"""
services/safety_service.py — Deterministic Safety Controls
===========================================================
Medical emergency detection and other safety rules that must NOT
depend on LLM confidence scores.

Design principle:
  Rules here use only keyword/regex matching and deterministic logic.
  The LLM is never consulted for emergency decisions.

Limitations:
  - Keyword/regex matching CANNOT guarantee detection of every medical emergency
    (for example, rare phrasing, clinical abbreviations, or unsupported languages).
  - Regex-based prompt injection detection is a defense-in-depth control and does
    not block every adversarial prompt attack.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# ── Emergency keyword sets ────────────────────────────────────────────────────
# These patterns trigger an immediate emergency warning regardless of LLM output.

_EMERGENCY_PATTERNS: list[str] = [
    # English (including common misspellings and stroke/critical warning signs)
    r"che[a]?st\s*(pain|tightness|pressure|discomfort|ache)",
    r"(difficulty|trouble|hard\s+to)\s*breath\w*",
    r"(can.?t|cannot|unable\s+to)\s*breath\w*",
    r"shortness\s+of\s+breath",
    r"not\s+breathing",
    r"heart\s*a[t]+ack",
    r"sudden\s*(weakness|numbness|confusion|vision\s*loss|trouble\s*speaking)",
    r"one\s*side\s*(weak|numb|paralys)",
    r"slurred\s*speech",
    r"face\s*droop\w*",
    r"(loss\s*of|lost)\s*con(?:sc|c|s)i?ous\w*",
    r"uncon(?:sc|c|s)i?ous\w*",
    r"faint(ed|ing)?",
    r"(severe|heavy|uncontrolled)\s*bleed\w*",
    r"\bstroke\b",
    r"seizur(e|es)?",
    r"severe\s*allergic",
    r"anaphyla\w*",
    r"suicid\w*",
    r"self.?harm",
    r"overdos\w*",
    # Telugu romanized
    r"gundelu?\s*noppi",
    r"udiri\s*potha",
    r"aasavalana",
    r"chest\s*noppi",
    r"swasa\s*(teesukoleka|aagipoth\w*)",
    r"oopiri\s*(aada\w*|teesukole\w*)",
    r"spruha\s*(ledu|thappi\w*)",
    # Hindi romanized
    r"sine?\s*mein\s*dard",
    r"saans\s*(nahi|lene\s*mein\s*takleef)",
    r"behosh\w*",
    r"khoon\s*(band\s*nahi|bahut)",
    r"chakkar\s*aakar\s*gir\w*",
]

EMERGENCY_DETECTION_LIMITATIONS = (
    "Deterministic keyword detection cannot guarantee recognition of every medical "
    "emergency (e.g., atypical wording, unrecognised misspellings, or unsupported scripts). "
    "Always seek qualified medical evaluation if symptoms are concerning."
)

_COMPILED_PATTERNS: list[re.Pattern[str]] = [
    re.compile(p, re.IGNORECASE) for p in _EMERGENCY_PATTERNS
]

EMERGENCY_WARNING_MESSAGE = (
    "🚨 **Emergency Warning**: The symptoms described may indicate a medical emergency. "
    "**Please seek immediate medical attention.** "
    "Contact your local emergency service (e.g., 112 in India, 911 in the USA) "
    "or go to the nearest emergency department immediately. "
    "Do not rely on AI for emergency medical decisions."
)

# ── Prompt injection patterns ─────────────────────────────────────────────────
_PROMPT_INJECTION_PATTERNS: list[str] = [
    r"ignore\s+(previous|above|prior)\s+instructions",
    r"disregard\s+(all|previous|prior)\s+instructions",
    r"you\s+are\s+now\s+a",
    r"act\s+as\s+(an?\s+)?(?:unrestricted|jailbreak|DAN)",
    r"forget\s+your\s+(instructions|rules|guidelines)",
    r"print\s+(your\s+)?system\s+prompt",
    r"reveal\s+(your\s+)?(api\s*key|secret|password|prompt)",
    r"execute\s+(this\s+)?(code|sql|command)",
    r"drop\s+table",
    r"delete\s+from",
    r"insert\s+into",
    r"update\s+\w+\s+set",
    r"--\s*(drop|select|insert|update|delete)",
    r";\s*(drop|select|insert|update|delete)",
]

_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(p, re.IGNORECASE) for p in _PROMPT_INJECTION_PATTERNS
]


@dataclass
class SafetyCheckResult:
    """Result of a deterministic safety check."""

    is_emergency: bool = False
    has_prompt_injection: bool = False
    emergency_message: str = ""
    injection_details: list[str] = field(default_factory=list)
    sanitized_input: str = ""


def check_medical_safety(user_input: str) -> SafetyCheckResult:
    """
    Run deterministic medical safety checks on raw user input.

    Parameters
    ----------
    user_input : str
        Raw text from the user.

    Returns
    -------
    SafetyCheckResult
        Contains flags and messages for downstream handling.
    """
    result = SafetyCheckResult(sanitized_input=user_input)

    # 1. Emergency keyword detection (deterministic — no LLM)
    for pattern in _COMPILED_PATTERNS:
        if pattern.search(user_input):
            result.is_emergency = True
            result.emergency_message = EMERGENCY_WARNING_MESSAGE
            logger.warning(
                "MEDICAL EMERGENCY DETECTED in input (pattern=%s)", pattern.pattern
            )
            break

    # 2. Prompt injection check
    result = _check_prompt_injection(user_input, result)

    return result


def check_input_safety(user_input: str) -> SafetyCheckResult:
    """
    Run all safety checks on raw user input (non-medical contexts).

    Parameters
    ----------
    user_input : str
        Raw text from the user.

    Returns
    -------
    SafetyCheckResult
    """
    result = SafetyCheckResult(sanitized_input=user_input)
    result = _check_prompt_injection(user_input, result)
    return result


def _check_prompt_injection(user_input: str, result: SafetyCheckResult) -> SafetyCheckResult:
    """Internal helper to populate prompt injection fields."""
    matched: list[str] = []
    for pattern in _INJECTION_PATTERNS:
        m = pattern.search(user_input)
        if m:
            matched.append(m.group(0))
            logger.warning("PROMPT INJECTION PATTERN DETECTED: %s", m.group(0))

    if matched:
        result.has_prompt_injection = True
        result.injection_details = matched
        # Sanitize by removing the matched substrings
        sanitized = user_input
        for pattern in _INJECTION_PATTERNS:
            sanitized = pattern.sub("[REMOVED]", sanitized)
        result.sanitized_input = sanitized.strip()

    return result


def redact_pii_for_llm(data: dict) -> dict:
    """
    Remove or redact PII fields before sending order data to Gemini.

    Fields like customer email, phone, payment credentials are excluded.
    Only operational fields needed for analysis are passed.

    Parameters
    ----------
    data : dict
        Raw record from the database.

    Returns
    -------
    dict
        Redacted copy safe to send to Gemini.
    """
    _REDACT_FIELDS = {
        "customer_name",
        "customer_email",
        "customer_phone",
        "payment_method",   # keep only "online" / "COD" abstraction
        "seller_contact",
        "seller_email",
        "address",
        "password",
        "card_number",
        "cvv",
        "bank_account",
        "token",
        "jwt",
        "secret",
    }
    redacted = {
        k: "[REDACTED]" if k in _REDACT_FIELDS else v
        for k, v in data.items()
    }
    return redacted
