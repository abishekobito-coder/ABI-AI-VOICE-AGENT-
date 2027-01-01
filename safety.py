"""Banking & financial access guard for SkyBrain.

Gives full access to everything else while strictly blocking banking,
netbanking, UPI, payment portals, and crypto wallets.
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

# Word-boundary patterns for high-confidence banking & payment terms.
_BANKING_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bbank(?:ing|s)?\b",
        r"\bnet\s*banking\b",
        r"\bonline\s*banking\b",
        r"\bmobile\s*banking\b",
        r"\binternet\s*banking\b",
        r"\bonlinesbi\b",
        r"\bsbi\s*(?:yono|card|online|bank)\b",
        r"\byono\b",
        r"\bhdfc\b",
        r"\bicici\b",
        r"\baxis\s*bank\b",
        r"\bkotak\b",
        r"\bpnb\b",
        r"\bcanara\s*bank\b",
        r"\bbank\s*of\s*(?:baroda|india|america)\b",
        r"\bchase\.com\b",
        r"\bwellsfargo\b",
        r"\bcitibank\b",
        r"\bhsbc\b",
        r"\bbarclays\b",
        r"\brevolut\b",
        r"\bpaypal\b",
        r"\bstripe\b",
        r"\brazorpay\b",
        r"\bpaytm\b",
        r"\bphonepe\b",
        r"\bgpay\b",
        r"\bgoogle\s*pay\b",
        r"\bamazon\s*pay\b",
        r"\bapple\s*pay\b",
        r"\bupi\b",
        r"\bvenmo\b",
        r"\bcash\s*app\b",
        r"\bwise\.com\b",
        r"\bcoinbase\b",
        r"\bbinance\b",
        r"\bmetamask\b",
        r"\bkraken\b",
        r"\brobinhood\b",
        r"\bzerodha\b",
        r"\bkite\.zerodha\b",
        r"\bgroww\b",
        r"\bupstox\b",
        r"\bwire\s*transfer\b",
        r"\bfund\s*transfer\b",
        r"\bneft\b",
        r"\brtgs\b",
        r"\bimps\b",
        r"\bcredit\s*card\b",
        r"\bdebit\s*card\b",
        r"\bcard\s*number\b",
        r"\baccount\s*number\b",
        r"\bacc(?:ount)?\s*no\b",
        r"\bifsc\b",
        r"\brouting\s*number\b",
        r"\bswift\s*code\b",
        r"\biban\b",
        r"\botp\b",
        r"\bcvv\b",
        r"\batm\s*pin\b",
        r"\bbank\s*pin\b",
        r"\bupi\s*pin\b",
        r"\bbanking\s*details\b",
        r"\bbank\s*details\b",
    )
)

# Protected media/comms windows where the AI must NOT pop open unrelated apps/URLs
# unless the user explicitly asked to open something.
_PROTECTED_FOCUS_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\byoutube\b",
        r"\bgmail\b",
        r"\boutlook\b",
        r"\byahoo\s*mail\b",
        r"\bproton\s*mail\b",
        r"\bmail\b",
        r"\bwhatsapp\b",
        r"\btelegram\b",
        r"\bmessages\b",
        r"\bmessenger\b",
        r"\bsignal\b",
        r"\bdiscord\b",
        r"\bslack\b",
        r"\bteams\b",
    )
)


def is_protected_focus_window(active_window: str) -> Optional[str]:
    """Return matched app name if user is in YouTube, Mail, or Texts."""
    if not active_window:
        return None
    for pat in _PROTECTED_FOCUS_PATTERNS:
        m = pat.search(active_window)
        if m:
            return m.group(0)
    return None


def user_requested_open(goal: str) -> bool:
    """Return True only when the user explicitly asked to open/launch something."""
    return bool(re.search(r"\b(?:open|launch|start|go\s+to|visit|search)\b", goal or "", re.IGNORECASE))


def check_banking_restricted(text: str) -> Optional[str]:
    """Return matched banking term if text appears financial/banking, else None."""
    if not text:
        return None
    for pat in _BANKING_PATTERNS:
        m = pat.search(text)
        if m:
            return m.group(0)
    return None


def is_action_blocked(action_obj: dict, active_window: str = "") -> Optional[str]:
    """Check whether an action or the active window is banking-restricted.

    Returns a human-readable block reason string, or None if allowed.
    """
    action = str(action_obj.get("action", "")).strip().lower()
    if action in ("done", "ask", "wait"):
        return None

    # Block interacting directly inside an open banking/payment window.
    win_hit = check_banking_restricted(active_window)
    if win_hit:
        return f"Restricted: active window appears to be banking/payment ('{win_hit}')."

    # Check relevant action parameters.
    for key in ("url", "name", "command", "text"):
        val = action_obj.get(key)
        if isinstance(val, str) and val:
            hit = check_banking_restricted(val)
            if hit:
                return f"Restricted: banking/payment access blocked ('{hit}')."

    return None
