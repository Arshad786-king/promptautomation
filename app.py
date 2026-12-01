"""
app.py — Q-AIRA Streamlit Dashboard Entry Point
================================================
Q-AIRA: Quantum-Aware Intelligent Risk Analyzer
Intelligent Automation Governance Platform

Run with:
    streamlit run app.py

Requires .env with GOOGLE_API_KEY set.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import streamlit as st

# ── Ensure project root is on sys.path ───────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))

# ── Page configuration (must be first Streamlit call) ────────────────────────
st.set_page_config(
    page_title="Q-AIRA — Intelligent Automation Governance",
    page_icon="⚛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Imports after path setup ──────────────────────────────────────────────────
from config import (
    APP_DESCRIPTION,
    APP_TITLE,
    APP_VERSION,
    SUPPORTED_LANGUAGES,
    ConfigurationError,
    configure_logging,
    get_settings,
)
from dashboard.components import (
    render_criticality_badge,
    render_ecommerce_facts,
    render_emergency_warning,
    render_human_approval_badge,
    render_quantum_comparison_chart,
    render_risk_charts,
    render_risk_table,
    render_score_gauges,
)
from database.database import init_db
from database.seed_data import seed_database

try:
    configure_logging()
except ConfigurationError as exc:
    st.error(str(exc))
    st.stop()
logger = logging.getLogger(__name__)


# ── Initialise DB on startup (idempotent) ─────────────────────────────────────
@st.cache_resource
def _init_database() -> bool:
    try:
        init_db()
        seed_database()
        return True
    except Exception as exc:
        logger.error("DB initialisation failed: %s", exc)
        return False


# ── Initialise Orchestrator (cached on success only) ──────────────────────────
@st.cache_resource
def _create_orchestrator():
    from agents.orchestrator import Orchestrator
    return Orchestrator()


def _get_orchestrator():
    try:
        return _create_orchestrator(), None
    except Exception as exc:
        logger.error("Failed to initialise Orchestrator: %s", exc, exc_info=True)
        return None, str(exc)


# ── Custom CSS ────────────────────────────────────────────────────────────────
def _inject_css() -> None:
    st.markdown("""
    <style>
    .main-header {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
        padding: 2rem;
        border-radius: 12px;
        color: white;
        text-align: center;
        margin-bottom: 1.5rem;
    }
    .main-header h1 { font-size: 2.2rem; margin: 0; }
    .main-header p  { font-size: 1rem; opacity: 0.8; margin: 0.5rem 0 0; }
    .metric-card {
        background: #f8f9fa;
        border-left: 4px solid #636efa;
        padding: 12px 16px;
        border-radius: 8px;
        margin: 8px 0;
    }
    .stAlert { border-radius: 8px; }
    </style>
    """, unsafe_allow_html=True)


# ═════════════════════════════════════════════════════════════════════════════
# MAIN APP
# ═════════════════════════════════════════════════════════════════════════════

def main() -> None:
    _inject_css()

    # ── Header ────────────────────────────────────────────────────────────────
    st.markdown(f"""
    <div class="main-header">
        <h1>⚛️ Q-AIRA</h1>
        <p>{APP_DESCRIPTION}</p>
        <p style="font-size:0.8rem;opacity:0.6;">v{APP_VERSION} | SelfAttention.in Prompt Automation Challenge @ ANITS</p>
    </div>
    """, unsafe_allow_html=True)

    # ── Sidebar Navigation ────────────────────────────────────────────────────
    with st.sidebar:
        st.image("https://img.shields.io/badge/Q--AIRA-v1.0.0-blue?style=for-the-badge", width="stretch")
        st.markdown("---")

        section = st.radio(
            "📌 Navigation",
            options=[
                "🏠 Overview",
                "🔍 Task Analyzer",
                "🛒 E-Commerce Intelligence",
                "🏥 Medical Advisory",
                "⚛️ AI vs Quantum",
                "⚠️ Risk & Mitigation",
                "📄 Reports",
                "ℹ️ System Info",
            ],
            label_visibility="collapsed",
        )

        st.markdown("---")
        st.markdown("**Response Language**")
        response_language = st.selectbox(
            "Language",
            SUPPORTED_LANGUAGES,
            label_visibility="collapsed",
        )
        st.markdown("---")

        # DB status
        db_ok = _init_database()
        st.markdown(f"🗄️ Database: {'✅ Ready' if db_ok else '❌ Error'}")

        # API key status
        try:
            settings = get_settings()
            st.markdown("🔑 API Key: ✅ Configured")
            st.markdown(f"🤖 Model: `{settings.gemini_model}`")
        except Exception:
            st.markdown("🔑 API Key: ❌ Missing")
            st.error("Set GOOGLE_API_KEY in .env file")

    # ── Orchestrator ──────────────────────────────────────────────────────────
    orchestrator, orch_error = _get_orchestrator()

    if orch_error:
        st.error(f"⚠️ Failed to initialise AI engine: {orch_error}")
        st.info("Please check your GOOGLE_API_KEY and internet connection.")

    # ── Route to Section ──────────────────────────────────────────────────────
    if "🏠 Overview" in section:
        _render_overview()
    elif "🔍 Task Analyzer" in section:
        _render_task_analyzer(orchestrator, response_language)
    elif "🛒 E-Commerce" in section:
        _render_ecommerce(orchestrator, response_language)
    elif "🏥 Medical" in section:
        _render_medical(orchestrator, response_language)
    elif "⚛️ AI vs Quantum" in section:
        _render_quantum(orchestrator, response_language)
    elif "⚠️ Risk" in section:
        _render_risk_demo()
    elif "📄 Reports" in section:
        _render_reports()
    elif "ℹ️ System" in section:
        _render_system_info()


# ══════════════════════════════════════════════════════════════════════════════
# SECTION: OVERVIEW
# ══════════════════════════════════════════════════════════════════════════════

def _render_overview() -> None:
    st.markdown("## 🏠 Platform Overview")
    st.markdown(
        "Q-AIRA is a **multi-agent AI governance platform** that analyzes "
        "automation feasibility, risks, and mitigation strategies for tasks "
        "across three criticality levels."
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("""
        <div class="metric-card">
        <h4>🛒 Task 1 — Medium Criticality</h4>
        <p>E-Commerce Automation Analysis</p>
        <ul>
        <li>Order inquiry & tracking</li>
        <li>Return & refund eligibility</li>
        <li>Complaint classification</li>
        <li>Customer prioritization</li>
        </ul>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown("""
        <div class="metric-card">
        <h4>🏥 Task 2 — High Criticality</h4>
        <p>Medical Advisory & Safety</p>
        <ul>
        <li>Symptom information (educational)</li>
        <li>Emergency detection (deterministic)</li>
        <li>Specialty recommendation</li>
        <li>Risk analysis</li>
        </ul>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown("""
        <div class="metric-card">
        <h4>⚛️ Task 3 — All Levels</h4>
        <p>AI vs Quantum Computing</p>
        <ul>
        <li>Low / Medium / High comparison</li>
        <li>10-dimension analysis</li>
        <li>Suitability scoring</li>
        <li>Scientific accuracy</li>
        </ul>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 🏗️ System Architecture")
    st.markdown("""
    ```
    User Input → Input Validation → Language Understanding (Multilingual)
              → Intent Detection → Criticality Classification
              → Domain Agent (E-Commerce / Medical / Quantum)
              → Risk Analysis Engine → Safety Validation
              → Structured Report → Dashboard
    ```
    """)

    st.markdown("### 🔑 Key Security Features")
    sec_col1, sec_col2 = st.columns(2)
    with sec_col1:
        st.markdown("""
        - ✅ Environment-based secret management
        - ✅ Parameterized SQL (no SQL injection)
        - ✅ Customer authorization before data access
        - ✅ PII redaction before LLM calls
        - ✅ Deterministic emergency detection
        """)
    with sec_col2:
        st.markdown("""
        - ✅ Prompt injection detection & sanitization
        - ✅ No automatic refunds or consequential actions
        - ✅ Human approval mandatory for high-risk actions
        - ✅ Audit logging
        - ✅ Pydantic input/output validation
        """)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION: TASK ANALYZER (Universal)
# ══════════════════════════════════════════════════════════════════════════════

def _render_task_analyzer(orchestrator, response_language: str) -> None:
    st.markdown("## 🔍 Universal Task Analyzer")
    st.info(
        "Enter any request in any language. The system will classify its criticality, "
        "analyze automation feasibility, and generate a risk assessment."
    )

    with st.form("task_form"):
        user_input = st.text_area(
            "Your Request (any language)",
            placeholder=(
                "Examples:\n"
                "• 'Naa order delivery eppudu vastundi?' (Telugu)\n"
                "• 'Mujhe mera order status batao' (Hindi)\n"
                "• 'Is it safe to automate medical diagnosis with AI?'\n"
                "• 'Compare AI and quantum computing for high criticality tasks'"
            ),
            height=120,
        )
        submitted = st.form_submit_button("🚀 Analyze", type="primary")

    if submitted and user_input.strip():
        if orchestrator is None:
            st.error("AI engine not available. Please check your GOOGLE_API_KEY.")
            return

        with st.spinner("🤖 Analyzing your request through multi-agent pipeline..."):
            result = orchestrator.process(
                raw_input=user_input,
                response_language=response_language,
            )

        if result.is_emergency:
            render_emergency_warning(result.emergency_message)

        if result.requires_clarification:
            st.warning(f"🤔 **Clarification needed:** {result.clarification_question}")
            return

        if not result.success:
            st.error(f"❌ Analysis error: {result.error_message}")
            return

        # ── Show results ──────────────────────────────────────────────────────
        la = result.language_analysis
        tc = result.task_classification

        st.markdown("---")
        st.markdown("### 📊 Analysis Results")

        # Language analysis
        with st.expander("🌐 Language & Intent Analysis", expanded=True):
            if la:
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"**Detected Language:** {la.detected_language}")
                    st.markdown(f"**Mixed Language:** {'Yes' if la.is_mixed_language else 'No'}")
                    st.markdown(f"**Spelling Errors:** {'Yes' if la.has_spelling_errors else 'No'}")
                with col2:
                    st.markdown(f"**Corrected Text:** {la.corrected_text}")
                    st.markdown(f"**Detected Intent:** {la.detected_intent}")
                    if la.is_ambiguous:
                        st.warning(f"⚠️ Ambiguous: {la.ambiguity_reason}")

        # Classification
        if tc:
            render_criticality_badge(tc.criticality_level)
            render_human_approval_badge(tc.human_approval_recommendation)

            render_score_gauges(
                risk_score=tc.overall_risk_score,
                readiness_score=tc.automation_readiness_score,
                confidence=tc.ai_confidence,
                automation_pct=tc.automation_percentage,
            )

        # Domain result + risk
        if result.domain_result:
            dr = result.domain_result
            if dr.get("risk_report"):
                st.markdown("---")
                st.markdown("### ⚠️ Risk Analysis")
                render_risk_charts(dr["risk_report"])
                render_risk_table(dr["risk_report"])

        # Final report
        if result.final_report:
            st.markdown("---")
            st.markdown("### 📄 Full Analysis Report")
            st.markdown(result.final_report)

            # Export options
            col1, col2 = st.columns(2)
            with col1:
                st.download_button(
                    "⬇️ Download Report (TXT)",
                    data=result.final_report,
                    file_name="qaira_report.txt",
                    mime="text/plain",
                )
            with col2:
                report_data = {
                    "domain": result.domain,
                    "language_analysis": la.model_dump() if la else {},
                    "task_classification": tc.model_dump() if tc else {},
                    "report": result.final_report,
                }
                st.download_button(
                    "⬇️ Download Report (JSON)",
                    data=json.dumps(report_data, indent=2, default=str),
                    file_name="qaira_report.json",
                    mime="application/json",
                )


