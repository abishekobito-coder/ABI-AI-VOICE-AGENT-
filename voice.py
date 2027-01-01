"""Crystal-clear human-like female voice (edge-tts neural) + STT for SkyBrain.

Uses already-installed `edge-tts` (free Microsoft neural female voice, e.g.
en-US-JennyNeural / en-IN-NeerjaNeural) played silently via built-in Windows
`winmm.dll` MCI — zero extra pip installs, 0% idle CPU, with automatic offline
fallback to Windows SAPI female voice.
"""

from __future__ import annotations

import asyncio
import base64
import ctypes
import io
import math
import os
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave
from typing import Callable, Optional

import requests

from config import AppConfig

try:
    import edge_tts  # type: ignore

    _HAS_EDGE_TTS = True
except ImportError:
    edge_tts = None
    _HAS_EDGE_TTS = False

try:
    import sounddevice as sd  # type: ignore

    _HAS_SD = True
except ImportError:
    sd = None
    _HAS_SD = False

DEFAULT_NEURAL_VOICE = "en-US-JennyNeural"
_CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_speak_lock = threading.Lock()


def _play_mp3_windows_mci(mp3_path: str) -> None:
    """Play an MP3 file silently on Windows using built-in winmm.dll MCI."""
    winmm = ctypes.windll.winmm
    alias = f"skybrain_{int(time.time() * 1000) % 100000}"
    try:
        winmm.mciSendStringW(f'open "{mp3_path}" type mpegvideo alias {alias}', None, 0, None)
        winmm.mciSendStringW(f"play {alias} wait", None, 0, None)
    finally:
        winmm.mciSendStringW(f"close {alias}", None, 0, None)


def _speak_edge_tts(text: str, voice_name: str = DEFAULT_NEURAL_VOICE) -> bool:
    """Generate and play natural neural speech via edge-tts. Returns True on success."""
    if not _HAS_EDGE_TTS or sys.platform != "win32":
        return False

    tmp_path = ""
    try:
        fd, tmp_path = tempfile.mkstemp(prefix="skybrain_", suffix=".mp3")
        os.close(fd)

        async def _save() -> None:
            communicate = edge_tts.Communicate(text=text, voice=voice_name, rate="+6%")
            await communicate.save(tmp_path)

        asyncio.run(_save())
        if os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 0:
            _play_mp3_windows_mci(tmp_path)
            return True
        return False
    except Exception:
        return False
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _speak_sapi_fallback(text: str, rate: int = 1) -> None:
    """Offline fallback using built-in Windows SAPI female voice."""
    if sys.platform != "win32":
        return
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "try { "
        "  $f = $s.GetInstalledVoices() | Where-Object { "
        "    $_.Enabled -and $_.VoiceInfo.Gender -eq 'Female' "
        "  } | Select-Object -First 1; "
        "  if ($f) { $s.SelectVoice($f.VoiceInfo.Name) } "
        "  else { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female) } "
        "} catch {}; "
        f"$s.Rate = {int(max(-2, min(4, rate)))}; "
        "$s.Volume = 100; "
        "$s.Speak($env:SKYBRAIN_TTS)"
    )
    env = os.environ.copy()
    env["SKYBRAIN_TTS"] = text
    subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=20,
        creationflags=_CREATE_NO_WINDOW,
    )


def speak_async(text: str, enabled: bool = True, voice_name: str = DEFAULT_NEURAL_VOICE) -> None:
    """Speak clearly like a real human female voice on a background thread."""
    if not enabled or not text or sys.platform != "win32":
        return

    clean = text.replace("\n", " ").strip()
    if not clean:
        return
    if len(clean) > 260:
        clean = clean[:257] + "..."

    def _worker() -> None:
        if not _speak_lock.acquire(blocking=False):
            return
        try:
            if not _speak_edge_tts(clean, voice_name=voice_name):
                _speak_sapi_fallback(clean)
        except Exception:
            pass
        finally:
            _speak_lock.release()

    threading.Thread(target=_worker, daemon=True).start()


def speak_greeting_async(enabled: bool = True) -> None:
    """Warm human-voice greeting when run.bat launches ABI Assistant."""
    speak_async("Hi Boss! ABI Assistant is ready. Just tap me or speak whenever you need me.", enabled=enabled)


