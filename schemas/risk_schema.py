"""
schemas/risk_schema.py — Risk Analysis Pydantic Models
=======================================================
Provides typed models for individual risks and the aggregated risk report.

Risk Severity Formula:
    severity = likelihood × impact
    Normalised score = (sum of severities / max_possible) × 100
    where max_possible = num_risks × 25  (5 × 5 each)
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, computed_field


class RiskEntry(BaseModel):
    """A single identified risk with full metadata."""

    category: Literal["Technical", "Security", "Privacy", "Business", "Human Safety"] = Field(
        description="Risk category."
    )
    name: str = Field(description="Short name of the risk.")
    description: str = Field(description="Detailed description of the risk.")
    likelihood: int = Field(ge=1, le=5, description="Likelihood score 1 (rare) – 5 (almost certain).")
    impact: int = Field(ge=1, le=5, description="Impact score 1 (negligible) – 5 (catastrophic).")
    prevention: str = Field(description="Preventive measure to reduce likelihood.")
    detection: str = Field(description="How to detect if this risk materialises.")
    monitoring: str = Field(description="Ongoing monitoring strategy.")
    corrective_action: str = Field(description="Action to take if the risk occurs.")
    human_approval_required: bool = Field(
        description="True if human approval is required before the associated action."
    )

    @computed_field  # type: ignore[misc]
    @property
    def severity(self) -> int:
        """Deterministic severity: likelihood × impact (range 1–25)."""
        return self.likelihood * self.impact

    @computed_field  # type: ignore[misc]
    @property
    def severity_label(self) -> str:
        """Human-readable severity label."""
        s = self.severity
        if s <= 4:
            return "Low"
        if s <= 9:
            return "Medium"
        if s <= 16:
            return "High"
        return "Critical"


class RiskReport(BaseModel):
    """Aggregated risk report across all categories."""

    risks: list[RiskEntry] = Field(description="All identified risks.")
    overall_risk_score: int = Field(
        ge=0, le=100, description="Normalised overall risk score 0–100."
    )
    highest_risk_category: str = Field(description="Category with the highest aggregate severity.")
    mitigation_summary: str = Field(description="Executive summary of mitigation strategies.")
    human_oversight_mandatory: bool = Field(
        description="True if any risk requires mandatory human oversight."
    )

    @classmethod
    def compute_overall_score(cls, risks: list[RiskEntry]) -> int:
        """
        Compute normalised overall risk score.

        Formula:
            score = min(100, int((sum_severities / max_possible) * 100))
        where max_possible = len(risks) * 25
        """
        if not risks:
            return 0
        total = sum(r.severity for r in risks)
        max_possible = len(risks) * 25
        return min(100, int((total / max_possible) * 100))
