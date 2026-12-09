"""Model evaluation, calibration diagnostics, and plot generation for PhishGuard AI."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def evaluate_binary_classifier(
    model: Any,
    X: Any,
    y_true: np.ndarray,
) -> tuple[dict[str, float | int], np.ndarray, np.ndarray]:
    """Evaluate a fitted binary classifier without touching training state."""
    t0 = time.perf_counter()
    y_prob = model.predict_proba(X)[:, 1]
    y_pred = (y_prob >= 0.5).astype(int)
    elapsed_sec = max(time.perf_counter() - t0, 1e-9)

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))

    fpr = fp / max(fp + tn, 1)
    fnr = fn / max(fn + tp, 1)

    metrics: dict[str, float | int] = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 6),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 6),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 6),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 6),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 6),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 6),
        "false_positive_rate": round(float(fpr), 6),
        "false_negative_rate": round(float(fnr), 6),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
        "inference_time_sec": round(elapsed_sec, 6),
        "inference_ms_per_1k": round((elapsed_sec / max(len(y_true), 1)) * 1000.0 * 1000.0, 4),
    }
    return metrics, y_pred, y_prob


def save_confusion_matrix_plot(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    title: str,
    output_path: Path,
) -> Path:
    """Render and save a clean confusion matrix heatmap PNG."""
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    fig, ax = plt.subplots(figsize=(5.2, 4.4), dpi=140)
    im = ax.imshow(cm, interpolation="nearest", cmap="Blues")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    classes = ["Legitimate (0)", "Phishing (1)"]
    ax.set(
        xticks=np.arange(2),
        yticks=np.arange(2),
        xticklabels=classes,
        yticklabels=classes,
        ylabel="Actual Class",
        xlabel="Predicted Class",
        title=title,
    )
    thresh = cm.max() / 2.0 if cm.size else 0.0
    for i in range(2):
        for j in range(2):
            ax.text(
                j,
                i,
                f"{cm[i, j]:,}",
                ha="center",
                va="center",
                color="white" if cm[i, j] > thresh else "#0F172A",
                fontsize=11,
                fontweight="bold",
            )
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path)
    plt.close(fig)
    return output_path


def save_roc_curve_plot(
    roc_entries: list[tuple[str, np.ndarray, np.ndarray, float]],
    output_path: Path,
    title: str = "ROC Curve Comparison",
) -> Path:
    """Render and save ROC curves for one or more models."""
    fig, ax = plt.subplots(figsize=(6.4, 4.8), dpi=140)
    for label, y_true, y_prob, auc_val in roc_entries:
        fpr, tpr, _ = roc_curve(y_true, y_prob)
        ax.plot(fpr, tpr, linewidth=2.0, label=f"{label} (AUC = {auc_val:.4f})")

    ax.plot([0, 1], [0, 1], linestyle="--", color="#64748B", linewidth=1.2, label="Random Baseline")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate (Phishing Recall)")
    ax.set_title(title)
    ax.legend(loc="lower right", fontsize=8.5)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path)
    plt.close(fig)
    return output_path


def save_calibration_plot(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    model_name: str,
    brier: float,
    output_path: Path,
) -> Path:
    """Render reliability diagram comparing predicted phishing probability vs observed rate."""
    prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=10, strategy="uniform")
    fig, ax = plt.subplots(figsize=(5.6, 4.5), dpi=140)
    ax.plot([0, 1], [0, 1], linestyle="--", color="#64748B", label="Perfectly Calibrated")
    ax.plot(
        prob_pred,
        prob_true,
        marker="o",
        linewidth=2.0,
        color="#2563EB",
        label=f"{model_name} (Brier = {brier:.4f})",
    )
    ax.set_xlabel("Mean Predicted Phishing Probability")
    ax.set_ylabel("Observed Phishing Fraction")
    ax.set_title(f"Probability Calibration Curve – {model_name}")
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path)
    plt.close(fig)
    return output_path


def extract_feature_importance(model: Any, feature_names: list[str]) -> list[tuple[str, float]]:
    """Extract normalized global feature importances from a fitted estimator or Pipeline."""
    estimator = model
    if hasattr(model, "named_steps"):
        estimator = list(model.named_steps.values())[-1]

    if hasattr(estimator, "feature_importances_"):
        raw = np.asarray(estimator.feature_importances_, dtype=float)
    elif hasattr(estimator, "coef_"):
        raw = np.abs(np.asarray(estimator.coef_, dtype=float)).ravel()
    elif hasattr(estimator, "calibrated_classifiers_"):
        coefs = [
            np.abs(np.asarray(cc.estimator.coef_, dtype=float)).ravel()
            for cc in estimator.calibrated_classifiers_
            if hasattr(cc.estimator, "coef_")
        ]
        raw = np.mean(coefs, axis=0) if coefs else np.zeros(len(feature_names))
    else:
        raw = np.zeros(len(feature_names))

    total = float(raw.sum())
    norm = raw / total if total > 0 else raw
    pairs = sorted(
        zip(feature_names, norm.tolist()),
        key=lambda item: item[1],
        reverse=True,
    )
    return [(name, round(float(score), 6)) for name, score in pairs]


def save_feature_importance_plot(
    importances: list[tuple[str, float]],
    model_name: str,
    output_path: Path,
    top_n: int = 15,
) -> Path:
    """Save horizontal bar chart of top global feature importances."""
    top = importances[:top_n][::-1]
    names = [item[0] for item in top]
    scores = [item[1] for item in top]

    fig, ax = plt.subplots(figsize=(6.8, 5.0), dpi=140)
    ax.barh(names, scores, color="#1D4ED8")
    ax.set_xlabel("Normalized Relative Importance")
    ax.set_title(f"Top {len(top)} Feature Importances – {model_name}")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path)
    plt.close(fig)
    return output_path
