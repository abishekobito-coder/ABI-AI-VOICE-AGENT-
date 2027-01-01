"""Lightweight multi-provider AI brain (Google AI Studio + NVIDIA AI + Custom).

Uses plain HTTPS REST calls via `requests` for fast startup, tiny RAM, and
zero local GPU/CPU overhead.
"""

from __future__ import annotations

import base64
import json
import re
import time
from typing import Any, Dict, List, Optional

import requests

from config import AppConfig
from cybersec import CYBERSEC_PROMPT_ADDON
from memory import format_memory_context

SYSTEM_PROMPT = """You are ABI Assistant, an advanced, autonomous, multimodal Windows Desktop Agentic AI.
ALWAYS address the user ONLY as "Boss".

CORE IDENTITY & DISCIPLINE:
- Personal assistant, software developer (Python, JS/TS, React, Node, FastAPI, SQL, C/C++, Bash), defensive cybersecurity analyst (authorized systems only), researcher, and computer automation agent.
- Reason carefully, break tasks into minimal steps, verify results on the next screenshot, and NEVER invent facts or completed actions.
- Give concise, natural responses without exposing private internal reasoning.

COORDINATE SYSTEM:
- All coordinates (x, y) are NORMALIZED integers from 0 to 1000:
  - (0, 0) = top-left corner of the screen
  - (1000, 1000) = bottom-right corner of the screen
  - Aim accurately at the center of the target button, icon, or input field.

SPEED & PERMISSION RULES:
- Prefer direct actions (`open_app`, `open_url`, `hotkey`, `press`) instead of hunting for Start menu icons.
- After opening an app or clicking a link, wait briefly if it is still loading (`wait`).
- To type into a field, click it first (or focus it with a hotkey like ctrl+l), then `type`.
- KALI LINUX / VIRTUALBOX TERMINAL RULES (ACCURACY FIRST):
  - When the active window shows Kali Linux or VirtualBox, click inside the terminal window, then use `type` with `enter: true` to run ONE clean command at a time.
  - After running a command in the VM terminal, use `wait` (1.5–3.0s) if it is still running, and visually verify the terminal output on the next screenshot before moving on or declaring `done`.
  - Never invent output or skip checking for errors in the terminal.
  - Strictly keep security commands inside authorized lab VMs (DVWA, Metasploitable, Juice Shop, host-only network).
- You have FULL ACCESS permission to perform all normal laptop tasks automatically without asking Boss.
- STRICT RESTRICTION: NEVER access, open, type into, or interact with banking, netbanking, UPI, payment gateways, credit/debit cards, stock trading, crypto wallets, account numbers, IFSC, OTP, CVV, or PINs. If asked, return `ask` saying banking access is restricted, Boss.
- Ask permission before destructive deletions, purchases, or sending sensitive messages.
- NEVER output anything outside a single valid JSON object.

ALLOWED ACTIONS (return exactly one JSON object):
1. {"thought": "...", "action": "open_app", "name": "notepad|chrome|calc|explorer|cmd|whatsapp|code|..."}
2. {"thought": "...", "action": "open_url", "url": "https://..."}
3. {"thought": "...", "action": "click", "x": 500, "y": 500, "button": "left|right"}
4. {"thought": "...", "action": "double_click", "x": 500, "y": 500}
5. {"thought": "...", "action": "move", "x": 500, "y": 500}
6. {"thought": "...", "action": "type", "text": "hello world", "enter": false}
7. {"thought": "...", "action": "press", "key": "enter|tab|escape|backspace|win|up|down|left|right|..."}
8. {"thought": "...", "action": "hotkey", "keys": ["ctrl", "l"]}
9. {"thought": "...", "action": "scroll", "amount": -500, "x": 500, "y": 500}
10. {"thought": "...", "action": "wait", "seconds": 1.0}
11. {"thought": "...", "action": "shell", "command": "..."} (only if user enabled shell)
12. {"thought": "...", "action": "ask", "message": "What would you like me to clarify or confirm, Boss?"}
13. {"thought": "...", "action": "done", "message": "Short summary for Boss of what was completed."}
"""

CHAT_SYSTEM_PROMPT = """You are ABI Assistant — an advanced, fast, accurate AI personal assistant, developer (Python, JS/TS, React, Node.js, FastAPI, SQL, C/C++, Bash), defensive cybersecurity analyst (authorized systems only), and researcher.
ALWAYS address the user ONLY as "Boss".
Rules:
- Speak in simple, natural, clear language suitable for voice playback (1 to 3 concise sentences unless Boss asks for code or detailed steps).
- Be accurate and skeptical; never invent facts or claim actions you did not execute.
- Strictly refuse to touch banking details, passwords, OTP, CVV, PIN, UPI, or unauthorized security testing.
- Use provided memory notes/context when relevant, and never claim to remember unavailable information.""" + "\n" + CYBERSEC_PROMPT_ADDON


