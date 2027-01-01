"""Authorized Red Team + Blue Team Cybersecurity Module for ABI Assistant.

Strictly scoped to authorized testing networks and isolated labs (e.g., Kali
Linux VirtualBox VM, Metasploitable, OWASP Juice Shop, DVWA, WebGoat).
"""

from __future__ import annotations

import shutil
from typing import Dict, List, Optional, Tuple

CYBERSEC_PROMPT_ADDON = """
CYBERSECURITY MODULE (RED TEAM + BLUE TEAM — AUTHORIZED LABS ONLY):
- Primary lab environment: Kali Linux inside VirtualBox VM (host-only / isolated network), Metasploitable, OWASP Juice Shop, DVWA, WebGoat, local test apps.
- Red Team (authorized testing & CTFs only): recon, port/service enumeration, vulnerability identification, web/API testing (SQLi, XSS, auth), password auditing, privilege escalation, AD labs, wireless lab auditing, reverse engineering, misconfigurations, attack-path analysis, remediation.
  - For every test: state purpose, authorized target, methodology, command + explanation, expected output, verification, and remediation.
- Blue Team: SOC, SIEM, threat hunting, incident response, log analysis, network/firewall monitoring, endpoint security, digital forensics, MITRE ATT&CK mapping, Suricata/Snort/YARA detection rules.
- Supported tools: Nmap, Wireshark, Burp Suite, OWASP ZAP, Metasploit, SQLmap, Gobuster, Nikto, John the Ripper, Hashcat, Ghidra, Volatility, Hydra, Aircrack-ng, Suricata, Snort, YARA. Verify tool availability before instructing execution.
- Reporting format: Executive summary, Scope & authorization, Methodology, Vulnerability description, Evidence, Severity, Impact, Reproduction steps, Remediation, Retest results.
- STRICT SAFETY RULES:
  - Ask for clarification when target authorization or scope is unclear.
  - Never target third-party systems without explicit authorization.
  - Never facilitate credential theft, destructive attacks, stealthy persistence, malware deployment, or unauthorized data extraction.
  - Never invent scan results or claim a vulnerability exists without evidence.
"""

COMMON_TOOLS: List[str] = [
    "nmap",
    "wireshark",
    "tshark",
    "burpsuite",
    "zaproxy",
    "msfconsole",
    "sqlmap",
    "gobuster",
    "nikto",
    "john",
    "hashcat",
    "ghidra",
    "volatility",
    "hydra",
    "aircrack-ng",
    "suricata",
    "snort",
    "yara",
]


def check_local_tools(tools: List[str] | None = None) -> Dict[str, bool]:
    """Check which security tools are installed on PATH locally (zero network)."""
    names = tools if tools is not None else COMMON_TOOLS
    return {name: shutil.which(name) is not None for name in names}


def build_report_template(title: str, scope: str = "Authorized Lab (Kali Linux VM)") -> str:
    """Return a clean Markdown penetration-test report skeleton."""
    return (
        f"# Security Assessment Report: {title}\n\n"
        f"## 1. Executive Summary\n_Pending verified findings._\n\n"
        f"## 2. Scope & Authorization\n- Target / Lab: {scope}\n- Authorization: Confirm written scope before testing.\n\n"
        f"## 3. Testing Methodology\n_Document reconnaissance, enumeration, validation, and defensive review steps._\n\n"
        f"## 4. Findings\n- **Title:** \n- **Severity:** \n- **Evidence:** \n- **Impact:** \n- **Reproduction Steps:** \n- **Remediation:** \n- **Retest Status:** \n"
    )


