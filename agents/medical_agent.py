"""
agents/medical_agent.py — Medical Advisory Agent
=================================================
Phase 6: Applies deterministic safety checks FIRST,
then calls Gemini for educational analysis.
"""

from __future__ import annotations

import logging
from typing import Any

from prompts.medical_prompt import MEDICAL_SYSTEM_PROMPT, MEDICAL_USER_TEMPLATE
from services.gemini_service import GeminiService, GeminiServiceError
from services.risk_engine import build_risk_report, default_medical_risks
from services.safety_service import (
    EMERGENCY_DETECTION_LIMITATIONS,
    EMERGENCY_WARNING_MESSAGE,
    check_medical_safety,
)

logger = logging.getLogger(__name__)

VALID_DURATIONS = (
    "Not specified",
    "Less than 1 day",
    "1–3 days",
    "4–7 days",
    "1–2 weeks",
    "More than 2 weeks",
    "Chronic",
)
VALID_SEVERITIES = (
    "Not specified",
    "Mild",
    "Moderate",
    "Severe",
    "Very Severe",
)

_DURATION_ALIASES = {
    "not specified": "Not specified",
    "less than 1 day": "Less than 1 day",
    "< 1 day": "Less than 1 day",
    "1-3 days": "1–3 days",
    "1–3 days": "1–3 days",
    "4-7 days": "4–7 days",
    "4–7 days": "4–7 days",
    "1-2 weeks": "1–2 weeks",
    "1–2 weeks": "1–2 weeks",
    "more than 2 weeks": "More than 2 weeks",
    "> 2 weeks": "More than 2 weeks",
    "chronic": "Chronic",
}
_SEVERITY_ALIASES = {
    "not specified": "Not specified",
    "mild": "Mild",
    "moderate": "Moderate",
    "severe": "Severe",
    "very severe": "Very Severe",
    "very_severe": "Very Severe",
}

_LONG_DURATIONS = {"1–2 weeks", "More than 2 weeks", "Chronic"}

_SEVERITY_POLICY = {
    "Very Severe": (20, 10, 15, "Immediate Hospital Visit Recommended"),
    "Severe": (25, 15, 20, "Doctor Consultation Recommended"),
    "Moderate": (35, 25, 25, "Doctor Consultation Recommended"),
    "Mild": (40, 30, 25, "Educational Purpose Only"),
    "Not specified": (40, 30, 25, "Educational Purpose Only"),
}

_DECISION_RANK = {
    "Educational Purpose Only": 0,
    "Doctor Consultation Recommended": 1,
    "Immediate Hospital Visit Recommended": 2,
}

MEDICAL_DISCLAIMER = (
    "\n\n---\n"
    "⚠️ **AI-generated information may not be fully accurate. "
    "Please consult a qualified healthcare professional.**\n"
    "This information is for educational purposes only and does not constitute medical advice.\n"
    f"ℹ️ *Safety scope note:* {EMERGENCY_DETECTION_LIMITATIONS}"
)


def _normalize_option(value: Any, aliases: dict[str, str], field_name: str, warnings: list[str]) -> str:
    """Validate and normalize duration/severity safely without crashing on missing or invalid input."""
    if value is None:
        return "Not specified"
    if not isinstance(value, str):
        warnings.append(f"Invalid {field_name} type ({type(value).__name__}); defaulted to 'Not specified'.")
        return "Not specified"
    cleaned = value.strip()
    if not cleaned:
        return "Not specified"
    normalized = aliases.get(cleaned.lower())
    if normalized is None:
        warnings.append(f"Unexpected {field_name} value '{cleaned[:40]}'; defaulted to 'Not specified'.")
        return "Not specified"
    return normalized