# ══════════════════════════════════════════════════════════════════════════════
# SECTION: E-COMMERCE
# ══════════════════════════════════════════════════════════════════════════════

def _render_ecommerce(orchestrator, response_language: str) -> None:
    st.markdown("## 🛒 E-Commerce Intelligence")
    st.markdown(
        "**Task 1 (Medium Criticality):** Analyze e-commerce requests with customer "
        "authorization, order retrieval, and AI-powered analysis."
    )

    st.info(
        "🔐 **Security:** Customer authorization is verified before any order data is displayed. "
        "PII is redacted before Gemini analysis."
    )

    with st.form("ecommerce_form"):
        col1, col2 = st.columns(2)
        with col1:
            order_id = st.text_input(
                "Order ID",
                placeholder="ORD-100001",
                help="Format: ORD-XXXXXX (6 digits)",
            )
        with col2:
            customer_id = st.text_input(
                "Your Customer ID",
                placeholder="CUST-1001",
                help="Format: CUST-XXXX (4 digits)",
            )
        user_request = st.text_area(
            "Your Request",
            placeholder="e.g. 'Where is my order?', 'I want to return this product', "
                        "'Delivery is delayed'",
            height=80,
        )
        submitted = st.form_submit_button("🔍 Analyze Order", type="primary")

    # Sample data hint
    with st.expander("📋 Sample Test Data"):
        st.markdown("""
        | Order ID | Customer ID | Scenario |
        |----------|-------------|----------|
        | ORD-100001 | CUST-1001 | Delivered — good experience |
        | ORD-100003 | CUST-1003 | Delivered late + complaint + return |
        | ORD-100002 | CUST-1002 | In Transit |
        | ORD-100008 | CUST-1008 | Wrong product complaint |
        | ORD-100004 | CUST-1004 | Processing — COD pending |
        """)

    if submitted:
        if not order_id or not customer_id or not user_request:
            st.error("Please fill in Order ID, Customer ID, and your request.")
            return

        if orchestrator is None:
            st.error("AI engine not available. Please check your GOOGLE_API_KEY.")
            return

        with st.spinner("🔍 Retrieving order and analyzing..."):
            result = orchestrator.process(
                raw_input=user_request,
                response_language=response_language,
                order_id=order_id.strip().upper(),
                customer_id=customer_id.strip().upper(),
                task_type="ecommerce",
            )

        if not result.success:
            st.error(f"❌ {result.error_message}")
            return

        st.success("✅ Order retrieved and analyzed successfully.")

        dr = result.domain_result or {}

        # DB Facts
        if db_facts := dr.get("db_facts"):
            render_ecommerce_facts(db_facts)

        # Return eligibility
        st.markdown("---")
        eligible = dr.get("return_eligible", False)
        reason = dr.get("return_eligibility_reason", "")
        if eligible:
            st.success(f"✅ **Return Eligible:** {reason}")
        else:
            st.error(f"❌ **Not Return Eligible:** {reason}")

        # Scores
        tc = result.task_classification
        if tc:
            st.markdown("---")
            render_criticality_badge(tc.criticality_level)
            render_human_approval_badge(dr.get("human_approval_recommendation", tc.human_approval_recommendation))
            render_score_gauges(
                risk_score=tc.overall_risk_score,
                readiness_score=tc.automation_readiness_score,
                confidence=tc.ai_confidence,
                automation_pct=dr.get("automation_percentage", tc.automation_percentage),
            )

        # Risk
        if dr.get("risk_report"):
            st.markdown("---")
            st.markdown("### ⚠️ Risk Analysis")
            render_risk_charts(dr["risk_report"])
            render_risk_table(dr["risk_report"])

        # AI Analysis
        if dr.get("ai_analysis"):
            st.markdown("---")
            st.markdown("### 🤖 AI Analysis *(LLM-generated — not a database fact)*")
            st.markdown(dr["ai_analysis"])

        # Full report
        if result.final_report:
            with st.expander("📄 Full Report"):
                st.markdown(result.final_report)
                st.download_button(
                    "⬇️ Download Report",
                    data=result.final_report,
                    file_name=f"ecommerce_report_{order_id}.txt",
                )


