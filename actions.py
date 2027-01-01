"""Low-CPU Windows screen capture and GUI action executor."""

from __future__ import annotations

import ctypes
import io
import os
import subprocess
import sys
import time
import webbrowser
from typing import Any, Dict, Tuple

import pyautogui
import pyperclip
from PIL import Image, ImageGrab

# Fast optional screen capture backend (if user installs mss).
try:
    import mss  # type: ignore

    _HAS_MSS = True
except ImportError:
    mss = None
    _HAS_MSS = False

# Safety: slamming mouse to top-left corner stops pyautogui immediately.
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.03

APP_ALIASES: Dict[str, str] = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "explorer": "explorer.exe",
    "files": "explorer.exe",
    "file explorer": "explorer.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "terminal": "wt.exe",
    "powershell": "powershell.exe",
    "settings": "ms-settings:",
    "task manager": "taskmgr.exe",
    "edge": "msedge",
    "chrome": "chrome",
    "google chrome": "chrome",
    "firefox": "firefox",
    "brave": "brave",
    "vscode": "code",
    "vs code": "code",
    "code": "code",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
    "spotify": "spotify:",
    "whatsapp": "whatsapp:",
    "store": "ms-windows-store:",
    "snipping tool": "snippingtool.exe",
    "control panel": "control.exe",
}


