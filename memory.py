"""Lightweight local memory store for ABI Assistant (`abi_memory.json`).

Keeps user-approved preferences/facts and short rolling conversation context
locally on disk with zero database overhead and 0% idle CPU.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Dict, List, Any

MEMORY_PATH = Path(__file__).resolve().parent / "abi_memory.json"
MAX_HISTORY = 10
MAX_NOTES = 40


def _default_data() -> Dict[str, Any]:
    return {
        "user_title": "Boss",
        "notes": [],
        "history": [],
    }


def load_memory(path: Path = MEMORY_PATH) -> Dict[str, Any]:
    if not path.exists():
        return _default_data()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return _default_data()
        data.setdefault("user_title", "Boss")
        data.setdefault("notes", [])
        data.setdefault("history", [])
        return data
    except (OSError, json.JSONDecodeError):
        return _default_data()


def save_memory(data: Dict[str, Any], path: Path = MEMORY_PATH) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def add_note(note: str, path: Path = MEMORY_PATH) -> str:
    """Save a user-approved preference or project fact."""
    clean = note.strip()
    if not clean:
        return "Nothing to remember, Boss."
    data = load_memory(path)
    notes: List[str] = list(data.get("notes", []))
    if clean not in notes:
        notes.append(clean)
        data["notes"] = notes[-MAX_NOTES:]
        save_memory(data, path)
    return f"Got it, Boss. I will remember: {clean}"


def clear_memory(path: Path = MEMORY_PATH) -> str:
    """Clear stored notes and conversation history."""
    save_memory(_default_data(), path)
    return "Memory cleared, Boss."


def get_notes(path: Path = MEMORY_PATH) -> List[str]:
    return list(load_memory(path).get("notes", []))


def append_turn(role: str, content: str, path: Path = MEMORY_PATH) -> None:
    """Record a short conversation turn for continuity."""
    clean = content.strip()
    if not clean:
        return
    data = load_memory(path)
    hist: List[Dict[str, Any]] = list(data.get("history", []))
    hist.append({"role": role, "text": clean[:240], "ts": int(time.time())})
    data["history"] = hist[-MAX_HISTORY:]
    save_memory(data, path)


def format_memory_context(path: Path = MEMORY_PATH) -> str:
    """Format compact memory context for injection into AI prompts."""
    data = load_memory(path)
    parts: List[str] = []
    notes = data.get("notes") or []
    if notes:
        parts.append("USER PREFERENCES / NOTES:\n- " + "\n- ".join(notes[-10:]))
    hist = data.get("history") or []
    if hist:
        lines = [f"{h.get('role', 'user').upper()}: {h.get('text', '')}" for h in hist[-6:]]
        parts.append("RECENT CONTEXT:\n" + "\n".join(lines))
    return "\n\n".join(parts)
