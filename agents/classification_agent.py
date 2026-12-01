"""
agents/classification_agent.py — Task Classification Agent
===========================================================
Phase 4: Takes normalized English input + language analysis,
returns a TaskClassification with deterministic overrides for
high-risk categories.
"""

from __future__ import annotations

import logging
from typing import Optional

from prompts.classification_prompt import (
    CLASSIFICATION_SYSTEM_PROMPT,
    CLASSIFICATION_USER_TEMPLATE,
)
from schemas.task_schema import LanguageAnalysis, TaskClassification
from services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)

# ── Deterministic keyword sets for domain routing ─────────────────────────────
_ECOMMERCE_KEYWORDS = {
    "order", "delivery", "refund", "return", "shipped", "shipping", "package",
    "product", "complaint", "tracking", "invoice", "payment", "cancel",
    "ord-", "cust-", "seller", "purchase",
}
_MEDICAL_KEYWORDS = {
    "symptom", "pain", "fever", "doctor", "medicine", "drug", "disease",
    "hospital", "treatment", "diagnosis", "headache", "cough", "noppi",
    "vomit", "rash", "chest", "bleed", "throat", "dizziness", "nausea",
    "skin", "acne", "allergy", "allerg", "diabetes", "hypertension",
    "blood pressure", "asthma", "breath", "breathing", "tablet", "pill",
    "capsule", "paracetamol", "ibuprofen", "antibiotic", "side effect",
    "interaction", "ear", "eye", "bone", "joint", "fracture", "cancer",
    "tumor", "lump", "pediatric", "cardiolog", "neurolog", "orthoped",
    "dermatolog", "oncolog", "stroke", "unconscious", "faint", "seizure",
    "dard", "bukhar", "khasi", "saans", "behosh", "swasa", "oopiri",
    "gundelu", "medical", "health",
}
_QUANTUM_KEYWORDS = {
    "quantum", "qubit", "superposition", "entanglement", "compare", "comparison",
    "ai vs", "quantum vs", "criticality", "low criticality", "high criticality",
    "medium criticality",
}


def _detect_domain(text: str, domain_hint: Optional[str] = None) -> str:
    """Deterministic keyword-based domain detection (respects explicit UI domain hints)."""
    if domain_hint in ("ecommerce", "medical", "quantum"):
        return domain_hint
    lower = text.lower()
    if any(kw in lower for kw in _QUANTUM_KEYWORDS):
        return "quantum"
    if any(kw in lower for kw in _MEDICAL_KEYWORDS):
        return "medical"
    if any(kw in lower for kw in _ECOMMERCE_KEYWORDS):
        return "ecommerce"
    return "general"


def _apply_deterministic_overrides(classification: TaskClassification) -> TaskClassification:
    """
    Apply non-negotiable business rules to the LLM classification output.

    These rules cannot be overridden by LLM scores.
    """
    updates: dict = {}

    # Rule 1: Medical tasks always require human approval
    if classification.domain == "medical":
        updates["human_approval_recommendation"] = "Human Approval Mandatory"
        updates["human_oversight_required"] = True
        # Cap automation percentage for medical
        if classification.automation_percentage > 50:
            updates["automation_percentage"] = 50

    # Rule 2: High criticality + safety risk → cap automation
    if classification.criticality_level == "High":
        if classification.automation_percentage > 60:
            updates["automation_percentage"] = 60
        if classification.human_approval_recommendation == "Fully Automated":
            updates["human_approval_recommendation"] = "Human Review Required"

    # Rule 3: If domain is quantum (pure analysis), allow full automation
    if classification.domain == "quantum":
        updates["human_approval_recommendation"] = "Fully Automated"
        updates["criticality_level"] = "Low"  # Comparison analysis only

    if updates:
        logger.info("Deterministic overrides applied to classification: %s", updates)
        classification = classification.model_copy(update=updates)

    return classification


class ClassificationAgent:
    """
    Task Classification Agent.

    Routes requests to the correct domain and assigns criticality,
    automation feasibility, and human approval requirement.
    """

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def classify(
        self,
        language_analysis: LanguageAnalysis,
        domain_hint: Optional[str] = None,
    ) -> TaskClassification:
        """
        Classify the user's normalized request.

        Parameters
        ----------
        language_analysis : LanguageAnalysis
            Output from the LanguageAgent.
        domain_hint : str, optional
            Explicit UI section domain hint ("ecommerce", "medical", "quantum").

        Returns
        -------
        TaskClassification
            Fully classified and deterministically validated task.
        """
        # 1. Deterministic domain detection (before LLM)
        detected_domain = _detect_domain(
            f"{language_analysis.normalized_english} {language_analysis.original_input}",
            domain_hint=domain_hint,
        )
        logger.info("Deterministic domain detection: %s", detected_domain)

        # If language service already failed, avoid unnecessary second LLM call when fallback suffices
        if getattr(language_analysis, "service_error", False):
            fallback = TaskClassification(
                task_category=f"{detected_domain.title()} Query" if detected_domain != "general" else "General Query",
                user_intent=language_analysis.detected_intent,
                criticality_level="High" if detected_domain == "medical" else ("Low" if detected_domain == "quantum" else "Medium"),
                automation_feasibility="Partially",
                automation_percentage=30 if detected_domain == "medical" else (90 if detected_domain == "quantum" else 50),
                ai_confidence=30,
                overall_risk_score=70 if detected_domain == "medical" else 50,
                automation_readiness_score=25 if detected_domain == "medical" else 50,
                potential_consequences=["AI classification unavailable; using conservative deterministic rules."],
                required_data=["Complete user context"],
                missing_information=[],
                security_concerns=["Cannot enrich classification without AI service"],
                human_oversight_required=detected_domain != "quantum",
                human_approval_recommendation="Human Approval Mandatory" if detected_domain == "medical" else "Human Review Required",
                domain=detected_domain,
            )
            return _apply_deterministic_overrides(fallback)

        # 2. Build LLM prompt
        user_message = CLASSIFICATION_USER_TEMPLATE.format(
            normalized_request=language_analysis.normalized_english,
            original_input=language_analysis.original_input,
            detected_intent=language_analysis.detected_intent,
        )

        try:
            classification: TaskClassification = self._gemini.structured_call(
                TaskClassification,
                CLASSIFICATION_SYSTEM_PROMPT,
                user_message,
            )
            # Override domain with deterministic result if LLM disagreed
            if classification.domain != detected_domain and detected_domain != "general":
                logger.info(
                    "Overriding LLM domain '%s' with deterministic domain '%s'",
                    classification.domain,
                    detected_domain,
                )
                classification = classification.model_copy(update={"domain": detected_domain})

        except GeminiServiceError as exc:
            logger.error("Classification LLM call failed: %s", exc)
            # Safe fallback classification
            classification = TaskClassification(
                task_category="General Query",
                user_intent=language_analysis.detected_intent,
                criticality_level="Medium",
                automation_feasibility="Partially",
                automation_percentage=50,
                ai_confidence=30,
                overall_risk_score=50,
                automation_readiness_score=40,
                potential_consequences=["Unknown due to service error"],
                required_data=["Clarification needed"],
                missing_information=["Full context"],
                security_concerns=["Cannot assess without AI service"],
                human_oversight_required=True,
                human_approval_recommendation="Human Review Required",
                domain=detected_domain,
            )

        # 3. Apply deterministic overrides (always, regardless of LLM output)
        classification = _apply_deterministic_overrides(classification)

        logger.info(
            "Classification complete: domain=%s, criticality=%s, approval=%s",
            classification.domain,
            classification.criticality_level,
            classification.human_approval_recommendation,
        )
        return classification
