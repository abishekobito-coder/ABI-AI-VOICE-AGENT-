# ABI AI Voice Agent (ABI Assistant)

An ultra-lightweight, floating **Desktop Agentic AI & Voice Assistant** for **Windows** and **Kali Linux** with **0% idle CPU**, **Dual AI Brain failover** (Google AI Studio + NVIDIA AI), **Skydive-style human takeover**, **crystal-clear neural female voice**, **local memory**, and an **authorized-lab Red Team + Blue Team cybersecurity module**.

> **Security & Privacy Notice:** This repository contains **authorized source code only**. No API keys, credentials, or local memory files are committed. Copy `config.example.json` to `config.json` locally and add your own API keys (or use environment variables: `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `NVIDIA_API_KEY`).

---

## Key Features

### 1. Floating Logo Orb & Live Status Pill (`app.py`)
- Launches as a sleek, draggable `64×64` always-on-top orb with **0% idle CPU** (pure event-driven `tkinter` — zero Electron/Chromium bloat).
- Live ring colors & icons show exact state: ready (`⚡`), listening (`🎙`), working (`⋯`), done (`✓`), blocked (`🛡`).
- Floating **Live Status Pill** beside the orb displays real-time actions and auto-hides when idle.
- **Left-click** orb to toggle the command bar; **right-click** for **Talk Now**, **Open Bar**, **Settings**, **Stop**, or **Exit**.

### 2. Dual AI Brain (`auto` mode) (`brain.py`, `config.py`)
- Combines **Google AI Studio (`gemini-2.5-flash`)** and **NVIDIA AI (`nvidia/nemotron-3.5-lightning-30b-a3b`)** in one self-healing configuration:
  - **Voice Q&A / Coding / Security questions** → routed straight to **NVIDIA Nemotron** (zero screenshot delay) with automatic failover to **Google AI Studio**.
  - **Screen / Mouse / App automation** → routed to **Google AI Studio** for vision accuracy with automatic failover to **NVIDIA Nemotron**.
  - Also supports standalone **AI Studio**, **NVIDIA**, or any **Custom OpenAI-compatible** endpoint.
- Built-in self-healing loader prevents invalid combined model strings from breaking API calls.

### 3. Natural Human Female Voice (`voice.py`)
- Uses **`edge-tts`** (`en-US-JennyNeural`) for crisp, natural human speech played silently via Windows `winmm.dll` MCI (zero popup windows, zero API key needed).
- Automatic offline fallback to Windows SAPI female voice (`Zira` / `Hazel` / `Heera`).
- Voice input records via `sounddevice` (auto-stops on pause) and transcribes with Google AI Studio audio (with offline Windows SAPI fallback).
- Greets you on startup when `run.bat` launches and speaks task completions, questions, and safety warnings.

### 4. Instant Local Fast Router (`fast_router.py`)
- Everyday commands execute locally in **~50 ms** with zero cloud API wait:
  - `open chrome`, `open notepad and type <text>`, `open calculator`, `open youtube`, `search <query> on youtube`, `search google for <query>`, `volume up/down/mute`, `copy`, `paste`, `save`, `close tab`, `close window`, `switch app`, `show desktop`, etc.

### 5. Skydive-Style Human-Like Automation (`actions.py`, `agent.py`)
- Smooth, visible cursor glides (`0.14s`) before clicking so you can follow every action.
- **Collaborative takeover:** moving your physical mouse more than `75px` during a task **immediately pauses** the agent and returns control to you.
- Emergency aborts: press **`Esc`**, click **Stop**, or slam the mouse to the **top-left corner** (`pyautogui` failsafe).
- **Kali Linux / VirtualBox Terminal optimized:** direct keystrokes up to `240` characters (works even when Guest Additions clipboard sharing is disabled), runs one command at a time, and waits to visually verify output.

### 6. Strict Safety & Focus Protection (`safety.py`)
- **Banking & Financial Lock (always ON):** strictly blocks access to banking, netbanking, UPI, payment gateways, credit/debit cards, stock trading, crypto wallets, account numbers, IFSC, OTP, CVV, ATM/UPI PINs, and active banking windows.
- **Focus Protection:** does **not** pop open unrelated apps or URLs while you are actively watching/reading **YouTube**, **Mail/Gmail/Outlook**, or **Texts/WhatsApp/Telegram/Messages** unless you explicitly ask to open something.

### 7. Local Memory System (`memory.py`)
- Lightweight local JSON store (`abi_memory.json`) for project continuity and user-approved notes:
  - `remember that <note>` — saves a note locally.
  - `what do you remember?` — reads back saved notes.
  - `forget memory` — clears all stored memory.

### 8. Authorized-Lab Cybersecurity Module — Red Team + Blue Team (`cybersec.py`)
- Strictly scoped to **authorized systems and isolated labs** (Kali Linux VirtualBox VM, Metasploitable, OWASP Juice Shop, DVWA, WebGoat, host-only virtual networks).
- Instant local cheat-sheet (`~13 ms`) for `nmap`, `wireshark`, `burpsuite`, `zaproxy`, `sqlmap`, `gobuster`, `nikto`, `metasploit`, `john`, `hashcat`, `hydra`, `aircrack-ng`, `ghidra`, `volatility`, `suricata`, `snort`, `yara`, and `instaloader`.
- Command **`check security tools`** checks which tools are installed on `PATH`.
- Includes a Markdown penetration-testing report skeleton (`build_report_template`).
- Never fabricates scan results or targets unauthorized third-party systems.

---

## Project Structure

```text
app.py                # Floating Logo Orb, Live Status Pill, command bar & Settings UI
agent.py              # Background agent loop, fast routing, memory & safety enforcement
brain.py              # Dual-Brain AI client (Google AI Studio + NVIDIA AI + Custom)
actions.py            # DPI-aware screen capture, smooth cursor glides & VirtualBox typing
voice.py              # edge-tts neural female voice + sounddevice STT + SAPI fallback
safety.py             # Banking/payment lock & YouTube/Mail/Texts focus protection
fast_router.py        # ~50 ms local instant command router
cybersec.py           # Authorized-lab Red Team / Blue Team module & instant tool guides
memory.py             # Lightweight local JSON memory store
config.py             # Self-healing configuration loader/saver
config.example.json   # Safe template configuration (NO API keys)
run.bat               # Windows double-click launcher (pythonw)
requirements.txt      # Python dependencies
```

---

## Setup — Windows

1. Clone the repository:
   ```bash
   git clone https://github.com/abishekobito-coder/ABI-AI-VOICE-AGENT-.git
   cd ABI-AI-VOICE-AGENT-
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `config.example.json` to `config.json` and add your free API keys (or paste them inside **Settings** after launching):
   - **Google AI Studio:** https://aistudio.google.com/apikey (`gemini-2.5-flash`)
   - **NVIDIA AI (NIM):** https://build.nvidia.com/ (`nvidia/nemotron-3.5-lightning-30b-a3b`)
4. Double-click **`run.bat`** (or run `python app.py`).

## Setup — Kali Linux (VirtualBox VM)

```bash
sudo apt update && sudo apt install -y python3-tk python3-venv scrot xclip portaudio19-dev mpg123
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

For mic input inside VirtualBox: shut down the VM → **Settings → Audio** → enable **Audio** and **Audio Input** → inside Kali run `pavucontrol` and verify the input meter moves.

---

## License & Responsible Use

Intended strictly for personal productivity, software development, and **authorized cybersecurity labs**. Never use against systems without explicit written permission.