# ══════════════════════════════════════════════════════════════════════════════
# SECTION: MEDICAL ADVISORY
# ══════════════════════════════════════════════════════════════════════════════

def _render_medical(orchestrator, response_language: str) -> None:
    st.markdown("## 🏥 Medical Advisory")
    st.warning(
        "⚠️ **Educational Purpose Only.** This module provides general health information. "
        "It does NOT diagnose, prescribe, or replace a qualified healthcare professional. "
        "For emergencies, call 112 immediately."
    )

    with st.form("medical_form"):
        symptoms = st.text_area(
            "Describe your symptoms or medical question",
            placeholder=(
                "e.g. 'I have a severe headache and dizziness for 2 days'\n"
                "Telugu: 'Naku chest pain undi breathlessness kuda undi'\n"
                "Hindi: 'Mujhe bukhar aur khasi hai'"
            ),
            height=100,
        )
        col1, col2 = st.columns(2)
        with col1:
            duration = st.selectbox(
                "Duration",
                ["Not specified", "Less than 1 day", "1–3 days", "4–7 days",
                 "1–2 weeks", "More than 2 weeks", "Chronic"],
            )
        with col2:
            severity = st.selectbox(
                "Severity",
                ["Not specified", "Mild", "Moderate", "Severe", "Very Severe"],
            )
        submitted = st.form_submit_button("🏥 Get Educational Information", type="primary")

    if submitted and symptoms.strip():
        if orchestrator is None:
            st.error("AI engine not available. Please check your GOOGLE_API_KEY.")
            return

        with st.spinner("🏥 Running deterministic safety check and medical analysis..."):
            result = orchestrator.process(
                raw_input=symptoms,
                response_language=response_language,
                task_type="medical",
                duration=duration,
                severity=severity,
            )

        # Emergency warning takes absolute priority
        if result.is_emergency:
            render_emergency_warning(result.emergency_message)

        if not result.success:
            st.error(f"❌ {result.error_message}")
            return

        dr = result.domain_result or {}

        st.markdown(
            f"**Reported Duration:** `{dr.get('duration', duration)}` | "
            f"**Reported Severity:** `{dr.get('severity', severity)}`"
        )

        # Final decision
        final_decision = dr.get("final_decision", "Educational Purpose Only")
        if "Immediate" in final_decision:
            st.error(f"🚨 **Final Decision: {final_decision}**")
        elif "Doctor" in final_decision:
            st.warning(f"⚠️ **Final Decision: {final_decision}**")
        else:
            st.info(f"ℹ️ **Final Decision: {final_decision}**")

        # Always show human approval
        render_human_approval_badge("Human Approval Mandatory")

        # Scores (derived from computed risk report & severity/duration policy)
        confidence = dr.get("ai_confidence", 40)
        automation_pct = dr.get("automation_percentage", 30)
        readiness_score = dr.get("automation_readiness_score", 25)
        risk_report = dr.get("risk_report")
        computed_risk_score = (
            risk_report.overall_risk_score
            if risk_report and hasattr(risk_report, "overall_risk_score")
            else 70
        )
        render_score_gauges(
            risk_score=computed_risk_score,
            readiness_score=readiness_score,
            confidence=confidence,
            automation_pct=automation_pct,
        )

        # AI Analysis
        if dr.get("ai_analysis"):
            st.markdown("---")
            st.markdown("### 📋 Educational Health Information")
            st.markdown(dr["ai_analysis"])
            st.markdown(f"\n*Confidence note: {dr.get('ai_confidence_explanation', '')}*")

        # Risk
        if dr.get("risk_report"):
            st.markdown("---")
            st.markdown("### ⚠️ Medical AI Risk Analysis")
            render_risk_charts(dr["risk_report"])
            render_risk_table(dr["risk_report"])


