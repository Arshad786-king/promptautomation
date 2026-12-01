"""
database/seed_data.py — Realistic Sample Data for Q-AIRA
=========================================================
Seeds the SQLite database with 20+ orders covering diverse
statuses, complaint types, return scenarios, and feedback ratings.

Data is fictional. No real personal information is used.
"""

from __future__ import annotations

import logging
import sqlite3

from database.database import get_connection, init_db

logger = logging.getLogger(__name__)

CUSTOMERS = [
    ("CUST-1001", "Arjun Reddy",    "arjun.reddy@example.com",   "+91-9876543210", "2023-01-15"),
    ("CUST-1002", "Priya Sharma",   "priya.sharma@example.com",  "+91-9123456789", "2023-03-22"),
    ("CUST-1003", "Mohammed Ali",   "mohammed.ali@example.com",  "+91-8765432109", "2023-06-10"),
    ("CUST-1004", "Anjali Nair",    "anjali.nair@example.com",   "+91-9988776655", "2022-11-30"),
    ("CUST-1005", "Ravi Kumar",     "ravi.kumar@example.com",    "+91-9012345678", "2024-02-14"),
    ("CUST-1006", "Sunita Patel",   "sunita.patel@example.com",  "+91-8901234567", "2023-09-05"),
    ("CUST-1007", "Vikram Singh",   "vikram.singh@example.com",  "+91-7890123456", "2024-05-18"),
    ("CUST-1008", "Deepa Thomas",   "deepa.thomas@example.com",  "+91-6789012345", "2022-07-23"),
    ("CUST-1009", "Suresh Babu",    "suresh.babu@example.com",   "+91-9871234560", "2023-12-01"),
    ("CUST-1010", "Kavya Menon",    "kavya.menon@example.com",   "+91-9761234509", "2024-08-20"),
]

SELLERS = [
    ("SELL-01", "TechBazaar India", "support@techbazaar.in", "Hyderabad"),
    ("SELL-02", "FashionHub",       "help@fashionhub.in",    "Mumbai"),
    ("SELL-03", "HomeEssentials",   "care@homeess.in",       "Bangalore"),
    ("SELL-04", "SportZone",        "orders@sportzone.in",   "Delhi"),
    ("SELL-05", "BookWorld",        "info@bookworld.in",     "Chennai"),
]

DELIVERY_PARTNERS = [
    ("DP-01", "BlueDart",  "https://bluedart.com/tracking"),
    ("DP-02", "Delhivery", "https://delhivery.com/tracking"),
    ("DP-03", "DTDC",      "https://dtdc.in/tracking"),
    ("DP-04", "Ekart",     "https://ekart.in/tracking"),
    ("DP-05", "Amazon Logistics", "https://amazon.in/tracking"),
]

