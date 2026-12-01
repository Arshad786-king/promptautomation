"""
agents/report_agent.py — Final Report Generator Agent
======================================================
Phase 9: Synthesizes all agent outputs into the 20-section report.
"""

from __future__ import annotations

import logging
from typing import Any

from prompts.report_prompt import REPORT_SYSTEM_PROMPT, REPORT_USER_TEMPLATE
from services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)


class ReportAgent:
    """
    Final Report Generator Agent.

    Collects outputs from language, classification, domain, and risk agents,
    then uses Gemini to synthesize a coherent 20-section narrative report.
    """

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def generate(
        self,
        language_analysis: Any,
        task_classification: Any,
        domain_result: dict,
        response_language: str = "English",
    ) -> str:
        """
        Generate the final 20-section Q-AIRA report.

        Parameters
        ----------
        language_analysis : LanguageAnalysis
        task_classification : TaskClassification
        domain_result : dict
            Output from the relevant domain agent (ecommerce/medical/quantum).
        response_language : str
            Language for the final report.

        Returns
        -------
        str
            Complete formatted report text.
        """
        # Prepare serializable summaries
        lang_summary = language_analysis.model_dump() if hasattr(language_analysis, "model_dump") else str(language_analysis)
        cls_summary = task_classification.model_dump() if hasattr(task_classification, "model_dump") else str(task_classification)

        risk_report = domain_result.get("risk_report")
        risk_summary = risk_report.model_dump() if risk_report and hasattr(risk_report, "model_dump") else str(risk_report)

        quantum_comparison = domain_result.get("comparison_analysis", "Not applicable for this task.")

        user_message = REPORT_USER_TEMPLATE.format(
            language_analysis=str(lang_summary),
            task_classification=str(cls_summary),
            domain_analysis=str(domain_result.get("ai_analysis", "")),
            risk_report=str(risk_summary),
            quantum_comparison=quantum_comparison,
            original_input=language_analysis.original_input if hasattr(language_analysis, "original_input") else "",
            response_language=response_language,
        )

        try:
            report = self._gemini.text_call(REPORT_SYSTEM_PROMPT, user_message)
            return report
        except GeminiServiceError as exc:
            logger.error("Report generation failed: %s", exc)
            return self._fallback_report(language_analysis, task_classification, domain_result)

    @staticmethod
    def _fallback_report(language_analysis: Any, task_classification: Any, domain_result: dict) -> str:
        """Generate a minimal text report when Gemini is unavailable."""
        lines = [
            "# Q-AIRA Analysis Report",
            "",
            f"**1. User Task:** {getattr(task_classification, 'task_category', 'N/A')}",
            f"**2. Original Input:** {getattr(language_analysis, 'original_input', 'N/A')}",
            f"**4. Criticality Level:** {getattr(task_classification, 'criticality_level', 'N/A')}",
            f"**6. Automation Possibility:** {getattr(task_classification, 'automation_feasibility', 'N/A')}",
            f"**7. Automation Percentage:** {getattr(task_classification, 'automation_percentage', 'N/A')}%",
            f"**12. Overall Risk Score:** {getattr(task_classification, 'overall_risk_score', 'N/A')}/100",
            f"**13. AI Confidence:** {getattr(task_classification, 'ai_confidence', 'N/A')}/100",
            f"**16. Human Approval:** {getattr(task_classification, 'human_approval_recommendation', 'N/A')}",
            "",
            "⚠️ Full report generation was unavailable. Please retry when the AI service is restored.",
            "",
            "**Disclaimer:** AI-generated information may not be fully accurate. "
            "Please consult a qualified professional for consequential decisions.",
        ]
        return "\n".join(lines)
