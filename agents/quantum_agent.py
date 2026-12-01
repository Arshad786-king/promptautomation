"""
agents/quantum_agent.py — AI vs Quantum Comparison Agent
=========================================================
Phase 7: Generates scientifically accurate comparison across
all three criticality levels.
"""

from __future__ import annotations

import logging
from typing import Literal

from prompts.quantum_prompt import QUANTUM_SYSTEM_PROMPT, QUANTUM_USER_TEMPLATE
from services.gemini_service import GeminiService, GeminiServiceError

logger = logging.getLogger(__name__)

CRITICALITY_LEVELS = ["Low", "Medium", "High"]

_BASE_AI_SCORES = {"Low": 92, "Medium": 78, "High": 55}
_BASE_QUANTUM_SCORES = {"Low": 15, "Medium": 20, "High": 35}

_LEVEL_FALLBACK_TEXT = {
    "Low": (
        "**LOW Criticality Tasks:**\n"
        "- **Classical AI:** Highly suitable. Text summarization, routing, and reminders are well-served by classical ML/LLMs.\n"
        "- **Quantum Computing:** Not recommended. Current NISQ systems offer no practical speedup over classical computing for everyday text tasks."
    ),
    "Medium": (
        "**MEDIUM Criticality Tasks:**\n"
        "- **Classical AI:** Well-suited as decision support for e-commerce triage, order tracking, and complaint classification with human oversight.\n"
        "- **Quantum Computing:** No demonstrated practical advantage for transactional customer workflows; combinatorial routing/inventory optimization remains largely research-stage."
    ),
    "High": (
        "**HIGH Criticality Tasks:**\n"
        "- **Classical AI:** Useful for assistive analysis (e.g., medical education, fraud/risk flagging) but requires mandatory human approval.\n"
        "- **Quantum Computing:** Theoretical long-term potential in molecular simulation and constrained optimization, but NISQ hardware (<1,000 noisy qubits) is NOT suitable for safety-critical deployment today."
    ),
}


def _normalize_levels(criticality_levels: list[str] | None) -> list[str]:
    """Validate and preserve canonical criticality levels; distinguish None from []."""
    if criticality_levels is None:
        return list(CRITICALITY_LEVELS)
    valid_map = {lvl.lower(): lvl for lvl in CRITICALITY_LEVELS}
    selected: list[str] = []
    for item in criticality_levels:
        if isinstance(item, str):
            canonical = valid_map.get(item.strip().lower())
            if canonical and canonical not in selected:
                selected.append(canonical)
    # Sort in standard Low -> Medium -> High display order
    order = {lvl: idx for idx, lvl in enumerate(CRITICALITY_LEVELS)}
    selected.sort(key=lambda x: order[x])
    return selected


class QuantumAgent:
    """
    AI vs Quantum Computing Comparison Agent.

    Generates a structured comparison strictly for the selected criticality
    levels, enforcing scientific accuracy and separating present NISQ
    limitations from theoretical research.
    """

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def compare(
        self,
        user_request: str,
        criticality_levels: list[str] | None = None,
    ) -> dict:
        """
        Generate AI vs Quantum comparison for requested criticality levels.
        """
        if criticality_levels is not None and len(criticality_levels) == 0:
            return {
                "domain": "quantum",
                "empty_selection": True,
                "criticality_levels_analyzed": [],
                "comparison_analysis": (
                    "No criticality levels were selected. Please select at least one level "
                    "(Low, Medium, or High) to run the AI vs Quantum comparison."
                ),
                "ai_suitability_scores": {},
                "quantum_suitability_scores": {},
                "human_approval_recommendation": "Human Review Required",
                "ai_confidence": 0,
                "automation_percentage": 0,
                "note": "Select at least one criticality level to display scores.",
            }

        levels = _normalize_levels(criticality_levels)
        if not levels:
            return {
                "domain": "quantum",
                "empty_selection": True,
                "criticality_levels_analyzed": [],
                "comparison_analysis": (
                    "No valid criticality levels found. Valid options are: Low, Medium, High."
                ),
                "ai_suitability_scores": {},
                "quantum_suitability_scores": {},
                "human_approval_recommendation": "Human Review Required",
                "ai_confidence": 0,
                "automation_percentage": 0,
                "note": "Valid criticality levels are Low, Medium, and High.",
            }

        user_message = QUANTUM_USER_TEMPLATE.format(
            user_request=user_request,
            criticality_levels=", ".join(levels),
        )

        try:
            ai_analysis = self._gemini.text_call(QUANTUM_SYSTEM_PROMPT, user_message)
        except GeminiServiceError as exc:
            logger.error("Quantum comparison Gemini call failed: %s", exc)
            ai_analysis = self._fallback_comparison(levels)

        return {
            "domain": "quantum",
            "empty_selection": False,
            "criticality_levels_analyzed": levels,
            "comparison_analysis": ai_analysis,
            "ai_suitability_scores": {lvl: _BASE_AI_SCORES[lvl] for lvl in levels},
            "quantum_suitability_scores": {lvl: _BASE_QUANTUM_SCORES[lvl] for lvl in levels},
            "human_approval_recommendation": "Fully Automated",
            "ai_confidence": 75,
            "automation_percentage": 90,
            "note": (
                "Suitability scores are indicative estimates reflecting current NISQ-era technology "
                "(classical AI vs experimental noisy qubits). Quantum advantage applies only to narrow "
                "problem classes and is not demonstrated for general task automation."
            ),
        }

    @staticmethod
    def _fallback_comparison(levels: list[str] | None = None) -> str:
        """Return a scientifically accurate fallback scoped strictly to selected levels."""
        selected = levels if levels else list(CRITICALITY_LEVELS)
        parts = [
            f"**AI vs Quantum Computing Comparison ({', '.join(selected)} — Fallback)**",
            "",
            "**Current State:** Classical AI systems are operational across many workflows, whereas "
            "quantum computers remain in the NISQ (Noisy Intermediate-Scale Quantum) era with limited "
            "noisy qubits and high error rates. Quantum computing is not faster or better for every problem.",
            "",
        ]
        for lvl in selected:
            if lvl in _LEVEL_FALLBACK_TEXT:
                parts.append(_LEVEL_FALLBACK_TEXT[lvl])
                parts.append("")
        parts.append(
            "**Key Takeaway:** Classical algorithms and AI handle everyday and business workloads today; "
            "potential quantum advantages are restricted to specialized mathematical, cryptographic, or "
            "quantum-chemistry simulations and remain largely theoretical or experimental."
        )
        return "\n".join(parts)
