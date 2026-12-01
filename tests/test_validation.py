"""
tests/test_validation.py — Validation Service Tests
====================================================
Tests Pydantic input validation, order/customer ID format checks.
"""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from services.validation_service import (
    UserInputRequest,
    validate_order_id,
    validate_customer_id,
    sanitize_free_text,
)


class TestUserInputRequest:
    """Pydantic model validation for user input."""

    def test_valid_input(self):
        req = UserInputRequest(raw_input="Where is my order?")
        assert req.raw_input == "Where is my order?"

    def test_input_stripped(self):
        req = UserInputRequest(raw_input="  hello  ")
        assert req.raw_input == "hello"

    def test_empty_input_rejected(self):
        with pytest.raises(Exception):
            UserInputRequest(raw_input="")

    def test_whitespace_only_rejected(self):
        with pytest.raises(Exception):
            UserInputRequest(raw_input="   ")

    def test_too_long_input_rejected(self):
        with pytest.raises(Exception):
            UserInputRequest(raw_input="x" * 2001)

    def test_max_length_accepted(self):
        req = UserInputRequest(raw_input="x" * 2000)
        assert len(req.raw_input) == 2000

    def test_valid_order_id_in_request(self):
        req = UserInputRequest(raw_input="Check order", order_id="ORD-100001")
        assert req.order_id == "ORD-100001"

    def test_invalid_order_id_in_request_rejected(self):
        with pytest.raises(Exception):
            UserInputRequest(raw_input="Check order", order_id="INVALID-ID")

    def test_valid_customer_id(self):
        req = UserInputRequest(raw_input="Test", customer_id="CUST-1001")
        assert req.customer_id == "CUST-1001"

    def test_invalid_customer_id_rejected(self):
        with pytest.raises(Exception):
            UserInputRequest(raw_input="Test", customer_id="CUSTOMER123")


class TestFreeTextSanitization:
    """Free text sanitization for safety."""

    def test_null_bytes_removed(self):
        text = "hello\x00world"
        result = sanitize_free_text(text)
        assert "\x00" not in result

    def test_long_text_truncated(self):
        text = "x" * 3000
        result = sanitize_free_text(text)
        assert len(result) <= 2000

    def test_normal_text_preserved(self):
        text = "My order hasn't arrived yet. Order ID: ORD-100001"
        result = sanitize_free_text(text)
        assert "ORD-100001" in result
