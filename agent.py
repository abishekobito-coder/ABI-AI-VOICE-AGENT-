"""Event-driven background agent loop for SkyBrain.

Runs only while a task is active — sleeps with zero CPU usage when idle.
"""

from __future__ import annotations

import threading
import time
from typing import Callable, List, Optional

import pyautogui

from actions import (
    capture_screen_jpeg,
    execute_action,
    get_active_window_title,
    get_mouse_position,
)
from brain import AIBrain, BrainError
from config import AppConfig
from cybersec import check_local_tools, try_instant_cyber_reply
from fast_router import try_fast_actions
from memory import add_note, append_turn, clear_memory, get_notes
from safety import (
    check_banking_restricted,
    is_action_blocked,
    is_protected_focus_window,
    user_requested_open,
)


StatusCallback = Callable[[str, str], None]  # (level, message)
CaptureHook = Callable[[], None]


def _is_voice_question(goal: str) -> bool:
    """Return True for pure conversational/Q&A requests that need no screen click."""
    low = goal.strip().lower()
    if not low:
        return False
    # If the user asks for a desktop/UI action, let the screen agent handle it.
    action_words = ("open ", "click ", "type ", "write ", "scroll ", "press ", "close ", "launch ", "start ", "switch ", "save ", "copy ", "paste ")
    if any(low.startswith(w) for w in action_words):
        return False
    question_starts = (
        "what ", "who ", "why ", "how ", "when ", "where ",
        "explain ", "tell me ", "define ", "summarize ", "hi", "hello", "hey ",
    )
    return low.startswith(question_starts) or low.endswith("?")


