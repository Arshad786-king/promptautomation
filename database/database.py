"""
database/database.py — SQLite Database Initialisation
======================================================
Creates the qaira.db schema with all required tables.

Security:
  - All queries use parameterized statements.
  - No raw string interpolation in SQL.
  - Database file path comes from Settings.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from config import get_settings

logger = logging.getLogger(__name__)


def get_connection() -> sqlite3.Connection:
    """Return a SQLite connection with row_factory set to Row."""
    db_path = get_settings().db_path_resolved
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db() -> None:
    """Create all tables if they do not already exist."""
    conn = get_connection()
    try:
        cursor = conn.cursor()

        cursor.executescript("""
        CREATE TABLE IF NOT EXISTS customers (
            customer_id     TEXT PRIMARY KEY,
            customer_name   TEXT NOT NULL,
            customer_email  TEXT NOT NULL,
            customer_phone  TEXT NOT NULL,
            registration_date TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS sellers (
            seller_id    TEXT PRIMARY KEY,
            seller_name  TEXT NOT NULL,
            seller_email TEXT NOT NULL,
            seller_city  TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS delivery_partners (
            partner_id   TEXT PRIMARY KEY,
            partner_name TEXT NOT NULL,
            tracking_url TEXT
        );

        CREATE TABLE IF NOT EXISTS orders (
            order_id              TEXT PRIMARY KEY,
            customer_id           TEXT NOT NULL,
            seller_id             TEXT NOT NULL,
            delivery_partner_id   TEXT NOT NULL,
            product_name          TEXT NOT NULL,
            product_category      TEXT NOT NULL,
            product_price         REAL NOT NULL,
            order_date            TEXT NOT NULL,
            expected_delivery_date TEXT NOT NULL,
            actual_delivery_date  TEXT,
            shipping_status       TEXT NOT NULL,
            payment_method        TEXT NOT NULL,
            payment_status        TEXT NOT NULL,
            FOREIGN KEY (customer_id)         REFERENCES customers(customer_id),
            FOREIGN KEY (seller_id)           REFERENCES sellers(seller_id),
            FOREIGN KEY (delivery_partner_id) REFERENCES delivery_partners(partner_id)
        );

        CREATE TABLE IF NOT EXISTS complaints (
            complaint_id   TEXT PRIMARY KEY,
            order_id       TEXT NOT NULL,
            customer_id    TEXT NOT NULL,
            complaint_type TEXT NOT NULL,
            description    TEXT NOT NULL,
            status         TEXT NOT NULL,
            created_date   TEXT NOT NULL,
            resolved_date  TEXT,
            FOREIGN KEY (order_id)    REFERENCES orders(order_id),
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );

        CREATE TABLE IF NOT EXISTS returns (
            return_id      TEXT PRIMARY KEY,
            order_id       TEXT NOT NULL,
            customer_id    TEXT NOT NULL,
            reason         TEXT NOT NULL,
            status         TEXT NOT NULL,
            requested_date TEXT NOT NULL,
            processed_date TEXT,
            refund_amount  REAL,
            FOREIGN KEY (order_id)    REFERENCES orders(order_id),
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );

        CREATE TABLE IF NOT EXISTS feedback (
            feedback_id   TEXT PRIMARY KEY,
            order_id      TEXT NOT NULL,
            customer_id   TEXT NOT NULL,
            rating        INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
            comment       TEXT,
            created_date  TEXT NOT NULL,
            FOREIGN KEY (order_id)    REFERENCES orders(order_id),
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            log_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type   TEXT NOT NULL,
            customer_id  TEXT,
            order_id     TEXT,
            description  TEXT NOT NULL,
            timestamp    TEXT NOT NULL DEFAULT (datetime('now'))
        );
        """)
        conn.commit()
        logger.info("Database schema initialised at %s", get_settings().db_path_resolved)
    except sqlite3.Error as exc:
        logger.error("Database initialisation failed: %s", exc)
        raise
    finally:
        conn.close()
