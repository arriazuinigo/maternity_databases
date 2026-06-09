"""Calibrated gradient boosting model for MIMO_SCORE tier comparison."""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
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
    stratified_three_way_split,
    transform_features,
    update_model_comparison,
)


OUT_DIR = MODEL_ROOT / "gradient_boosting"


@dataclass
class Stump:
    class_idx: int
    feature_idx: int
    threshold: float
    left_value: float
    right_value: float
    gain: float


class MulticlassStumpBoosting:
    def __init__(
        self,
        n_estimators: int = 80,
        learning_rate: float = 0.08,
        max_thresholds: int = 12,
    ) -> None:
        self.n_estimators = n_estimators
        self.learning_rate = learning_rate
        self.max_thresholds = max_thresholds
        self.initial_logits: np.ndarray | None = None
        self.stumps: list[Stump] = []

    def _thresholds(self, x_col: np.ndarray) -> np.ndarray:
        quantiles = np.linspace(0.05, 0.95, self.max_thresholds)
        values = np.quantile(x_col, quantiles)
        return np.unique(values)

    def _best_stump(self, x: np.ndarray, residual: np.ndarray, class_idx: int) -> Stump:
        base_mean = residual.mean()
        base_sse = float(((residual - base_mean) ** 2).sum())
        best = Stump(class_idx, 0, 0.0, base_mean, base_mean, 0.0)
        n_features = x.shape[1]

        for feature_idx in range(n_features):
            col = x[:, feature_idx]
            for threshold in self._thresholds(col):
                left = col <= threshold
                right = ~left
                if left.sum() < 20 or right.sum() < 20:
                    continue
                left_value = residual[left].mean()
                right_value = residual[right].mean()
                sse = float(((residual[left] - left_value) ** 2).sum())
                sse += float(((residual[right] - right_value) ** 2).sum())
                gain = base_sse - sse
                if gain > best.gain:
                    best = Stump(
                        class_idx=class_idx,
                        feature_idx=feature_idx,
                        threshold=float(threshold),
                        left_value=float(left_value),
                        right_value=float(right_value),
                        gain=float(gain),
                    )
        return best

    def fit(self, x: np.ndarray, y: np.ndarray) -> "MulticlassStumpBoosting":
        y_one = one_hot(y, 3)
        priors = np.clip(y_one.mean(axis=0), 1e-6, 1)
        self.initial_logits = np.log(priors)
        logits = np.tile(self.initial_logits, (len(x), 1))

        for _ in range(self.n_estimators):
            probs = softmax(logits)
            residuals = y_one - probs
            for class_idx in range(3):
                stump = self._best_stump(x, residuals[:, class_idx], class_idx)
                self.stumps.append(stump)
                update = np.where(
                    x[:, stump.feature_idx] <= stump.threshold,
                    stump.left_value,
                    stump.right_value,
                )
                logits[:, class_idx] += self.learning_rate * update
        return self

    def decision_function(self, x: np.ndarray) -> np.ndarray:
        if self.initial_logits is None:
            raise RuntimeError("Model is not fitted.")
        logits = np.tile(self.initial_logits, (len(x), 1))
        for stump in self.stumps:
            update = np.where(
                x[:, stump.feature_idx] <= stump.threshold,
                stump.left_value,
                stump.right_value,
            )
            logits[:, stump.class_idx] += self.learning_rate * update
        return logits


def nll(y: np.ndarray, probs: np.ndarray) -> float:
    return float(-np.log(np.clip(probs[np.arange(len(y)), y], 1e-12, 1)).mean())


def best_temperature(logits: np.ndarray, y: np.ndarray) -> float:
    grid = np.linspace(0.4, 3.0, 80)
    scores = [(temp, nll(y, softmax(logits, temp))) for temp in grid]
    return float(min(scores, key=lambda item: item[1])[0])


def feature_importance(model: MulticlassStumpBoosting, features: list[tuple[str, str]]) -> pd.DataFrame:
    rows = []
    for idx, (col, label) in enumerate(features):
        gains = [stump.gain for stump in model.stumps if stump.feature_idx == idx]
        rows.append(
            {
                "feature": col,
                "label": label,
                "split_count": len(gains),
                "total_gain": round(float(np.sum(gains)), 6),
                "mean_gain": round(float(np.mean(gains)) if gains else 0, 6),
            }
        )
    return pd.DataFrame(rows).sort_values("total_gain", ascending=False)