# ══════════════════════════════════════════════════════════════════════════════
# SECTION: AI VS QUANTUM
# ══════════════════════════════════════════════════════════════════════════════

def _render_quantum(orchestrator, response_language: str) -> None:
    st.markdown("## ⚛️ AI vs Quantum Computing Comparison")
    st.info(
        "**Task 3:** Compare classical AI and quantum computing across all three criticality levels. "
        "The analysis is scientifically accurate and clearly separates present-day capabilities "
        "from theoretical future possibilities."
    )

    with st.form("quantum_form"):
        user_request = st.text_area(
            "What would you like to compare?",
            value="Compare AI and quantum computing for automating low, medium, and high criticality tasks",
            height=80,
        )
        levels = st.multiselect(
            "Criticality Levels to Analyze",
            ["Low", "Medium", "High"],
            default=["Low", "Medium", "High"],
        )
        submitted = st.form_submit_button("⚛️ Generate Comparison", type="primary")

    if submitted:
        if not levels:
            st.warning("⚠️ Please select at least one criticality level (Low, Medium, or High) to run the comparison.")
            return

        if not user_request.strip():
            st.warning("⚠️ Please enter a comparison request.")
            return

        if orchestrator is None:
            st.error("AI engine not available. Please check your GOOGLE_API_KEY.")
            return

        with st.spinner("⚛️ Generating AI vs Quantum comparison..."):
            result = orchestrator.process(
                raw_input=user_request,
                response_language=response_language,
                task_type="quantum",
                criticality_levels=levels,
            )

        if not result.success:
            st.error(f"❌ {result.error_message}")
            return

        dr = result.domain_result or {}

        analyzed = dr.get("criticality_levels_analyzed", levels)
        st.markdown(f"**Criticality Levels Analyzed:** {', '.join(analyzed)}")

        # Suitability chart
        st.markdown("### 📊 Suitability Comparison")
        render_quantum_comparison_chart(dr)

        # Analysis
        if dr.get("comparison_analysis"):
            st.markdown("---")
            st.markdown("### 📋 Detailed Analysis")
            st.markdown(dr["comparison_analysis"])

        # Disclaimer
        if dr.get("note"):
            st.caption(f"ℹ️ {dr['note']}")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION: RISK DEMO
