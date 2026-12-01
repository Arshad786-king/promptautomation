"""
agents/medical_agent.py — Medical Advisory Agent
=================================================
Phase 6: Applies deterministic safety checks FIRST,
then calls Gemini for educational analysis.
"""

from __future__ import annotations

import logging

from prompts.medical_prompt import MEDICAL_SYSTEM_PROMPT, MEDICAL_USER_TEMPLATE
from services.gemini_service import GeminiService, GeminiServiceError
from services.risk_engine import build_risk_report, default_medical_risks
from services.safety_service import EMERGENCY_WARNING_MESSAGE, check_medical_safety

logger = logging.getLogger(__name__)

MEDICAL_DISCLAIMER = (
    "\n\n---\n"
    "⚠️ **AI-generated information may not be fully accurate. "
    "Please consult a qualified healthcare professional.**\n"
    "This information is for educational purposes only and does not constitute medical advice."
)


class MedicalAgent:
    """
    Medical Advisory Agent.

    Safety workflow:
      1. Deterministic emergency keyword detection (before LLM)
      2. If emergency detected → show emergency warning, do NOT proceed with LLM alone
      3. Call Gemini for educational analysis
      4. Append mandatory disclaimer
      5. Build risk report
    """

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def analyze(
        self,
        user_query: str,
        symptoms: str = "",
        duration: str = "Not specified",
        severity: str = "Not specified",
        context: str = "",
    ) -> dict:
        """
        Perform medical advisory analysis.

        Parameters
        ----------
        user_query : str
            Original user query.
        symptoms : str
            Extracted symptoms.
        duration : str
            Duration of symptoms.
        severity : str
            User-reported severity.
        context : str
            Additional medical context.

        Returns
        -------
        dict
            Full medical analysis result.
        """
        # ── STEP 1: Deterministic safety check (MUST run first) ───────────────
        full_text = f"{user_query} {symptoms} {context}"
        safety = check_medical_safety(full_text)

        is_emergency = safety.is_emergency
        emergency_message = safety.emergency_message if is_emergency else ""

        if is_emergency:
            logger.warning("MEDICAL EMERGENCY DETECTED. Displaying emergency warning.")

        # ── STEP 2: Determine final medical decision (deterministic override) ──
        if is_emergency:
            final_decision = "Immediate Hospital Visit Recommended"
        else:
            final_decision = None  # Will come from LLM

        # ── STEP 3: Call Gemini for educational analysis ───────────────────────
        user_message = MEDICAL_USER_TEMPLATE.format(
            user_query=user_query,
            symptoms=symptoms or "Not specified",
            duration=duration,
            severity=severity,
            context=context or "None provided",
            is_emergency=str(is_emergency),
        )

        try:
            ai_analysis = self._gemini.text_call(MEDICAL_SYSTEM_PROMPT, user_message)
        except GeminiServiceError as exc:
            logger.error("Medical Gemini analysis failed: %s", exc)
            ai_analysis = (
                "AI medical analysis is temporarily unavailable. "
                "Please consult a qualified healthcare professional directly."
            )

        # ── STEP 4: Append mandatory disclaimer ───────────────────────────────
        ai_analysis_with_disclaimer = ai_analysis + MEDICAL_DISCLAIMER

        # ── STEP 5: Build deterministic risk report ───────────────────────────
        risks = default_medical_risks()
        risk_report = build_risk_report(risks)

        # ── STEP 6: Determine AI confidence (conservative for medical) ────────
        ai_confidence = 40 if not is_emergency else 10  # Medical AI is inherently uncertain

        # ── STEP 7: Final decision (deterministic overrides LLM) ──────────────
        if final_decision is None:
            # Try to extract from LLM response or default conservatively
            if any(
                kw in ai_analysis.lower()
                for kw in ("immediate", "emergency", "urgent", "hospital")
            ):
                final_decision = "Immediate Hospital Visit Recommended"
            elif any(
                kw in ai_analysis.lower()
                for kw in ("consult", "doctor", "physician", "specialist")
            ):
                final_decision = "Doctor Consultation Recommended"
            else:
                final_decision = "Educational Purpose Only"

        return {
            "domain": "medical",
            "user_query": user_query,
            "symptoms": symptoms,
            "duration": duration,
            "severity": severity,
            "is_emergency": is_emergency,
            "emergency_message": emergency_message,
            "ai_analysis": ai_analysis_with_disclaimer,
            "final_decision": final_decision,
            "ai_confidence": ai_confidence,
            "ai_confidence_explanation": (
                "Medical AI confidence is intentionally capped at 40% maximum. "
                "AI systems cannot reliably diagnose medical conditions. "
                "This estimate reflects educational information quality only, "
                "not diagnostic accuracy."
            ),
            "risk_report": risk_report,
            "human_approval_recommendation": "Human Approval Mandatory",
            "automation_percentage": 30,  # Medical: max 30% automation
            "automation_readiness_score": 25,
        }
