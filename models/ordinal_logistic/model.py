"""Ordinal logistic-style model for Low / Moderate / High MIMO_SCORE tiers."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from models.common import (
    COMPARISON_DIR,
    MODEL_ROOT,
    NHANES_PATH,
    TIER_ORDER,
    fit_binary_logistic,
    fit_preprocessor,
    load_nhanes,
    multiclass_confusion,
    multiclass_metrics,
    plot_confusion_matrix,
    plot_probability_by_tier,
    plot_tier_distribution,
    predict_binary_logistic,
    save_json,
    save_predictions,
    stratified_split,
    transform_features,
    update_model_comparison,
)


OUT_DIR = MODEL_ROOT / "ordinal_logistic"


def fit_ordinal_model(
    input_path: Path = NHANES_PATH,
    out_dir: Path = OUT_DIR,
    test_size: float = 0.25,
    seed: int = 42,
) -> dict:
    df, raw_x, y, features = load_nhanes(input_path)
    train_idx, test_idx = stratified_split(y, test_size=test_size, seed=seed)
    medians, means, stds = fit_preprocessor(raw_x, train_idx)
    x = transform_features(raw_x, medians, means, stds)

    weights_gt_low = fit_binary_logistic(x[train_idx], (y[train_idx] > 0).astype(int))
    weights_gt_moderate = fit_binary_logistic(x[train_idx], (y[train_idx] > 1).astype(int))

    p_gt_low = predict_binary_logistic(x, weights_gt_low)
    p_gt_moderate = np.minimum(predict_binary_logistic(x, weights_gt_moderate), p_gt_low)
    probs = np.column_stack(
        [
            1 - p_gt_low,
            p_gt_low - p_gt_moderate,
            p_gt_moderate,
        ]
    )
    probs = np.clip(probs, 1e-8, 1)
    probs = probs / probs.sum(axis=1, keepdims=True)
    y_pred = probs.argmax(axis=1)

    out_dir.mkdir(parents=True, exist_ok=True)
    pred_path = out_dir / "ordinal_predictions.csv"
    save_predictions(pred_path, df, y_pred, probs, prefix="ordinal")

    metrics = multiclass_metrics(y[test_idx], y_pred[test_idx], probs[test_idx])
    matrix = multiclass_confusion(y, y_pred)
    pd.DataFrame(matrix, index=TIER_ORDER, columns=TIER_ORDER).to_csv(
        out_dir / "ordinal_confusion_matrix.csv"
    )

    coef_rows = []
    for i, (col, label) in enumerate(features, start=1):
        coef_rows.append(
            {
                "feature": col,
                "label": label,
                "coefficient_low_vs_higher": round(float(weights_gt_low[i]), 6),
                "coefficient_high_vs_lower": round(float(weights_gt_moderate[i]), 6),
            }
        )
    coefficients = pd.DataFrame(coef_rows)
    coefficients["max_abs_coefficient"] = coefficients[
        ["coefficient_low_vs_higher", "coefficient_high_vs_lower"]
    ].abs().max(axis=1)
    coefficients = coefficients.sort_values("max_abs_coefficient", ascending=False)
    coefficients.to_csv(out_dir / "ordinal_coefficients.csv", index=False)

    summary = {
        "model": "ordinal_logistic",
        "target": "rule_based_low_moderate_high_tier",
        "rows": int(len(df)),
        "train_rows": int(len(train_idx)),
        "test_rows": int(len(test_idx)),
        "feature_count": len(features),
        "metrics": metrics,
        "outputs": {
            "predictions": str(pred_path),
            "coefficients": str(out_dir / "ordinal_coefficients.csv"),
            "confusion_matrix": str(out_dir / "ordinal_confusion_matrix.csv"),
        },
        "clinical_outcome_warning": (
            "This model predicts the current rule-based MIMO_SCORE tiers, "
            "not future cardiovascular events."
        ),
    }
    save_json(out_dir / "ordinal_model_summary.json", summary)

    plot_confusion_matrix(matrix, "Ordinal Logistic Tier Confusion Matrix", out_dir / "ordinal_confusion_matrix.png")
    plot_tier_distribution(y, y_pred, "Ordinal Logistic Tier Distribution", out_dir / "ordinal_tier_distribution.png")
    plot_probability_by_tier(df, probs, "Ordinal Logistic High-Risk Probability", out_dir / "ordinal_probability_by_rule_tier.png")
    plot_coefficients(coefficients, out_dir / "ordinal_coefficients.png")

    update_model_comparison(
        {
            "model": "ordinal_logistic",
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


def plot_coefficients(coefficients: pd.DataFrame, path: Path) -> None:
    top = coefficients.head(12).sort_values("max_abs_coefficient")
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(top["label"], top["coefficient_high_vs_lower"], color="#D85A30", label="High vs lower")
    ax.barh(
        top["label"],
        top["coefficient_low_vs_higher"],
        color="#185FA5",
        alpha=0.65,
        label="Above low",
    )
    ax.axvline(0, color="#333333", linewidth=0.8)
    ax.set_xlabel("Standardized coefficient")
    ax.set_title("Ordinal Logistic Coefficients")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train ordinal logistic MIMO_SCORE model")
    parser.add_argument("--input", type=Path, default=NHANES_PATH)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--test-size", type=float, default=0.25)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    summary = fit_ordinal_model(args.input, args.out_dir, args.test_size, args.seed)
    print(f"Ordinal logistic outputs saved -> {args.out_dir}")
    print(summary["metrics"])


if __name__ == "__main__":
    main()
