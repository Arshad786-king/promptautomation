"""
services/risk_engine.py — Risk Analysis and Scoring Engine
===========================================================
Creates RiskEntry objects from raw LLM analysis and applies
the deterministic severity formula:

    severity = likelihood × impact           (1–25)
    overall  = min(100, sum_sev / max_poss × 100)

This engine is domain-agnostic. Each domain agent calls it
with its own set of risks.
"""

from __future__ import annotations

import logging
from typing import Literal

from schemas.risk_schema import RiskEntry, RiskReport

logger = logging.getLogger(__name__)


def build_risk_entry(
    category: Literal["Technical", "Security", "Privacy", "Business", "Human Safety"],
    name: str,
    description: str,
    likelihood: int,
    impact: int,
    prevention: str,
    detection: str,
    monitoring: str,
    corrective_action: str,
    human_approval_required: bool = False,
) -> RiskEntry:
    """
    Construct a validated RiskEntry.

    Clamps likelihood and impact to 1–5 to guard against LLM hallucinations.
    """
    return RiskEntry(
        category=category,
        name=name,
        description=description,
        likelihood=max(1, min(5, likelihood)),
        impact=max(1, min(5, impact)),
        prevention=prevention,
        detection=detection,
        monitoring=monitoring,
        corrective_action=corrective_action,
        human_approval_required=human_approval_required,
    )


def build_risk_report(risks: list[RiskEntry]) -> RiskReport:
    """
    Aggregate individual RiskEntry objects into a RiskReport.

    Parameters
    ----------
    risks : list[RiskEntry]
        All identified risks across categories.

    Returns
    -------
    RiskReport
        Fully populated risk report with overall score.
    """
    if not risks:
        logger.warning("build_risk_report called with empty risk list.")
        return RiskReport(
            risks=[],
            overall_risk_score=0,
            highest_risk_category="None",
            mitigation_summary="No risks identified.",
            human_oversight_mandatory=False,
        )

    overall_score = RiskReport.compute_overall_score(risks)

    # Find highest-severity category
    category_sums: dict[str, int] = {}
    for r in risks:
        category_sums[r.category] = category_sums.get(r.category, 0) + r.severity
    highest_category = max(category_sums, key=lambda k: category_sums[k])

    human_mandatory = any(r.human_approval_required for r in risks)

    mitigation_parts = [
        f"**{r.category} — {r.name}** ({r.severity_label}): {r.prevention}"
        for r in sorted(risks, key=lambda x: x.severity, reverse=True)
    ]
    mitigation_summary = "\n".join(mitigation_parts)

    report = RiskReport(
        risks=risks,
        overall_risk_score=overall_score,
        highest_risk_category=highest_category,
        mitigation_summary=mitigation_summary,
        human_oversight_mandatory=human_mandatory,
    )
    logger.info(
        "Risk report built: %d risks, overall_score=%d, highest=%s",
        len(risks),
        overall_score,
        highest_category,
    )
    return report


def default_ecommerce_risks() -> list[RiskEntry]:
    """Return deterministic baseline risks for e-commerce automation."""
    return [
        build_risk_entry(
            "Technical", "AI Misclassification",
            "AI may incorrectly classify complaint type or refund eligibility.",
            3, 3,
            "Human review for edge-case classifications.",
            "Confidence score threshold monitoring.",
            "Weekly accuracy audit on classified tickets.",
            "Reroute low-confidence cases to human agents.",
        ),
        build_risk_entry(
            "Security", "Unauthorized Data Access",
            "Without proper auth checks, one customer may access another's order data.",
            2, 5,
            "Enforce customer ID verification before every query.",
            "Access log monitoring for anomalies.",
            "Real-time alert on cross-customer queries.",
            "Immediate session revocation and incident report.",
            human_approval_required=True,
        ),
        build_risk_entry(
            "Privacy", "PII Exposure to LLM",
            "Sending raw customer data to Gemini may expose PII unnecessarily.",
            3, 4,
            "Redact PII fields before LLM calls; pass only operational data.",
            "Data lineage audit.",
            "Monthly PII audit of LLM inputs.",
            "Sanitize data pipeline and retrain redaction rules.",
        ),
        build_risk_entry(
            "Business", "Automated Refund Fraud",
            "Fully automated refunds could be exploited by fraudulent claims.",
            3, 4,
            "Never execute refunds automatically; require human approval.",
            "Pattern detection on refund request frequency.",
            "Daily refund rate monitoring.",
            "Freeze refund automation and escalate to fraud team.",
            human_approval_required=True,
        ),
        build_risk_entry(
            "Human Safety", "Customer Dissatisfaction",
            "Poorly automated responses may frustrate customers and damage reputation.",
            4, 2,
            "Implement satisfaction scoring; escalate below threshold.",
            "Post-interaction CSAT surveys.",
            "Track CSAT trend weekly.",
            "Increase human agent ratio for affected query types.",
        ),
    ]


