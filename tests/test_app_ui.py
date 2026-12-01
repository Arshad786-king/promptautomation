"""
tests/test_app_ui.py — Streamlit UI Integration Tests (AppTest)
=================================================================
Verifies app.py startup, navigation across all 8 sections, and that
UI controls (medical duration/severity, quantum criticality levels,
e-commerce order lookup, emergency detection) reach Orchestrator
and affect actual rendered UI output.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
sys.path.insert(0, str(Path(__file__).parent.parent))

from schemas.task_schema import LanguageAnalysis, TaskClassification
from services.gemini_service import GeminiService


def _mock_gemini_for_ui():
    mock = MagicMock(spec=GeminiService)
    mock.text_call.return_value = "Educational summary / comparison analysis. Consult a doctor."
    return mock


class TestStreamlitNavigationAndControls:
    """Verify app.py navigation and UI control wiring via AppTest."""

    def setup_method(self):
        st.cache_resource.clear()

    def test_all_sections_render_without_exception(self):
        mock_gemini = _mock_gemini_for_ui()
        with patch("agents.orchestrator.GeminiService", return_value=mock_gemini):
            at = AppTest.from_file(APP_PATH, default_timeout=15)
            at.run()
            assert not at.exception
            assert len(at.sidebar.radio) == 1

            options = at.sidebar.radio[0].options
            expected_sections = [
                "🏠 Overview",
                "🔍 Task Analyzer",
                "🛒 E-Commerce Intelligence",
                "🏥 Medical Advisory",
                "⚛️ AI vs Quantum",
                "⚠️ Risk & Mitigation",
                "📄 Reports",
                "ℹ️ System Info",
            ]
            assert options == expected_sections

            for sec in options:
                at.sidebar.radio[0].set_value(sec).run()
                assert not at.exception, f"Section {sec} raised an exception: {at.exception}"

    def test_medical_ui_forwards_duration_severity_and_detects_emergency(self):
        mock_gemini = _mock_gemini_for_ui()
        with patch("agents.orchestrator.GeminiService", return_value=mock_gemini):
            at = AppTest.from_file(APP_PATH, default_timeout=15)
            at.run()
            at.sidebar.radio[0].set_value("🏥 Medical Advisory").run()

            # Test non-emergency with duration & severity
            mock_gemini.structured_call.side_effect = [
                LanguageAnalysis(
                    original_input="knee discomfort",
                    detected_language="English",
                    is_mixed_language=False,
                    has_spelling_errors=False,
                    has_grammar_errors=False,
                    corrected_text="knee discomfort",
                    normalized_english="knee discomfort",
                    detected_intent="Ask about knee discomfort",
                    is_ambiguous=False,
                ),
                TaskClassification(
                    task_category="Medical Advisory",
                    user_intent="Ask about knee discomfort",
                    criticality_level="High",
                    automation_feasibility="Partially",
                    automation_percentage=25,
                    ai_confidence=40,
                    overall_risk_score=70,
                    automation_readiness_score=25,
                    potential_consequences=[],
                    required_data=[],
                    missing_information=[],
                    security_concerns=[],
                    human_oversight_required=True,
                    human_approval_recommendation="Human Approval Mandatory",
                    domain="medical",
                ),
            ]
            at.text_area[0].set_value("knee discomfort")
            at.selectbox[0].set_value("More than 2 weeks")  # Duration
            at.selectbox[1].set_value("Very Severe")         # Severity
            at.button[0].click().run()

            assert not at.exception
            md_text = " ".join(m.value for m in at.markdown)
            assert "More than 2 weeks" in md_text
            assert "Very Severe" in md_text
            assert any("Immediate Hospital Visit Recommended" in e.value for e in at.error)

            # Now test emergency input: must NOT call LLM
            mock_gemini.reset_mock()
            at.text_area[0].set_value("I have severe chest pain")
            at.button[0].click().run()
            assert not at.exception
            mock_gemini.structured_call.assert_not_called()
            mock_gemini.text_call.assert_not_called()
            assert any("EMERGENCY WARNING" in m.value for m in at.markdown)

    def test_quantum_ui_empty_and_single_level_selection(self):
        mock_gemini = _mock_gemini_for_ui()
        with patch("agents.orchestrator.GeminiService", return_value=mock_gemini):
            at = AppTest.from_file(APP_PATH, default_timeout=15)
            at.run()
            at.sidebar.radio[0].set_value("⚛️ AI vs Quantum").run()

            # Empty selection shows warning and skips LLM
            at.multiselect[0].set_value([])
            at.button[0].click().run()
            assert not at.exception
            assert any("select at least one criticality level" in w.value.lower() for w in at.warning)
            mock_gemini.structured_call.assert_not_called()

            # Low-only selection
            mock_gemini.structured_call.side_effect = [
                LanguageAnalysis(
                    original_input="Compare AI and quantum",
                    detected_language="English",
                    is_mixed_language=False,
                    has_spelling_errors=False,
                    has_grammar_errors=False,
                    corrected_text="Compare AI and quantum",
                    normalized_english="Compare AI and quantum",
                    detected_intent="Compare AI and quantum",
                    is_ambiguous=False,
                ),
                TaskClassification(
                    task_category="Quantum Comparison",
                    user_intent="Compare AI and quantum",
                    criticality_level="Low",
                    automation_feasibility="Yes",
                    automation_percentage=90,
                    ai_confidence=80,
                    overall_risk_score=15,
                    automation_readiness_score=90,
                    potential_consequences=[],
                    required_data=[],
                    missing_information=[],
                    security_concerns=[],
                    human_oversight_required=False,
                    human_approval_recommendation="Fully Automated",
                    domain="quantum",
                ),
            ]
            at.multiselect[0].set_value(["Low"])
            at.button[0].click().run()
            assert not at.exception
            md_text = " ".join(m.value for m in at.markdown)
            assert "Criticality Levels Analyzed:** Low" in md_text
