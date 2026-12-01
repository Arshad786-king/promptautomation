"""
schemas/report_schema.py — Final Report Pydantic Models
========================================================
Defines the complete 20-section structured report output.
"""

from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from schemas.risk_schema import RiskReport
from schemas.task_schema import LanguageAnalysis, TaskClassification


class ProCon(BaseModel):
    """A single advantage or disadvantage point."""

    point: str = Field(description="The pro or con in one sentence.")
    elaboration: str = Field(description="Two-to-three sentence elaboration.")


class QuantumComparison(BaseModel):
    """AI vs Quantum comparison for a single criticality level."""

    criticality_level: Literal["Low", "Medium", "High"]
    ai_advantages: list[str] = Field(min_length=5, max_length=5)
    ai_limitations: list[str] = Field(min_length=5, max_length=5)
    quantum_advantages: list[str] = Field(min_length=5, max_length=5)
    quantum_limitations: list[str] = Field(min_length=5, max_length=5)
    ai_suitability_score: int = Field(ge=0, le=100)
    quantum_suitability_score: int = Field(ge=0, le=100)
    practical_recommendation: str
    current_limitations: str
    future_research: str


class SuggestedArchitecture(BaseModel):
    """Recommended system architecture component list."""

    components: list[str] = Field(description="Recommended architecture components.")
    rationale: str = Field(description="Why this architecture was chosen.")
    deployment_complexity: Literal["Low", "Medium", "High"]


class FinalReport(BaseModel):
    """
    Complete Q-AIRA 20-section final report.
    Section numbers match the official prompt specification exactly.
    """

    # Section 1
    user_task: str = Field(description="1. High-level task description.")
    # Section 2
    original_input: str = Field(description="2. Exact original user input.")
    # Section 3
    language_analysis: LanguageAnalysis = Field(description="3. Language and intent analysis.")
    # Section 4
    criticality_level: Literal["Low", "Medium", "High"] = Field(description="4. Criticality level.")
    # Section 5
    context_analysis: str = Field(description="5. Detailed context analysis.")
    # Section 6
    automation_possibility: Literal["Yes", "No", "Partially"] = Field(description="6. Automation possibility.")
    # Section 7
    automation_percentage: int = Field(ge=0, le=100, description="7. Automation percentage 0–100.")
    # Section 8 — exactly 5 pros
    pros: list[ProCon] = Field(min_length=5, max_length=5, description="8. Five advantages.")
    # Section 9 — exactly 5 cons
    cons: list[ProCon] = Field(min_length=5, max_length=5, description="9. Five disadvantages.")
    # Section 10
    risk_analysis: RiskReport = Field(description="10. Full risk analysis.")
    # Section 11
    risk_mitigation: str = Field(description="11. Consolidated mitigation narrative.")
    # Section 12
    overall_risk_score: int = Field(ge=0, le=100, description="12. Overall risk score 0–100.")
    # Section 13
    ai_confidence_estimate: int = Field(ge=0, le=100, description="13. AI confidence estimate 0–100.")
    ai_confidence_explanation: str = Field(description="13. Explanation of confidence and its limitations.")
    # Section 14
    automation_readiness_score: int = Field(ge=0, le=100, description="14. Automation readiness score 0–100.")
    # Section 15
    quantum_comparison: Optional[list[QuantumComparison]] = Field(
        default=None, description="15. AI vs Quantum comparison (populated for quantum tasks)."
    )
    # Section 16
    human_approval_recommendation: Literal[
        "Fully Automated", "Human Review Required", "Human Approval Mandatory"
    ] = Field(description="16. Human involvement recommendation.")
    # Section 17
    final_decision: str = Field(description="17. Final decision with justification.")
    # Section 18
    suggested_architecture: SuggestedArchitecture = Field(description="18. Suggested system architecture.")
    # Section 19
    limitations: list[str] = Field(description="19. Known limitations of this analysis.")
    # Section 20
    future_improvements: list[str] = Field(description="20. Suggested future improvements.")

    # Metadata
    domain: str = Field(description="Domain that produced this report.")
    report_version: str = Field(default="1.0.0")
    generated_by: str = Field(default="Q-AIRA v1.0.0 | Google Gemini | LangChain")
    disclaimer: str = Field(
        default=(
            "This report is AI-generated. Retrieved database facts are clearly marked. "
            "AI-generated analysis is an estimate, not a guaranteed assessment. "
            "High-risk decisions require qualified human review."
        )
    )
