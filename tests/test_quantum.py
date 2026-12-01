"""
tests/test_quantum.py — AI vs Quantum Comparison Tests
======================================================
Tests criticality level selection, empty/invalid selection handling,
fallback output scoping, and scientific accuracy guardrails.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.quantum_agent import QuantumAgent
from services.gemini_service import GeminiService, GeminiServiceError


def _mock_gemini(text: str = "Balanced AI vs Quantum analysis.") -> MagicMock:
    mock = MagicMock(spec=GeminiService)
    mock.text_call.return_value = text
    return mock


class TestQuantumCriticalitySelection:
    """Only selected criticality levels should be processed and returned."""

    def test_low_only_selection(self):
        mock = _mock_gemini("Low criticality comparison")
        agent = QuantumAgent(mock)
        res = agent.compare("Compare for low tasks", criticality_levels=["Low"])
        assert res["empty_selection"] is False
        assert res["criticality_levels_analyzed"] == ["Low"]
        assert list(res["ai_suitability_scores"].keys()) == ["Low"]
        assert list(res["quantum_suitability_scores"].keys()) == ["Low"]
        assert "Low" in mock.text_call.call_args[0][1]

    def test_medium_only_selection(self):
        agent = QuantumAgent(_mock_gemini("Medium criticality comparison"))
        res = agent.compare("Compare for medium tasks", criticality_levels=["Medium"])
        assert res["criticality_levels_analyzed"] == ["Medium"]
        assert list(res["ai_suitability_scores"].keys()) == ["Medium"]
        assert list(res["quantum_suitability_scores"].keys()) == ["Medium"]

    def test_high_only_selection(self):
        agent = QuantumAgent(_mock_gemini("High criticality comparison"))
        res = agent.compare("Compare for high tasks", criticality_levels=["High"])
        assert res["criticality_levels_analyzed"] == ["High"]
        assert list(res["ai_suitability_scores"].keys()) == ["High"]
        assert list(res["quantum_suitability_scores"].keys()) == ["High"]

    def test_combination_selection(self):
        agent = QuantumAgent(_mock_gemini())
        res = agent.compare("Compare", criticality_levels=["High", "Low"])
        assert res["criticality_levels_analyzed"] == ["Low", "High"]
        assert set(res["ai_suitability_scores"].keys()) == {"Low", "High"}

    def test_empty_selection_handled_safely_without_llm(self):
        mock = _mock_gemini()
        agent = QuantumAgent(mock)
        res = agent.compare("Compare", criticality_levels=[])
        assert res["empty_selection"] is True
        assert res["criticality_levels_analyzed"] == []
        assert res["ai_suitability_scores"] == {}
        assert res["quantum_suitability_scores"] == {}
        mock.text_call.assert_not_called()

    def test_fallback_respects_selected_levels_only(self):
        mock = MagicMock(spec=GeminiService)
        mock.text_call.side_effect = GeminiServiceError("503 unavailable")
        agent = QuantumAgent(mock)
        res = agent.compare("Compare low", criticality_levels=["Low"])
        assert "LOW Criticality" in res["comparison_analysis"]
        assert "HIGH Criticality" not in res["comparison_analysis"]
        assert "not faster or better for every problem" in res["comparison_analysis"].lower()
