"""PhishGuard AI – Gradio Enterprise Cybersecurity Dashboard & URL Threat Analyzer."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Any

# ZeroGPU requires `spaces` to be imported before Gradio/ML frameworks when available
try:
    import spaces
except ImportError:
    spaces = None

import gradio as gr
import pandas as pd

from src.config import (
    MAX_BATCH_FILE_SIZE_MB,
    MAX_BATCH_ROWS,
    MAX_URL_LENGTH,
    SQLITE_DB_PATH,
    UCI_CITATION_DATASET,
    UCI_CITATION_PAPER,
    UCI_LICENSE,
    UCI_SOURCE_URL,
)
from src.database import get_dashboard_summary, init_db
from src.predict import PhishGuardPredictor
from src.security import sanitize_dataframe_for_csv, validate_batch_csv
from src.ui_helpers import (
    build_batch_summary_charts,
    build_kpi_cards_html,
    build_local_explanation_chart,
    build_model_comparison_chart,
    build_risk_distribution_chart,
    build_scan_result_card_html,
    build_trends_chart,
    load_model_performance_bundle,
)


def _zerogpu_startup_probe() -> None:
    """Register optional ZeroGPU startup probe without moving CPU inference onto GPU."""
    return


if spaces is not None:
    _zerogpu_startup_probe = spaces.GPU(duration=5)(_zerogpu_startup_probe)

CUSTOM_CSS = """
.gradio-container {
    background-color: #071021 !important;
    color: #F8FAFC !important;
    font-family: 'Inter', 'Segoe UI', Roboto, sans-serif !important;
    max-width: 1280px !important;
    width: 100% !important;
    box-sizing: border-box !important;
    overflow-x: hidden !important;
    margin: auto !important;
}
.pg-header {
    background: linear-gradient(135deg, #0B162C 0%, #102A4C 100%);
    border: 1px solid #1E3A5F;
    border-radius: 12px;
    padding: 20px 24px;
    margin-bottom: 16px;
}
.pg-header h1 {
    margin: 0;
    color: #FFFFFF;
    font-size: 26px;
    font-weight: 700;
}
.pg-header p {
    margin: 6px 0 0 0;
    color: #CBD5E1;
    font-size: 14px;
}
.pg-card {
    background-color: #112240;
    border: 1px solid #1E3A5F;
    border-radius: 10px;
    padding: 18px;
}
.pg-banner-warn {
    background-color: #172554;
    border-left: 4px solid #3B82F6;
    border-radius: 6px;
    padding: 10px 14px;
    color: #E2E8F0;
    font-size: 13px;
    margin-bottom: 12px;
}
.gradio-container code {
    background-color: #1E293B !important;
    color: #93C5FD !important;
    padding: 2px 6px !important;
    border-radius: 4px !important;
    border: 1px solid #334155 !important;
}
.gradio-container pre {
    background-color: #0B162C !important;
    color: #E2E8F0 !important;
    border: 1px solid #1E3A5F !important;
}
.gradio-container table,
.gradio-container th,
.gradio-container td {
    background-color: #0F172A !important;
    color: #F8FAFC !important;
    border-color: #1E3A5F !important;
}
.gradio-container th {
    background-color: #162447 !important;
    color: #E2E8F0 !important;
    font-weight: 600 !important;
}
"""

SAFE_EXAMPLE_URLS = [
    ["https://www.example.com"],
    ["https://www.example.org"],
    ["http://192.0.2.45/paypal-login/verify?account=update&id=881"],
    ["https://login.verify-account.example.org/signin%20update%2Fconfirm?next=1"],
]


def _get_predictor() -> PhishGuardPredictor:
    return PhishGuardPredictor()


def refresh_dashboard() -> tuple[str, Any, Any, pd.DataFrame]:
    summary = get_dashboard_summary(db_path=SQLITE_DB_PATH, recent_limit=15)
    kpi_html = build_kpi_cards_html(summary)
    risk_fig = build_risk_distribution_chart(summary["risk_distribution"])
    trend_fig = build_trends_chart(summary["daily_trends"])
    history_df = pd.DataFrame(summary["recent_history"])
    if history_df.empty:
        history_df = pd.DataFrame(
            columns=[
                "analyzed_at_utc",
                "anonymized_url_hash",
                "domain",
                "predicted_label",
                "model_probability",
                "risk_level",
                "source_mode",
            ]
        )
    return kpi_html, risk_fig, trend_fig, history_df


def scan_single_url(
    url_input: str, predictor: PhishGuardPredictor
) -> tuple[str, Any, pd.DataFrame, pd.DataFrame, str]:
    result = predictor.predict_single(url_input, log_to_db=True, source_mode="single")
    card_html = build_scan_result_card_html(result)

    if not result.get("is_valid"):
        empty_fig = build_local_explanation_chart([], "Validation Failed")
        empty_exp_df = pd.DataFrame(columns=["feature", "value", "contribution", "direction"])
        empty_obs_df = pd.DataFrame(columns=["severity", "indicator", "detail"])
        return card_html, empty_fig, empty_exp_df, empty_obs_df, f"**Error:** {result.get('error')}"

    exp_fig = build_local_explanation_chart(
        result["local_explanations"], result["explanation_method"]
    )
    exp_df = pd.DataFrame(result["local_explanations"])[
        ["feature", "value", "contribution", "direction", "description"]
    ]
    obs_df = pd.DataFrame(result["rule_observations"])
    recs_md = "### Defensive Security Recommendations\n" + "\n".join(
        f"- {rec}" for rec in result["recommendations"]
    )
    recs_md += (
        "\n\n> **Prototype Notice:** PhishGuard AI performs static lexical/structural URL analysis only "
        "and never visits target webpages. Results are educational decision support, not a guarantee of website safety."
    )
    return card_html, exp_fig, exp_df, obs_df, recs_md


def analyze_batch_csv(
    uploaded_file: Any, predictor: PhishGuardPredictor
) -> tuple[str, pd.DataFrame, Any, Any, str | None]:
    if uploaded_file is None:
        empty_cls, empty_risk = build_batch_summary_charts(pd.DataFrame())
        return (
            "Please upload a UTF-8 `.csv` file containing a `url` column.",
            pd.DataFrame(),
            empty_cls,
            empty_risk,
            None,
        )

    file_path = uploaded_file.name if hasattr(uploaded_file, "name") else str(uploaded_file)
    ok, msg, input_df = validate_batch_csv(file_path)
    if not ok or input_df is None:
        empty_cls, empty_risk = build_batch_summary_charts(pd.DataFrame())
        return f"**Validation Error:** {msg}", pd.DataFrame(), empty_cls, empty_risk, None

    results = predictor.predict_batch(input_df["url"].tolist(), log_to_db=True)
    res_df = pd.DataFrame(results)
    cls_fig, risk_fig = build_batch_summary_charts(res_df)

    safe_export_df = sanitize_dataframe_for_csv(res_df)
    tmp_dir = Path(tempfile.mkdtemp(prefix="phishguard_batch_"))
    export_path = tmp_dir / "phishguard_batch_results.csv"
    safe_export_df.to_csv(export_path, index=False)

    phish_n = int((res_df["predicted_label"] == "Phishing").sum())
    legit_n = int((res_df["predicted_label"] == "Legitimate").sum())
    invalid_n = int((res_df["predicted_label"] == "Invalid URL").sum())
    status_md = (
        f"**Batch Completed:** Analyzed **{len(res_df)}** rows — "
        f"**{phish_n}** Phishing, **{legit_n}** Legitimate, **{invalid_n}** Invalid URL(s)."
    )
    return status_md, res_df, cls_fig, risk_fig, str(export_path)


def generate_sample_batch_csv() -> str:
    tmp_dir = Path(tempfile.mkdtemp(prefix="phishguard_sample_"))
    sample_path = tmp_dir / "sample_urls.csv"
    sample_df = pd.DataFrame(
        {
            "url": [
                "https://www.example.com",
                "https://www.example.org",
                "http://192.0.2.15/paypal-login/verify?id=42",
                "https://secure-update.example.net/account/confirm%20password",
                "http://bit.ly/example-promo",
            ]
        }
    )
    sample_df.to_csv(sample_path, index=False)
    return str(sample_path)


def build_model_performance_DataFrame(comparison_data: dict[str, Any]) -> pd.DataFrame:
    rows = []
    for m in comparison_data.get("models", []):
        vm = m["validation_metrics"]
        rows.append(
            {
                "Model": m["model_name"],
                "Accuracy": vm["accuracy"],
                "Precision": vm["precision"],
                "Recall": vm["recall"],
                "F1-Score": vm["f1_score"],
                "ROC-AUC": vm["roc_auc"],
                "Brier Score": vm["brier_score"],
                "FPR": vm["false_positive_rate"],
                "FNR": vm["false_negative_rate"],
                "Train Time (s)": m["training_time_sec"],
                "Infer (ms/1k)": vm["inference_ms_per_1k"],
            }
        )
    return pd.DataFrame(rows)


def build_theme() -> gr.Theme:
    """Build the enterprise dark-navy Gradio 6 theme."""
    return gr.themes.Base(
        primary_hue=gr.themes.colors.blue,
        neutral_hue=gr.themes.colors.slate,
    ).set(
        body_background_fill="#071021",
        body_text_color="#F8FAFC",
        block_background_fill="#112240",
        block_border_color="#1E3A5F",
        block_label_background_fill="#162447",
        block_label_text_color="#E2E8F0",
        input_background_fill="#0B162C",
        input_border_color="#334155",
        table_even_background_fill="#0F172A",
        table_odd_background_fill="#13203C",
        table_border_color="#1E3A5F",
        code_background_fill="#1E293B",
        button_primary_background_fill="#2563EB",
        button_primary_background_fill_hover="#1D4ED8",
        button_primary_text_color="#FFFFFF",
    )


def create_app() -> gr.Blocks:
    init_db(SQLITE_DB_PATH)
    predictor = _get_predictor()
    perf_bundle = load_model_performance_bundle()
    comp_data = perf_bundle["comparison"]
    meta_data = perf_bundle["metadata"]
    val_report = perf_bundle["validation"]
    spark_data = perf_bundle["spark"]
    assets = perf_bundle["assets"]

    with gr.Blocks(title="PhishGuard AI – Threat Analysis Platform") as demo:
        gr.HTML(
            """
            <div class="pg-header">
              <h1>PhishGuard AI – Intelligent URL Phishing Detection &amp; Threat Analysis</h1>
              <p>Cloud-Native Static URL Security Platform | CPPE (21IPE315P) | Zero-Crawl Defensive Analysis</p>
            </div>
            """
        )

        with gr.Tabs():
            # TAB 1: DASHBOARD
            with gr.Tab("Dashboard"):
                gr.HTML(
                    """
                    <div class="pg-banner-warn">
                      <strong>Privacy &amp; Storage Notice:</strong> All analytics below come from real scans logged to the local SQLite star schema.
                      Raw submitted URLs are <strong>not stored</strong> by default (only SHA-256 hashes and domain groups).
                      Note: On free-tier Hugging Face Spaces, local SQLite storage is ephemeral across Space restarts.
                    </div>
                    """
                )
                refresh_btn = gr.Button("Refresh Dashboard Analytics", variant="primary")
                dash_kpi_html = gr.HTML()
                with gr.Row():
                    dash_risk_plot = gr.Plot(label="Risk Tier Distribution")
                    dash_trend_plot = gr.Plot(label="Daily Prediction Trends")
                dash_history_table = gr.Dataframe(
                    label="Recent Anonymized Analysis History",
                    interactive=False,
                    wrap=True,
                )

                refresh_btn.click(
                    fn=refresh_dashboard,
                    outputs=[dash_kpi_html, dash_risk_plot, dash_trend_plot, dash_history_table],
                )
                demo.load(
                    fn=refresh_dashboard,
                    outputs=[dash_kpi_html, dash_risk_plot, dash_trend_plot, dash_history_table],
                )

            # TAB 2: URL SCANNER
            with gr.Tab("URL Scanner"):
                gr.Markdown(
                    f"Enter an `http://` or `https://` URL (max {MAX_URL_LENGTH} chars). "
                    "Submitted URLs are analyzed purely as static text—PhishGuard AI never fetches or visits target sites."
                )
                with gr.Row():
                    url_box = gr.Textbox(
                        label="Target URL String",
                        placeholder="https://www.example.com/login",
                        scale=4,
                    )
                    scan_btn = gr.Button("Analyze URL", variant="primary", scale=1)

                gr.Examples(
                    examples=SAFE_EXAMPLE_URLS,
                    inputs=[url_box],
                    label="Safe Example Inputs (RFC 2606 / RFC 5737 Reserved Domains)",
                )

                scan_card_html = gr.HTML()
                with gr.Row():
                    scan_shap_plot = gr.Plot(label="Model Feature Attribution")
                    scan_recs_md = gr.Markdown()

                with gr.Row():
                    scan_shap_table = gr.Dataframe(
                        label="Top Local Feature Contributions (ML Model)",
                        interactive=False,
                        wrap=True,
                    )
                    scan_rules_table = gr.Dataframe(
                        label="Independent Rule-Based Security Observations",
                        interactive=False,
                        wrap=True,
                    )

                scan_btn.click(
                    fn=lambda u: scan_single_url(u, predictor),
                    inputs=[url_box],
                    outputs=[
                        scan_card_html,
                        scan_shap_plot,
                        scan_shap_table,
                        scan_rules_table,
                        scan_recs_md,
                    ],
                )

            # TAB 3: BATCH ANALYSIS
            with gr.Tab("Batch Analysis"):
                gr.Markdown(
                    f"Upload a UTF-8 `.csv` file with a `url` column (max **{MAX_BATCH_FILE_SIZE_MB:.0f} MB**, max **{MAX_BATCH_ROWS} rows**)."
                )
                with gr.Row():
                    batch_file_in = gr.File(
                        label="Upload CSV File",
                        file_types=[".csv"],
                        type="filepath",
                    )
                    with gr.Column():
                        batch_run_btn = gr.Button("Run Batch Analysis", variant="primary")
                        sample_csv_btn = gr.Button("Download Safe Sample CSV")
                        sample_csv_out = gr.File(label="Sample Input CSV", interactive=False)

                batch_status_md = gr.Markdown()
                with gr.Row():
                    batch_cls_plot = gr.Plot(label="Classification Breakdown")
                    batch_risk_plot = gr.Plot(label="Risk Tier Distribution")

                batch_results_table = gr.Dataframe(
                    label="Batch Results (URLs Defanged & Non-Clickable)",
                    interactive=False,
                    wrap=True,
                )
                batch_export_file = gr.File(
                    label="Download Sanitized Results CSV",
                    interactive=False,
                )

                sample_csv_btn.click(fn=generate_sample_batch_csv, outputs=[sample_csv_out])
                batch_run_btn.click(
                    fn=lambda f: analyze_batch_csv(f, predictor),
                    inputs=[batch_file_in],
                    outputs=[
                        batch_status_md,
                        batch_results_table,
                        batch_cls_plot,
                        batch_risk_plot,
                        batch_export_file,
                    ],
                )

            # TAB 4: MODEL PERFORMANCE
            with gr.Tab("Model Performance"):
                champ_name = meta_data.get("champion_model", "Not trained yet")
                champ_ver = meta_data.get("registered_model_version", "-")
                champ_alias = meta_data.get("champion_alias", "champion")
                ds_hash = meta_data.get("dataset_version_sha256_prefix", "-")
                test_m = meta_data.get("champion_test_metrics", {})

                gr.Markdown(
                    f"""
### Selected Champion Model: `{champ_name}` (MLflow Registry `{meta_data.get('registered_model_name', 'PhishGuardChampion')}` v`{champ_ver}` `@`{champ_alias})
- **Dataset Version (SHA-256 prefix):** `{ds_hash}` | **Splits (Domain-Grouped):** Train `{meta_data.get('train_rows', 0):,}` / Val `{meta_data.get('val_rows', 0):,}` / Test `{meta_data.get('test_rows', 0):,}`
- **Untouched Test Set Performance:** Accuracy `{test_m.get('accuracy', '-')}` | Precision `{test_m.get('precision', '-')}` | Recall `{test_m.get('recall', '-')}` | F1-Score `{test_m.get('f1_score', '-')}` | ROC-AUC `{test_m.get('roc_auc', '-')}` | Brier Score `{test_m.get('brier_score', '-')}`
- **Calibration Note:** {meta_data.get('calibration_note', '')}
                    """
                )

                gr.Plot(
                    value=build_model_comparison_chart(comp_data),
                    label="Validation Performance Comparison",
                )
                gr.Dataframe(
                    value=build_model_performance_DataFrame(comp_data),
                    label="All 5 Candidate Models – Validation Metrics",
                    interactive=False,
                    wrap=True,
                )

                with gr.Row():
                    if Path(assets["cm_test"]).exists():
                        gr.Image(value=assets["cm_test"], label="Champion Test Confusion Matrix")
                    if Path(assets["roc_val_all"]).exists():
                        gr.Image(value=assets["roc_val_all"], label="Validation ROC Comparison")
                with gr.Row():
                    if Path(assets["cal_test"]).exists():
                        gr.Image(value=assets["cal_test"], label="Probability Calibration Curve")
                    if Path(assets["fi_champion"]).exists():
                        gr.Image(value=assets["fi_champion"], label="Global Feature Importance")

                if spark_data:
                    gr.Markdown("### PySpark & SparkSQL Dataset Insights (Cleaned UCI PhiUSIIL)")
                    with gr.Row():
                        gr.Dataframe(
                            value=pd.DataFrame(spark_data.get("protocol_stats", [])),
                            label="Protocol vs Phishing Rate (SparkSQL)",
                            interactive=False,
                        )
                        gr.Dataframe(
                            value=pd.DataFrame(spark_data.get("url_length_stats", [])),
                            label="URL Length Percentiles (SparkSQL)",
                            interactive=False,
                        )

            # TAB 5: THREAT INTELLIGENCE
            with gr.Tab("Threat Intelligence"):
                gr.Markdown(
                    """
### Phishing Threat Landscape & Defensive Security Engineering

#### 1. Common Phishing URL Characteristics
- **IP Address Literals:** Attackers bypass brand-name scrutiny by embedding raw IPv4/IPv6 addresses (`http://192.0.2.10/login`).
- **Off-Domain Brand Impersonation:** Placing trusted brand names in subdomains or paths (e.g., `https://paypal.verify-session.example.net`) while the actual registered domain is attacker-controlled.
- **IDN Homograph & Punycode (`xn--`):** Using lookalike Unicode characters encoded in Punycode to visually spoof legitimate domains.
- **`@` Symbol & Percent-Encoding Obfuscation:** Using `@` in authority sections or heavy `%XX` encoding to confuse human readers.
- **The HTTPS Misconception:** Approximately 26.6% of `https://` URLs in the cleaned UCI PhiUSIIL dataset (`48,878` of `183,728`) are phishing. Free automated TLS certificates encrypt traffic in transit but **do not verify site trustworthiness**.

#### 2. Credential Theft & Website Impersonation Risks
Phishing URLs serve as the primary delivery vector for credential harvesting, MFA token relay (adversary-in-the-middle), OAuth consent abuse, and malware staging.

#### 3. STRIDE Threat Model Summary (PhishGuard AI)
| Category | Threat Example | Mitigation Implemented |
| :--- | :--- | :--- |
| **Spoofing** | Malicious URL spoofing trusted brand; forged CSV uploads | Off-domain brand feature detection, strict CSV schema validation |
| **Tampering** | SQL injection, CSV formula injection (`=CMD`), model artifact tampering | Parameterized SQLite queries, CSV cell sanitization, SHA-256 dataset versioning |
| **Repudiation** | Unaudited predictions or missing experiment provenance | SQLite `fact_predictions` audit log, MLflow tracking & Model Registry |
| **Information Disclosure** | Sensitive query tokens leaked in public dashboard logs | Raw URLs NOT stored by default; SHA-256 hashing & URL defanging |
| **Denial of Service** | Oversized URLs, massive CSV uploads, ReDoS regex | 2,048-char URL limit, 2 MB / 500-row batch caps, linear-time regexes |
| **Elevation of Privilege** | XSS via clickable malicious URLs, hardcoded deployment tokens | HTML escaping + defanging, non-root Docker user, Jenkins/env secret injection |

#### 4. OWASP Defensive Principles Applied
- **A03 Injection:** Parameterized SQLite queries and neutralized CSV exports (`sanitize_csv_cell`).
- **A04 Insecure Design:** Zero-crawl architecture (never visits or fetches external URLs).
- **A05 Security Misconfiguration:** `.env.example` template, secret-free repo, non-clickable UI rendering.
- **A06 Vulnerable Components:** Automated `bandit` and `pip-audit` checks in CI pipeline.
                    """
                )

            # TAB 6: ABOUT PROJECT
            with gr.Tab("About Project"):
                gr.Markdown(
                    f"""
### About PhishGuard AI
**PhishGuard AI** is a cloud-native, explainable machine learning platform built for **Cloud Product and Platform Engineering (`21IPE315P`)**.

#### Architecture & Technology Stack
- **Frontend:** Gradio (`6.x`) Enterprise Dark-Navy Dashboard + Plotly interactive charts
- **Data Engineering:** Pandas, PyArrow (Apache Parquet), PySpark & SparkSQL (`local[*]`)
- **Machine Learning & XAI:** Scikit-learn, XGBoost, Calibrated LinearSVC, SHAP (`TreeExplainer`)
- **Experiment Tracking & Registry:** MLflow (`sqlite:///mlruns.db`, `@champion` alias, `MLproject`)
- **Database:** SQLite normalized star schema (`fact_predictions`, `dim_date`, `dim_domain`, `dim_risk`, `dim_model`)
- **DevOps & Quality:** Pytest, Ruff, Bandit, Jenkins 11-stage CI/CD, Docker, Hugging Face Spaces

#### Official Dataset Provenance
- **Source:** [UCI Machine Learning Repository – PhiUSIIL Phishing URL Dataset]({UCI_SOURCE_URL})
- **License:** {UCI_LICENSE}
- **Dataset Citation:** {UCI_CITATION_DATASET}
- **Paper Citation:** {UCI_CITATION_PAPER}
- **Leakage Prevention:** Cleaned `{val_report.get('counts', {}).get('cleaned_rows', 0):,}` URLs split by registered domain group (`0` domain overlap across Train/Val/Test).

#### CPPE (`21IPE315P`) Syllabus Alignment
- **Unit 1 (Cloud Product Engineering):** Agile/Scrum Jira backlog, 12-Factor config, GitHub workflow, Docker, Jenkins CI/CD, Pytest.
- **Unit 2 (Data Engineering):** Python ETL, Pandas, Parquet, PySpark/SparkSQL, Scikit-learn, XGBoost, MLflow.
- **Unit 3 (Modern Data Architectures):** Star schema dimensional modeling, normalization, ER diagrams, analytical SQL & Plotly dashboards.
- **Unit 4 (AI Engineering):** Lexical EDA, Logistic Regression, Decision Tree, Random Forest, LinearSVC, XGBoost, tuning, calibration, SHAP.
- **Unit 5 (Security & Threat Mitigation):** Input/CSV validation, STRIDE threat model, OWASP controls, privacy-by-design hashing, secret management.

#### Known Limitations
1. **Static URL Analysis Only:** PhishGuard AI inspects only URL strings; it does not fetch HTML/DOM content, WHOIS age, or live certificates.
2. **Dataset Protocol Distribution:** In UCI PhiUSIIL, HTTP URLs are heavily skewed toward phishing while legitimate samples are predominantly root `https://` URLs; real-world HTTP intranet/legacy sites may score higher.
3. **External Dataset Generalization (Without Retraining):** On `9,043` non-overlapping URLs from `DatasetWebFraudDetection` (`4,925` phishing, `4,118` legitimate), the champion achieved `99.07%` phishing recall (`TP=4,879`, `FN=46`) but `54.22%` accuracy (`FPR=0.9942`, `ROC-AUC=0.4980`) due to covariate shift on legitimate deep-path/HTTP URLs (`3.80` avg slashes, `47.35%` HTTPS).
4. **Ephemeral Free-Tier Storage:** Local SQLite persistence resets when a free Hugging Face Space restarts.
                    """
                )

    return demo


if __name__ == "__main__":
    app = create_app()
    host = os.getenv("APP_HOST") or os.getenv("GRADIO_SERVER_NAME") or None
    port = int(os.getenv("APP_PORT") or os.getenv("GRADIO_SERVER_PORT") or "7860")
    app.launch(
        server_name=host,
        server_port=port,
        show_error=True,
        theme=build_theme(),
        css=CUSTOM_CSS,
    )