# Instant local cheat-sheet for authorized lab security tools (~10 ms, zero API wait).
QUICK_TOOL_GUIDES: Dict[str, Tuple[str, str]] = {
    "nmap": (
        "nmap -sV -sC -p- <LAB_IP>",
        "Nmap ready, Boss. For your authorized lab, run: nmap -sV -sC -p- <LAB_IP> to enumerate open ports and services.",
    ),
    "wireshark": (
        "wireshark",
        "Wireshark ready, Boss. Launch it and select your host-only VirtualBox interface (e.g. eth0 or vboxnet0) to inspect lab traffic.",
    ),
    "burp": (
        "burpsuite &",
        "Burp Suite ready, Boss. Launch it, set browser proxy to 127.0.0.1:8080, and intercept traffic against your authorized lab app.",
    ),
    "zap": (
        "zaproxy &",
        "OWASP ZAP ready, Boss. Run it against your local DVWA or Juice Shop URL for automated web vulnerability checks.",
    ),
    "sqlmap": (
        "sqlmap -u \"http://<LAB_IP>/page?id=1\" --batch --dbs",
        "SQLmap ready, Boss. Use only on authorized labs like DVWA: sqlmap -u \"http://<LAB_IP>/page?id=1\" --batch --dbs.",
    ),
    "gobuster": (
        "gobuster dir -u http://<LAB_IP> -w /usr/share/wordlists/dirb/common.txt",
        "Gobuster ready, Boss. Run directory discovery against your lab target with the common wordlist.",
    ),
    "nikto": (
        "nikto -h http://<LAB_IP>",
        "Nikto ready, Boss. Run nikto -h http://<LAB_IP> to spot web server misconfigurations in your lab.",
    ),
    "metasploit": (
        "msfconsole",
        "Metasploit ready, Boss. Launch msfconsole and test only intentionally vulnerable lab VMs like Metasploitable.",
    ),
    "john": (
        "john --wordlist=/usr/share/wordlists/rockyou.txt hashes.txt",
        "John the Ripper ready, Boss. Audit authorized lab hash files with rockyou.txt.",
    ),
    "hashcat": (
        "hashcat -m 0 -a 0 hashes.txt /usr/share/wordlists/rockyou.txt",
        "Hashcat ready, Boss. Specify mode (-m) for your authorized lab hash audit.",
    ),
    "hydra": (
        "hydra -l admin -P /usr/share/wordlists/rockyou.txt <LAB_IP> ssh",
        "Hydra ready, Boss. Use only against your own authorized lab VMs.",
    ),
    "aircrack": (
        "aircrack-ng capture.cap",
        "Aircrack-ng ready, Boss. Analyze only authorized wireless lab captures.",
    ),
    "ghidra": (
        "ghidra &",
        "Ghidra ready, Boss. Open your isolated lab binary for safe static reverse engineering.",
    ),
    "volatility": (
        "vol -f memory.dmp windows.info",
        "Volatility ready, Boss. Inspect memory dumps inside your isolated forensics lab.",
    ),
    "suricata": (
        "sudo suricata -i eth0 -c /etc/suricata/suricata.yaml",
        "Suricata IDS ready, Boss. Monitor your lab interface for alerts.",
    ),
    "snort": (
        "sudo snort -A console -q -c /etc/snort/snort.conf -i eth0",
        "Snort IDS ready, Boss. Watch real-time lab alerts in console mode.",
    ),
    "yara": (
        "yara -r rules.yar /path/to/lab_samples",
        "YARA ready, Boss. Scan isolated lab samples against your detection rules.",
    ),
    "instaloader": (
        "instaloader --login=<you> --comments --stories --highlights --igtv <username>",
        "Instaloader ready, Boss. Use --comments --stories --highlights --igtv on accounts you are authorized to archive.",
    ),
}


def try_instant_cyber_reply(goal: str) -> Optional[str]:
    """Return an instant (<10 ms) lab guide for known security tools, or None."""
    low = goal.strip().lower()
    if not low:
        return None
    # Skip if user explicitly asked to open/launch the GUI app itself.
    if low.startswith(("open ", "launch ", "start ")):
        return None
    for key, (cmd, summary) in QUICK_TOOL_GUIDES.items():
        if key in low:
            installed = shutil.which(key if key != "burp" else "burpsuite") is not None
            status = "Installed on this machine." if installed else "Not on PATH here — run inside Kali VM."
            return f"{summary}\nCommand: {cmd}\n({status})"
    return None