def _record_wav_bytes(
    max_seconds: float = 7.0,
    sample_rate: int = 16000,
    silence_seconds: float = 1.3,
    silence_threshold: int = 450,
    stop_event: Optional[threading.Event] = None,
) -> bytes:
    """Record mono 16-bit PCM WAV with simple silence auto-stop."""
    if not _HAS_SD:
        raise RuntimeError("sounddevice is not installed.")

    chunk_frames = int(sample_rate * 0.2)
    max_chunks = max(1, int(max_seconds / 0.2))
    silence_chunks_needed = max(2, int(silence_seconds / 0.2))

    frames: list[bytes] = []
    heard_speech = False
    silent_count = 0

    with sd.RawInputStream(
        samplerate=sample_rate,
        channels=1,
        dtype="int16",
        blocksize=chunk_frames,
    ) as stream:
        for _ in range(max_chunks):
            if stop_event and stop_event.is_set():
                break
            data, _overflow = stream.read(chunk_frames)
            raw = bytes(data)
            frames.append(raw)

            samples = struct.unpack(f"<{len(raw) // 2}h", raw)
            if samples:
                rms = math.sqrt(sum(s * s for s in samples) / len(samples))
                if rms >= silence_threshold:
                    heard_speech = True
                    silent_count = 0
                elif heard_speech:
                    silent_count += 1
                    if silent_count >= silence_chunks_needed:
                        break

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"".join(frames))
    return buf.getvalue()


def _transcribe_with_ai_studio(wav_bytes: bytes, api_key: str, model: str) -> str:
    """Send recorded WAV to Google AI Studio for accurate speech-to-text."""
    audio_b64 = base64.b64encode(wav_bytes).decode("ascii")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent"
    )
    body = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            "Transcribe the spoken command exactly. "
                            "Return only the plain command text, no quotes or extra commentary. "
                            "If no speech is heard, return EMPTY."
                        )
                    },
                    {
                        "inline_data": {
                            "mime_type": "audio/wav",
                            "data": audio_b64,
                        }
                    },
                ],
            }
        ],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 120},
    }
    resp = requests.post(
        url,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        json=body,
        timeout=25,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"AI Studio STT HTTP {resp.status_code}: {resp.text[:200]}")
    data = resp.json()
    text = (
        data.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [{}])[0]
        .get("text", "")
        .strip()
    )
    return "" if text.upper() == "EMPTY" else text


def _listen_windows_sapi(timeout_seconds: int = 8) -> str:
    """Offline fallback using built-in Windows SpeechRecognitionEngine."""
    if sys.platform != "win32":
        return ""
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$r = New-Object System.Speech.Recognition.SpeechRecognitionEngine; "
        "$r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar)); "
        "$r.SetInputToDefaultAudioDevice(); "
        f"$res = $r.Recognize([TimeSpan]::FromSeconds({int(timeout_seconds)})); "
        "if ($res) { Write-Output $res.Text }"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
        timeout=timeout_seconds + 6,
        creationflags=_CREATE_NO_WINDOW,
    )
    return (proc.stdout or "").strip()


def listen_once_async(
    cfg: AppConfig,
    on_result: Callable[[Optional[str], Optional[str]], None],
    stop_event: Optional[threading.Event] = None,
) -> None:
    """Record one spoken command on a background thread and invoke on_result(text, err)."""

    def _worker() -> None:
        try:
            ai_studio_key = cfg.ai_studio_api_key.strip()
            if _HAS_SD and ai_studio_key:
                wav = _record_wav_bytes(stop_event=stop_event)
                text = _transcribe_with_ai_studio(
                    wav,
                    api_key=ai_studio_key,
                    model=cfg.ai_studio_model.strip() or "gemini-2.5-flash",
                )
                if text:
                    on_result(text, None)
                    return
                on_result(None, "Didn't catch any speech. Try again.")
                return

            text = _listen_windows_sapi()
            if text:
                on_result(text, None)
            else:
                on_result(None, "Didn't catch any speech. Try again.")
        except Exception as exc:
            on_result(None, str(exc))

    threading.Thread(target=_worker, daemon=True).start()
