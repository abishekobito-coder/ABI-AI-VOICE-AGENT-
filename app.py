"""SkyBrain — Ultra-fast floating Logo Orb + Desktop Agentic AI UI.

0.0% idle CPU (pure event-driven tkinter).
- Starts as a sleek draggable floating Logo Orb ("logo wise").
- Click orb -> command bar (auto-executes immediately on voice or Enter).
- Full access for normal desktop tasks; STRICTLY blocks banking/payment apps & sites.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Optional

from actions import enable_dpi_awareness
from agent import DesktopAgent
from config import AppConfig, PRESET_MODELS, load_config, save_config
from voice import listen_once_async, speak_async, speak_greeting_async

BG = "#0f1117"
SURFACE = "#181c26"
INPUT_BG = "#11141c"
BORDER = "#2a3042"
FG = "#e8ecf4"
MUTED = "#8c96ad"
ACCENT = "#4f8cff"
ACCENT_HOVER = "#6aa0ff"
SUCCESS = "#34d399"
WARN = "#fbbf24"
DANGER = "#f87171"
TRANSPARENT_KEY = "#010203"


class FloatingLogoOrb(tk.Toplevel):
    """Compact draggable floating SkyBrain logo widget (always on top)."""

    def __init__(
        self,
        master: tk.Tk,
        on_click: callable,
        on_voice: callable,
        on_settings: callable,
        on_stop: callable,
        on_exit: callable,
    ) -> None:
        super().__init__(master)
        self._on_click = on_click
        self._on_voice = on_voice
        self._on_settings = on_settings
        self._on_stop = on_stop
        self._on_exit = on_exit

        self._drag_x = 0
        self._drag_y = 0
        self._moved = False

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=TRANSPARENT_KEY)
        try:
            self.attributes("-transparentcolor", TRANSPARENT_KEY)
        except tk.TclError:
            pass

        size = 64
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{size}x{size}+{sw - size - 26}+{sh - size - 78}")

        self.canvas = tk.Canvas(
            self,
            width=size,
            height=size,
            bg=TRANSPARENT_KEY,
            highlightthickness=0,
            cursor="hand2",
        )
        self.canvas.pack()

        # Outer glowing ring + inner dark badge + crisp lightning emblem.
        self._ring = self.canvas.create_oval(3, 3, size - 3, size - 3, fill=BG, outline=ACCENT, width=3)
        self._inner = self.canvas.create_oval(9, 9, size - 9, size - 9, fill=SURFACE, outline="")
        self._icon = self.canvas.create_text(
            size // 2,
            size // 2 - 1,
            text="⚡",
            fill=FG,
            font=("Segoe UI Emoji", 20),
        )

        # Right-click context menu.
        self.menu = tk.Menu(self, tearoff=0, bg=SURFACE, fg=FG, activebackground=ACCENT, activeforeground="#fff")
        self.menu.add_command(label="🎙 Talk Now", command=self._on_voice)
        self.menu.add_command(label="⌨ Open Bar", command=self._on_click)
        self.menu.add_command(label="⚙ Settings", command=self._on_settings)
        self.menu.add_command(label="■ Stop", command=self._on_stop)
        self.menu.add_separator()
        self.menu.add_command(label="Exit", command=self._on_exit)

        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._do_drag)
        self.canvas.bind("<ButtonRelease-1>", self._release)
        self.canvas.bind("<Button-3>", self._show_menu)

    def set_state(self, color: str, icon: str = "⚡") -> None:
        self.canvas.itemconfig(self._ring, outline=color)
        self.canvas.itemconfig(self._icon, text=icon)

    def _start_drag(self, event: tk.Event) -> None:
        self._drag_x = event.x
        self._drag_y = event.y
        self._moved = False

    def _do_drag(self, event: tk.Event) -> None:
        dx = event.x - self._drag_x
        dy = event.y - self._drag_y
        if abs(dx) > 3 or abs(dy) > 3:
            self._moved = True
        nx = self.winfo_x() + dx
        ny = self.winfo_y() + dy
        self.geometry(f"+{nx}+{ny}")

    def _release(self, _event: tk.Event) -> None:
        if not self._moved:
            self._on_click()

    def _show_menu(self, event: tk.Event) -> None:
        self.menu.tk_popup(event.x_root, event.y_root)


class LiveStatusPill(tk.Toplevel):
    """Tiny Skydive-style floating caption pill showing what the AI is doing."""

    def __init__(self, master: tk.Tk) -> None:
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=SURFACE)
        self.label = tk.Label(
            self,
            text="",
            bg=SURFACE,
            fg=FG,
            font=("Segoe UI", 8, "bold"),
            padx=10,
            pady=5,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        self.label.pack()
        self.withdraw()

    def show_near(self, orb: FloatingLogoOrb, text: str, color: str = ACCENT) -> None:
        short = text if len(text) <= 44 else text[:41] + "..."
        self.label.config(text=short, fg=FG, highlightbackground=color)
        self.update_idletasks()
        pw = self.winfo_reqwidth()
        ph = self.winfo_reqheight()
        ox = orb.winfo_x()
        oy = orb.winfo_y()
        x = max(12, ox - pw - 10)
        y = max(12, oy + (orb.winfo_height() - ph) // 2)
        self.geometry(f"+{x}+{y}")
        self.deiconify()

    def hide(self) -> None:
        self.withdraw()


class SkyBrainApp:
    """Floating Logo Orb + fast auto-run command bar."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.cfg: AppConfig = load_config()
        self.mode = "orb"  # "orb" | "bar" | "full"
        self.show_settings = not bool(self.cfg.active_api_key())
        self._listening = False

        self.root.title("ABI Assistant")
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", self.cfg.always_on_top)
        self.root.resizable(True, True)
        self.root.minsize(460, 118)

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        w, h = 540, 460 if self.show_settings else 320
        self.root.geometry(f"{w}x{h}+{max(20, sw - w - 26)}+{max(20, sh - h - 150)}")

        self.agent = DesktopAgent(
            on_status=self._threadsafe_status,
            on_before_capture=self._threadsafe_hide,
            on_after_capture=self._threadsafe_show,
            on_finish=self._threadsafe_finish,
        )

        # Tk variables.
        self.goal_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready • Full access (Banking blocked)")
        self.provider_var = tk.StringVar(value=self.cfg.provider)
        self.api_key_var = tk.StringVar(value=self._get_ui_key())
        self.model_var = tk.StringVar(value=self.cfg.active_model())
        self.custom_url_var = tk.StringVar(value=self.cfg.custom_base_url)
        self.max_steps_var = tk.IntVar(value=self.cfg.max_steps)
        self.step_delay_var = tk.DoubleVar(value=self.cfg.step_delay)
        self.hide_capture_var = tk.BooleanVar(value=self.cfg.hide_during_capture)
        self.allow_shell_var = tk.BooleanVar(value=self.cfg.allow_shell)
        self.topmost_var = tk.BooleanVar(value=self.cfg.always_on_top)
        self.voice_reply_var = tk.BooleanVar(value=self.cfg.voice_reply)

        self._configure_styles()
        self._build_ui()

        self.orb = FloatingLogoOrb(
            master=self.root,
            on_click=self._toggle_from_orb,
            on_voice=self._on_voice,
            on_settings=self._open_settings_panel,
            on_stop=self._on_stop,
            on_exit=self._on_close,
        )
        self.pill = LiveStatusPill(self.root)

        self.root.bind("<Escape>", lambda _e: self._on_stop())
        self.root.protocol("WM_DELETE_WINDOW", self._minimize_to_orb)

        # Start cleanly as the floating Logo Orb ("logo wise") if keys are ready.
        if self.cfg.active_api_key():
            self.root.withdraw()
            self.mode = "orb"
        else:
            self.mode = "full"
            self.show_settings = True
            self._refresh_visibility()

        # Greet user aloud in a friendly female voice right when run.bat starts!
        self.root.after(250, lambda: speak_greeting_async(enabled=bool(self.voice_reply_var.get())))

    def _configure_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TCombobox",
            fieldbackground=INPUT_BG,
            background=SURFACE,
            foreground=FG,
            arrowcolor=FG,
            bordercolor=BORDER,
        )

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=BG, padx=10, pady=8)
        outer.pack(fill="both", expand=True)

        # Header
        header = tk.Frame(outer, bg=BG)
        header.pack(fill="x", pady=(0, 6))

        tk.Label(header, text="⚡ ABI Assistant", bg=BG, fg=FG, font=("Segoe UI", 10, "bold")).pack(side="left")

        self.badge = tk.Label(
            header,
            text=self._provider_badge(),
            bg=SURFACE,
            fg=ACCENT,
            font=("Segoe UI", 8, "bold"),
            padx=7,
            pady=2,
        )
        self.badge.pack(side="left", padx=(8, 0))

        self.guard_badge = tk.Label(
            header,
            text="🛡 Bank Lock",
            bg=SURFACE,
            fg=SUCCESS,
            font=("Segoe UI", 7, "bold"),
            padx=6,
            pady=2,
        )
        self.guard_badge.pack(side="left", padx=(6, 0))

        tk.Button(
            header,
            text="Logo",
            command=self._minimize_to_orb,
            bg=SURFACE,
            fg=MUTED,
            relief="flat",
            bd=0,
            padx=7,
            pady=2,
            font=("Segoe UI", 8),
            cursor="hand2",
        ).pack(side="right", padx=(4, 0))

        tk.Button(
            header,
            text="Settings",
            command=self._toggle_settings,
            bg=SURFACE,
            fg=FG,
            relief="flat",
            bd=0,
            padx=7,
            pady=2,
            font=("Segoe UI", 8),
            cursor="hand2",
        ).pack(side="right", padx=(4, 0))

        self.expand_btn = tk.Button(
            header,
            text="Log",
            command=self._toggle_log,
            bg=SURFACE,
            fg=MUTED,
            relief="flat",
            bd=0,
            padx=7,
            pady=2,
            font=("Segoe UI", 8),
            cursor="hand2",
        )
        self.expand_btn.pack(side="right")

        # Command bar (auto-executes immediately on Enter or Voice!)
        cmd_row = tk.Frame(outer, bg=SURFACE, highlightbackground=BORDER, highlightthickness=1)
        cmd_row.pack(fill="x")

        self.goal_entry = tk.Entry(
            cmd_row,
            textvariable=self.goal_var,
            bg=SURFACE,
            fg=FG,
            insertbackground=FG,
            relief="flat",
            font=("Segoe UI", 10),
        )
        self.goal_entry.pack(side="left", fill="x", expand=True, padx=10, pady=8)
        self.goal_entry.bind("<Return>", lambda _e: self._on_run())

        self.stop_btn = tk.Button(
            cmd_row,
            text="■",
            command=self._on_stop,
            bg=BORDER,
            fg=DANGER,
            relief="flat",
            bd=0,
            padx=9,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            state="disabled",
            cursor="hand2",
        )
        self.stop_btn.pack(side="right", padx=(2, 5), pady=4)

        self.run_btn = tk.Button(
            cmd_row,
            text="Go",
            command=self._on_run,
            bg=ACCENT,
            fg="#ffffff",
            activebackground=ACCENT_HOVER,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=12,
            pady=6,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        self.run_btn.pack(side="right", padx=(2, 2), pady=4)

        self.mic_btn = tk.Button(
            cmd_row,
            text="🎙",
            command=self._on_voice,
            bg=BORDER,
            fg=FG,
            activebackground=ACCENT,
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            padx=9,
            pady=6,
            font=("Segoe UI", 9),
            cursor="hand2",
        )
        self.mic_btn.pack(side="right", padx=(0, 2), pady=4)

        # Status line
        status_row = tk.Frame(outer, bg=BG)
        status_row.pack(fill="x", pady=(5, 0))
        self.status_dot = tk.Label(status_row, text="●", bg=BG, fg=SUCCESS, font=("Segoe UI", 8))
        self.status_dot.pack(side="left")
        tk.Label(
            status_row,
            textvariable=self.status_var,
            bg=BG,
            fg=MUTED,
            font=("Segoe UI", 8),
            anchor="w",
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        # Body (Settings + Live Log)
        self.body_frame = tk.Frame(outer, bg=BG)

        self.settings_frame = tk.Frame(
            self.body_frame,
            bg=SURFACE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        self._build_settings(self.settings_frame)

        log_frame = tk.Frame(
            self.body_frame,
            bg=INPUT_BG,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        log_frame.pack(fill="both", expand=True, pady=(6, 0))

        self.log_text = tk.Text(
            log_frame,
            bg=INPUT_BG,
            fg=FG,
            relief="flat",
            wrap="word",
            font=("Consolas", 9),
            padx=8,
            pady=6,
            height=9,
            state="disabled",
        )
        self.log_text.pack(side="left", fill="both", expand=True)

        scroll = tk.Scrollbar(log_frame, command=self.log_text.yview)
        scroll.pack(side="right", fill="y")
        self.log_text.configure(yscrollcommand=scroll.set)

        self.log_text.tag_config("info", foreground=MUTED)
        self.log_text.tag_config("step", foreground=ACCENT)
        self.log_text.tag_config("thought", foreground="#c4b5fd")
        self.log_text.tag_config("action", foreground=FG)
        self.log_text.tag_config("done", foreground=SUCCESS)
        self.log_text.tag_config("warn", foreground=WARN)
        self.log_text.tag_config("error", foreground=DANGER)

        self._append_log("info", "Ready, Boss. Full access ON (banking/payment locked).")

    def _build_settings(self, parent: tk.Frame) -> None:
        row0 = tk.Frame(parent, bg=SURFACE)
        row0.pack(fill="x", pady=(0, 6))
        tk.Label(row0, text="AI Brain:", bg=SURFACE, fg=FG, font=("Segoe UI", 8, "bold"), width=9, anchor="w").pack(side="left")
        for val, text in [
            ("auto", "Auto (Both)"),
            ("ai_studio", "AI Studio"),
            ("nvidia", "NVIDIA"),
            ("custom", "Custom"),
        ]:
            tk.Radiobutton(
                row0,
                text=text,
                variable=self.provider_var,
                value=val,
                command=self._on_provider_change,
                bg=SURFACE,
                fg=FG,
                selectcolor=INPUT_BG,
                activebackground=SURFACE,
                activeforeground=FG,
                font=("Segoe UI", 8),
            ).pack(side="left", padx=(0, 8))

        row1 = tk.Frame(parent, bg=SURFACE)
        row1.pack(fill="x", pady=(0, 6))
        tk.Label(row1, text="API Key:", bg=SURFACE, fg=FG, font=("Segoe UI", 8), width=9, anchor="w").pack(side="left")
        tk.Entry(
            row1,
            textvariable=self.api_key_var,
            show="•",
            bg=INPUT_BG,
            fg=FG,
            insertbackground=FG,
            relief="flat",
            font=("Segoe UI", 9),
        ).pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=3)
        tk.Button(
            row1,
            text="Test",
            command=self._on_test,
            bg=BORDER,
            fg=FG,
            relief="flat",
            bd=0,
            padx=8,
            pady=3,
            font=("Segoe UI", 8),
            cursor="hand2",
        ).pack(side="right")

        row2 = tk.Frame(parent, bg=SURFACE)
        row2.pack(fill="x", pady=(0, 6))
        tk.Label(row2, text="Model:", bg=SURFACE, fg=FG, font=("Segoe UI", 8), width=9, anchor="w").pack(side="left")
        self.model_combo = ttk.Combobox(
            row2,
            textvariable=self.model_var,
            values=PRESET_MODELS.get(self.provider_var.get(), []),
            font=("Segoe UI", 8),
        )
        self.model_combo.pack(side="left", fill="x", expand=True)

        self.url_row = tk.Frame(parent, bg=SURFACE)
        tk.Label(self.url_row, text="Base URL:", bg=SURFACE, fg=FG, font=("Segoe UI", 8), width=9, anchor="w").pack(side="left")
        tk.Entry(
            self.url_row,
            textvariable=self.custom_url_var,
            bg=INPUT_BG,
            fg=FG,
            insertbackground=FG,
            relief="flat",
            font=("Segoe UI", 8),
        ).pack(side="left", fill="x", expand=True, ipady=2)

        row3 = tk.Frame(parent, bg=SURFACE)
        row3.pack(fill="x", pady=(2, 4))
        tk.Label(row3, text="Steps:", bg=SURFACE, fg=MUTED, font=("Segoe UI", 8)).pack(side="left")
        tk.Spinbox(
            row3, from_=3, to=60, width=4, textvariable=self.max_steps_var,
            bg=INPUT_BG, fg=FG, relief="flat", buttonbackground=SURFACE,
        ).pack(side="left", padx=(4, 10))
        tk.Checkbutton(row3, text="Voice reply", variable=self.voice_reply_var, bg=SURFACE, fg=MUTED, selectcolor=INPUT_BG, font=("Segoe UI", 8)).pack(side="left", padx=(0, 8))
        tk.Checkbutton(row3, text="Hide capture", variable=self.hide_capture_var, bg=SURFACE, fg=MUTED, selectcolor=INPUT_BG, font=("Segoe UI", 8)).pack(side="left", padx=(0, 8))
        tk.Checkbutton(row3, text="Full shell", variable=self.allow_shell_var, bg=SURFACE, fg=SUCCESS, selectcolor=INPUT_BG, font=("Segoe UI", 8)).pack(side="left")

        row4 = tk.Frame(parent, bg=SURFACE)
        row4.pack(fill="x", pady=(2, 0))
        tk.Button(
            row4,
            text="Save",
            command=self._save_ui_to_config,
            bg=ACCENT,
            fg="#ffffff",
            relief="flat",
            bd=0,
            padx=12,
            pady=4,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        ).pack(side="right")
        tk.Label(
            row4,
            text="🛡 Banking, UPI, cards & payments are always blocked.",
            bg=SURFACE,
            fg=MUTED,
            font=("Segoe UI", 7),
        ).pack(side="left")

    def _get_ui_key(self) -> str:
        p = self.cfg.provider
        if p == "auto":
            return self.cfg.ai_studio_api_key
        if p == "ai_studio":
            return self.cfg.ai_studio_api_key
        if p == "nvidia":
            return self.cfg.nvidia_api_key
        return self.cfg.custom_api_key

    def _provider_badge(self) -> str:
        return {
            "auto": "Dual AI",
            "ai_studio": "AI Studio",
            "nvidia": "NVIDIA AI",
            "custom": "Custom",
        }.get(self.cfg.provider, self.cfg.provider)

    def _on_provider_change(self) -> None:
        old = self.cfg.provider
        model_val = self.model_var.get().strip()
        is_combined = " + " in model_val
        if old == "ai_studio":
            self.cfg.ai_studio_api_key = self.api_key_var.get().strip()
            if model_val and not is_combined:
                self.cfg.ai_studio_model = model_val
        elif old == "nvidia":
            self.cfg.nvidia_api_key = self.api_key_var.get().strip()
            if model_val and not is_combined:
                self.cfg.nvidia_model = model_val
        elif old == "custom":
            self.cfg.custom_api_key = self.api_key_var.get().strip()
            if model_val and not is_combined:
                self.cfg.custom_model = model_val

        new_p = self.provider_var.get()
        self.cfg.provider = new_p
        self.api_key_var.set(self._get_ui_key())
        self.model_combo["values"] = PRESET_MODELS.get(new_p, [])
        self.model_var.set(self.cfg.active_model())
        self.badge.config(text=self._provider_badge())

    def _save_ui_to_config(self) -> None:
        p = self.provider_var.get()
        self.cfg.provider = p
        model_val = self.model_var.get().strip()
        is_combined = " + " in model_val
        if p in ("auto", "ai_studio"):
            self.cfg.ai_studio_api_key = self.api_key_var.get().strip() or self.cfg.ai_studio_api_key
            if p == "ai_studio" and model_val and not is_combined:
                self.cfg.ai_studio_model = model_val
        elif p == "nvidia":
            self.cfg.nvidia_api_key = self.api_key_var.get().strip()
            if model_val and not is_combined:
                self.cfg.nvidia_model = model_val
        else:
            self.cfg.custom_api_key = self.api_key_var.get().strip()
            if model_val and not is_combined:
                self.cfg.custom_model = model_val
            self.cfg.custom_base_url = self.custom_url_var.get().strip()

        self.cfg.max_steps = int(self.max_steps_var.get())
        self.cfg.step_delay = float(self.step_delay_var.get())
        self.cfg.hide_during_capture = bool(self.hide_capture_var.get())
        self.cfg.allow_shell = bool(self.allow_shell_var.get())
        self.cfg.always_on_top = bool(self.topmost_var.get())
        self.cfg.voice_reply = bool(self.voice_reply_var.get())
        save_config(self.cfg)
        self.badge.config(text=self._provider_badge())
        self.root.attributes("-topmost", self.cfg.always_on_top)
        self._append_log("done", "Settings saved.")

    def _toggle_from_orb(self) -> None:
        if self.mode == "orb":
            self.mode = "bar"
            self.show_settings = False
            self.root.deiconify()
            self._refresh_visibility()
            self.goal_entry.focus_set()
        else:
            self._minimize_to_orb()

    def _minimize_to_orb(self) -> None:
        self.mode = "orb"
        self.root.withdraw()

    def _open_settings_panel(self) -> None:
        self.mode = "full"
        self.show_settings = True
        self.root.deiconify()
        self._refresh_visibility()

    def _toggle_settings(self) -> None:
        if self.mode == "bar":
            self.mode = "full"
            self.show_settings = True
        else:
            self.show_settings = not self.show_settings
        self._refresh_visibility()

    def _toggle_log(self) -> None:
        self.mode = "bar" if self.mode == "full" else "full"
        self._refresh_visibility()

    def _refresh_visibility(self) -> None:
        if self.mode == "bar":
            self.body_frame.pack_forget()
            self.expand_btn.config(text="Log")
            self.root.geometry("540x118")
        else:
            self.body_frame.pack(fill="both", expand=True, pady=(6, 0))
            self.expand_btn.config(text="Compact")
            if self.show_settings:
                self.settings_frame.pack(fill="x", pady=(0, 6))
                if self.provider_var.get() == "custom":
                    self.url_row.pack(fill="x", pady=(0, 6))
                else:
                    self.url_row.pack_forget()
                self.root.geometry("540x460")
            else:
                self.settings_frame.pack_forget()
                self.root.geometry("540x300")

    def _on_test(self) -> None:
        self._save_ui_to_config()
        self._set_status("Testing...", ACCENT)
        self.agent.test_connection(
            self.cfg,
            lambda ok, msg: self.root.after(0, self._on_test_done, ok, msg),
        )

    def _on_test_done(self, ok: bool, msg: str) -> None:
        self._append_log("done" if ok else "error", msg)
        self._set_status("Connected" if ok else "Failed", SUCCESS if ok else DANGER)

    def _on_run(self) -> None:
        goal = self.goal_var.get().strip()
        if not goal:
            return
        self._save_ui_to_config()
        if self.agent.start(goal, self.cfg):
            self.run_btn.config(state="disabled")
            self.stop_btn.config(state="normal")
            self.orb.set_state(ACCENT, "⋯")
            self._set_status("Running...", ACCENT)

    def _on_stop(self) -> None:
        if self.agent.is_running:
            self.agent.stop()
            self.orb.set_state(WARN, "■")
            self._set_status("Stopping...", WARN)

    def _on_voice(self) -> None:
        if self._listening or self.agent.is_running:
            return
        self._listening = True
        self.mic_btn.config(bg=DANGER, fg="#ffffff", text="●")
        self.orb.set_state(DANGER, "🎙")
        self.pill.show_near(self.orb, "Listening... speak now", DANGER)
        self._set_status("Listening...", DANGER)

        def _done(text: Optional[str], err: Optional[str]) -> None:
            def _apply() -> None:
                self._listening = False
                self.mic_btn.config(bg=BORDER, fg=FG, text="🎙")
                if text:
                    self.goal_var.set(text)
                    self._append_log("done", f"Heard: {text}")
                    # Auto-execute immediately without waiting for Run click!
                    self._on_run()
                else:
                    self.orb.set_state(ACCENT, "⚡")
                    self._append_log("warn", err or "No speech detected.")
                    self._set_status("Ready", MUTED)

            self.root.after(0, _apply)

        listen_once_async(self.cfg, _done)

    def _append_log(self, level: str, text: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{text}\n", level)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _set_status(self, text: str, color: str) -> None:
        self.status_var.set(text)
        self.status_dot.config(fg=color)

    # Thread-safe UI hooks.
    def _threadsafe_status(self, level: str, msg: str) -> None:
        def _apply() -> None:
            self._append_log(level, msg)
            color = {"done": SUCCESS, "error": DANGER, "warn": WARN}.get(level, ACCENT)
            short = msg if len(msg) <= 56 else msg[:53] + "..."
            self._set_status(short, color)
            if self.mode == "orb":
                self.pill.show_near(self.orb, short, color)

        self.root.after(0, _apply)

    def _threadsafe_hide(self) -> None:
        if self.mode != "orb":
            self.root.after(0, self.root.withdraw)

    def _threadsafe_show(self) -> None:
        if self.mode != "orb":
            self.root.after(0, self.root.deiconify)

    def _threadsafe_finish(self, kind: str, msg: str) -> None:
        def _apply() -> None:
            self.run_btn.config(state="normal")
            self.stop_btn.config(state="disabled")
            icon_map = {
                "done": (SUCCESS, "✓"),
                "blocked": (WARN, "🛡"),
                "error": (DANGER, "!"),
                "stopped": (WARN, "⚡"),
                "ask": (WARN, "?"),
            }
            color, icon = icon_map.get(kind, (ACCENT, "⚡"))
            self.orb.set_state(color, icon)
            self._set_status(f"Idle • {kind.upper()}", color)
            if self.mode == "orb":
                self.pill.show_near(self.orb, msg or kind.upper(), color)
            # If an API error occurred, reveal the log so the user sees why immediately.
            if kind == "error":
                self.mode = "full"
                self.show_settings = False
                self._refresh_visibility()
                self.root.deiconify()
            elif self.mode != "orb":
                self.root.deiconify()
            if kind in ("done", "blocked", "ask", "error", "stopped") and msg:
                speak_async(msg, enabled=bool(self.voice_reply_var.get()))
            # Reset orb emblem and hide pill after 2.8s (one-shot timer, 0% CPU).
            def _reset() -> None:
                if not self.agent.is_running and not self._listening:
                    self.orb.set_state(ACCENT, "⚡")
                    self.pill.hide()

            self.root.after(2800, _reset)

        self.root.after(0, _apply)

    def _on_close(self) -> None:
        self.agent.stop()
        self.root.destroy()


def main() -> None:
    enable_dpi_awareness()
    root = tk.Tk()
    SkyBrainApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