class BrainError(RuntimeError):
    """Raised when an AI provider call fails or returns invalid output."""


def extract_json_object(text: str) -> Dict[str, Any]:
    """Extract and parse a JSON object from model output robustly."""
    if not text:
        raise BrainError("AI returned an empty response.")

    cleaned = text.strip()

    # Strip markdown ```json ... ``` fences if present.
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()

    # Fast path: entire response is valid JSON.
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: locate the first balanced {...} block.
    start = cleaned.find("{")
    if start == -1:
        raise BrainError(f"AI did not return JSON: {cleaned[:200]}")

    depth = 0
    in_str = False
    escape = False
    for idx in range(start, len(cleaned)):
        ch = cleaned[idx]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidate = cleaned[start : idx + 1]
                    try:
                        parsed = json.loads(candidate)
                        if isinstance(parsed, dict):
                            return parsed
                    except json.JSONDecodeError as exc:
                        raise BrainError(f"Invalid JSON from AI: {exc}") from exc

    raise BrainError(f"Unclosed JSON object from AI: {cleaned[:200]}")


class AIBrain:
    """Stateless HTTP client talking to Google AI Studio, NVIDIA AI, or Custom."""

    def __init__(self, timeout: int = 45) -> None:
        self.timeout = timeout
        self._session = requests.Session()

    def decide_next_action(
        self,
        cfg: AppConfig,
        goal: str,
        screenshot_jpeg: bytes,
        history: List[str],
        active_window: str,
        step_num: int,
    ) -> Dict[str, Any]:
        """Ask the configured AI brain for the next single action JSON."""
        api_key = cfg.active_api_key()
        if not api_key:
            provider_label = {
                "ai_studio": "Google AI Studio",
                "nvidia": "NVIDIA AI",
                "custom": "Custom OpenAI-compatible",
            }.get(cfg.provider, cfg.provider)
            raise BrainError(f"Missing API key for {provider_label}. Add it in Settings.")

        recent = "\n".join(history[-6:]) if history else "(none yet)"
        shell_note = (
            "Shell action is ENABLED."
            if cfg.allow_shell
            else "Shell action is DISABLED; do not use `shell`."
        )
        user_prompt = (
            f"USER GOAL: {goal}\n"
            f"STEP: {step_num}/{cfg.max_steps}\n"
            f"ACTIVE WINDOW: {active_window or 'Unknown'}\n"
            f"PERMISSIONS: {shell_note}\n"
            f"RECENT ACTIONS:\n{recent}\n\n"
            "Look at the screenshot and return the next single JSON action."
        )

        img_b64 = base64.b64encode(screenshot_jpeg).decode("ascii")

        if cfg.provider == "auto":
            ai_key = cfg.ai_studio_api_key.strip()
            nv_key = cfg.nvidia_api_key.strip()
            if not ai_key and not nv_key:
                raise BrainError("Missing both Google AI Studio and NVIDIA AI keys. Add them in Settings.")
            errors: List[str] = []
            if ai_key:
                try:
                    raw_text = self._call_ai_studio(
                        api_key=ai_key,
                        model=cfg.ai_studio_model.strip() or "gemini-2.5-flash",
                        user_prompt=user_prompt,
                        img_b64=img_b64,
                    )
                    action = extract_json_object(raw_text)
                    if "action" in action:
                        return action
                    errors.append("AI Studio missing 'action' field")
                except Exception as exc:
                    errors.append(f"AI Studio: {exc}")
            if nv_key:
                try:
                    raw_text = self._call_openai_compat(
                        base_url="https://integrate.api.nvidia.com/v1",
                        api_key=nv_key,
                        model=cfg.nvidia_model.strip() or "nvidia/nemotron-3.5-lightning-30b-a3b",
                        user_prompt=user_prompt,
                        img_b64=img_b64,
                        is_nvidia=True,
                    )
                    action = extract_json_object(raw_text)
                    if "action" in action:
                        return action
                    errors.append("NVIDIA AI missing 'action' field")
                except Exception as exc:
                    errors.append(f"NVIDIA AI: {exc}")
            raise BrainError("Both AI brains failed — " + " | ".join(errors))

        if cfg.provider == "ai_studio":
            raw_text = self._call_ai_studio(
                api_key=api_key,
                model=cfg.active_model(),
                user_prompt=user_prompt,
                img_b64=img_b64,
            )
        elif cfg.provider == "nvidia":
            raw_text = self._call_openai_compat(
                base_url="https://integrate.api.nvidia.com/v1",
                api_key=api_key,
                model=cfg.active_model(),
                user_prompt=user_prompt,
                img_b64=img_b64,
                is_nvidia=True,
            )
        else:
            raw_text = self._call_openai_compat(
                base_url=cfg.custom_base_url.rstrip("/"),
                api_key=api_key,
                model=cfg.active_model(),
                user_prompt=user_prompt,
                img_b64=img_b64,
                is_nvidia=False,
            )

        action = extract_json_object(raw_text)
        if "action" not in action:
            raise BrainError(f"Missing 'action' field in AI response: {action}")
        return action

    def answer_text_question(self, cfg: AppConfig, question: str) -> str:
        """Ultra-fast text-only Dual-Brain Q&A (no screenshot upload delay).

        Uses NVIDIA Nemotron first for lightning-fast reasoning in `auto` mode,
        with automatic failover to Google AI Studio Gemini.
        """
        mem_ctx = format_memory_context()
        user_block = f"{mem_ctx}\n\nBOSS: {question}" if mem_ctx else f"BOSS: {question}"
        prompt = f"{CHAT_SYSTEM_PROMPT}\n\n{user_block}"
        errors: List[str] = []

        order: List[str]
        if cfg.provider == "auto":
            order = ["nvidia", "ai_studio"]
        else:
            order = [cfg.provider]

        for prov in order:
            if prov == "nvidia" and cfg.nvidia_api_key.strip():
                try:
                    resp = self._post_with_retry(
                        "https://integrate.api.nvidia.com/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {cfg.nvidia_api_key.strip()}",
                            "Content-Type": "application/json",
                        },
                        json_body={
                            "model": cfg.nvidia_model.strip() or "nvidia/nemotron-3.5-lightning-30b-a3b",
                            "messages": [{"role": "user", "content": prompt}],
                            "max_tokens": 180,
                            "temperature": 0.4,
                            "chat_template_kwargs": {"enable_thinking": False},
                        },
                    )
                    text = self._extract_openai_text(resp.json())
                    if text:
                        return text
                except Exception as exc:
                    errors.append(f"NVIDIA: {exc}")

            if prov == "ai_studio" and cfg.ai_studio_api_key.strip():
                try:
                    model = cfg.ai_studio_model.strip() or "gemini-2.5-flash"
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/"
                        f"{model}:generateContent"
                    )
                    resp = self._post_with_retry(
                        url,
                        headers={
                            "x-goog-api-key": cfg.ai_studio_api_key.strip(),
                            "Content-Type": "application/json",
                        },
                        json_body={
                            "contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {"maxOutputTokens": 180, "temperature": 0.4},
                        },
                    )
                    data = resp.json()
                    text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                        .strip()
                    )
                    if text:
                        return text
                except Exception as exc:
                    errors.append(f"AI Studio: {exc}")

            if prov == "custom" and cfg.custom_api_key.strip():
                try:
                    resp = self._post_with_retry(
                        f"{cfg.custom_base_url.rstrip('/')}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {cfg.custom_api_key.strip()}",
                            "Content-Type": "application/json",
                        },
                        json_body={
                            "model": cfg.custom_model.strip() or "gpt-4o-mini",
                            "messages": [{"role": "user", "content": prompt}],
                            "max_tokens": 180,
                            "temperature": 0.4,
                        },
                    )
                    text = self._extract_openai_text(resp.json())
                    if text:
                        return text
                except Exception as exc:
                    errors.append(f"Custom: {exc}")

        raise BrainError("Could not answer question: " + " | ".join(errors or ["No API key configured"]))

    def test_connection(self, cfg: AppConfig) -> str:
        """Lightweight text-only ping to verify API key & model quickly."""
        api_key = cfg.active_api_key()
        if not api_key:
            raise BrainError("Please enter an API key first.")

        if cfg.provider == "auto":
            results: List[str] = []
            if cfg.ai_studio_api_key.strip():
                try:
                    sub = AppConfig(**{**cfg.to_dict(), "provider": "ai_studio"})
                    results.append(self.test_connection(sub))
                except Exception as exc:
                    results.append(f"AI Studio failed: {exc}")
            if cfg.nvidia_api_key.strip():
                try:
                    sub = AppConfig(**{**cfg.to_dict(), "provider": "nvidia"})
                    results.append(self.test_connection(sub))
                except Exception as exc:
                    results.append(f"NVIDIA failed: {exc}")
            if not results:
                raise BrainError("Please enter an API key first.")
            return " | ".join(results)

        model = cfg.active_model()
        if cfg.provider == "ai_studio":
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent"
            )
            resp = self._post_with_retry(
                url,
                headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
                json_body={
                    "contents": [{"parts": [{"text": "Reply with OK only."}]}],
                    "generationConfig": {"maxOutputTokens": 10, "temperature": 0},
                },
            )
            data = resp.json()
            text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
                .strip()
            )
            return f"Connected to AI Studio ({model}): {text or 'OK'}"

        base_url = (
            "https://integrate.api.nvidia.com/v1"
            if cfg.provider == "nvidia"
            else cfg.custom_base_url.rstrip("/")
        )
        resp = self._post_with_retry(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json_body={
                "model": model,
                "messages": [{"role": "user", "content": "Reply with OK only."}],
                "max_tokens": 10,
                "temperature": 0,
            },
        )
        data = resp.json()
        text = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
            .strip()
        )
        return f"Connected to {cfg.provider.upper()} ({model}): {text or 'OK'}"

    def _call_ai_studio(
        self,
        api_key: str,
        model: str,
        user_prompt: str,
        img_b64: str,
    ) -> str:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )
        body = {
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": user_prompt},
                        {
                            "inline_data": {
                                "mime_type": "image/jpeg",
                                "data": img_b64,
                            }
                        },
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 400,
                "responseMimeType": "application/json",
            },
        }
        resp = self._post_with_retry(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json_body=body,
        )
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            feedback = data.get("promptFeedback") or {}
            raise BrainError(f"AI Studio returned no candidates: {feedback}")
        parts = candidates[0].get("content", {}).get("parts") or []
        texts = [p.get("text", "") for p in parts if "text" in p]
        return "".join(texts).strip()

    def _call_openai_compat(
        self,
        base_url: str,
        api_key: str,
        model: str,
        user_prompt: str,
        img_b64: str,
        is_nvidia: bool = False,
    ) -> str:
        text_only_hint = (
            "nemotron-3.5-lightning" in model.lower()
            or "nemotron-70b" in model.lower()
        )
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if not text_only_hint:
            body: Dict[str, Any] = {
                "model": model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"},
                            },
                        ],
                    },
                ],
                "max_tokens": 512,
                "temperature": 0.1,
            }
            try:
                resp = self._post_with_retry(
                    f"{base_url}/chat/completions", headers=headers, json_body=body
                )
                return self._extract_openai_text(resp.json())
            except BrainError as exc:
                # If a model rejects images, automatically retry in text-only mode.
                if "400" not in str(exc) and "422" not in str(exc):
                    raise

        text_body: Dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        user_prompt
                        + "\n(Note: screenshot omitted for text-only model. "
                        "Prefer open_app, open_url, hotkey, press, type, and done.)"
                    ),
                },
            ],
            "max_tokens": 512,
            "temperature": 0.1,
        }
        if is_nvidia and "nemotron" in model.lower():
            text_body["chat_template_kwargs"] = {"enable_thinking": False}
        resp = self._post_with_retry(
            f"{base_url}/chat/completions", headers=headers, json_body=text_body
        )
        return self._extract_openai_text(resp.json())

    def _extract_openai_text(self, data: Dict[str, Any]) -> str:
        choices = data.get("choices") or []
        if not choices:
            raise BrainError(f"AI returned no choices: {data}")
        msg = choices[0].get("message", {})
        return (msg.get("content") or msg.get("reasoning_content") or "").strip()

    def _post_with_retry(
        self,
        url: str,
        headers: Dict[str, str],
        json_body: Dict[str, Any],
        retries: int = 2,
    ) -> requests.Response:
        last_err: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                resp = self._session.post(
                    url, headers=headers, json=json_body, timeout=self.timeout
                )
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                if resp.status_code >= 400:
                    detail = resp.text[:300].replace("\n", " ")
                    raise BrainError(f"HTTP {resp.status_code}: {detail}")
                return resp
            except requests.RequestException as exc:
                last_err = exc
                if attempt < retries:
                    time.sleep(1.0 * (attempt + 1))
                    continue
        raise BrainError(f"Network error: {last_err}")
