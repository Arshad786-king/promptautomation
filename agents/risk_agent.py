"""
agents/risk_agent.py — Risk Analysis Agent
==========================================
Phase 8: Standalone risk analysis agent that can be called for any domain.
Wraps the risk_engine service and enriches with Gemini narrative.
"""

from __future__ import annotations

import logging

from schemas.risk_schema import RiskReport
from services.gemini_service import GeminiService, GeminiServiceError
from services.risk_engine import build_risk_report

logger = logging.getLogger(__name__)

RISK_NARRATIVE_SYSTEM = """You are a Risk Analysis Expert for Q-AIRA.

Given a risk report with identified risks and their severity scores,
generate a clear, structured mitigation narrative that:
1. Summarizes the top 3 highest-severity risks
2. Provides actionable mitigation steps for each
3. Identifies which risks require immediate human attention
4. Provides an overall risk management recommendation

Be concise, specific, and actionable. Do not add risks not in the input.
"""


class RiskAgent:
    """
    Risk Analysis Agent.

    Takes a list of RiskEntry objects (from domain agents),
    builds a RiskReport, and enriches with Gemini narrative analysis.
    """

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def analyze(
        self,
        risks: list,
        domain_context: str = "",
    ) -> tuple[RiskReport, str]:
        """
        Run full risk analysis.

        Parameters
        ----------
        risks : list[RiskEntry]
            Pre-built risk entries from the domain agent.
        domain_context : str
            Additional context for the narrative.

        Returns
        -------
        (RiskReport, narrative: str)
        """
        risk_report = build_risk_report(risks)

        # Build risk summary for Gemini
        risk_summary = "\n".join(
            f"- [{r.category}] {r.name} (Severity: {r.severity_label}, "
            f"L={r.likelihood}, I={r.impact}): {r.description}"
            for r in risk_report.risks
        )

        try:
            narrative = self._gemini.text_call(
                RISK_NARRATIVE_SYSTEM,
                f"Domain context: {domain_context}\n\nRisks:\n{risk_summary}\n\n"
                f"Overall score: {risk_report.overall_risk_score}/100\n"
                f"Highest category: {risk_report.highest_risk_category}",
            )
        except GeminiServiceError as exc:
            logger.error("Risk narrative Gemini call failed: %s", exc)
            narrative = risk_report.mitigation_summary

        return risk_report, narrative