def fit_gradient_boosting(
    input_path: Path = NHANES_PATH,
    out_dir: Path = OUT_DIR,
    seed: int = 42,
    n_estimators: int = 80,
    learning_rate: float = 0.08,
) -> dict:
    df, raw_x, y, features = load_nhanes(input_path)
    train_idx, cal_idx, test_idx = stratified_three_way_split(y, seed=seed)
    medians, means, stds = fit_preprocessor(raw_x, train_idx)
    x = transform_features(raw_x, medians, means, stds)

    model = MulticlassStumpBoosting(n_estimators=n_estimators, learning_rate=learning_rate)
    model.fit(x[train_idx], y[train_idx])
    cal_logits = model.decision_function(x[cal_idx])
    temperature = best_temperature(cal_logits, y[cal_idx])
    probs = softmax(model.decision_function(x), temperature)
    y_pred = probs.argmax(axis=1)

    out_dir.mkdir(parents=True, exist_ok=True)
    save_predictions(out_dir / "gradient_boosting_predictions.csv", df, y_pred, probs, "gb")

    metrics = multiclass_metrics(y[test_idx], y_pred[test_idx], probs[test_idx])
    matrix = multiclass_confusion(y, y_pred)
    pd.DataFrame(matrix, index=TIER_ORDER, columns=TIER_ORDER).to_csv(
        out_dir / "gradient_boosting_confusion_matrix.csv"
    )
    importance = feature_importance(model, features)
    importance.to_csv(out_dir / "gradient_boosting_feature_importance.csv", index=False)
    with open(out_dir / "gradient_boosting_stumps.json", "w") as f:
        json.dump([stump.__dict__ for stump in model.stumps], f, indent=2)

    summary = {
        "model": "calibrated_gradient_boosting",
        "target": "rule_based_low_moderate_high_tier",
        "rows": int(len(df)),
        "train_rows": int(len(train_idx)),
        "calibration_rows": int(len(cal_idx)),
        "test_rows": int(len(test_idx)),
        "feature_count": len(features),
        "n_estimators": n_estimators,
        "learning_rate": learning_rate,
        "temperature": round(temperature, 6),
        "metrics": metrics,
        "clinical_outcome_warning": (
            "This model predicts the current rule-based MIMO_SCORE tiers, "
            "not future cardiovascular events."
        ),
    }
    save_json(out_dir / "gradient_boosting_summary.json", summary)

    plot_confusion_matrix(matrix, "Calibrated Gradient Boosting Confusion Matrix", out_dir / "gradient_boosting_confusion_matrix.png")
    plot_tier_distribution(y, y_pred, "Calibrated Gradient Boosting Tier Distribution", out_dir / "gradient_boosting_tier_distribution.png")
    plot_probability_by_tier(df, probs, "Gradient Boosting High-Risk Probability", out_dir / "gradient_boosting_probability_by_rule_tier.png")
    plot_feature_importance(importance, out_dir / "gradient_boosting_feature_importance.png")

    update_model_comparison(
        {
            "model": "calibrated_gradient_boosting",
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


def plot_feature_importance(importance: pd.DataFrame, path: Path) -> None:
    top = importance.head(12).sort_values("total_gain")
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(top["label"], top["total_gain"], color="#D85A30")
    ax.set_xlabel("Total squared-error gain")
    ax.set_title("Gradient Boosting Feature Importance")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train calibrated gradient boosting MIMO_SCORE model")
    parser.add_argument("--input", type=Path, default=NHANES_PATH)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n-estimators", type=int, default=80)
    parser.add_argument("--learning-rate", type=float, default=0.08)
    args = parser.parse_args()

    summary = fit_gradient_boosting(
        input_path=args.input,
        out_dir=args.out_dir,
        seed=args.seed,
        n_estimators=args.n_estimators,
        learning_rate=args.learning_rate,
    )
    print(f"Gradient boosting outputs saved -> {args.out_dir}")
    print(summary["metrics"])


if __name__ == "__main__":
    main()