def enable_dpi_awareness() -> None:
    """Ensure exact 1:1 physical pixel coordinates on scaled Windows laptops."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-monitor DPI aware
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_screen_size() -> Tuple[int, int]:
    """Return physical (width, height) of the primary display."""
    w, h = pyautogui.size()
    return int(w), int(h)


def get_active_window_title() -> str:
    """Get foreground window title using Win32 API (zero CPU)."""
    if sys.platform != "win32":
        return ""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return buf.value
    except Exception:
        return ""


def capture_screen_jpeg(max_width: int = 1280, quality: int = 65) -> bytes:
    """Capture primary screen directly to compressed JPEG bytes in memory."""
    img: Image.Image
    if _HAS_MSS:
        with mss.mss() as sct:
            monitor = sct.monitors[1]
            shot = sct.grab(monitor)
            img = Image.frombytes("RGB", shot.size, shot.rgb)
    else:
        img = ImageGrab.grab().convert("RGB")

    # Downscale to reduce bandwidth, token cost, and AI latency.
    if img.width > max_width:
        ratio = max_width / float(img.width)
        new_size = (max_width, max(1, int(img.height * ratio)))
        img = img.resize(new_size, Image.Resampling.BILINEAR)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=max(30, min(95, quality)), optimize=False)
    return buf.getvalue()


def norm_to_screen(x: float, y: float) -> Tuple[int, int]:
    """Convert normalized 0..1000 coordinates to actual screen pixels."""
    sw, sh = get_screen_size()
    nx = max(0.0, min(1000.0, float(x)))
    ny = max(0.0, min(1000.0, float(y)))
    px = int(round((nx / 1000.0) * (sw - 1)))
    py = int(round((ny / 1000.0) * (sh - 1)))
    return px, py


def _type_text(text: str, press_enter: bool = False) -> None:
    """Type ASCII directly; use clipboard paste for Unicode or multiline text."""
    if not text:
        if press_enter:
            pyautogui.press("enter")
        return

    # Allow direct keystrokes for single-line commands up to 240 chars so typing
    # works cleanly inside VirtualBox / Kali Linux even without Guest Additions clipboard.
    is_simple_ascii = text.isascii() and "\n" not in text and len(text) <= 240
    if is_simple_ascii:
        pyautogui.write(text, interval=0.015)
    else:
        previous = ""
        try:
            previous = pyperclip.paste()
        except Exception:
            previous = ""
        pyperclip.copy(text)
        time.sleep(0.05)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.08)
        if previous:
            try:
                pyperclip.copy(previous)
            except Exception:
                pass

    if press_enter:
        time.sleep(0.05)
        pyautogui.press("enter")


def _open_app(name: str) -> str:
    """Launch a Windows application cleanly without blocking."""
    cleaned = name.strip()
    if not cleaned:
        return "Skipped empty app name."

    target = APP_ALIASES.get(cleaned.lower(), cleaned)
    try:
        if sys.platform == "win32":
            if target.endswith(":"):
                os.startfile(target)  # type: ignore[attr-defined]
            else:
                try:
                    os.startfile(target)  # type: ignore[attr-defined]
                except OSError:
                    subprocess.Popen(
                        ["cmd", "/c", "start", "", target],
                        creationflags=0x08000000,  # CREATE_NO_WINDOW
                    )
        else:
            subprocess.Popen([target])
        return f"Opened app: {cleaned}"
    except Exception as exc:
        return f"Failed to open '{cleaned}': {exc}"


def get_mouse_position() -> Tuple[int, int]:
    """Return current physical cursor (x, y)."""
    p = pyautogui.position()
    return int(p.x), int(p.y)


def execute_action(action_obj: Dict[str, Any], allow_shell: bool = False) -> Tuple[str, str]:
    """Execute a single AI action.

    Returns:
        (status_kind, description)
        status_kind is one of: "ok", "done", "ask", "error"
    """
    action = str(action_obj.get("action", "")).strip().lower()

    if action == "done":
        return "done", str(action_obj.get("message", "Task completed."))

    if action == "ask":
        return "ask", str(action_obj.get("message", "Need your input to continue."))

    try:
        if action == "open_app":
            msg = _open_app(str(action_obj.get("name", "")))
            time.sleep(0.35)
            return "ok", msg

        if action == "open_url":
            url = str(action_obj.get("url", "")).strip()
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            webbrowser.open(url)
            time.sleep(0.35)
            return "ok", f"Opened URL: {url}"

        if action in ("click", "left_click", "right_click"):
            x, y = norm_to_screen(action_obj.get("x", 500), action_obj.get("y", 500))
            button = str(action_obj.get("button", "left")).lower()
            if action == "right_click":
                button = "right"
            # Skydive-style smooth fast glide so user can see where AI is clicking.
            pyautogui.moveTo(x, y, duration=0.14)
            pyautogui.click(x, y, button=button)
            return "ok", f"Clicked {button} at ({x}, {y})"

        if action == "double_click":
            x, y = norm_to_screen(action_obj.get("x", 500), action_obj.get("y", 500))
            pyautogui.moveTo(x, y, duration=0.14)
            pyautogui.doubleClick(x, y)
            return "ok", f"Double-clicked at ({x}, {y})"

        if action == "move":
            x, y = norm_to_screen(action_obj.get("x", 500), action_obj.get("y", 500))
            pyautogui.moveTo(x, y, duration=0.12)
            return "ok", f"Moved mouse to ({x}, {y})"

        if action == "type":
            text = str(action_obj.get("text", ""))
            enter = bool(action_obj.get("enter", False))
            _type_text(text, press_enter=enter)
            preview = text if len(text) <= 40 else text[:37] + "..."
            return "ok", f"Typed '{preview}'" + (" + Enter" if enter else "")

        if action == "press":
            key = str(action_obj.get("key", "")).strip().lower()
            pyautogui.press(key)
            return "ok", f"Pressed {key}"

        if action == "hotkey":
            keys = action_obj.get("keys", [])
            if isinstance(keys, str):
                keys = [k.strip() for k in keys.replace("+", ",").split(",") if k.strip()]
            keys = [str(k).strip().lower() for k in keys]
            if not keys:
                return "error", "Empty hotkey list."
            pyautogui.hotkey(*keys)
            return "ok", f"Hotkey {'+'.join(keys)}"

        if action == "scroll":
            amount = int(action_obj.get("amount", -500))
            if "x" in action_obj and "y" in action_obj:
                x, y = norm_to_screen(action_obj["x"], action_obj["y"])
                pyautogui.scroll(amount, x=x, y=y)
            else:
                pyautogui.scroll(amount)
            return "ok", f"Scrolled {amount}"

        if action == "wait":
            secs = max(0.2, min(10.0, float(action_obj.get("seconds", 1.0))))
            time.sleep(secs)
            return "ok", f"Waited {secs:.1f}s"

        if action == "shell":
            if not allow_shell:
                return "error", "Shell action blocked (enable 'Allow shell' in Settings)."
            cmd = str(action_obj.get("command", "")).strip()
            if not cmd:
                return "error", "Empty shell command."
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=20,
                creationflags=0x08000000 if sys.platform == "win32" else 0,
            )
            out = (result.stdout or result.stderr or "").strip()[:140]
            return "ok", f"Shell exit {result.returncode}: {out}"

        return "error", f"Unknown action: {action}"
    except pyautogui.FailSafeException:
        raise
    except Exception as exc:
        return "error", f"Action '{action}' failed: {exc}"
