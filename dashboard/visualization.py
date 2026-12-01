"""
dashboard/visualization.py — Plotly Chart Factory
==================================================
All charts are interactive Plotly figures.
No decorative chart without useful data.
"""

from __future__ import annotations

from typing import Optional

import plotly.graph_objects as go
import plotly.express as px


def make_gauge(
    title: str,
    value: int,
    max_value: int = 100,
    low_threshold: int = 33,
    high_threshold: int = 66,
    low_color: str = "#00cc96",
    mid_color: str = "#ffa15a",
    high_color: str = "#ef553b",
    reverse: bool = False,
) -> go.Figure:
    """
    Create a Plotly gauge indicator.

    Parameters
    ----------
    title : str
        Display title.
    value : int
        Current value.
    max_value : int
        Maximum value (default 100).
    low_threshold, high_threshold : int
        Color transition points.
    reverse : bool
        If True, low=red and high=green (for readiness/confidence).
    """
    if reverse:
        low_color, high_color = high_color, low_color

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=value,
        title={"text": title, "font": {"size": 14}},
        gauge={
            "axis": {"range": [0, max_value], "tickwidth": 1},
            "bar": {"color": "darkblue"},
            "steps": [
                {"range": [0, low_threshold],      "color": low_color},
                {"range": [low_threshold, high_threshold], "color": mid_color},
                {"range": [high_threshold, max_value], "color": high_color},
            ],
            "threshold": {
                "line": {"color": "black", "width": 4},
                "thickness": 0.75,
                "value": value,
            },
        },
    ))
    fig.update_layout(
        height=200,
        margin=dict(l=20, r=20, t=40, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def make_risk_category_chart(risk_report: object) -> go.Figure:
    """
    Bar chart of risk severity by category.

    Parameters
    ----------
    risk_report : RiskReport
        Risk report with .risks attribute.
    """
    if not hasattr(risk_report, "risks") or not risk_report.risks:
        return _empty_chart("No Risk Data Available")

    category_sums: dict[str, int] = {}
    for r in risk_report.risks:
        category_sums[r.category] = category_sums.get(r.category, 0) + r.severity

    categories = list(category_sums.keys())
    values = list(category_sums.values())
    colors = ["#ef553b" if v >= 15 else "#ffa15a" if v >= 8 else "#00cc96" for v in values]

    fig = go.Figure(go.Bar(
        x=categories,
        y=values,
        marker_color=colors,
        text=values,
        textposition="auto",
    ))
    fig.update_layout(
        title="Risk Severity by Category",
        xaxis_title="Risk Category",
        yaxis_title="Aggregate Severity Score",
        height=300,
        margin=dict(l=40, r=20, t=50, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def make_ai_vs_quantum_chart(
    ai_scores: dict[str, int],
    quantum_scores: dict[str, int],
) -> go.Figure:
    """
    Grouped bar chart comparing AI vs Quantum suitability scores.

    Parameters
    ----------
    ai_scores : dict[str, int]
        {"Low": 92, "Medium": 78, "High": 55}
    quantum_scores : dict[str, int]
        {"Low": 15, "Medium": 20, "High": 35}
    """
    levels = list(ai_scores.keys())

    fig = go.Figure(data=[
        go.Bar(
            name="AI Suitability",
            x=levels,
            y=[ai_scores.get(l, 0) for l in levels],
            marker_color="#636efa",
            text=[f"{ai_scores.get(l, 0)}%" for l in levels],
            textposition="auto",
        ),
        go.Bar(
            name="Quantum Suitability",
            x=levels,
            y=[quantum_scores.get(l, 0) for l in levels],
            marker_color="#ab63fa",
            text=[f"{quantum_scores.get(l, 0)}%" for l in levels],
            textposition="auto",
        ),
    ])
    fig.update_layout(
        barmode="group",
        title="AI vs Quantum Suitability by Criticality Level",
        xaxis_title="Criticality Level",
        yaxis_title="Suitability Score (%)",
        height=350,
        margin=dict(l=40, r=20, t=50, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        yaxis=dict(range=[0, 100]),
    )
    return fig


def make_risk_severity_distribution(risk_report: object) -> go.Figure:
    """
    Pie chart of risk severity label distribution.
    """
    if not hasattr(risk_report, "risks") or not risk_report.risks:
        return _empty_chart("No Risk Data Available")

    label_counts: dict[str, int] = {}
    for r in risk_report.risks:
        label_counts[r.severity_label] = label_counts.get(r.severity_label, 0) + 1

    color_map = {
        "Low": "#00cc96",
        "Medium": "#ffa15a",
        "High": "#ef553b",
        "Critical": "#7f0000",
    }

    labels = list(label_counts.keys())
    values = list(label_counts.values())
    colors = [color_map.get(l, "#aaa") for l in labels]

    fig = go.Figure(go.Pie(
        labels=labels,
        values=values,
        marker=dict(colors=colors),
        hole=0.4,
    ))
    fig.update_layout(
        title="Risk Severity Distribution",
        height=280,
        margin=dict(l=20, r=20, t=50, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def make_automation_suitability_radar(
    scores: dict[str, int],
    title: str = "Automation Suitability Radar",
) -> go.Figure:
    """
    Radar chart of automation scores across dimensions.
    """
    categories = list(scores.keys())
    values = list(scores.values()) + [list(scores.values())[0]]  # close the loop
    categories_loop = categories + [categories[0]]

    fig = go.Figure(go.Scatterpolar(
        r=values,
        theta=categories_loop,
        fill="toself",
        marker_color="#636efa",
        name="Score",
    ))
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        title=title,
        height=350,
        margin=dict(l=40, r=40, t=60, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def _empty_chart(message: str) -> go.Figure:
    """Return a blank chart with a message."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper", yref="paper",
        x=0.5, y=0.5,
        showarrow=False,
        font=dict(size=14),
    )
    fig.update_layout(height=200, paper_bgcolor="rgba(0,0,0,0)")
    return fig
