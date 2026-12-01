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


class QuantumAgent:
    """
    AI vs Quantum Computing Comparison Agent.

    Generates a structured comparison across Low, Medium, and High
    criticality tasks. Uses Gemini for content but enforces scientific
    accuracy guardrails on the prompt side.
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

        Parameters
        ----------
        user_request : str
            User's comparison request.
        criticality_levels : list[str], optional
            Specific levels to compare. Defaults to all three.

        Returns
        -------
        dict
            Full comparison result with per-level analysis.
        """
        levels = criticality_levels or CRITICALITY_LEVELS

        user_message = QUANTUM_USER_TEMPLATE.format(
            user_request=user_request,
            criticality_levels=", ".join(levels),
        )

        try:
            ai_analysis = self._gemini.text_call(QUANTUM_SYSTEM_PROMPT, user_message)
        except GeminiServiceError as exc:
            logger.error("Quantum comparison Gemini call failed: %s", exc)
            ai_analysis = self._fallback_comparison()

        return {
            "domain": "quantum",
            "criticality_levels_analyzed": levels,
            "comparison_analysis": ai_analysis,
            "ai_suitability_scores": {
                "Low": 92,
                "Medium": 78,
                "High": 55,
            },
            "quantum_suitability_scores": {
                "Low": 15,
                "Medium": 20,
                "High": 35,
            },
            "human_approval_recommendation": "Fully Automated",
            "ai_confidence": 75,
            "automation_percentage": 90,
            "note": (
                "Suitability scores are indicative estimates based on current technology (2026). "
                "Quantum computing scores reflect NISQ-era capabilities. "
                "These are not scientifically validated measurements."
            ),
        }

    @staticmethod
    def _fallback_comparison() -> str:
        """Return a minimal fallback when Gemini is unavailable."""
        return """
**AI vs Quantum Computing Comparison (Fallback — Gemini Unavailable)**

**Current State (2026):**
Classical AI systems are deployed and operational across all criticality levels.
Quantum computers remain in the NISQ (Noisy Intermediate-Scale Quantum) era with
fewer than 1,000 usable qubits in most commercial systems.

**LOW Criticality Tasks:**
- AI: Highly suitable. Text summarization, classification, and reminders are
  well-solved problems for classical ML.
- Quantum: Not applicable. These tasks do not benefit from quantum speedup.

**MEDIUM Criticality Tasks:**
- AI: Well-suited for e-commerce automation, complaint routing, order analysis.
- Quantum: No demonstrated advantage over classical approaches for these tasks.

**HIGH Criticality Tasks:**
- AI: Useful decision-support tool but requires human oversight for safety decisions.
- Quantum: Theoretical potential in molecular simulation and optimization problems,
  but not ready for medical or safety-critical deployment.

**Key Takeaway:**
Quantum computing is NOT a replacement for AI or classical computing in 2026.
Its potential advantages lie in specific domains: cryptography, molecular simulation,
and certain optimization problems — not general-purpose task automation.

Please reconnect the AI service for a detailed analysis.
"""