# ══════════════════════════════════════════════════════════════════════════════

def _render_risk_demo() -> None:
    st.markdown("## ⚠️ Risk & Mitigation Engine")
    st.markdown(
        "The Risk Engine uses a deterministic formula: **Severity = Likelihood × Impact** (1–25). "
        "Overall score is normalised to 0–100."
    )

    from services.risk_engine import build_risk_report, default_ecommerce_risks, default_medical_risks

    tab1, tab2 = st.tabs(["🛒 E-Commerce Risks", "🏥 Medical Risks"])

    with tab1:
        risks = default_ecommerce_risks()
        report = build_risk_report(risks)
        st.metric("Overall Risk Score", f"{report.overall_risk_score}/100")
        st.metric("Highest Category", report.highest_risk_category)
        render_risk_charts(report)
        render_risk_table(report)

    with tab2:
        risks = default_medical_risks()
        report = build_risk_report(risks)
        st.metric("Overall Risk Score", f"{report.overall_risk_score}/100")
        st.metric("Highest Category", report.highest_risk_category)
        render_risk_charts(report)
        render_risk_table(report)


# ══════════════════════════════════════════════════════════════════════════════
# SECTION: REPORTS
# ══════════════════════════════════════════════════════════════════════════════

def _render_reports() -> None:
    st.markdown("## 📄 Reports")
    st.info(
        "Reports are generated in the Task Analyzer, E-Commerce, and Medical sections. "
        "Use the ⬇️ download buttons in those sections to export reports as TXT or JSON."
    )

    st.markdown("### Report Structure (20 Sections)")
    sections = [
        "1. User Task", "2. Original Input", "3. Language & Intent Analysis",
        "4. Criticality Level", "5. Context Analysis", "6. Automation Possibility",
        "7. Automation Percentage", "8. Five Pros", "9. Five Cons",
        "10. Risk Analysis", "11. Risk Mitigation", "12. Overall Risk Score",
        "13. AI Confidence Estimate", "14. Automation Readiness Score",
        "15. AI vs Quantum Comparison", "16. Human Approval Recommendation",
        "17. Final Decision", "18. Suggested System Architecture",
        "19. Limitations", "20. Future Improvements",
    ]
    for i in range(0, len(sections), 4):
        cols = st.columns(4)
        for j, col in enumerate(cols):
            if i + j < len(sections):
                col.markdown(f"✅ {sections[i+j]}")


