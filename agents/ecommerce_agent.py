"""
agents/ecommerce_agent.py — E-Commerce Intelligence Agent
==========================================================
Phase 5: Retrieves order from SQLite (with auth), redacts PII,
calls Gemini for analysis, builds risk report.
"""

from __future__ import annotations

import json
import logging
from typing import Optional

from prompts.ecommerce_prompt import ECOMMERCE_SYSTEM_PROMPT, ECOMMERCE_USER_TEMPLATE
from services.database_service import (
    OrderNotFoundError,
    UnauthorizedAccessError,
    get_order_by_id,
)
from services.gemini_service import GeminiService, GeminiServiceError
from services.risk_engine import build_risk_report, default_ecommerce_risks
from services.safety_service import redact_pii_for_llm

logger = logging.getLogger(__name__)


class EcommerceAgent:
    """
    E-Commerce Intelligence Agent.

    Workflow:
      1. Retrieve order from DB (parameterized SQL)
      2. Verify customer authorization
      3. Redact PII before Gemini call
      4. Call Gemini for analysis
      5. Build deterministic risk report
      6. Return combined result dict
    """

    def __init__(self, gemini_service: GeminiService) -> None:
        self._gemini = gemini_service

    def analyze(
        self,
        order_id: str,
        customer_id: str,
        user_request: str,
    ) -> dict:
        """
        Analyze an e-commerce order and generate a full report.

        Parameters
        ----------
        order_id : str
            Validated order ID (ORD-XXXXXX).
        customer_id : str
            Authenticated session customer ID.
        user_request : str
            The user's original request (normalized English).

        Returns
        -------
        dict
            Combined database facts + AI analysis + risk report.

        Raises
        ------
        OrderNotFoundError
            If the order does not exist.
        UnauthorizedAccessError
            If the customer is not authorized.
        """
        # 1. Retrieve from DB (auth check is inside get_order_by_id)
        order_data = get_order_by_id(order_id, customer_id)
        logger.info("Order %s retrieved for customer %s", order_id, customer_id)

        # 2. Redact PII before passing to LLM
        redacted_data = redact_pii_for_llm(order_data)

        # 3. Serialize for prompt (safe JSON)
        order_json = json.dumps(redacted_data, indent=2, default=str)

        # 4. Build Gemini prompt
        user_message = ECOMMERCE_USER_TEMPLATE.format(
            order_data=order_json,
            user_request=user_request,
            customer_id=customer_id,
        )

        # 5. Get AI analysis (plain text — rich analysis)
        try:
            ai_analysis = self._gemini.text_call(ECOMMERCE_SYSTEM_PROMPT, user_message)
        except GeminiServiceError as exc:
            logger.error("Ecommerce Gemini analysis failed: %s", exc)
            ai_analysis = (
                "AI analysis unavailable due to service error. "
                "Please review the database facts below manually."
            )

        # 6. Build deterministic risk report
        risks = default_ecommerce_risks()
        risk_report = build_risk_report(risks)

        # 7. Determine return eligibility (deterministic rule)
        return_eligible, return_reason = self._check_return_eligibility(order_data)

        # 8. Determine automation recommendation (deterministic)
        approval_rec = self._determine_approval(user_request, order_data)
        automation_pct = (
            40 if approval_rec == "Human Approval Mandatory"
            else 55 if approval_rec == "Human Review Required"
            else 85
        )

        return {
            "domain": "ecommerce",
            "order_id": order_id,
            "customer_id": customer_id,
            # DB facts (safe to show authorized customer)
            "db_facts": {
                "product_name": order_data["product_name"],
                "product_category": order_data["product_category"],
                "product_price": order_data["product_price"],
                "order_date": order_data["order_date"],
                "expected_delivery_date": order_data["expected_delivery_date"],
                "actual_delivery_date": order_data.get("actual_delivery_date"),
                "shipping_status": order_data["shipping_status"],
                "payment_status": order_data["payment_status"],
                "seller_name": order_data["seller_name"],
                "delivery_partner": order_data["delivery_partner_name"],
                "complaints": order_data["complaints"],
                "return_history": order_data["return_history"],
                "feedback": order_data["feedback"],
                "previous_orders_count": order_data["previous_orders_count"],
                "total_customer_complaints": order_data["total_customer_complaints"],
            },
            "return_eligible": return_eligible,
            "return_eligibility_reason": return_reason,
            "ai_analysis": ai_analysis,
            "risk_report": risk_report,
            "human_approval_recommendation": approval_rec,
            "automation_percentage": automation_pct,
        }

    @staticmethod
    def _check_return_eligibility(order_data: dict) -> tuple[bool, str]:
        """
        Deterministic return eligibility check.

        Returns (eligible: bool, reason: str)
        """
        from datetime import datetime, date

        actual_delivery = order_data.get("actual_delivery_date")
        payment_status = order_data.get("payment_status", "")
        complaints = order_data.get("complaints", [])

        if not actual_delivery:
            return False, "Order has not been delivered yet."

        if payment_status == "Pending":
            return False, "Payment is pending. Return cannot be initiated."

        try:
            delivery_date = datetime.strptime(str(actual_delivery), "%Y-%m-%d").date()
            today = date.today()
            days_since = (today - delivery_date).days
        except ValueError:
            return False, "Could not parse delivery date. Manual review required."

        has_defect_complaint = any(
            c.get("complaint_type", "").lower() in ("defective item", "wrong product")
            for c in complaints
        )

        if days_since <= 7:
            if has_defect_complaint:
                return True, f"Eligible: defect reported within {days_since} day(s) of delivery."
            return True, f"Eligible: within 7-day return window ({days_since} day(s) since delivery)."
        elif days_since <= 30:
            return False, f"Return window (7 days) expired. {days_since} day(s) since delivery. Escalate for seller review."
        else:
            return False, f"Return not eligible. {days_since} day(s) since delivery exceeds policy limit."

    @staticmethod
    def _determine_approval(user_request: str, order_data: dict) -> str:
        """
        Deterministic human approval recommendation based on request type.
        """
        lower = user_request.lower()
        payment_status = order_data.get("payment_status", "")

        if any(kw in lower for kw in ("refund", "return", "cancel")):
            return "Human Approval Mandatory"
        if any(kw in lower for kw in ("complaint", "escalat", "legal", "fraud")):
            return "Human Review Required"
        if payment_status == "Pending":
            return "Human Review Required"
        return "Fully Automated"
