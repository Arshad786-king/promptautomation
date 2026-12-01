"""
agents/orchestrator.py — Central Multi-Agent Orchestrator
==========================================================
Phase 9: Routes user requests through the full agent pipeline.

Workflow:
  Input Validation → Language Understanding → Intent Detection
  → Criticality Classification → Domain Agent → Risk Analysis
  → Safety Validation → Report Generation
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

from agents.classification_agent import ClassificationAgent, _detect_domain
from agents.ecommerce_agent import EcommerceAgent
from agents.language_agent import LanguageAgent
from agents.medical_agent import MedicalAgent
from agents.quantum_agent import QuantumAgent
from agents.report_agent import ReportAgent
from agents.risk_agent import RiskAgent
from schemas.task_schema import LanguageAnalysis, TaskClassification
from services.database_service import OrderNotFoundError, UnauthorizedAccessError
from services.gemini_service import GeminiService
from services.safety_service import EMERGENCY_DETECTION_LIMITATIONS, check_medical_safety
from services.validation_service import UserInputRequest, validate_order_id

logger = logging.getLogger(__name__)


@dataclass
class OrchestratorResult:
    """Complete result from the orchestration pipeline."""

    success: bool
    domain: str
    language_analysis: Optional[LanguageAnalysis] = None
    task_classification: Optional[TaskClassification] = None
    domain_result: Optional[dict] = None
    final_report: str = ""
    error_message: str = ""
    is_emergency: bool = False
    emergency_message: str = ""
    requires_clarification: bool = False
    clarification_question: str = ""


class Orchestrator:
    """
    Central orchestrator for Q-AIRA.

    Initialises all agents with a shared GeminiService instance.
    Runs deterministic medical emergency detection BEFORE LLM calls and routes
    requests to the appropriate domain agent.
    """

    def __init__(self) -> None:
        self._gemini = GeminiService()
        self._language_agent = LanguageAgent(self._gemini)
        self._classification_agent = ClassificationAgent(self._gemini)
        self._ecommerce_agent = EcommerceAgent(self._gemini)
        self._medical_agent = MedicalAgent(self._gemini)
        self._quantum_agent = QuantumAgent(self._gemini)
        self._risk_agent = RiskAgent(self._gemini)
        self._report_agent = ReportAgent(self._gemini)
        logger.info("Orchestrator initialised with all agents.")

    def process(
        self,
        raw_input: str,
        response_language: str = "English",
        order_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        task_type: str = "auto",
        duration: Optional[str] = None,
        severity: Optional[str] = None,
        criticality_levels: Optional[list[str]] = None,
    ) -> OrchestratorResult:
        """
        Process a user request through the full multi-agent pipeline.
        """
        logger.info("Orchestrator.process called, input_length=%d, task_type=%s", len(raw_input), task_type)

        # ── STAGE 1: Input Validation ──────────────────────────────────────────
        try:
            validated = UserInputRequest(
                raw_input=raw_input,
                task_type=task_type,
                order_id=order_id,
                customer_id=customer_id,
                response_language=response_language,
            )
        except Exception as exc:
            return OrchestratorResult(
                success=False,
                domain="validation",
                error_message=f"Input validation error: {exc}",
            )

        domain_hint = validated.task_type if validated.task_type in ("ecommerce", "medical", "quantum") else None

        if domain_hint == "quantum" and criticality_levels is not None and len(criticality_levels) == 0:
            return OrchestratorResult(
                success=False,
                domain="quantum",
                error_message="Please select at least one criticality level (Low, Medium, or High).",
            )

        # ── STAGE 1.5 (CRITICAL): Pre-LLM Deterministic Medical Emergency Check ─
        if domain_hint != "ecommerce":
            pre_safety = check_medical_safety(validated.raw_input)
            if pre_safety.is_emergency:
                return self._build_emergency_result(
                    raw_input=validated.raw_input,
                    symptoms=validated.raw_input,
                    duration=duration,
                    severity=severity,
                )

        # ── STAGE 2: Language Understanding ───────────────────────────────────
        language_analysis = self._language_agent.analyze(validated.raw_input)

        # ── STAGE 2.5: Post-Normalization Emergency Check (catches non-ASCII/translated emergencies) ─
        if domain_hint != "ecommerce":
            post_safety = check_medical_safety(language_analysis.normalized_english)
            if post_safety.is_emergency:
                return self._build_emergency_result(
                    raw_input=validated.raw_input,
                    symptoms=language_analysis.normalized_english,
                    duration=duration,
                    severity=severity,
                    language_analysis=language_analysis,
                )

        # ── STAGE 3: Service Error & Ambiguity Check ───────────────────────────
        det_domain = _detect_domain(
            f"{language_analysis.normalized_english} {validated.raw_input}",
            domain_hint=domain_hint,
        )
        if getattr(language_analysis, "service_error", False):
            can_fallback = (
                domain_hint in ("medical", "quantum")
                or (domain_hint == "ecommerce" and bool(validated.order_id))
                or det_domain in ("medical", "quantum")
            )
            if not can_fallback:
                return OrchestratorResult(
                    success=False,
                    domain=det_domain if det_domain != "general" else "language_service",
                    language_analysis=language_analysis,
                    error_message=language_analysis.error_message
                    or "AI language service is temporarily unavailable. Please try again.",
                )

        if language_analysis.is_ambiguous and language_analysis.clarification_question and domain_hint is None:
            return OrchestratorResult(
                success=True,
                domain="clarification",
                language_analysis=language_analysis,
                requires_clarification=True,
                clarification_question=language_analysis.clarification_question,
            )

        # ── STAGE 4: Task Classification ───────────────────────────────────────
        task_classification = self._classification_agent.classify(
            language_analysis,
            domain_hint=domain_hint,
        )

        # ── STAGE 5: Domain Agent Routing ─────────────────────────────────────
        domain = task_classification.domain
        domain_result: dict = {}

        try:
            if domain == "ecommerce":
                domain_result = self._handle_ecommerce(
                    task_classification,
                    language_analysis,
                    validated,
                )
            elif domain == "medical":
                domain_result = self._handle_medical(
                    task_classification,
                    language_analysis,
                    duration=duration,
                    severity=severity,
                )
            elif domain == "quantum":
                domain_result = self._quantum_agent.compare(
                    user_request=language_analysis.normalized_english,
                    criticality_levels=criticality_levels,
                )
            else:
                selected_levels = (
                    criticality_levels
                    if criticality_levels is not None
                    else [task_classification.criticality_level]
                )
                domain_result = self._quantum_agent.compare(
                    user_request=language_analysis.normalized_english,
                    criticality_levels=selected_levels,
                )

        except (OrderNotFoundError, UnauthorizedAccessError, ValueError) as exc:
            return OrchestratorResult(
                success=False,
                domain=domain,
                language_analysis=language_analysis,
                task_classification=task_classification,
                error_message=str(exc),
            )
        except Exception as exc:
            logger.error("Domain agent error (%s): %s", domain, exc, exc_info=True)
            return OrchestratorResult(
                success=False,
                domain=domain,
                language_analysis=language_analysis,
                task_classification=task_classification,
                error_message=f"Domain analysis error: {exc}",
            )

        if domain_result.get("empty_selection"):
            return OrchestratorResult(
                success=False,
                domain=domain,
                language_analysis=language_analysis,
                task_classification=task_classification,
                domain_result=domain_result,
                error_message=domain_result.get("comparison_analysis", "No criticality levels selected."),
            )

        if domain_result.get("is_emergency"):
            return OrchestratorResult(
                success=True,
                domain="medical",
                language_analysis=language_analysis,
                task_classification=task_classification,
                domain_result=domain_result,
                final_report=self._build_emergency_report(language_analysis, domain_result),
                is_emergency=True,
                emergency_message=domain_result.get("emergency_message", ""),
            )

        # ── STAGE 6: Final Report Generation ──────────────────────────────────
        if getattr(language_analysis, "service_error", False):
            final_report = self._report_agent._fallback_report(
                language_analysis,
                task_classification,
                domain_result,
            )
        else:
            final_report = self._report_agent.generate(
                language_analysis=language_analysis,
                task_classification=task_classification,
                domain_result=domain_result,
                response_language=response_language,
            )

        return OrchestratorResult(
            success=True,
            domain=domain,
            language_analysis=language_analysis,
            task_classification=task_classification,
            domain_result=domain_result,
            final_report=final_report,
            is_emergency=domain_result.get("is_emergency", False),
            emergency_message=domain_result.get("emergency_message", ""),
        )

    def _build_emergency_result(
        self,
        raw_input: str,
        symptoms: str,
        duration: Optional[str] = None,
        severity: Optional[str] = None,
        language_analysis: Optional[LanguageAnalysis] = None,
    ) -> OrchestratorResult:
        """Execute deterministic medical emergency handling with zero extra LLM calls."""
        la = language_analysis or LanguageAnalysis(
            original_input=raw_input,
            detected_language="Deterministic Emergency Bypass",
            is_mixed_language=False,
            has_spelling_errors=False,
            has_grammar_errors=False,
            corrected_text=raw_input,
            normalized_english=symptoms,
            detected_intent="Urgent medical emergency symptom screening",
            is_ambiguous=False,
        )
        domain_result = self._medical_agent.analyze(
            user_query=raw_input,
            symptoms=symptoms,
            duration=duration,
            severity=severity,
        )
        tc = TaskClassification(
            task_category="Medical Emergency Screening",
            user_intent="Seek assistance for potentially life-threatening symptoms",
            criticality_level="High",
            automation_feasibility="No",
            automation_percentage=0,
            ai_confidence=10,
            overall_risk_score=domain_result["risk_report"].overall_risk_score,
            automation_readiness_score=domain_result.get("automation_readiness_score", 10),
            potential_consequences=[
                "Delaying emergency clinical care can lead to severe harm or loss of life.",
                "AI cannot evaluate vital signs or perform emergency triage.",
            ],
            required_data=["Immediate in-person clinical evaluation"],
            missing_information=["Vital signs, medical history, physical examination"],
            security_concerns=["Do not rely on automated AI for emergency triage."],
            human_oversight_required=True,
            human_approval_recommendation="Human Approval Mandatory",
            domain="medical",
        )
        return OrchestratorResult(
            success=True,
            domain="medical",
            language_analysis=la,
            task_classification=tc,
            domain_result=domain_result,
            final_report=self._build_emergency_report(la, domain_result),
            is_emergency=True,
            emergency_message=domain_result.get("emergency_message", ""),
        )

    @staticmethod
    def _build_emergency_report(language_analysis: LanguageAnalysis, domain_result: dict) -> str:
        """Build a clear deterministic report for medical emergencies without calling LLM."""
        risk_score = domain_result["risk_report"].overall_risk_score if domain_result.get("risk_report") else 85
        return "\n".join([
            "# Q-AIRA Emergency Safety Report",
            "",
            domain_result.get("emergency_message", ""),
            "",
            f"- **Original Input:** {language_analysis.original_input}",
            f"- **Domain / Criticality:** Medical / High",
            f"- **Reported Duration:** {domain_result.get('duration', 'Not specified')}",
            f"- **Reported Severity:** {domain_result.get('severity', 'Not specified')}",
            f"- **Overall Risk Score:** {risk_score}/100",
            f"- **Human Approval Recommendation:** Human Approval Mandatory",
            f"- **Final Decision:** {domain_result.get('final_decision', 'Immediate Hospital Visit Recommended')}",
            "",
            domain_result.get("ai_analysis", ""),
            "",
            f"**Limitation Notice:** {EMERGENCY_DETECTION_LIMITATIONS}",
        ])

    def _handle_ecommerce(
        self,
        task_classification: TaskClassification,
        language_analysis: LanguageAnalysis,
        validated: UserInputRequest,
    ) -> dict:
        """Route to EcommerceAgent with validation."""
        order_id = validated.order_id
        customer_id = validated.customer_id

        # Extract order ID from text if not explicitly provided
        if not order_id:
            import re
            match = re.search(r"ORD-\d{6}", language_analysis.normalized_english, re.IGNORECASE)
            if match:
                order_id = match.group(0).upper()

        if not order_id or not customer_id:
            raise ValueError(
                "Order ID and Customer ID are required for e-commerce queries. "
                "Please provide both to look up your order securely."
            )

        return self._ecommerce_agent.analyze(
            order_id=order_id,
            customer_id=customer_id,
            user_request=language_analysis.normalized_english,
        )

    def _handle_medical(
        self,
        task_classification: TaskClassification,
        language_analysis: LanguageAnalysis,
        duration: Optional[str] = None,
        severity: Optional[str] = None,
    ) -> dict:
        """Route to MedicalAgent, forwarding duration and severity context."""
        return self._medical_agent.analyze(
            user_query=language_analysis.original_input,
            symptoms=language_analysis.normalized_english,
            duration=duration,
            severity=severity,
        )