class DesktopAgent:
    """Executes multi-step desktop tasks on a single background thread."""

    def __init__(
        self,
        on_status: StatusCallback,
        on_before_capture: Optional[CaptureHook] = None,
        on_after_capture: Optional[CaptureHook] = None,
        on_finish: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        self._brain = AIBrain()
        self._on_status = on_status
        self._on_before_capture = on_before_capture
        self._on_after_capture = on_after_capture
        self._on_finish = on_finish

        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, goal: str, cfg: AppConfig) -> bool:
        """Start running `goal` asynchronously. Returns False if already busy."""
        if self.is_running:
            self._on_status("warn", "Already running a task. Press Stop first.")
            return False

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            args=(goal, cfg),
            daemon=True,
        )
        self._thread.start()
        return True

    def stop(self) -> None:
        """Signal the agent loop to halt cleanly."""
        self._stop_event.set()

    def test_connection(self, cfg: AppConfig, callback: Callable[[bool, str], None]) -> None:
        """Run a lightweight API ping on a background thread."""

        def _worker() -> None:
            try:
                msg = self._brain.test_connection(cfg)
                callback(True, msg)
            except Exception as exc:
                callback(False, str(exc))

        threading.Thread(target=_worker, daemon=True).start()

    def _run_loop(self, goal: str, cfg: AppConfig) -> None:
        history: List[str] = []
        finish_kind = "stopped"
        finish_msg = "Stopped by user."

        # Strict banking/payment guard before doing anything.
        bank_hit = check_banking_restricted(goal)
        if bank_hit:
            finish_kind = "blocked"
            finish_msg = f"Blocked: banking/payment access is restricted ('{bank_hit}')."
            self._on_status("warn", finish_msg)
            if self._on_finish:
                self._on_finish(finish_kind, finish_msg)
            return

        self._on_status("info", f"Starting: {goal}")

        # Instant local fast path (~50ms, zero cloud API delay) for common commands.
        fast_actions = try_fast_actions(goal)
        if fast_actions:
            self._on_status("step", "⚡ Instant mode — executing immediately...")
            try:
                active_win = get_active_window_title()
                for act in fast_actions:
                    if self._stop_event.is_set():
                        break
                    block_reason = is_action_blocked(act, active_win)
                    if block_reason:
                        finish_kind = "blocked"
                        finish_msg = block_reason
                        self._on_status("warn", block_reason)
                        break
                    kind, desc = execute_action(act, allow_shell=cfg.allow_shell)
                    if kind == "done":
                        finish_kind = "done"
                        finish_msg = desc
                        self._on_status("done", f"Done: {desc}")
                        break
                    if kind == "error":
                        self._on_status("error", desc)
                    else:
                        self._on_status("action", desc)
            except pyautogui.FailSafeException:
                finish_kind = "stopped"
                finish_msg = "Emergency stop triggered (mouse moved to top-left corner)."
                self._on_status("warn", finish_msg)
            except Exception as exc:
                finish_kind = "error"
                finish_msg = f"Instant action error: {exc}"
                self._on_status("error", finish_msg)
            if self._on_finish:
                self._on_finish(finish_kind, finish_msg)
            return

        # Instant local memory commands ("remember that ...", "what do you remember", "forget memory").
        low_goal = goal.strip().lower()
        if low_goal.startswith(("remember that ", "remember ")):
            note = goal.split(" ", 2)[2] if low_goal.startswith("remember that ") else goal.split(" ", 1)[1]
            finish_kind = "done"
            finish_msg = add_note(note)
            self._on_status("done", finish_msg)
            if self._on_finish:
                self._on_finish(finish_kind, finish_msg)
            return
        if low_goal in ("forget memory", "clear memory", "reset memory"):
            finish_kind = "done"
            finish_msg = clear_memory()
            self._on_status("done", finish_msg)
            if self._on_finish:
                self._on_finish(finish_kind, finish_msg)
            return
        if "what do you remember" in low_goal or low_goal == "show memory":
            notes = get_notes()
            finish_kind = "done"
            finish_msg = (
                "Here is what I remember, Boss: " + "; ".join(notes[-5:])
                if notes
                else "I have no saved notes yet, Boss."
            )
            self._on_status("done", finish_msg)
            if self._on_finish:
                self._on_finish(finish_kind, finish_msg)
            return

        if "check security tools" in low_goal or "check cyber tools" in low_goal:
            found = [name for name, ok in check_local_tools().items() if ok]
            finish_kind = "done"
            finish_msg = (
                f"Installed security tools on this host, Boss: {', '.join(found)}."
                if found
                else "No Kali security tools found on Windows PATH, Boss — run them inside your Kali Linux VirtualBox VM."
            )
            self._on_status("done", finish_msg)
            if self._on_finish:
                self._on_finish(finish_kind, finish_msg)
            return

        # Instant cybersecurity tool lookup (<10 ms, zero cloud API delay).
        cyber_reply = try_instant_cyber_reply(goal)
        if cyber_reply:
            finish_kind = "done"
            finish_msg = cyber_reply
            self._on_status("done", cyber_reply)
            if self._on_finish:
                self._on_finish(finish_kind, finish_msg)
            return

        # Fast Dual-Brain conversational Q&A (zero screenshot delay -> spoken neural voice).
        if _is_voice_question(goal):
            self._on_status("step", "🧠 Thinking (ABI Dual Brain — zero delay)...")
            try:
                answer = self._brain.answer_text_question(cfg, goal)
                append_turn("boss", goal)
                append_turn("abi", answer)
                finish_kind = "done"
                finish_msg = answer
                self._on_status("done", answer)
            except BrainError as exc:
                finish_kind = "error"
                finish_msg = str(exc)
                self._on_status("error", finish_msg)
            if self._on_finish:
                self._on_finish(finish_kind, finish_msg)
            return

        self._on_status(
            "info",
            f"Brain: {cfg.provider.upper()} ({cfg.active_model()})",
        )

        try:
            last_ai_pos = get_mouse_position()
            for step in range(1, max(1, cfg.max_steps) + 1):
                if self._stop_event.is_set():
                    break

                # Skydive-style collaborative takeover: if user moved their mouse
                # significantly since the AI's last action, pause immediately.
                if step > 1:
                    cur_pos = get_mouse_position()
                    dx = abs(cur_pos[0] - last_ai_pos[0])
                    dy = abs(cur_pos[1] - last_ai_pos[1])
                    if dx > 75 or dy > 75:
                        finish_kind = "stopped"
                        finish_msg = "Paused — you moved the mouse and took control."
                        self._on_status("warn", finish_msg)
                        break

                # Capture screenshot with optional window hide so UI doesn't block target.
                if cfg.hide_during_capture and self._on_before_capture:
                    self._on_before_capture()
                    time.sleep(0.06)
                try:
                    jpeg = capture_screen_jpeg(
                        max_width=cfg.image_max_width,
                        quality=cfg.jpeg_quality,
                    )
                    active_win = get_active_window_title()
                finally:
                    if cfg.hide_during_capture and self._on_after_capture:
                        self._on_after_capture()

                if self._stop_event.is_set():
                    break

                win_block = check_banking_restricted(active_win)
                if win_block:
                    finish_kind = "blocked"
                    finish_msg = f"Blocked: active window is banking/payment ('{win_block}')."
                    self._on_status("warn", finish_msg)
                    break

                self._on_status("step", f"Step {step}/{cfg.max_steps} — thinking ({len(jpeg)//1024} KB)...")

                try:
                    decision = self._brain.decide_next_action(
                        cfg=cfg,
                        goal=goal,
                        screenshot_jpeg=jpeg,
                        history=history,
                        active_window=active_win,
                        step_num=step,
                    )
                except BrainError as exc:
                    finish_kind = "error"
                    finish_msg = str(exc)
                    self._on_status("error", finish_msg)
                    break

                if self._stop_event.is_set():
                    break

                block_reason = is_action_blocked(decision, active_win)
                if block_reason:
                    finish_kind = "blocked"
                    finish_msg = block_reason
                    self._on_status("warn", block_reason)
                    break

                # Focus protection: do NOT open new apps/URLs while user is on
                # YouTube, Mail, or Texts unless they explicitly asked to open one.
                act_name = str(decision.get("action", "")).strip().lower()
                if act_name in ("open_app", "open_url") and not user_requested_open(goal):
                    focus_hit = is_protected_focus_window(active_win)
                    if focus_hit:
                        finish_kind = "blocked"
                        finish_msg = (
                            f"Paused: kept your {focus_hit} window uninterrupted "
                            "(not opening anything else)."
                        )
                        self._on_status("warn", finish_msg)
                        break

                thought = str(decision.get("thought", "")).strip()
                if thought:
                    self._on_status("thought", thought)

                kind, desc = execute_action(decision, allow_shell=cfg.allow_shell)
                last_ai_pos = get_mouse_position()
                history.append(f"Step {step}: {decision.get('action')} -> {desc}")

                if kind == "done":
                    finish_kind = "done"
                    finish_msg = desc
                    self._on_status("done", f"Done: {desc}")
                    break
                if kind == "ask":
                    finish_kind = "ask"
                    finish_msg = desc
                    self._on_status("warn", f"Needs input: {desc}")
                    break
                if kind == "error":
                    self._on_status("error", desc)
                else:
                    self._on_status("action", desc)

                # Cooperative sleep so Stop responds immediately.
                waited = 0.0
                delay = max(0.1, float(cfg.step_delay))
                while waited < delay:
                    if self._stop_event.is_set():
                        break
                    chunk = min(0.1, delay - waited)
                    time.sleep(chunk)
                    waited += chunk
            else:
                finish_kind = "limit"
                finish_msg = f"Reached max steps ({cfg.max_steps})."
                self._on_status("warn", finish_msg)

        except pyautogui.FailSafeException:
            finish_kind = "stopped"
            finish_msg = "Emergency stop triggered (mouse moved to top-left corner)."
            self._on_status("warn", finish_msg)
        except Exception as exc:
            finish_kind = "error"
            finish_msg = f"Unexpected error: {exc}"
            self._on_status("error", finish_msg)
        finally:
            if self._on_finish:
                self._on_finish(finish_kind, finish_msg)
