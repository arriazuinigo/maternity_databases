"""Explainable GAM-like additive model for MIMO_SCORE tier comparison."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from models.common import (
    BINARY_FEATURES,
    MODEL_ROOT,
    NHANES_PATH,
    TIER_ORDER,
    fit_preprocessor,
    load_nhanes,
    multiclass_confusion,
    multiclass_metrics,
    one_hot,
    plot_confusion_matrix,
    plot_probability_by_tier,
    plot_tier_distribution,
    save_json,
    save_predictions,
    softmax,
    stratified_split,
    update_model_comparison,
)


OUT_DIR = MODEL_ROOT / "explainable_gam"


def fit_bin_edges(raw_x: pd.DataFrame, train_idx: np.ndarray, max_bins: int = 6) -> dict[str, np.ndarray]:
    edges: dict[str, np.ndarray] = {}
    train = raw_x.iloc[train_idx]
    for col in raw_x.columns:
        values = pd.to_numeric(train[col], errors="coerce").dropna()
        if col in BINARY_FEATURES or values.nunique() <= 2:
            edges[col] = np.array([0.5])
            continue
        quantiles = np.linspace(0, 1, max_bins + 1)[1:-1]
        edges[col] = np.unique(np.quantile(values, quantiles))
    return edges


def encode_bins(raw_x: pd.DataFrame, medians: pd.Series, edges: dict[str, np.ndarray]) -> tuple[np.ndarray, list[dict]]:
    columns: list[np.ndarray] = []
    metadata: list[dict] = []
    for col, col_edges in edges.items():
        values = pd.to_numeric(raw_x[col], errors="coerce").fillna(medians[col]).to_numpy()
        bins = np.digitize(values, col_edges)
        n_bins = len(col_edges) + 1
        for bin_idx in range(n_bins):
            columns.append((bins == bin_idx).astype(float))
            metadata.append(
                {
                    "feature": col,
                    "bin_index": bin_idx,
                    "bin_label": bin_label(col_edges, bin_idx),
                }
            )
    return np.column_stack(columns), metadata


def bin_label(edges: np.ndarray, idx: int) -> str:
    if len(edges) == 1 and np.isclose(edges[0], 0.5):
        return "0" if idx == 0 else "1"
    if idx == 0:
        return f"<= {edges[0]:.2f}"
    if idx == len(edges):
        return f"> {edges[-1]:.2f}"
    return f"{edges[idx - 1]:.2f} to {edges[idx]:.2f}"


def fit_softmax_additive(
    x: np.ndarray,
    y: np.ndarray,
    learning_rate: float = 0.2,
    max_iter: int = 2500,
    l2: float = 0.1,
) -> tuple[np.ndarray, np.ndarray]:
    y_one = one_hot(y, 3)
    priors = np.clip(y_one.mean(axis=0), 1e-6, 1)
    intercept = np.log(priors)
    weights = np.zeros((x.shape[1], 3))

    for _ in range(max_iter):
        logits = intercept + x @ weights
        probs = softmax(logits)
        residual = probs - y_one
        grad_intercept = residual.mean(axis=0)
        grad_weights = x.T @ residual / len(x)
        grad_weights += (l2 / len(x)) * weights
        intercept -= learning_rate * grad_intercept
        weights -= learning_rate * grad_weights
        weights -= weights.mean(axis=1, keepdims=True)
    return intercept, weights


def predict_additive(x: np.ndarray, intercept: np.ndarray, weights: np.ndarray) -> np.ndarray:
    return softmax(intercept + x @ weights)


def feature_importance(weights: np.ndarray, metadata: list[dict], features: list[tuple[str, str]]) -> pd.DataFrame:
    labels = dict(features)
    rows = []
    meta = pd.DataFrame(metadata)
    for feature in meta["feature"].unique():
        idx = meta.index[meta["feature"] == feature].to_numpy()
        rows.append(
            {
                "feature": feature,
                "label": labels.get(feature, feature),
                "importance": round(float(np.abs(weights[idx]).sum()), 6),
                "bin_count": len(idx),
            }
        )
    return pd.DataFrame(rows).sort_values("importance", ascending=False)


def coefficient_table(weights: np.ndarray, metadata: list[dict], features: list[tuple[str, str]]) -> pd.DataFrame:
    labels = dict(features)
    rows = []
    for idx, item in enumerate(metadata):
        row = {
            "feature": item["feature"],
            "label": labels.get(item["feature"], item["feature"]),
            "bin_index": item["bin_index"],
            "bin_label": item["bin_label"],
        }
        for class_idx, tier in enumerate(TIER_ORDER):
            row[f"contribution_{tier.lower()}"] = round(float(weights[idx, class_idx]), 6)
        rows.append(row)
    return pd.DataFrame(rows)


def fit_gam_model(
    input_path: Path = NHANES_PATH,
    out_dir: Path = OUT_DIR,
    test_size: float = 0.25,
    seed: int = 42,
) -> dict:
    df, raw_x, y, features = load_nhanes(input_path)
    train_idx, test_idx = stratified_split(y, test_size=test_size, seed=seed)
    medians, _, _ = fit_preprocessor(raw_x, train_idx)
    edges = fit_bin_edges(raw_x, train_idx)
    x, metadata = encode_bins(raw_x, medians, edges)

    intercept, weights = fit_softmax_additive(x[train_idx], y[train_idx])
    probs = predict_additive(x, intercept, weights)
    y_pred = probs.argmax(axis=1)

    out_dir.mkdir(parents=True, exist_ok=True)
    save_predictions(out_dir / "gam_predictions.csv", df, y_pred, probs, "gam")

    metrics = multiclass_metrics(y[test_idx], y_pred[test_idx], probs[test_idx])
    matrix = multiclass_confusion(y, y_pred)
    pd.DataFrame(matrix, index=TIER_ORDER, columns=TIER_ORDER).to_csv(out_dir / "gam_confusion_matrix.csv")

    importance = feature_importance(weights, metadata, features)
    importance.to_csv(out_dir / "gam_feature_importance.csv", index=False)
    coefficients = coefficient_table(weights, metadata, features)
    coefficients.to_csv(out_dir / "gam_bin_contributions.csv", index=False)

    summary = {
        "model": "explainable_gam",
        "target": "rule_based_low_moderate_high_tier",
        "rows": int(len(df)),
        "train_rows": int(len(train_idx)),
        "test_rows": int(len(test_idx)),
        "feature_count": len(features),
        "expanded_bin_features": int(x.shape[1]),
        "metrics": metrics,
        "clinical_outcome_warning": (
            "This model predicts the current rule-based MIMO_SCORE tiers, "
            "not future cardiovascular events."
        ),
    }
    save_json(out_dir / "gam_summary.json", summary)

    plot_confusion_matrix(matrix, "Explainable GAM Confusion Matrix", out_dir / "gam_confusion_matrix.png")
    plot_tier_distribution(y, y_pred, "Explainable GAM Tier Distribution", out_dir / "gam_tier_distribution.png")
    plot_probability_by_tier(df, probs, "Explainable GAM High-Risk Probability", out_dir / "gam_probability_by_rule_tier.png")
    plot_importance(importance, out_dir / "gam_feature_importance.png")
    plot_top_shapes(coefficients, importance, out_dir / "gam_top_feature_shapes.png")

    update_model_comparison(
        {
            "model": "explainable_gam",
            "target": "rule_based_low_moderate_high_tier",
            "rows": len(df),
            "test_rows": len(test_idx),
            "accuracy": metrics["accuracy"],
            "macro_f1": metrics["macro_f1"],
            "mean_absolute_tier_error": metrics["mean_absolute_tier_error"],
            "brier_score_multiclass": metrics.get("brier_score_multiclass"),
            "output_dir": str(out_dir),
        }
    )
    return summary


def plot_importance(importance: pd.DataFrame, path: Path) -> None:
    top = importance.head(12).sort_values("importance")
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(top["label"], top["importance"], color="#6CAEA3")
    ax.set_xlabel("Sum of absolute additive contributions")
    ax.set_title("Explainable GAM Feature Importance")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_top_shapes(coefficients: pd.DataFrame, importance: pd.DataFrame, path: Path) -> None:
    top_features = importance.head(6)["feature"].tolist()
    fig, axes = plt.subplots(2, 3, figsize=(14, 8))
    axes = axes.ravel()
    for ax, feature in zip(axes, top_features):
        rows = coefficients[coefficients["feature"] == feature].sort_values("bin_index")
        ax.plot(rows["bin_label"], rows["contribution_high"], marker="o", color="#D85A30")
        ax.axhline(0, color="#333333", linewidth=0.8)
        ax.set_title(rows["label"].iloc[0])
        ax.tick_params(axis="x", rotation=35, labelsize=8)
        ax.set_ylabel("High-tier contribution")
        ax.spines[["top", "right"]].set_visible(False)
    for ax in axes[len(top_features):]:
        ax.axis("off")
    fig.suptitle("Top GAM Feature Shapes For High-Risk Tier", fontsize=14, fontweight="bold")
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train explainable GAM-like MIMO_SCORE model")
    parser.add_argument("--input", type=Path, default=NHANES_PATH)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--test-size", type=float, default=0.25)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    summary = fit_gam_model(args.input, args.out_dir, args.test_size, args.seed)
    print(f"Explainable GAM outputs saved -> {args.out_dir}")
    print(summary["metrics"])


if __name__ == "__main__":
    main()