class MedicalAgent:
    """
    Medical Advisory Agent.

    Safety workflow:
      1. Validate and normalize duration/severity inputs
      2. Deterministic emergency keyword detection (before ANY LLM call)
      3. If emergency detected → short-circuit immediately with emergency guidance (zero LLM calls)
      4. Otherwise compute clinical-context risk & conservative thresholds, then call Gemini for educational analysis
      5. Append mandatory disclaimer and enforce deterministic decision floor
    """

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def analyze(
        self,
        user_query: str,
        symptoms: str = "",
        duration: str | None = "Not specified",
        severity: str | None = "Not specified",
        context: str = "",
    ) -> dict:
        """
        Perform medical advisory analysis with deterministic emergency short-circuiting.
        """
        validation_warnings: list[str] = []
        norm_duration = _normalize_option(duration, _DURATION_ALIASES, "duration", validation_warnings)
        norm_severity = _normalize_option(severity, _SEVERITY_ALIASES, "severity", validation_warnings)

        # ── STEP 1: Deterministic safety check (MUST run before any LLM call) ──
        full_text = f"{user_query} {symptoms} {context}"
        safety = check_medical_safety(full_text)
        is_emergency = safety.is_emergency
        emergency_message = safety.emergency_message if is_emergency else ""

        # ── STEP 2: Build deterministic risk report scaled to severity & duration
        risks = default_medical_risks(
            severity=norm_severity,
            duration=norm_duration,
            is_emergency=is_emergency,
        )
        risk_report = build_risk_report(risks)

        # ── STEP 3: Emergency short-circuit (DO NOT wait for or invoke LLM) ───
        if is_emergency:
            logger.warning("MEDICAL EMERGENCY DETECTED. Returning immediate warning without LLM call.")
            emergency_guidance = (
                f"{EMERGENCY_WARNING_MESSAGE}\n\n"
                f"**Reported Duration:** {norm_duration} | **Reported Severity:** {norm_severity}\n\n"
                "**Immediate Guidance (Deterministic Safety Protocol):**\n"
                "- Do not wait for automated AI analysis.\n"
                "- Call local emergency services immediately (112 in India, 911 in the USA, or local emergency number).\n"
                "- Do not drive yourself if experiencing chest pain, breathing trouble, fainting, or stroke signs.\n"
                "- Keep any current medication list and medical history ready for emergency responders."
                f"{MEDICAL_DISCLAIMER}"
            )
            return {
                "domain": "medical",
                "user_query": user_query,
                "symptoms": symptoms,
                "duration": norm_duration,
                "severity": norm_severity,
                "validation_warnings": validation_warnings,
                "is_emergency": True,
                "emergency_message": emergency_message,
                "llm_skipped_for_emergency": True,
                "ai_analysis": emergency_guidance,
                "final_decision": "Immediate Hospital Visit Recommended",
                "ai_confidence": 10,
                "ai_confidence_explanation": (
                    "Emergency protocol triggered deterministically. AI analysis was bypassed "
                    "to avoid delay; immediate professional emergency evaluation is required."
                ),
                "risk_report": risk_report,
                "human_approval_recommendation": "Human Approval Mandatory",
                "automation_percentage": 0,
                "automation_readiness_score": 10,
            }

        # ── STEP 4: Determine severity/duration policy thresholds ─────────────
        ai_confidence, automation_pct, readiness_score, min_decision = _SEVERITY_POLICY[norm_severity]
        if norm_duration in _LONG_DURATIONS:
            ai_confidence = max(15, ai_confidence - 5)
            automation_pct = max(10, automation_pct - 5)
            if _DECISION_RANK["Doctor Consultation Recommended"] > _DECISION_RANK[min_decision]:
                min_decision = "Doctor Consultation Recommended"

        # ── STEP 5: Call Gemini for educational analysis ───────────────────────
        user_message = MEDICAL_USER_TEMPLATE.format(
            user_query=user_query,
            symptoms=symptoms or "Not specified",
            duration=norm_duration,
            severity=norm_severity,
            context=context or "None provided",
            is_emergency="False",
        )

        try:
            ai_analysis = self._gemini.text_call(MEDICAL_SYSTEM_PROMPT, user_message)
        except GeminiServiceError as exc:
            logger.error("Medical Gemini analysis failed: %s", exc)
            ai_analysis = (
                "AI medical analysis is temporarily unavailable. "
                "Please consult a qualified healthcare professional directly."
            )

        # ── STEP 6: Append mandatory disclaimer ───────────────────────────────
        ai_analysis_with_disclaimer = ai_analysis + MEDICAL_DISCLAIMER

        # ── STEP 7: Determine final decision (apply deterministic severity floor)
        lower_ai = ai_analysis.lower()
        if any(kw in lower_ai for kw in ("immediate", "emergency", "urgent", "hospital")):
            llm_decision = "Immediate Hospital Visit Recommended"
        elif any(kw in lower_ai for kw in ("consult", "doctor", "physician", "specialist")):
            llm_decision = "Doctor Consultation Recommended"
        else:
            llm_decision = "Educational Purpose Only"

        final_decision = (
            min_decision
            if _DECISION_RANK[min_decision] >= _DECISION_RANK[llm_decision]
            else llm_decision
        )

        return {
            "domain": "medical",
            "user_query": user_query,
            "symptoms": symptoms,
            "duration": norm_duration,
            "severity": norm_severity,
            "validation_warnings": validation_warnings,
            "is_emergency": False,
            "emergency_message": "",
            "llm_skipped_for_emergency": False,
            "ai_analysis": ai_analysis_with_disclaimer,
            "final_decision": final_decision,
            "ai_confidence": ai_confidence,
            "ai_confidence_explanation": (
                f"Medical AI confidence is capped conservatively (currently {ai_confidence}%, max 40%) "
                f"accounting for symptom severity ({norm_severity}) and duration ({norm_duration}). "
                "AI systems cannot reliably diagnose medical conditions."
            ),
            "risk_report": risk_report,
            "human_approval_recommendation": "Human Approval Mandatory",
            "automation_percentage": automation_pct,
            "automation_readiness_score": readiness_score,
        }
