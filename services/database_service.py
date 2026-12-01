"""
services/database_service.py — Parameterized SQLite Query Service
==================================================================
Provides typed, secure query methods.

Security:
  - ALL queries use parameterized placeholders (?).
  - No raw string interpolation in SQL.
  - Customer authorization verified before returning order data.
  - PII fields documented so callers can redact before LLM calls.
"""

from __future__ import annotations

import logging
import sqlite3
from typing import Optional

from database.database import get_connection
from services.validation_service import validate_customer_id, validate_order_id

logger = logging.getLogger(__name__)


class OrderNotFoundError(Exception):
    """Raised when an order ID does not exist in the database."""
    pass


class UnauthorizedAccessError(Exception):
    """Raised when a customer attempts to access another's order."""
    pass


def get_order_by_id(
    order_id: str,
    requesting_customer_id: str,
) -> dict:
    """
    Retrieve full order details for a given order ID.

    Parameters
    ----------
    order_id : str
        The validated order ID (e.g. ORD-100001).
    requesting_customer_id : str
        The customer ID of the authenticated session user.

    Returns
    -------
    dict
        Full order record joined with customer, seller, delivery partner,
        complaints, returns, and feedback.

    Raises
    ------
    ValueError
        If order_id or requesting_customer_id fails format validation.
    OrderNotFoundError
        If the order does not exist.
    UnauthorizedAccessError
        If the authenticated customer does not own this order.
    """
    valid_oid, oid_err = validate_order_id(order_id)
    if not valid_oid:
        raise ValueError(oid_err)

    if not requesting_customer_id or not requesting_customer_id.strip():
        raise UnauthorizedAccessError("Customer authorization ID is required.")

    valid_cid, cid_err = validate_customer_id(requesting_customer_id)
    if not valid_cid:
        raise UnauthorizedAccessError(cid_err)

    conn = get_connection()
    try:
        cursor = conn.cursor()

        # 1. Fetch the core order row (parameterized)
        cursor.execute(
            """
            SELECT
                o.order_id, o.customer_id, o.seller_id, o.delivery_partner_id,
                o.product_name, o.product_category, o.product_price,
                o.order_date, o.expected_delivery_date, o.actual_delivery_date,
                o.shipping_status, o.payment_method, o.payment_status,
                c.customer_name, c.customer_email, c.customer_phone,
                s.seller_name, s.seller_email, s.seller_city,
                d.partner_name AS delivery_partner_name, d.tracking_url
            FROM orders o
            JOIN customers c ON o.customer_id = c.customer_id
            JOIN sellers   s ON o.seller_id   = s.seller_id
            JOIN delivery_partners d ON o.delivery_partner_id = d.partner_id
            WHERE o.order_id = ?
            """,
            (order_id.upper(),),
        )
        row = cursor.fetchone()

        if row is None:
            raise OrderNotFoundError(f"Order '{order_id}' not found.")

        order = dict(row)

        # 2. Authorization check — deterministic, not LLM-based
        if order["customer_id"].upper() != requesting_customer_id.strip().upper():
            logger.warning(
                "UNAUTHORIZED ACCESS: customer=%s tried to access order=%s owned by customer=%s",
                requesting_customer_id,
                order_id,
                order["customer_id"],
            )
            raise UnauthorizedAccessError(
                "You are not authorized to view this order. "
                "Please verify your Customer ID."
            )

        # 3. Fetch previous orders count
        cursor.execute(
            "SELECT COUNT(*) FROM orders WHERE customer_id = ? AND order_id != ?",
            (order["customer_id"], order_id.upper()),
        )
        order["previous_orders_count"] = cursor.fetchone()[0]

        # 4. Fetch complaints for this order
        cursor.execute(
            """
            SELECT complaint_id, complaint_type, description, status, created_date, resolved_date
            FROM complaints
            WHERE order_id = ?
            ORDER BY created_date DESC
            """,
            (order_id.upper(),),
        )
        order["complaints"] = [dict(r) for r in cursor.fetchall()]

        # 5. Fetch return history for this order
        cursor.execute(
            """
            SELECT return_id, reason, status, requested_date, processed_date, refund_amount
            FROM returns
            WHERE order_id = ?
            ORDER BY requested_date DESC
            """,
            (order_id.upper(),),
        )
        order["return_history"] = [dict(r) for r in cursor.fetchall()]

        # 6. Fetch feedback
        cursor.execute(
            """
            SELECT feedback_id, rating, comment, created_date
            FROM feedback
            WHERE order_id = ?
            """,
            (order_id.upper(),),
        )
        order["feedback"] = [dict(r) for r in cursor.fetchall()]

        # 7. Fetch previous complaints across all orders by this customer
        cursor.execute(
            "SELECT COUNT(*) FROM complaints WHERE customer_id = ?",
            (order["customer_id"],),
        )
        order["total_customer_complaints"] = cursor.fetchone()[0]

        # 8. Log audit event (without PII in the description)
        _log_audit_event(
            conn,
            "ORDER_ACCESSED",
            requesting_customer_id,
            order_id,
            f"Order accessed by customer {requesting_customer_id}",
        )
        conn.commit()

        return order

    except (OrderNotFoundError, UnauthorizedAccessError):
        raise
    except sqlite3.Error as exc:
        logger.error("Database error retrieving order %s: %s", order_id, exc)
        raise RuntimeError("Database error. Please try again.") from exc
    finally:
        conn.close()


def _log_audit_event(
    conn: sqlite3.Connection,
    event_type: str,
    customer_id: Optional[str],
    order_id: Optional[str],
    description: str,
) -> None:
    """Write an audit log entry. Swallows errors to avoid masking primary errors."""
    try:
        conn.execute(
            """
            INSERT INTO audit_log (event_type, customer_id, order_id, description, timestamp)
            VALUES (?, ?, ?, ?, datetime('now'))
            """,
            (event_type, customer_id, order_id, description),
        )
    except sqlite3.Error as exc:
        logger.warning("Audit log write failed (non-critical): %s", exc)


def get_customer_order_summary(customer_id: str) -> dict:
    """
    Return aggregate order statistics for a customer (no PII).

    Parameters
    ----------
    customer_id : str
        Validated customer ID.

    Returns
    -------
    dict
        Summary statistics.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                COUNT(*) AS total_orders,
                SUM(CASE WHEN shipping_status = 'Delivered' THEN 1 ELSE 0 END) AS delivered,
                SUM(CASE WHEN shipping_status != 'Delivered' THEN 1 ELSE 0 END) AS pending,
                AVG(product_price) AS avg_order_value,
                SUM(product_price) AS total_spend
            FROM orders
            WHERE customer_id = ?
            """,
            (customer_id.upper(),),
        )
        row = cursor.fetchone()
        return dict(row) if row else {}
    finally:
        conn.close()
