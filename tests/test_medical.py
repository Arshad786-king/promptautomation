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
