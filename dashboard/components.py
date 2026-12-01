"""
dashboard/components.py — Streamlit UI Components
==================================================
Reusable Streamlit UI components for Q-AIRA dashboard.
"""

from __future__ import annotations

from typing import Optional

import streamlit as st

from config import AUTOMATION_DECISIONS, CRITICALITY_LEVELS
from dashboard.visualization import (
    make_ai_vs_quantum_chart,
    make_gauge,
    make_risk_category_chart,
    make_risk_severity_distribution,
)


def render_criticality_badge(level: str) -> None:
    """Render a colored criticality level badge."""
    colors = {"Low": "🟢", "Medium": "🟡", "High": "🔴"}
    icon = colors.get(level, "⚪")
    st.markdown(f"### {icon} Criticality Level: **{level}**")


def render_human_approval_badge(recommendation: str) -> None:
    """Render a human approval recommendation badge."""
    if recommendation == "Fully Automated":
        st.success(f"✅ **{recommendation}**")
    elif recommendation == "Human Review Required":
        st.warning(f"⚠️ **{recommendation}**")
    else:
        st.error(f"🛑 **{recommendation}**")


def render_emergency_warning(message: str) -> None:
    """Render emergency medical warning prominently."""
    st.markdown(
        f"""
        <div style="background-color:#ff4444;color:white;padding:20px;border-radius:10px;
                    font-size:16px;font-weight:bold;text-align:center;margin:10px 0;">
        🚨 EMERGENCY WARNING 🚨<br><br>{message}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_score_gauges(
    risk_score: int,
    readiness_score: int,
    confidence: int,
    automation_pct: int,
) -> None:
    """Render four key score gauges in a 2×2 grid."""
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.plotly_chart(
            make_gauge("Risk Score", risk_score, reverse=False),
            width="stretch",
        )
    with col2:
        st.plotly_chart(
            make_gauge("Readiness Score", readiness_score, reverse=True),
            width="stretch",
        )
    with col3:
        st.plotly_chart(
            make_gauge("AI Confidence", confidence, reverse=True),
            width="stretch",
        )
    with col4:
        st.plotly_chart(
            make_gauge("Automation %", automation_pct, reverse=True),
            width="stretch",
        )


def render_risk_charts(risk_report: object) -> None:
    """Render risk analysis charts side by side."""
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(
            make_risk_category_chart(risk_report),
            width="stretch",
        )
    with col2:
        st.plotly_chart(
            make_risk_severity_distribution(risk_report),
            width="stretch",
        )


def render_risk_table(risk_report: object) -> None:
    """Render risk entries as a formatted table."""
    if not hasattr(risk_report, "risks") or not risk_report.risks:
        st.info("No risk data available.")
        return

    st.markdown("#### Risk Registry")
    for r in sorted(risk_report.risks, key=lambda x: x.severity, reverse=True):
        severity_color = {
            "Critical": "🔴",
            "High": "🟠",
            "Medium": "🟡",
            "Low": "🟢",
        }.get(r.severity_label, "⚪")

        with st.expander(
            f"{severity_color} [{r.category}] {r.name} — {r.severity_label} (Score: {r.severity}/25)"
        ):
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Description:** {r.description}")
                st.markdown(f"**Likelihood:** {r.likelihood}/5 | **Impact:** {r.impact}/5")
                st.markdown(f"**Prevention:** {r.prevention}")
            with col2:
                st.markdown(f"**Detection:** {r.detection}")
                st.markdown(f"**Monitoring:** {r.monitoring}")
                st.markdown(f"**Corrective Action:** {r.corrective_action}")
            if r.human_approval_required:
                st.error("🛑 Human Approval Required for this risk area.")


def render_quantum_comparison_chart(domain_result: dict) -> None:
    """Render AI vs Quantum suitability comparison chart."""
    ai_scores = domain_result.get("ai_suitability_scores")
    quantum_scores = domain_result.get("quantum_suitability_scores")
    if ai_scores is None:
        ai_scores = {"Low": 92, "Medium": 78, "High": 55}
    if quantum_scores is None:
        quantum_scores = {"Low": 15, "Medium": 20, "High": 35}

    if not ai_scores or not quantum_scores:
        st.warning("No criticality levels selected for suitability comparison.")
        return

    st.plotly_chart(
        make_ai_vs_quantum_chart(ai_scores, quantum_scores),
        width="stretch",
    )

    note = domain_result.get("note", "")
    if note:
        st.caption(f"ℹ️ {note}")


def render_ecommerce_facts(db_facts: dict) -> None:
    """Render order DB facts in a structured layout."""
    st.markdown("#### 📦 Order Details *(Database Facts)*")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Product", db_facts.get("product_name", "N/A"))
        st.metric("Price", f"₹{db_facts.get('product_price', 0):,.2f}")
        st.metric("Category", db_facts.get("product_category", "N/A"))
    with col2:
        st.metric("Order Date", db_facts.get("order_date", "N/A"))
        st.metric("Expected Delivery", db_facts.get("expected_delivery_date", "N/A"))
        st.metric("Actual Delivery", db_facts.get("actual_delivery_date") or "Pending")
    with col3:
        status = db_facts.get("shipping_status", "N/A")
        st.metric("Shipping Status", status)
        st.metric("Payment Status", db_facts.get("payment_status", "N/A"))
        st.metric("Seller", db_facts.get("seller_name", "N/A"))

    complaints = db_facts.get("complaints", [])
    if complaints:
        st.markdown("**Complaints:**")
        for c in complaints:
            st.markdown(
                f"- **{c.get('complaint_type','N/A')}** [{c.get('status','N/A')}]: "
                f"{c.get('description','N/A')} *(Filed: {c.get('created_date','N/A')})*"
            )

    returns = db_facts.get("return_history", [])
    if returns:
        st.markdown("**Return History:**")
        for r in returns:
            refund = f"₹{r.get('refund_amount'):,.2f}" if r.get("refund_amount") else "Pending"
            st.markdown(
                f"- {r.get('reason','N/A')} [{r.get('status','N/A')}] — Refund: {refund}"
            )

    feedback = db_facts.get("feedback", [])
    if feedback:
        st.markdown("**Customer Feedback:**")
        for f in feedback:
            stars = "⭐" * int(f.get("rating", 0))
            st.markdown(f"- {stars} {f.get('comment','No comment')} *(Date: {f.get('created_date','N/A')})*")