# ══════════════════════════════════════════════════════════════════════════════
# SECTION: SYSTEM INFO
# ══════════════════════════════════════════════════════════════════════════════

def _render_system_info() -> None:
    st.markdown("## ℹ️ System Information")

    try:
        settings = get_settings()
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("### Configuration")
            st.code(f"""
App Version  : {APP_VERSION}
Gemini Model : {settings.gemini_model}
Temperature  : {settings.gemini_temperature}
Max Tokens   : {settings.gemini_max_output_tokens}
DB Path      : {settings.db_path}
Log Level    : {settings.log_level}
Rate Limit   : {settings.rate_limit_rpm} req/min
""")
        with col2:
            st.markdown("### Technology Stack")
            st.markdown("""
| Component | Technology |
|-----------|-----------|
| AI Model | Google Gemini |
| Orchestration | LangChain |
| UI | Streamlit |
| Charts | Plotly |
| Validation | Pydantic v2 |
| Database | SQLite |
| Testing | pytest |
| PDF Export | ReportLab |
""")
    except Exception as exc:
        st.error(f"Configuration error: {exc}")
        st.info("Ensure .env file is configured with GOOGLE_API_KEY.")

    st.markdown("### Security Checklist")
    items = [
        ("✅", "Environment-based API key — no hardcoded secrets"),
        ("✅", "Parameterized SQL queries — no SQL injection"),
        ("✅", "Customer authorization check before order data access"),
        ("✅", "PII redaction before Gemini API calls"),
        ("✅", "Deterministic emergency medical detection (no LLM dependency)"),
        ("✅", "Prompt injection detection and sanitization"),
        ("✅", "No automatic refunds, payments, or prescriptions"),
        ("✅", "Human approval mandatory for consequential actions"),
        ("✅", "Pydantic v2 input and output validation"),
        ("✅", "Audit logging for order access events"),
    ]
    for icon, item in items:
        st.markdown(f"{icon} {item}")


if __name__ == "__main__":
    main()
