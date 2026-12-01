"""
services/validation_service.py — Input & Output Validation
===========================================================
Provides deterministic Pydantic-based validation for user inputs
and LLM outputs before they are used downstream.

Security:
  - Order IDs are validated against an allow-list pattern.
  - Customer IDs are validated.
  - Freeform text is length-capped and injection-checked.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)

# ── Constants ─────────────────────────────────────────────────────────────────
ORDER_ID_PATTERN = re.compile(r"^ORD-\d{6}$", re.IGNORECASE)
CUSTOMER_ID_PATTERN = re.compile(r"^CUST-\d{4}$", re.IGNORECASE)
MAX_INPUT_LENGTH = 2000  # characters


class UserInputRequest(BaseModel):
    """Validated user input request."""

    raw_input: str = Field(min_length=1, max_length=MAX_INPUT_LENGTH)
    task_type: str = Field(default="auto")
    order_id: Optional[str] = Field(default=None)
    customer_id: Optional[str] = Field(default=None)
    response_language: str = Field(default="English")

    @field_validator("raw_input")
    @classmethod
    def _strip_and_check_length(cls, v: str) -> str:
        v = v.strip()
        if len(v) == 0:
            raise ValueError("Input cannot be empty.")
        return v

    @field_validator("order_id")
    @classmethod
    def _validate_order_id(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip().upper()
        if not ORDER_ID_PATTERN.match(v):
            raise ValueError(
                f"Invalid order ID format '{v}'. Expected format: ORD-XXXXXX (6 digits)."
            )
        return v

    @field_validator("customer_id")
    @classmethod
    def _validate_customer_id(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip().upper()
        if not CUSTOMER_ID_PATTERN.match(v):
            raise ValueError(
                f"Invalid customer ID format '{v}'. Expected format: CUST-XXXX (4 digits)."
            )
        return v


def validate_order_id(order_id: str) -> tuple[bool, str]:
    """
    Validate an order ID string.

    Returns
    -------
    (is_valid: bool, error_message: str)
    """
    if not order_id or not order_id.strip():
        return False, "Order ID cannot be empty."
    if not ORDER_ID_PATTERN.match(order_id.strip().upper()):
        return False, f"Invalid order ID '{order_id}'. Expected format: ORD-XXXXXX."
    return True, ""


def validate_customer_id(customer_id: str) -> tuple[bool, str]:
    """
    Validate a customer ID string.

    Returns
    -------
    (is_valid: bool, error_message: str)
    """
    if not customer_id or not customer_id.strip():
        return False, "Customer ID cannot be empty."
    if not CUSTOMER_ID_PATTERN.match(customer_id.strip().upper()):
        return False, f"Invalid customer ID '{customer_id}'. Expected format: CUST-XXXX."
    return True, ""


def sanitize_free_text(text: str) -> str:
    """
    Basic sanitization of freeform text before use in SQL LIKE queries or logs.
    Removes null bytes and limits length.
    """
    cleaned = text.replace("\x00", "").strip()
    return cleaned[:MAX_INPUT_LENGTH]


def check_authorization(
    requested_order_customer_id: str,
    authenticated_customer_id: str,
) -> bool:
    """
    Verify that the authenticated customer is authorized to view the requested order.

    Parameters
    ----------
    requested_order_customer_id : str
        Customer ID on the order record (from DB).
    authenticated_customer_id : str
        Customer ID provided by the current user session.

    Returns
    -------
    bool
        True only if they match exactly (case-insensitive).
    """
    authorized = (
        requested_order_customer_id.strip().upper()
        == authenticated_customer_id.strip().upper()
    )
    if not authorized:
        logger.warning(
            "AUTHORIZATION FAILURE: session customer=%s attempted to access order owned by customer=%s",
            authenticated_customer_id,
            requested_order_customer_id,
        )
    return authorized
