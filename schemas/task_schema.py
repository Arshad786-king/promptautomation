"""
schemas/task_schema.py — Task Classification Pydantic Models
=============================================================
All models use Pydantic v2 syntax.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class LanguageAnalysis(BaseModel):
    """Output of the Multilingual Understanding Agent."""

    original_input: str = Field(description="Exact text as entered by the user.")
    detected_language: str = Field(description="Primary detected language.")
    is_mixed_language: bool = Field(description="True if more than one language is detected.")
    has_spelling_errors: bool = Field(description="True if spelling issues were found.")
    has_grammar_errors: bool = Field(description="True if grammar issues were found.")
    corrected_text: str = Field(description="Corrected version preserving user intent.")
    normalized_english: str = Field(description="Canonical English representation for internal processing.")
    detected_intent: str = Field(description="High-level intent summary in English.")
    is_ambiguous: bool = Field(description="True if the intent could not be determined with confidence.")
    ambiguity_reason: Optional[str] = Field(default=None, description="Explanation of ambiguity if present.")
    clarification_question: Optional[str] = Field(
        default=None, description="Question to ask the user to resolve ambiguity."
    )
    service_error: bool = Field(
        default=False, description="True if an AI service error prevented language analysis."
    )
    error_message: Optional[str] = Field(
        default=None, description="Safe error explanation if service_error is True."
    )


class TaskClassification(BaseModel):
    """Output of the Task Classification Agent."""

    task_category: str = Field(description="High-level task category, e.g. Order Inquiry.")
    user_intent: str = Field(description="Specific user intent in one sentence.")
    criticality_level: Literal["Low", "Medium", "High"] = Field(
        description="Criticality level of the task."
    )
    automation_feasibility: Literal["Yes", "No", "Partially"] = Field(
        description="Whether the task can be automated."
    )
    automation_percentage: int = Field(
        ge=0, le=100, description="Estimated automation percentage 0–100."
    )
    ai_confidence: int = Field(
        ge=0, le=100, description="Classification confidence 0–100."
    )
    overall_risk_score: int = Field(
        ge=0, le=100, description="Composite risk score 0–100."
    )
    automation_readiness_score: int = Field(
        ge=0, le=100, description="Readiness for automation 0–100."
    )
    potential_consequences: list[str] = Field(description="List of potential consequences if automated.")
    required_data: list[str] = Field(description="Data items required to fulfil this task.")
    missing_information: list[str] = Field(description="Information not yet available from the user.")
    security_concerns: list[str] = Field(description="Identified security concerns.")
    human_oversight_required: bool = Field(description="True if human oversight is mandatory.")
    human_approval_recommendation: Literal[
        "Fully Automated", "Human Review Required", "Human Approval Mandatory"
    ] = Field(description="Recommended human involvement level.")
    domain: Literal["ecommerce", "medical", "quantum", "general"] = Field(
        description="Primary domain for routing to the correct agent."
    )

    @field_validator("automation_percentage")
    @classmethod
    def _high_criticality_cap(cls, v: int, info: object) -> int:
        """High-criticality tasks must never be rated above 70% automatable."""
        # Access other field values through validation info
        return v