ORDERS = [
    # (order_id, customer_id, seller_id, delivery_partner_id, product_name, category, price,
    #  order_date, expected_delivery, actual_delivery, shipping_status, payment_method, payment_status)
    ("ORD-100001","CUST-1001","SELL-01","DP-01","Samsung Galaxy S24","Electronics",  79999.00,"2026-11-01","2026-11-06","2026-11-05","Delivered","Credit Card","Paid"),
    ("ORD-100002","CUST-1002","SELL-02","DP-02","Men's Running Shoes","Footwear",    3499.00, "2026-11-05","2026-11-10",None,         "In Transit","UPI",         "Paid"),
    ("ORD-100003","CUST-1003","SELL-03","DP-03","Air Fryer 5L",       "Appliances",  5999.00, "2026-10-20","2026-10-25","2026-10-28","Delivered","Debit Card", "Paid"),
    ("ORD-100004","CUST-1004","SELL-04","DP-04","Cricket Bat MSD",    "Sports",      2199.00, "2026-11-10","2026-11-15",None,         "Processing","COD",        "Pending"),
    ("ORD-100005","CUST-1005","SELL-05","DP-05","Python Programming","Books",        599.00,  "2026-11-12","2026-11-14","2026-11-14","Delivered","UPI",         "Paid"),
    ("ORD-100006","CUST-1006","SELL-01","DP-01","OnePlus 12 Pro",     "Electronics", 64999.00,"2026-10-15","2026-10-20","2026-10-21","Delivered","EMI",         "Paid"),
    ("ORD-100007","CUST-1007","SELL-02","DP-02","Women's Saree Silk", "Clothing",    4500.00, "2026-11-08","2026-11-13",None,         "Shipped",   "Credit Card","Paid"),
    ("ORD-100008","CUST-1008","SELL-03","DP-03","Pressure Cooker 5L", "Appliances",  1899.00, "2026-11-02","2026-11-07","2026-11-09","Delivered","Debit Card", "Paid"),
    ("ORD-100009","CUST-1009","SELL-04","DP-04","Yoga Mat Premium",   "Sports",      999.00,  "2026-11-15","2026-11-18",None,         "Shipped",   "UPI",        "Paid"),
    ("ORD-100010","CUST-1010","SELL-05","DP-05","Machine Learning Textbook","Books", 1250.00, "2026-11-16","2026-11-19","2026-11-19","Delivered","Net Banking","Paid"),
    ("ORD-100011","CUST-1001","SELL-02","DP-05","Formal Shirt Blue",  "Clothing",    1299.00, "2026-10-28","2026-11-02","2026-11-04","Delivered","UPI",         "Paid"),
    ("ORD-100012","CUST-1002","SELL-01","DP-01","Bluetooth Speaker",  "Electronics", 2999.00, "2026-11-18","2026-11-23",None,         "Processing","COD",        "Pending"),
    ("ORD-100013","CUST-1003","SELL-03","DP-02","Kitchen Mixer 750W", "Appliances",  3499.00, "2026-10-10","2026-10-15","2026-10-13","Delivered","Credit Card","Paid"),
    ("ORD-100014","CUST-1004","SELL-04","DP-04","Football Pro",       "Sports",      1799.00, "2026-11-20","2026-11-25",None,         "Processing","UPI",        "Paid"),
    ("ORD-100015","CUST-1005","SELL-01","DP-01","Laptop Bag 15.6\"",  "Accessories", 899.00,  "2026-11-05","2026-11-08","2026-11-07","Delivered","Debit Card", "Paid"),
    ("ORD-100016","CUST-1006","SELL-05","DP-03","English Grammar Book","Books",      350.00,  "2026-11-22","2026-11-25",None,         "Shipped",   "UPI",        "Paid"),
    ("ORD-100017","CUST-1007","SELL-03","DP-02","Microwave Oven 20L", "Appliances",  7999.00, "2026-11-11","2026-11-16",None,         "In Transit","EMI",        "Paid"),
    ("ORD-100018","CUST-1008","SELL-02","DP-04","Casual Sneakers",    "Footwear",    2199.00, "2026-10-25","2026-10-30","2026-11-01","Delivered","Credit Card","Paid"),
    ("ORD-100019","CUST-1009","SELL-04","DP-05","Gym Dumbbell Set",   "Sports",      3200.00, "2026-11-13","2026-11-17","2026-11-16","Delivered","UPI",        "Paid"),
    ("ORD-100020","CUST-1010","SELL-01","DP-01","Wireless Earbuds",   "Electronics", 4499.00, "2026-11-25","2026-11-29",None,         "Processing","COD",       "Pending"),
]

