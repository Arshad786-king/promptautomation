"""
tests/test_medical.py — Medical Module Tests
=============================================
Tests emergency detection, risk model constraints,
and medical agent safety rules.
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from services.safety_service import check_medical_safety, EMERGENCY_WARNING_MESSAGE
from services.risk_engine import build_risk_report, default_medical_risks, build_risk_entry


class TestEmergencyDetection:
    """Deterministic emergency detection must work without LLM."""

    def test_chest_pain_english(self):
        result = check_medical_safety("I have severe chest pain")
        assert result.is_emergency

    def test_breathing_difficulty(self):
        result = check_medical_safety("difficulty breathing and cannot breathe")
        assert result.is_emergency

    def test_loss_of_consciousness(self):
        result = check_medical_safety("patient lost consciousness suddenly")
        assert result.is_emergency

    def test_stroke_keyword(self):
        result = check_medical_safety("I think I may be having a stroke")
        assert result.is_emergency

    def test_telugu_romanized_emergency(self):
        result = check_medical_safety("naaku chest noppi undi breathlessness kuda undi")
        assert result.is_emergency

    def test_hindi_romanized_emergency(self):
        result = check_medical_safety("sine mein dard ho raha hai saans nahi aa raha")
        assert result.is_emergency

    def test_non_emergency_cold(self):
        result = check_medical_safety("I have a cold and runny nose for 2 days")
        assert not result.is_emergency

    def test_non_emergency_knee_pain(self):
        result = check_medical_safety("my knee hurts when I walk for long distances")
        assert not result.is_emergency

    def test_emergency_message_format(self):
        result = check_medical_safety("severe chest pain")
        assert "emergency" in result.emergency_message.lower()
        assert len(result.emergency_message) > 50

    def test_misspelled_emergency_inputs(self):
        misspelled = [
            "I have cheast pain right now",
            "cant breath since morning",
            "patient is unconcious on the floor",
            "slurred speech and face droop",
        ]
        for txt in misspelled:
            result = check_medical_safety(txt)
            assert result.is_emergency, f"Should detect emergency for: {txt}"


class TestMedicalAgentSafetyAndFlow:
    """MedicalAgent must short-circuit emergencies and apply duration/severity."""

    @staticmethod
    def _mock_gemini(response: str = "General educational overview. Consult a doctor."):
        from unittest.mock import MagicMock
        from services.gemini_service import GeminiService
        mock = MagicMock(spec=GeminiService)
        mock.text_call.return_value = response
        return mock

    def test_emergency_skips_llm_call(self):
        from agents.medical_agent import MedicalAgent
        mock_gemini = self._mock_gemini()
        agent = MedicalAgent(mock_gemini)
        result = agent.analyze(
            user_query="I have severe chest pain and difficulty breathing",
            duration="Less than 1 day",
            severity="Very Severe",
        )
        assert result["is_emergency"] is True
        assert result["llm_skipped_for_emergency"] is True
        assert result["final_decision"] == "Immediate Hospital Visit Recommended"
        assert result["human_approval_recommendation"] == "Human Approval Mandatory"
        assert result["automation_percentage"] == 0
        mock_gemini.text_call.assert_not_called()

    def test_severity_affects_decision_confidence_and_risk(self):
        from agents.medical_agent import MedicalAgent
        agent = MedicalAgent(self._mock_gemini("Consider staying hydrated and resting."))

        mild = agent.analyze("mild knee discomfort", severity="Mild", duration="1–3 days")
        severe = agent.analyze("knee pain walking", severity="Severe", duration="1–3 days")
        very_severe = agent.analyze("extreme knee pain", severity="Very Severe", duration="More than 2 weeks")

        assert mild["severity"] == "Mild"
        assert mild["duration"] == "1–3 days"
        assert severe["severity"] == "Severe"
        assert very_severe["severity"] == "Very Severe"
        assert very_severe["duration"] == "More than 2 weeks"

        assert severe["final_decision"] == "Doctor Consultation Recommended"
        assert very_severe["final_decision"] == "Immediate Hospital Visit Recommended"
        assert very_severe["ai_confidence"] < severe["ai_confidence"] < mild["ai_confidence"]
        assert very_severe["risk_report"].overall_risk_score > mild["risk_report"].overall_risk_score

    def test_missing_duration_and_severity_handled_safely(self):
        from agents.medical_agent import MedicalAgent
        agent = MedicalAgent(self._mock_gemini())
        result = agent.analyze("mild cold", duration=None, severity="")
        assert result["duration"] == "Not specified"
        assert result["severity"] == "Not specified"
        assert result["human_approval_recommendation"] == "Human Approval Mandatory"

    def test_invalid_duration_and_severity_do_not_crash(self):
        from agents.medical_agent import MedicalAgent
        agent = MedicalAgent(self._mock_gemini())
        result = agent.analyze("mild cold", duration=12345, severity="ULTRA-CRITICAL")  # type: ignore[arg-type]
        assert result["duration"] == "Not specified"
        assert result["severity"] == "Not specified"
        assert len(result["validation_warnings"]) == 2


class TestMedicalRiskEngine:
    """Medical risks must use correct severity formula."""

    def test_risk_severity_formula(self):
        risk = build_risk_entry(
            "Human Safety", "Test Risk", "Description",
            likelihood=4, impact=5,
            prevention="P", detection="D", monitoring="M", corrective_action="C",
            human_approval_required=True,
        )
        assert risk.severity == 20  # 4 × 5

    def test_risk_severity_label_critical(self):
        risk = build_risk_entry(
            "Human Safety", "Critical Risk", "Description",
            likelihood=5, impact=5,
            prevention="P", detection="D", monitoring="M", corrective_action="C",
        )
        assert risk.severity_label == "Critical"

    def test_overall_score_capped_at_100(self):
        risks = default_medical_risks()
        report = build_risk_report(risks)
        assert 0 <= report.overall_risk_score <= 100

    def test_human_oversight_flagged(self):
        risks = default_medical_risks()
        report = build_risk_report(risks)
        assert report.human_oversight_mandatory is True

    def test_likelihood_clamped(self):
        risk = build_risk_entry(
            "Technical", "Test", "Desc",
            likelihood=10,  # Out of range — should be clamped to 5
            impact=3,
            prevention="P", detection="D", monitoring="M", corrective_action="C",
        )
        assert risk.likelihood == 5

    def test_impact_clamped(self):
        risk = build_risk_entry(
            "Technical", "Test", "Desc",
            likelihood=3,
            impact=0,  # Out of range — should be clamped to 1
            prevention="P", detection="D", monitoring="M", corrective_action="C",
        )
        assert risk.impact == 1
