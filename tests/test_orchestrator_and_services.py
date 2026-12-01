"""
tests/test_orchestrator_and_services.py — Orchestrator, DB Auth, Gemini & Report Tests
====================================================================================
Tests end-to-end orchestrator routing with mocked Gemini calls (no API cost),
deterministic pre-LLM emergency short-circuiting, duration/severity propagation,
quantum level forwarding, real SQLite authorization & parameterization,
GeminiService error/retry behavior, and ReportAgent synthesis/fallback.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.language_agent import LanguageAgent
from agents.orchestrator import Orchestrator
from agents.report_agent import ReportAgent
from schemas.task_schema import LanguageAnalysis, TaskClassification
from services.database_service import (
    OrderNotFoundError,
    UnauthorizedAccessError,
    get_order_by_id,
)
from services.gemini_service import GeminiService, GeminiServiceError


def _make_orch_with_mock_gemini() -> tuple[Orchestrator, MagicMock]:
    mock_gemini = MagicMock(spec=GeminiService)
    with patch("agents.orchestrator.GeminiService", return_value=mock_gemini):
        orch = Orchestrator()
    return orch, mock_gemini


class TestOrchestratorMedicalEmergencyOrder:
    """Emergency check MUST run BEFORE any Gemini call and avoid LLM waiting."""

    @pytest.mark.parametrize(
        "emergency_text",
        [
            "I have severe chest pain",
            "difficulty breathing since an hour",
            "patient lost consciousness",
            "slurred speech and face drooping like stroke",
            "Naaku chest noppi undi gundelu noppi",
            "Sine mein dard aur saans nahi aa raha",
            "cant breath right now",
        ],
    )
    def test_emergency_short_circuits_before_any_llm_call(self, emergency_text):
        orch, mock_gemini = _make_orch_with_mock_gemini()
        res = orch.process(raw_input=emergency_text)

        assert res.success is True
        assert res.is_emergency is True
        assert res.domain == "medical"
        assert "emergency" in res.emergency_message.lower()
        assert res.domain_result["final_decision"] == "Immediate Hospital Visit Recommended"
        assert res.task_classification.human_approval_recommendation == "Human Approval Mandatory"
        # Crucial check: ZERO Gemini LLM calls should occur!
        mock_gemini.structured_call.assert_not_called()
        mock_gemini.text_call.assert_not_called()

    def test_post_normalization_emergency_still_triggers_without_medical_llm(self):
        """If non-English script normalizes to chest pain, block medical/report LLMs."""
        orch, mock_gemini = _make_orch_with_mock_gemini()
        mock_gemini.structured_call.return_value = LanguageAnalysis(
            original_input="నాకు ఛాతీ నొప్పిగా ఉంది",
            detected_language="Telugu",
            is_mixed_language=False,
            has_spelling_errors=False,
            has_grammar_errors=False,
            corrected_text="నాకు ఛాతీ నొప్పిగా ఉంది",
            normalized_english="I have severe chest pain",
            detected_intent="Report chest pain",
            is_ambiguous=False,
        )
        res = orch.process(raw_input="నాకు ఛాతీ నొప్పిగా ఉంది", task_type="medical")
        assert res.is_emergency is True
        assert res.domain == "medical"
        assert mock_gemini.structured_call.call_count == 1  # LanguageAgent only
        mock_gemini.text_call.assert_not_called()  # MedicalAgent & ReportAgent skipped!


class TestOrchestratorMedicalDataFlow:
    """Duration and severity must flow from Orchestrator to MedicalAgent."""

    def test_duration_and_severity_reach_medical_agent(self):
        orch, mock_gemini = _make_orch_with_mock_gemini()
        mock_gemini.structured_call.side_effect = [
            LanguageAnalysis(
                original_input="I have a rash on my arm",
                detected_language="English",
                is_mixed_language=False,
                has_spelling_errors=False,
                has_grammar_errors=False,
                corrected_text="I have a rash on my arm",
                normalized_english="I have a rash on my arm",
                detected_intent="Seek health information about a rash",
                is_ambiguous=False,
            ),
            TaskClassification(
                task_category="Medical Information",
                user_intent="Ask about rash",
                criticality_level="High",
                automation_feasibility="Partially",
                automation_percentage=30,
                ai_confidence=40,
                overall_risk_score=70,
                automation_readiness_score=25,
                potential_consequences=["Misinterpretation"],
                required_data=["Clinical exam"],
                missing_information=[],
                security_concerns=["Medical privacy"],
                human_oversight_required=True,
                human_approval_recommendation="Human Approval Mandatory",
                domain="medical",
            ),
        ]
        mock_gemini.text_call.side_effect = [
            "Educational overview: rashes can have many causes. Consult a doctor.",
            "# 20-Section Report\nComplete educational report.",
        ]

        res = orch.process(
            raw_input="I have a rash on my arm",
            task_type="medical",
            duration="More than 2 weeks",
            severity="Very Severe",
        )
        assert res.success is True
        assert res.domain == "medical"
        assert res.domain_result["duration"] == "More than 2 weeks"
        assert res.domain_result["severity"] == "Very Severe"
        assert res.domain_result["final_decision"] == "Immediate Hospital Visit Recommended"


class TestOrchestratorQuantumDataFlow:
    """Selected criticality levels must flow from Orchestrator to QuantumAgent."""

    def test_empty_criticality_levels_returns_validation_error_without_llm(self):
        orch, mock_gemini = _make_orch_with_mock_gemini()
        res = orch.process(
            raw_input="Compare AI and quantum",
            task_type="quantum",
            criticality_levels=[],
        )
        assert res.success is False
        assert "select at least one" in res.error_message.lower()
        mock_gemini.structured_call.assert_not_called()
        mock_gemini.text_call.assert_not_called()

    def test_selected_criticality_levels_propagate(self):
        orch, mock_gemini = _make_orch_with_mock_gemini()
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
                potential_consequences=["Outdated benchmarks"],
                required_data=[],
                missing_information=[],
                security_concerns=[],
                human_oversight_required=False,
                human_approval_recommendation="Fully Automated",
                domain="quantum",
            ),
        ]
        mock_gemini.text_call.side_effect = ["Medium-only comparison.", "20-Section Report."]

        res = orch.process(
            raw_input="Compare AI and quantum",
            task_type="quantum",
            criticality_levels=["Medium"],
        )
        assert res.success is True
        assert res.domain_result["criticality_levels_analyzed"] == ["Medium"]
        assert list(res.domain_result["ai_suitability_scores"].keys()) == ["Medium"]


class TestLanguageServiceErrorHandling:
    """Gemini outages must NEVER be misreported as user ambiguity."""

    def test_language_agent_service_error_not_ambiguous(self):
        mock_gemini = MagicMock(spec=GeminiService)
        mock_gemini.structured_call.side_effect = GeminiServiceError("503 model overloaded")
        agent = LanguageAgent(mock_gemini)
        res = agent.analyze("naa order were can i know")
        assert res.is_ambiguous is False
        assert res.clarification_question is None
        assert res.service_error is True
        assert "503" in (res.error_message or "")

    def test_orchestrator_returns_service_error_instead_of_rephrase_prompt(self):
        orch, mock_gemini = _make_orch_with_mock_gemini()
        mock_gemini.structured_call.side_effect = GeminiServiceError("Service unavailable")
        res = orch.process(raw_input="naa order were can i know")
        assert res.requires_clarification is False
        assert res.success is False
        assert "unavailable" in res.error_message.lower()


class TestDatabaseAuthorizationAndSQL:
    """Real SQLite database tests verifying auth checks and parameterized SQL."""

    @pytest.fixture
    def temp_db(self, tmp_path):
        db_file = tmp_path / "test_qaira.db"
        conn = sqlite3.connect(str(db_file))
        conn.row_factory = sqlite3.Row
        conn.executescript("""
        CREATE TABLE customers (customer_id TEXT PRIMARY KEY, customer_name TEXT, customer_email TEXT, customer_phone TEXT, registration_date TEXT);
        CREATE TABLE sellers (seller_id TEXT PRIMARY KEY, seller_name TEXT, seller_email TEXT, seller_city TEXT);
        CREATE TABLE delivery_partners (partner_id TEXT PRIMARY KEY, partner_name TEXT, tracking_url TEXT);
        CREATE TABLE orders (order_id TEXT PRIMARY KEY, customer_id TEXT, seller_id TEXT, delivery_partner_id TEXT, product_name TEXT, product_category TEXT, product_price REAL, order_date TEXT, expected_delivery_date TEXT, actual_delivery_date TEXT, shipping_status TEXT, payment_method TEXT, payment_status TEXT);
        CREATE TABLE complaints (complaint_id TEXT PRIMARY KEY, order_id TEXT, customer_id TEXT, complaint_type TEXT, description TEXT, status TEXT, created_date TEXT, resolved_date TEXT);
        CREATE TABLE returns (return_id TEXT PRIMARY KEY, order_id TEXT, customer_id TEXT, reason TEXT, status TEXT, requested_date TEXT, processed_date TEXT, refund_amount REAL);
        CREATE TABLE feedback (feedback_id TEXT PRIMARY KEY, order_id TEXT, customer_id TEXT, rating INTEGER, comment TEXT, created_date TEXT);
        CREATE TABLE audit_log (log_id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT, customer_id TEXT, order_id TEXT, description TEXT, timestamp TEXT);
        INSERT INTO customers VALUES ('CUST-1001', 'Arjun', 'arjun@example.com', '9999999999', '2025-01-01');
        INSERT INTO customers VALUES ('CUST-1002', 'Priya', 'priya@example.com', '8888888888', '2025-01-01');
        INSERT INTO sellers VALUES ('SELL-01', 'TechShop', 'seller@example.com', 'Hyderabad');
        INSERT INTO delivery_partners VALUES ('DP-01', 'BlueDart', 'https://example.com');
        INSERT INTO orders VALUES ('ORD-100001', 'CUST-1001', 'SELL-01', 'DP-01', 'Phone', 'Electronics', 50000.0, '2026-11-01', '2026-11-05', '2026-11-04', 'Delivered', 'Card', 'Paid');
        """)
        conn.commit()
        conn.close()
        return db_file

    def _connect_temp(self, db_file: Path):
        conn = sqlite3.connect(str(db_file))
        conn.row_factory = sqlite3.Row
        return conn

    def test_authorized_customer_retrieves_order_and_logs_audit(self, temp_db):
        with patch("services.database_service.get_connection", side_effect=lambda: self._connect_temp(temp_db)):
            order = get_order_by_id("ORD-100001", "CUST-1001")
        assert order["product_name"] == "Phone"

        conn = self._connect_temp(temp_db)
        logs = conn.execute("SELECT * FROM audit_log").fetchall()
        conn.close()
        assert len(logs) == 1
        assert logs[0]["event_type"] == "ORDER_ACCESSED"

    def test_unauthorized_customer_blocked(self, temp_db):
        with patch("services.database_service.get_connection", side_effect=lambda: self._connect_temp(temp_db)):
            with pytest.raises(UnauthorizedAccessError):
                get_order_by_id("ORD-100001", "CUST-1002")

    def test_missing_order_raises_not_found(self, temp_db):
        with patch("services.database_service.get_connection", side_effect=lambda: self._connect_temp(temp_db)):
            with pytest.raises(OrderNotFoundError):
                get_order_by_id("ORD-999999", "CUST-1001")

    def test_sql_injection_order_id_rejected(self, temp_db):
        with patch("services.database_service.get_connection", side_effect=lambda: self._connect_temp(temp_db)):
            with pytest.raises(ValueError):
                get_order_by_id("ORD-100001' OR '1'='1", "CUST-1001")


class TestGeminiServiceAndReportAgent:
    """Verify GeminiService error classification and ReportAgent fallback."""

    def test_structured_call_none_raises_gemini_service_error(self):
        with patch("services.gemini_service._build_llm") as mock_build, \
             patch("services.gemini_service.get_settings"):
            svc = GeminiService()
            with patch.object(svc, "_invoke_structured", side_effect=ValueError("Empty structured response")):
                with pytest.raises(GeminiServiceError):
                    svc.structured_call(LanguageAnalysis, "sys", "usr")

    def test_rate_limit_message_user_friendly(self):
        from services.gemini_service import _classify_gemini_error, _is_retryable_exception
        err = Exception("429 RESOURCE_EXHAUSTED quota exceeded")
        assert _is_retryable_exception(err) is True
        assert "rate limit" in _classify_gemini_error(err).lower()

        not_found = Exception("404 NOT_FOUND model missing")
        assert _is_retryable_exception(not_found) is False
        assert "unavailable" in _classify_gemini_error(not_found).lower()

    def test_report_agent_fallback_when_gemini_fails(self):
        mock_gemini = MagicMock(spec=GeminiService)
        mock_gemini.text_call.side_effect = GeminiServiceError("Timeout")
        agent = ReportAgent(mock_gemini)
        la = LanguageAnalysis(
            original_input="Check order",
            detected_language="English",
            is_mixed_language=False,
            has_spelling_errors=False,
            has_grammar_errors=False,
            corrected_text="Check order",
            normalized_english="Check order",
            detected_intent="Check order",
            is_ambiguous=False,
        )
        tc = TaskClassification(
            task_category="Order Inquiry",
            user_intent="Check order",
            criticality_level="Medium",
            automation_feasibility="Yes",
            automation_percentage=70,
            ai_confidence=80,
            overall_risk_score=30,
            automation_readiness_score=75,
            potential_consequences=[],
            required_data=[],
            missing_information=[],
            security_concerns=[],
            human_oversight_required=False,
            human_approval_recommendation="Fully Automated",
            domain="ecommerce",
        )
        report = agent.generate(la, tc, {"ai_analysis": "ok"})
        assert "Q-AIRA Analysis Report" in report
        assert "Order Inquiry" in report

    def test_conversation_call_preserves_ai_messages(self):
        from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
        with patch("services.gemini_service._build_llm") as mock_build, \
             patch("services.gemini_service.get_settings"):
            mock_llm = MagicMock()
            mock_llm.invoke.return_value = MagicMock(content="Follow-up reply")
            mock_build.return_value = mock_llm
            svc = GeminiService()
            reply = svc.conversation_call(
                "System",
                [{"role": "human", "content": "Hi"}, {"role": "ai", "content": "Hello!"}],
                "Next question",
            )
            assert reply == "Follow-up reply"
            sent_messages = mock_llm.invoke.call_args[0][0]
            assert isinstance(sent_messages[0], SystemMessage)
            assert isinstance(sent_messages[1], HumanMessage)
            assert isinstance(sent_messages[2], AIMessage)
            assert isinstance(sent_messages[3], HumanMessage)
