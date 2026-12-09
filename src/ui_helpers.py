"""UI formatting and Plotly chart helpers for the PhishGuard AI Gradio dashboard."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

import pandas as pd
import plotly.graph_objects as go

from src.config import (
    ASSETS_DIR,
    MODEL_COMPARISON_PATH,
    MODEL_METADATA_PATH,
    SPARK_SUMMARY_PATH,
    VALIDATION_REPORT_PATH,
)

NAVY_BG = "#0B162C"
CARD_BG = "#112240"
BORDER_COLOR = "#1E3A5F"
TEXT_PRIMARY = "#F8FAFC"
TEXT_MUTED = "#94A3B8"
BLUE_ACCENT = "#3B82F6"
GREEN_SAFE = "#10B981"
AMBER_WARN = "#F59E0B"
RED_RISK = "#EF4444"


def _apply_dark_plotly_layout(fig: go.Figure, title: str, height: int = 340) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"color": TEXT_PRIMARY, "size": 15}},
        paper_bgcolor=CARD_BG,
        plot_bgcolor=NAVY_BG,
        font={"color": TEXT_PRIMARY, "family": "Inter, Segoe UI, sans-serif"},
        margin={"l": 40, "r": 24, "t": 50, "b": 40},
        height=height,
        legend={"bgcolor": "rgba(0,0,0,0)", "font": {"color": TEXT_PRIMARY}},
    )
    fig.update_xaxes(gridcolor="#1E293B", zerolinecolor="#334155")
    fig.update_yaxes(gridcolor="#1E293B", zerolinecolor="#334155")
    return fig


def build_kpi_cards_html(summary: dict[str, Any]) -> str:
    """Render responsive KPI cards for the Dashboard tab."""
    total = int(summary.get("total_analyzed", 0))
    phish = int(summary.get("phishing_detected", 0))
    legit = int(summary.get("lower_risk_detected", 0))
    avg_prob = float(summary.get("avg_phishing_probability", 0.0))

    return f"""
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px;margin-bottom:12px;width:100%;box-sizing:border-box;">
      <div style="background:{CARD_BG};border:1px solid {BORDER_COLOR};border-top:3px solid {BLUE_ACCENT};border-radius:10px;padding:16px;">
        <div style="color:{TEXT_MUTED};font-size:12px;text-transform:uppercase;letter-spacing:0.06em;">Total URLs Analyzed</div>
        <div style="color:{TEXT_PRIMARY};font-size:28px;font-weight:700;margin-top:6px;">{total:,}</div>
      </div>
      <div style="background:{CARD_BG};border:1px solid {BORDER_COLOR};border-top:3px solid {RED_RISK};border-radius:10px;padding:16px;">
        <div style="color:{TEXT_MUTED};font-size:12px;text-transform:uppercase;letter-spacing:0.06em;">Potential Phishing Detected</div>
        <div style="color:{RED_RISK};font-size:28px;font-weight:700;margin-top:6px;">{phish:,}</div>
      </div>
      <div style="background:{CARD_BG};border:1px solid {BORDER_COLOR};border-top:3px solid {GREEN_SAFE};border-radius:10px;padding:16px;">
        <div style="color:{TEXT_MUTED};font-size:12px;text-transform:uppercase;letter-spacing:0.06em;">Lower-Risk URLs Detected</div>
        <div style="color:{GREEN_SAFE};font-size:28px;font-weight:700;margin-top:6px;">{legit:,}</div>
      </div>
      <div style="background:{CARD_BG};border:1px solid {BORDER_COLOR};border-top:3px solid {AMBER_WARN};border-radius:10px;padding:16px;">
        <div style="color:{TEXT_MUTED};font-size:12px;text-transform:uppercase;letter-spacing:0.06em;">Avg Model Phishing Prob</div>
        <div style="color:{TEXT_PRIMARY};font-size:28px;font-weight:700;margin-top:6px;">{avg_prob * 100:.1f}%</div>
      </div>
    </div>
    """


def build_risk_distribution_chart(risk_rows: list[dict[str, Any]]) -> go.Figure:
    """Build a Plotly bar/donut chart of Low/Medium/High risk counts."""
    labels = [r["risk_level"] for r in risk_rows] or ["Low", "Medium", "High"]
    values = [int(r["count"]) for r in risk_rows] or [0, 0, 0]
    color_map = {"Low": GREEN_SAFE, "Medium": AMBER_WARN, "High": RED_RISK}
    colors = [color_map.get(lbl, BLUE_ACCENT) for lbl in labels]

    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=values,
                marker_color=colors,
                text=values,
                textposition="auto",
            )
        ]
    )
    fig.update_layout(xaxis_title="Risk Tier", yaxis_title="Analyzed URLs")
    return _apply_dark_plotly_layout(fig, "Risk Tier Distribution (SQLite Analytics)")


def build_trends_chart(trend_rows: list[dict[str, Any]]) -> go.Figure:
    """Build a Plotly time-series trend chart of daily phishing vs legitimate scans."""
    if not trend_rows:
        fig = go.Figure()
        fig.add_annotation(
            text="No URL scans recorded yet. Analyze URLs in Scanner or Batch tabs.",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
            font={"color": TEXT_MUTED, "size": 13},
        )
        return _apply_dark_plotly_layout(fig, "Daily Prediction Trends")

    dates = [r["date"] for r in trend_rows]
    phish = [int(r["phishing_urls"]) for r in trend_rows]
    legit = [int(r["legitimate_urls"]) for r in trend_rows]

    fig = go.Figure(
        data=[
            go.Bar(name="Phishing", x=dates, y=phish, marker_color=RED_RISK),
            go.Bar(name="Legitimate", x=dates, y=legit, marker_color=GREEN_SAFE),
        ]
    )
    fig.update_layout(barmode="stack", xaxis_title="Date (UTC)", yaxis_title="URL Count")
    return _apply_dark_plotly_layout(fig, "Daily Prediction Trends")


def build_scan_result_card_html(result: dict[str, Any]) -> str:
    """Render an accessible, XSS-safe, non-clickable result card for a single URL scan."""
    if not result.get("is_valid"):
        err = html.escape(str(result.get("error", "Invalid URL input.")))
        return f"""
        <div style="background:{CARD_BG};border:1px solid {RED_RISK};border-radius:10px;padding:18px;">
          <div style="color:{RED_RISK};font-weight:700;font-size:16px;">Input Validation Rejected</div>
          <p style="color:{TEXT_PRIMARY};margin:8px 0 0 0;">{err}</p>
        </div>
        """

    label = html.escape(str(result["predicted_label"]))
    risk_level = html.escape(str(result["risk_level"]))
    prob = float(result["phishing_probability"])
    heur = float(result["heuristic_risk_score"])
    defanged = str(result["defanged_url"])  # Already HTML-escaped & defanged
    domain = html.escape(str(result["domain_group"]))
    latency = float(result["inference_ms"])
    model_info = result.get("model_info", {})
    model_badge = html.escape(
        f"{model_info.get('model_name', 'Champion')} v{model_info.get('model_version', '1')} (@{model_info.get('alias', 'champion')})"
    )

    risk_color = (
        RED_RISK if risk_level == "High" else (AMBER_WARN if risk_level == "Medium" else GREEN_SAFE)
    )
    pred_color = RED_RISK if label == "Phishing" else GREEN_SAFE

    return f"""
    <div style="background:{CARD_BG};border:1px solid {BORDER_COLOR};border-left:5px solid {risk_color};border-radius:10px;padding:18px;">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;">
        <div>
          <span style="background:{pred_color}22;color:{pred_color};border:1px solid {pred_color};padding:4px 10px;border-radius:999px;font-weight:700;font-size:13px;">
            Classification: {label.upper()}
          </span>
          <span style="background:{risk_color}22;color:{risk_color};border:1px solid {risk_color};padding:4px 10px;border-radius:999px;font-weight:700;font-size:13px;margin-left:8px;">
            Risk Level: {risk_level.upper()}
          </span>
        </div>
        <div style="color:{TEXT_MUTED};font-size:12px;">Model: {model_badge} | Latency: {latency:.2f} ms</div>
      </div>

      <div style="margin-top:12px;padding:10px;background:{NAVY_BG};border-radius:6px;font-family:monospace;color:{TEXT_PRIMARY};word-break:break-all;">
        <strong>Defanged Target (Non-Clickable):</strong> {defanged}<br/>
        <span style="color:{TEXT_MUTED};font-size:12px;">Registered Domain Group: {domain}</span>
      </div>

      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-top:14px;">
        <div style="background:{NAVY_BG};border-radius:8px;padding:12px;">
          <div style="color:{TEXT_MUTED};font-size:12px;">ML Model Phishing Probability</div>
          <div style="color:{pred_color};font-size:24px;font-weight:700;">{prob * 100:.2f}%</div>
          <div style="color:{TEXT_MUTED};font-size:11px;">Output of trained classifier pipeline</div>
        </div>
        <div style="background:{NAVY_BG};border-radius:8px;padding:12px;">
          <div style="color:{TEXT_MUTED};font-size:12px;">Rule-Based Heuristic Risk Score</div>
          <div style="color:{risk_color};font-size:24px;font-weight:700;">{heur * 100:.1f}%</div>
          <div style="color:{TEXT_MUTED};font-size:11px;">Independent static URL rule indicator score</div>
        </div>
      </div>
    </div>
    """


def build_local_explanation_chart(
    local_explanations: list[dict[str, Any]], method_label: str
) -> go.Figure:
    """Plot horizontal bar chart of local SHAP / feature contributions."""
    if not local_explanations:
        return _apply_dark_plotly_layout(go.Figure(), "Local Prediction Explanation")

    items = local_explanations[::-1]
    labels = [f"{it['feature']} (={it['value']})" for it in items]
    vals = [float(it["contribution"]) for it in items]
    colors = [RED_RISK if v > 0 else (GREEN_SAFE if v < 0 else TEXT_MUTED) for v in vals]

    fig = go.Figure(
        data=[
            go.Bar(
                x=vals,
                y=labels,
                orientation="h",
                marker_color=colors,
            )
        ]
    )
    fig.update_layout(
        xaxis_title="SHAP Value (+ Phishing, - Legitimate)",
        yaxis_title="",
    )
    fig = _apply_dark_plotly_layout(
        fig, f"Model Explanation ({method_label})", height=360
    )
    fig.update_yaxes(automargin=True)
    fig.update_xaxes(automargin=True)
    return fig


def build_batch_summary_charts(df: pd.DataFrame) -> tuple[go.Figure, go.Figure]:
    """Build predicted-class and risk-tier Plotly charts for batch CSV analysis."""
    if df.empty:
        return _apply_dark_plotly_layout(go.Figure(), "Batch Classification"), _apply_dark_plotly_layout(
            go.Figure(), "Batch Risk Tiers"
        )

    class_counts = df["predicted_label"].value_counts()
    class_colors = {
        "Phishing": RED_RISK,
        "Legitimate": GREEN_SAFE,
        "Invalid URL": TEXT_MUTED,
    }
    fig_cls = go.Figure(
        data=[
            go.Pie(
                labels=class_counts.index.tolist(),
                values=class_counts.values.tolist(),
                hole=0.45,
                marker={
                    "colors": [class_colors.get(k, BLUE_ACCENT) for k in class_counts.index]
                },
            )
        ]
    )
    _apply_dark_plotly_layout(fig_cls, "Batch Classification Breakdown", height=320)

    risk_order = ["Low", "Medium", "High", "Invalid"]
    risk_counts = df["risk_level"].value_counts()
    r_labels = [r for r in risk_order if r in risk_counts.index]
    r_vals = [int(risk_counts[r]) for r in r_labels]
    r_colors = {
        "Low": GREEN_SAFE,
        "Medium": AMBER_WARN,
        "High": RED_RISK,
        "Invalid": TEXT_MUTED,
    }
    fig_risk = go.Figure(
        data=[
            go.Bar(
                x=r_labels,
                y=r_vals,
                marker_color=[r_colors.get(r, BLUE_ACCENT) for r in r_labels],
                text=r_vals,
                textposition="auto",
            )
        ]
    )
    fig_risk.update_layout(xaxis_title="Risk Tier", yaxis_title="URL Count")
    _apply_dark_plotly_layout(fig_risk, "Batch Risk Distribution", height=320)
    return fig_cls, fig_risk


def load_model_performance_bundle(
    comparison_path: Path = MODEL_COMPARISON_PATH,
    metadata_path: Path = MODEL_METADATA_PATH,
    validation_path: Path = VALIDATION_REPORT_PATH,
    spark_path: Path = SPARK_SUMMARY_PATH,
    assets_dir: Path = ASSETS_DIR,
) -> dict[str, Any]:
    """Load precomputed model comparison, metadata, validation, and asset paths."""
    comparison = (
        json.loads(comparison_path.read_text(encoding="utf-8"))
        if comparison_path.exists()
        else {}
    )
    metadata = (
        json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata_path.exists()
        else {}
    )
    validation = (
        json.loads(validation_path.read_text(encoding="utf-8"))
        if validation_path.exists()
        else {}
    )
    spark = (
        json.loads(spark_path.read_text(encoding="utf-8"))
        if spark_path.exists()
        else {}
    )
    return {
        "comparison": comparison,
        "metadata": metadata,
        "validation": validation,
        "spark": spark,
        "assets": {
            "cm_test": str(assets_dir / "champion_confusion_matrix_test.png"),
            "roc_val_all": str(assets_dir / "roc_comparison_val.png"),
            "roc_test": str(assets_dir / "champion_roc_test.png"),
            "cal_test": str(assets_dir / "champion_calibration_test.png"),
            "fi_champion": str(assets_dir / "champion_feature_importance.png"),
        },
    }


def build_model_comparison_chart(comparison_data: dict[str, Any]) -> go.Figure:
    """Create grouped bar chart comparing validation metrics across all trained models."""
    models = comparison_data.get("models", [])
    if not models:
        return _apply_dark_plotly_layout(go.Figure(), "Model Validation Comparison")

    names = [m["model_name"] for m in models]
    metrics_to_plot = [
        ("Accuracy", "accuracy", "#60A5FA"),
        ("Precision", "precision", "#34D399"),
        ("Recall", "recall", "#FBBF24"),
        ("F1-Score", "f1_score", "#3B82F6"),
        ("ROC-AUC", "roc_auc", "#A78BFA"),
    ]

    fig = go.Figure()
    for label, key, color in metrics_to_plot:
        fig.add_trace(
            go.Bar(
                name=label,
                x=names,
                y=[round(float(m["validation_metrics"][key]), 4) for m in models],
                marker_color=color,
            )
        )
    fig.update_layout(
        barmode="group",
        yaxis={"range": [0.0, 1.05], "title": "Score"},
        xaxis_title="Candidate Model",
    )
    return _apply_dark_plotly_layout(
        fig, "Candidate Model Validation Performance Comparison", height=380
    )