COMPLAINTS = [
    ("COMP-001","ORD-100003","CUST-1003","Late Delivery","Order arrived 3 days after expected date.","Resolved","2026-10-29","2026-11-01"),
    ("COMP-002","ORD-100008","CUST-1008","Wrong Product", "Received 3L cooker instead of 5L.","Open",    "2026-11-10",None),
    ("COMP-003","ORD-100006","CUST-1006","Defective Item","Screen has a dead pixel.","Resolved","2026-10-22","2026-10-25"),
    ("COMP-004","ORD-100011","CUST-1001","Damaged Package","Shirt arrived with a tear.","Open",   "2026-11-05",None),
    ("COMP-005","ORD-100018","CUST-1008","Late Delivery",  "Shoes arrived 2 days late.","Resolved","2026-11-02","2026-11-04"),
]

RETURNS = [
    ("RET-001","ORD-100003","CUST-1003","Received different model","Approved","2026-10-29","2026-11-02",5999.00),
    ("RET-002","ORD-100006","CUST-1006","Defective screen",        "Approved","2026-10-22","2026-10-26",64999.00),
    ("RET-003","ORD-100011","CUST-1001","Damaged on delivery",     "Pending", "2026-11-05",None,         None),
]

FEEDBACK = [
    ("FB-001","ORD-100001","CUST-1001",5,"Excellent product, fast delivery!","2026-11-06"),
    ("FB-002","ORD-100003","CUST-1003",2,"Late delivery and wrong product sent.","2026-10-29"),
    ("FB-003","ORD-100005","CUST-1005",5,"Good book, delivered on time.","2026-11-14"),
    ("FB-004","ORD-100006","CUST-1006",3,"Good phone but had a screen defect.","2026-10-22"),
    ("FB-005","ORD-100008","CUST-1008",1,"Completely wrong product. Very disappointing.","2026-11-10"),
    ("FB-006","ORD-100010","CUST-1010",4,"Good book, slightly expensive.","2026-11-20"),
    ("FB-007","ORD-100013","CUST-1003",5,"Mixer works great, early delivery!","2026-10-14"),
    ("FB-008","ORD-100015","CUST-1005",5,"Perfect bag for my laptop.","2026-11-08"),
    ("FB-009","ORD-100018","CUST-1008",3,"Decent shoes but arrived late.","2026-11-02"),
    ("FB-010","ORD-100019","CUST-1009",5,"Great quality dumbbells.","2026-11-17"),
]


def seed_database() -> None:
    """Insert all sample records. Skips if data already exists."""
    conn = get_connection()
    try:
        cursor = conn.cursor()

        # Check if already seeded
        cursor.execute("SELECT COUNT(*) FROM customers")
        if cursor.fetchone()[0] > 0:
            logger.info("Database already seeded. Skipping.")
            return

        cursor.executemany(
            "INSERT OR IGNORE INTO customers VALUES (?,?,?,?,?)", CUSTOMERS
        )
        cursor.executemany(
            "INSERT OR IGNORE INTO sellers VALUES (?,?,?,?)", SELLERS
        )
        cursor.executemany(
            "INSERT OR IGNORE INTO delivery_partners VALUES (?,?,?)", DELIVERY_PARTNERS
        )
        cursor.executemany(
            "INSERT OR IGNORE INTO orders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", ORDERS
        )
        cursor.executemany(
            "INSERT OR IGNORE INTO complaints VALUES (?,?,?,?,?,?,?,?)", COMPLAINTS
        )
        cursor.executemany(
            "INSERT OR IGNORE INTO returns VALUES (?,?,?,?,?,?,?,?)", RETURNS
        )
        cursor.executemany(
            "INSERT OR IGNORE INTO feedback VALUES (?,?,?,?,?,?)", FEEDBACK
        )
        conn.commit()
        logger.info(
            "Database seeded: %d customers, %d orders, %d complaints, %d returns, %d feedback",
            len(CUSTOMERS), len(ORDERS), len(COMPLAINTS), len(RETURNS), len(FEEDBACK),
        )
    except sqlite3.Error as exc:
        conn.rollback()
        logger.error("Seeding failed: %s", exc)
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    import sys
    sys.path.insert(0, ".")
    init_db()
    seed_database()
    print("✅ Database initialised and seeded successfully.")
