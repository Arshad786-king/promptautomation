"""
tests/test_ecommerce.py — E-Commerce Module Tests
==================================================
Tests order retrieval, authorization, return eligibility,
and approval recommendation logic.
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from services.validation_service import validate_order_id
from agents.ecommerce_agent import EcommerceAgent


class TestReturnEligibility:
    """Test deterministic return eligibility logic."""

    def test_not_delivered_not_eligible(self):
        order = {"actual_delivery_date": None, "payment_status": "Paid", "complaints": []}
        eligible, reason = EcommerceAgent._check_return_eligibility(order)
        assert not eligible
        assert "not been delivered" in reason.lower()

    def test_pending_payment_not_eligible(self):
        order = {
            "actual_delivery_date": "2026-11-28",
            "payment_status": "Pending",
            "complaints": [],
        }
        eligible, reason = EcommerceAgent._check_return_eligibility(order)
        assert not eligible
        assert "pending" in reason.lower()

    def test_within_7_days_eligible(self):
        from datetime import date, timedelta
        recent = (date.today() - timedelta(days=3)).strftime("%Y-%m-%d")
        order = {
            "actual_delivery_date": recent,
            "payment_status": "Paid",
            "complaints": [],
        }
        eligible, reason = EcommerceAgent._check_return_eligibility(order)
        assert eligible

    def test_beyond_7_days_not_eligible(self):
        order = {
            "actual_delivery_date": "2026-01-01",  # well past 7 days
            "payment_status": "Paid",
            "complaints": [],
        }
        eligible, reason = EcommerceAgent._check_return_eligibility(order)
        assert not eligible


class TestApprovalRecommendation:
    """Test deterministic human approval recommendation."""

    def test_refund_requires_human_approval(self):
        result = EcommerceAgent._determine_approval("I want a refund", {"payment_status": "Paid"})
        assert result == "Human Approval Mandatory"

    def test_return_requires_human_approval(self):
        result = EcommerceAgent._determine_approval("Can I return this product?", {"payment_status": "Paid"})
        assert result == "Human Approval Mandatory"

    def test_complaint_requires_review(self):
        result = EcommerceAgent._determine_approval("I have a complaint about my order", {"payment_status": "Paid"})
        assert result == "Human Review Required"

    def test_order_status_fully_automated(self):
        result = EcommerceAgent._determine_approval("Where is my order?", {"payment_status": "Paid"})
        assert result == "Fully Automated"

    def test_cod_pending_requires_review(self):
        result = EcommerceAgent._determine_approval("Order status", {"payment_status": "Pending"})
        assert result == "Human Review Required"


class TestOrderIDValidation:
    """Order ID format validation."""

    def test_valid_order_ids(self):
        valid_ids = ["ORD-100001", "ORD-999999", "ord-100001"]
        for oid in valid_ids:
            valid, _ = validate_order_id(oid)
            assert valid, f"Should accept: {oid}"

    def test_invalid_order_ids(self):
        invalid_ids = [
            "100001",         # missing prefix
            "ORD-10001",      # only 5 digits
            "ORD-1000001",    # 7 digits
            "ORDER-100001",   # wrong prefix
            "",               # empty
            "ORD-",           # no digits
        ]
        for oid in invalid_ids:
            valid, _ = validate_order_id(oid)
            assert not valid, f"Should reject: {oid}"
