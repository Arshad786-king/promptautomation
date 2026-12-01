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

from agents.classification_agent import ClassificationAgent
from agents.ecommerce_agent import EcommerceAgent
from agents.language_agent import LanguageAgent
from agents.medical_agent import MedicalAgent
from agents.quantum_agent import QuantumAgent
from agents.report_agent import ReportAgent
from agents.risk_agent import RiskAgent
from schemas.task_schema import LanguageAnalysis, TaskClassification
from services.database_service import OrderNotFoundError, UnauthorizedAccessError
from services.gemini_service import GeminiService
from services.safety_service import check_medical_safety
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
    Routes requests to the appropriate domain agent based on classification.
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
    ) -> OrchestratorResult:
        """
        Process a user request through the full multi-agent pipeline.

        Parameters
        ----------
        raw_input : str
            Raw text from the user.
        response_language : str
            Desired output language.
        order_id : str, optional
            Order ID for e-commerce queries.
        customer_id : str, optional
            Authenticated customer ID for e-commerce authorization.

        Returns
        -------
        OrchestratorResult
        """
        logger.info("Orchestrator.process called, input_length=%d", len(raw_input))

        # ── STAGE 1: Input Validation ──────────────────────────────────────────
        try:
            validated = UserInputRequest(
                raw_input=raw_input,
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

        # ── STAGE 2: Language Understanding ───────────────────────────────────
        language_analysis = self._language_agent.analyze(validated.raw_input)

        # ── STAGE 3: Ambiguity Check ───────────────────────────────────────────
        if language_analysis.is_ambiguous and language_analysis.clarification_question:
            return OrchestratorResult(
                success=True,
                domain="clarification",
                language_analysis=language_analysis,
                requires_clarification=True,
                clarification_question=language_analysis.clarification_question,
            )

        # ── STAGE 4: Task Classification ───────────────────────────────────────
        task_classification = self._classification_agent.classify(language_analysis)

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
                )
            elif domain == "quantum":
                domain_result = self._quantum_agent.compare(
                    user_request=language_analysis.normalized_english,
                )
            else:
                # General query — use quantum comparison as default
                domain_result = self._quantum_agent.compare(
                    user_request=language_analysis.normalized_english,
                    criticality_levels=[task_classification.criticality_level],
                )

        except (OrderNotFoundError, UnauthorizedAccessError) as exc:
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

        # ── STAGE 6: Final Report Generation ──────────────────────────────────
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
    ) -> dict:
        """Route to MedicalAgent."""
        return self._medical_agent.analyze(
            user_query=language_analysis.original_input,
            symptoms=language_analysis.normalized_english,
        )
