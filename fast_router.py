"""Ultra-fast local command router (~50ms, zero API latency).

Handles common everyday commands immediately without waiting for a cloud AI
round-trip. Complex multi-step commands seamlessly fall through to the AI brain.
"""

from __future__ import annotations

import re
import urllib.parse
from typing import Any, Dict, List, Optional

_APP_KEYWORDS = {
    "notepad": "notepad",
    "calculator": "calc",
    "calc": "calc",
    "paint": "paint",
    "file explorer": "explorer",
    "explorer": "explorer",
    "files": "explorer",
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "edge",
    "firefox": "firefox",
    "brave": "brave",
    "vs code": "code",
    "vscode": "code",
    "code": "code",
    "terminal": "terminal",
    "command prompt": "cmd",
    "cmd": "cmd",
    "powershell": "powershell",
    "settings": "settings",
    "task manager": "task manager",
    "whatsapp": "whatsapp",
    "spotify": "spotify",
    "word": "word",
    "excel": "excel",
    "powerpoint": "powerpoint",
    "snipping tool": "snipping tool",
    "control panel": "control panel",
}

_SITE_SHORTCUTS = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "chatgpt": "https://chatgpt.com",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "twitter": "https://x.com",
    "x": "https://x.com",
    "linkedin": "https://www.linkedin.com",
    "reddit": "https://www.reddit.com",
    "maps": "https://maps.google.com",
    "google maps": "https://maps.google.com",
    "drive": "https://drive.google.com",
    "google drive": "https://drive.google.com",
}


def try_fast_actions(goal: str) -> Optional[List[Dict[str, Any]]]:
    """Return a list of instant local actions if `goal` is a simple command.

    Returns None when the command needs the full cloud AI vision brain.
    """
    raw = goal.strip()
    if not raw:
        return None
    low = raw.lower().rstrip(".!?")

    # Skip fast path if it's a compound multi-clause instruction except "open X and type Y".
    m_open_type = re.match(
        r"^open\s+(notepad|word)\s+(?:and\s+)?(?:type|write)\s*:?\s*(.+)$",
        raw,
        re.IGNORECASE,
    )
    if m_open_type:
        app_name = m_open_type.group(1).lower()
        text = m_open_type.group(2).strip()
        return [
            {"action": "open_app", "name": app_name},
            {"action": "wait", "seconds": 0.9},
            {"action": "type", "text": text, "enter": False},
            {"action": "done", "message": f"Opened {app_name} and typed your message."},
        ]

    # "search <query> on youtube" / "play <query> on youtube"
    m_yt = re.match(r"^(?:search|play|find)\s+(.+?)\s+on\s+youtube$", raw, re.IGNORECASE)
    if m_yt:
        q = urllib.parse.quote_plus(m_yt.group(1).strip())
        return [
            {"action": "open_url", "url": f"https://www.youtube.com/results?search_query={q}"},
            {"action": "done", "message": f"Opened YouTube search for {m_yt.group(1).strip()}."},
        ]

    # "search google for <query>" / "google <query>"
    m_g = re.match(
        r"^(?:search\s+(?:google\s+)?for|google)\s+(.+)$", raw, re.IGNORECASE
    )
    if m_g and " and " not in low:
        q = urllib.parse.quote_plus(m_g.group(1).strip())
        return [
            {"action": "open_url", "url": f"https://www.google.com/search?q={q}"},
            {"action": "done", "message": f"Searched Google for {m_g.group(1).strip()}."},
        ]

    # Direct "open <app or website>"
    m_open = re.match(r"^(?:open|launch|start)\s+(.+)$", low)
    if m_open and " and " not in low:
        target = m_open.group(1).strip()
        if target in _APP_KEYWORDS:
            return [
                {"action": "open_app", "name": _APP_KEYWORDS[target]},
                {"action": "done", "message": f"Opened {target}."},
            ]
        if target in _SITE_SHORTCUTS:
            return [
                {"action": "open_url", "url": _SITE_SHORTCUTS[target]},
                {"action": "done", "message": f"Opened {target}."},
            ]
        if re.match(r"^[a-z0-9.-]+\.[a-z]{2,}(?:/.*)?$", target):
            return [
                {"action": "open_url", "url": f"https://{target}"},
                {"action": "done", "message": f"Opened {target}."},
            ]

    # Direct typing
    m_type = re.match(r"^(?:type|write)\s*:?\s*(.+)$", raw, re.IGNORECASE)
    if m_type and " in " not in low and " into " not in low:
        text = m_type.group(1).strip()
        return [
            {"action": "type", "text": text, "enter": False},
            {"action": "done", "message": "Typed your text."},
        ]

    # Quick media / window controls
    shortcuts = {
        "copy": ({"action": "hotkey", "keys": ["ctrl", "c"]}, "Copied."),
        "paste": ({"action": "hotkey", "keys": ["ctrl", "v"]}, "Pasted."),
        "cut": ({"action": "hotkey", "keys": ["ctrl", "x"]}, "Cut."),
        "undo": ({"action": "hotkey", "keys": ["ctrl", "z"]}, "Undone."),
        "select all": ({"action": "hotkey", "keys": ["ctrl", "a"]}, "Selected all."),
        "save": ({"action": "hotkey", "keys": ["ctrl", "s"]}, "Saved."),
        "new tab": ({"action": "hotkey", "keys": ["ctrl", "t"]}, "Opened new tab."),
        "close tab": ({"action": "hotkey", "keys": ["ctrl", "w"]}, "Closed tab."),
        "close window": ({"action": "hotkey", "keys": ["alt", "f4"]}, "Closed window."),
        "switch app": ({"action": "hotkey", "keys": ["alt", "tab"]}, "Switched app."),
        "minimize all": ({"action": "hotkey", "keys": ["win", "d"]}, "Minimized all windows."),
        "show desktop": ({"action": "hotkey", "keys": ["win", "d"]}, "Showing desktop."),
        "lock screen": ({"action": "hotkey", "keys": ["win", "l"]}, "Locked screen."),
        "press enter": ({"action": "press", "key": "enter"}, "Pressed Enter."),
        "scroll down": ({"action": "scroll", "amount": -600}, "Scrolled down."),
        "scroll up": ({"action": "scroll", "amount": 600}, "Scrolled up."),
        "volume up": ({"action": "press", "key": "volumeup"}, "Volume up."),
        "volume down": ({"action": "press", "key": "volumedown"}, "Volume down."),
        "mute": ({"action": "press", "key": "volumemute"}, "Toggled mute."),
    }
    if low in shortcuts:
        act, msg = shortcuts[low]
        return [act, {"action": "done", "message": msg}]

    return None