def default_medical_risks(
    severity: str = "Not specified",
    duration: str = "Not specified",
    is_emergency: bool = False,
) -> list[RiskEntry]:
    """Return deterministic baseline risks for medical AI assistance, adjusted by clinical context."""
    sev_norm = (severity or "Not specified").strip()
    dur_norm = (duration or "Not specified").strip()

    diagnostic_likelihood = 4
    missed_emergency_likelihood = 2
    regulatory_likelihood = 3

    if is_emergency or sev_norm == "Very Severe":
        diagnostic_likelihood = 5
        missed_emergency_likelihood = 4
        regulatory_likelihood = 4
    elif sev_norm == "Severe" or dur_norm in ("More than 2 weeks", "Chronic"):
        diagnostic_likelihood = 5
        missed_emergency_likelihood = 3
        regulatory_likelihood = 4
    elif sev_norm == "Moderate":
        missed_emergency_likelihood = 3

    return [
        build_risk_entry(
            "Technical", "Diagnostic Hallucination",
            "LLM may generate plausible-sounding but incorrect medical information.",
            diagnostic_likelihood, 5,
            "Display clear AI disclaimer; use only for educational context.",
            "Expert review of AI outputs on a sample basis.",
            "Track user-reported inaccuracies.",
            "Remove hallucinated content; retrain or update prompts.",
            human_approval_required=True,
        ),
        build_risk_entry(
            "Security", "Medical Data Privacy Breach",
            "Sensitive health information entered by users could be logged or leaked.",
            2, 5,
            "No persistent storage of symptom inputs; session-only data.",
            "Security audit of data flows.",
            "Continuous SIEM monitoring.",
            "Incident response; notify affected users.",
            human_approval_required=True,
        ),
        build_risk_entry(
            "Privacy", "Re-identification Risk",
            "Combining symptoms and demographics may re-identify anonymous users.",
            2, 4,
            "Collect minimum necessary information; no demographic linking.",
            "Data minimisation audit.",
            "Quarterly privacy impact assessment.",
            "Delete unnecessary data; update collection policy.",
        ),
        build_risk_entry(
            "Business", "Regulatory Non-Compliance",
            "AI medical advice may breach healthcare regulations (e.g., MCI guidelines).",
            regulatory_likelihood, 5,
            "Clearly label as educational; never diagnose or prescribe.",
            "Legal review of output templates.",
            "Annual regulatory compliance audit.",
            "Engage legal counsel; update disclaimers.",
            human_approval_required=True,
        ),
        build_risk_entry(
            "Human Safety", "Missed Emergency",
            "Emergency symptoms may not be caught if user phrasing bypasses keyword checks.",
            missed_emergency_likelihood, 5,
            "Deterministic keyword checks run before every LLM call; advise clinical assessment.",
            "Emergency alert trigger logging.",
            "Daily review of emergency alert logs.",
            "Reinforce keyword list; alert clinical team.",
            human_approval_required=True,
        ),
    ]
