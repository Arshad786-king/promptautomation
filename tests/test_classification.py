"""
tests/test_classification.py — Task Classification Tests
========================================================
Tests the ClassificationAgent and deterministic override rules.
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.classification_agent import _detect_domain, _apply_deterministic_overrides
from schemas.task_schema import TaskClassification


# ── Helper to build a minimal TaskClassification ──────────────────────────────
def make_cls(**kwargs) -> TaskClassification:
    defaults = dict(
        task_category="Test",
        user_intent="Test intent",
        criticality_level="Medium",
        automation_feasibility="Yes",
        automation_percentage=70,
        ai_confidence=80,
        overall_risk_score=50,
        automation_readiness_score=60,
        potential_consequences=["test"],
        required_data=["test"],
        missing_information=[],
        security_concerns=[],
        human_oversight_required=False,
        human_approval_recommendation="Fully Automated",
        domain="general",
    )
    defaults.update(kwargs)
    return TaskClassification(**defaults)


class TestDomainDetection:
    """Unit tests for deterministic domain detection."""

    def test_ecommerce_order_keyword(self):
        assert _detect_domain("where is my order ORD-100001") == "ecommerce"

    def test_ecommerce_refund_keyword(self):
        assert _detect_domain("I want a refund for my purchase") == "ecommerce"

    def test_medical_symptom_keyword(self):
        assert _detect_domain("I have chest pain and difficulty breathing") == "medical"

    def test_medical_doctor_keyword(self):
        assert _detect_domain("Should I see a doctor for my fever?") == "medical"

    def test_quantum_keyword(self):
        assert _detect_domain("Compare AI vs quantum computing") == "quantum"

    def test_general_fallback(self):
        assert _detect_domain("Hello how are you today") == "general"

    def test_telugu_romanized_ecommerce(self):
        assert _detect_domain("naa order delivery eppudu vastundi") == "ecommerce"

    def test_medical_takes_priority_over_ecommerce(self):
        # quantum > medical > ecommerce
        result = _detect_domain("quantum medical comparison")
        assert result == "quantum"


class TestDeterministicOverrides:
    """Test deterministic business rule overrides on classification."""

    def test_medical_always_human_approval_mandatory(self):
        cls = make_cls(domain="medical", human_approval_recommendation="Fully Automated")
        result = _apply_deterministic_overrides(cls)
        assert result.human_approval_recommendation == "Human Approval Mandatory"

    def test_medical_automation_capped_at_50(self):
        cls = make_cls(domain="medical", automation_percentage=90)
        result = _apply_deterministic_overrides(cls)
        assert result.automation_percentage <= 50

    def test_high_criticality_automation_capped_at_60(self):
        cls = make_cls(criticality_level="High", automation_percentage=85)
        result = _apply_deterministic_overrides(cls)
        assert result.automation_percentage <= 60

    def test_high_criticality_fully_automated_blocked(self):
        cls = make_cls(
            criticality_level="High",
            human_approval_recommendation="Fully Automated",
            domain="ecommerce",
        )
        result = _apply_deterministic_overrides(cls)
        assert result.human_approval_recommendation != "Fully Automated"

    def test_quantum_domain_fully_automated(self):
        cls = make_cls(domain="quantum", human_approval_recommendation="Human Approval Mandatory")
        result = _apply_deterministic_overrides(cls)
        assert result.human_approval_recommendation == "Fully Automated"

    def test_low_criticality_no_override(self):
        cls = make_cls(
            criticality_level="Low",
            domain="general",
            automation_percentage=90,
            human_approval_recommendation="Fully Automated",
        )
        result = _apply_deterministic_overrides(cls)
        assert result.automation_percentage == 90
        assert result.human_approval_recommendation == "Fully Automated"


class TestClassificationScoreRanges:
    """Validate that all classification scores are within acceptable ranges."""

    def test_automation_percentage_in_range(self):
        cls = make_cls(automation_percentage=75)
        assert 0 <= cls.automation_percentage <= 100

    def test_ai_confidence_in_range(self):
        cls = make_cls(ai_confidence=65)
        assert 0 <= cls.ai_confidence <= 100

    def test_overall_risk_score_in_range(self):
        cls = make_cls(overall_risk_score=42)
        assert 0 <= cls.overall_risk_score <= 100

    def test_invalid_automation_percentage_rejected(self):
        with pytest.raises(Exception):
            make_cls(automation_percentage=150)

    def test_invalid_criticality_level_rejected(self):
        with pytest.raises(Exception):
            make_cls(criticality_level="Ultra-High")
