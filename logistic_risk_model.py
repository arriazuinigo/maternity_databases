"""Train a logistic comparison model for the MIMO_SCORE NHANES risk tier.

This model predicts the current rule-based ``High`` risk tier from extracted
NHANES features. It is a comparison model, not a validated CVD outcome model.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker


NHANES_PATH = Path("MIMO_score_output/nhanes_processed.csv")
OUT_DIR = Path("MIMO_score_output/logistic_model")
COMPARISON_DIR = Path("comparison")

TIER_ORDER = ["Low", "Moderate", "High"]
TIER_COLORS = {"Low": "#1D9E75", "Moderate": "#EF9F27", "High": "#D85A30"}

FEATURES = [
    ("RIDAGEYR", "Age"),
    ("recent_postpartum_12mo", "Recent postpartum <=12 mo"),
    ("gest_dm_hx", "Gestational diabetes history"),
    ("systolic_bp_mean", "Systolic BP"),
    ("diastolic_bp_mean", "Diastolic BP"),
    ("heart_rate_bpm_mean", "Heart rate"),
    ("elevated_heart_rate", "Heart rate >100 bpm"),
    ("hbp_medication_current", "Current HBP medication"),
    ("diabetes_hx", "Diabetes history"),
    ("BMXBMI", "BMI"),
    ("obese", "Obesity"),
    ("LBXTC", "Total cholesterol"),
    ("LBDHDD", "HDL cholesterol"),
    ("dyslipidemia", "Dyslipidemia"),
    ("phq9_score", "PHQ-9 score"),
    ("depression_phq9_moderate", "PHQ-9 depression >=10"),
    ("live_birth_count", "Live birth count"),
    ("months_since_delivery", "Months since delivery"),
]

BINARY_FEATURES = {
    "recent_postpartum_12mo",
    "gest_dm_hx",
    "elevated_heart_rate",
    "hbp_medication_current",
    "diabetes_hx",
    "obese",
    "dyslipidemia",
    "depression_phq9_moderate",
}


def sigmoid(values: np.ndarray) -> np.ndarray:
    values = np.clip(values, -500, 500)
    return 1 / (1 + np.exp(-values))


def stratified_split(y: np.ndarray, test_size: float, seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    train_parts: list[np.ndarray] = []
    test_parts: list[np.ndarray] = []

    for cls in [0, 1]:
        idx = np.where(y == cls)[0]
        rng.shuffle(idx)
        n_test = max(1, int(round(len(idx) * test_size)))
        test_parts.append(idx[:n_test])
        train_parts.append(idx[n_test:])

    train_idx = np.concatenate(train_parts)
    test_idx = np.concatenate(test_parts)
    rng.shuffle(train_idx)
    rng.shuffle(test_idx)
    return train_idx, test_idx


def load_training_frame(path: Path) -> tuple[pd.DataFrame, list[tuple[str, str]]]:
    df = pd.read_csv(path, low_memory=False)
    if "risk_tier" not in df.columns:
        raise ValueError("Input NHANES file must include risk_tier.")

    available = [(col, label) for col, label in FEATURES if col in df.columns]
    if not available:
        raise ValueError("No configured logistic model features were found in the input file.")

    return df, available


def numeric_features(df: pd.DataFrame, features: list[tuple[str, str]]) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for col, _ in features:
        out[col] = pd.to_numeric(df[col], errors="coerce")
    return out


def fit_preprocessor(
    raw_x: pd.DataFrame,
    train_idx: np.ndarray,
) -> tuple[pd.Series, pd.Series, pd.Series]:
    train = raw_x.iloc[train_idx].copy()
    medians = train.median(numeric_only=True).fillna(0)

    for col in raw_x.columns:
        if col in BINARY_FEATURES:
            medians[col] = 0

    imputed = train.fillna(medians)
    means = imputed.mean(numeric_only=True)
    stds = imputed.std(numeric_only=True).replace(0, 1).fillna(1)
    return medians, means, stds


def transform_features(
    raw_x: pd.DataFrame,
    medians: pd.Series,
    means: pd.Series,
    stds: pd.Series,
) -> np.ndarray:
    imputed = raw_x.fillna(medians)
    standardized = (imputed - means) / stds
    return standardized.to_numpy(dtype=float)


def fit_logistic_regression(
    x_train: np.ndarray,
    y_train: np.ndarray,
    learning_rate: float,
    max_iter: int,
    l2: float,
) -> np.ndarray:
    x_design = np.column_stack([np.ones(len(x_train)), x_train])
    weights = np.zeros(x_design.shape[1])

    for _ in range(max_iter):
        probs = sigmoid(x_design @ weights)
        gradient = x_design.T @ (probs - y_train) / len(y_train)
        gradient[1:] += (l2 / len(y_train)) * weights[1:]
        weights -= learning_rate * gradient

    return weights


def predict_probabilities(x: np.ndarray, weights: np.ndarray) -> np.ndarray:
    x_design = np.column_stack([np.ones(len(x)), x])
    return sigmoid(x_design @ weights)


def roc_curve(y_true: np.ndarray, probabilities: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    positives = y_true.sum()
    negatives = len(y_true) - positives
    if positives == 0 or negatives == 0:
        return np.array([0, 1]), np.array([0, 1]), float("nan")

    order = np.argsort(-probabilities)
    y_sorted = y_true[order]
    tpr = np.r_[0, np.cumsum(y_sorted) / positives]
    fpr = np.r_[0, np.cumsum(1 - y_sorted) / negatives]
    auc = float(np.sum((fpr[1:] - fpr[:-1]) * (tpr[1:] + tpr[:-1]) / 2))
    return fpr, tpr, auc


def binary_metrics(y_true: np.ndarray, y_pred: np.ndarray, probabilities: np.ndarray) -> dict:
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    tn = int(((y_true == 0) & (y_pred == 0)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())

    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0
    specificity = tn / (tn + fp) if tn + fp else 0
    accuracy = (tp + tn) / len(y_true) if len(y_true) else 0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
    brier = float(np.mean((probabilities - y_true) ** 2))

    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "sensitivity": round(recall, 4),
        "specificity": round(specificity, 4),
        "f1": round(f1, 4),
        "brier_score": round(brier, 4),
    }


def tier_from_probability(probabilities: np.ndarray, low_threshold: float, high_threshold: float) -> pd.Series:
    return pd.Series(
        np.select(
            [probabilities < low_threshold, probabilities >= high_threshold],
            ["Low", "High"],
            default="Moderate",
        )
    )


def calibration_table(y_true: np.ndarray, probabilities: np.ndarray, bins: int = 10) -> pd.DataFrame:
    df = pd.DataFrame({"target": y_true, "probability": probabilities})
    df["bin"] = pd.qcut(df["probability"], q=bins, duplicates="drop")
    return (
        df.groupby("bin", observed=True)
        .agg(
            n=("target", "size"),
            mean_probability=("probability", "mean"),
            observed_rate=("target", "mean"),
        )
        .reset_index(drop=True)
    )


def save_outputs(
    df: pd.DataFrame,
    features: list[tuple[str, str]],
    weights: np.ndarray,
    medians: pd.Series,
    means: pd.Series,
    stds: pd.Series,
    probabilities: np.ndarray,
    train_idx: np.ndarray,
    test_idx: np.ndarray,
    y: np.ndarray,
    low_threshold: float,
    high_threshold: float,
    out_dir: Path,
    comparison_dir: Path,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    comparison_dir.mkdir(exist_ok=True)

    y_test = y[test_idx]
    probs_test = probabilities[test_idx]
    pred_test = (probs_test >= high_threshold).astype(int)
    fpr, tpr, auc = roc_curve(y_test, probs_test)
    metrics = binary_metrics(y_test, pred_test, probs_test)
    metrics["auc"] = round(auc, 4) if not np.isnan(auc) else None

    rule_score = pd.to_numeric(df["risk_score"], errors="coerce")
    prob_series = pd.Series(probabilities, index=df.index)
    metrics["pearson_probability_vs_rule_score"] = round(float(prob_series.corr(rule_score)), 4)
    metrics["spearman_probability_vs_rule_score"] = round(
        float(prob_series.rank().corr(rule_score.rank())),
        4,
    )

    logistic_tier = tier_from_probability(probabilities, low_threshold, high_threshold)
    scored = df.copy()
    scored["target_rule_high_risk"] = y
    scored["logistic_probability_high"] = probabilities
    scored["logistic_score_0_100"] = (probabilities * 100).round(2)
    scored["logistic_pred_high"] = (probabilities >= high_threshold).astype(int)
    scored["logistic_tier"] = pd.Categorical(logistic_tier, categories=TIER_ORDER, ordered=True)
    scored["logistic_matches_rule_tier"] = scored["logistic_tier"].astype(str) == scored["risk_tier"].astype(str)
    scored_path = out_dir / "logistic_scored_nhanes.csv"
    scored.to_csv(scored_path, index=False)

    coef_rows = []
    for i, (col, label) in enumerate(features, start=1):
        coef = float(weights[i])
        coef_rows.append(
            {
                "feature": col,
                "label": label,
                "coefficient_standardized": round(coef, 6),
                "odds_ratio_per_sd": round(float(np.exp(np.clip(coef, -20, 20))), 4),
                "median_imputation": round(float(medians[col]), 4),
                "training_mean": round(float(means[col]), 4),
                "training_std": round(float(stds[col]), 4),
            }
        )
    coefficients = pd.DataFrame(coef_rows).sort_values(
        "coefficient_standardized",
        key=lambda s: s.abs(),
        ascending=False,
    )
    coefficients.to_csv(out_dir / "logistic_model_coefficients.csv", index=False)

    calib = calibration_table(y_test, probs_test)
    calib.to_csv(out_dir / "logistic_calibration_table.csv", index=False)

    tier_compare = pd.DataFrame(
        {
            "rule_tier": pd.Categorical(df["risk_tier"], categories=TIER_ORDER, ordered=True),
            "logistic_tier": pd.Categorical(logistic_tier, categories=TIER_ORDER, ordered=True),
        }
    )
    tier_matrix = pd.crosstab(tier_compare["rule_tier"], tier_compare["logistic_tier"])
    tier_matrix.to_csv(out_dir / "logistic_vs_rule_tier_matrix.csv")

    comparison = pd.DataFrame(
        [
            {
                "model": "logistic_regression",
                "target": "rule_based_high_risk_tier",
                "rows": len(df),
                "train_rows": len(train_idx),
                "test_rows": len(test_idx),
                "feature_count": len(features),
                "auc_test": metrics["auc"],
                "brier_score_test": metrics["brier_score"],
                "accuracy_test": metrics["accuracy"],
                "precision_test": metrics["precision"],
                "sensitivity_test": metrics["sensitivity"],
                "specificity_test": metrics["specificity"],
                "f1_test": metrics["f1"],
                "pearson_probability_vs_rule_score": metrics["pearson_probability_vs_rule_score"],
                "spearman_probability_vs_rule_score": metrics["spearman_probability_vs_rule_score"],
                "low_tier_probability_threshold": round(float(low_threshold), 6),
                "high_tier_probability_threshold": round(float(high_threshold), 6),
                "notes": (
                    "Compares a logistic model to the current rule-based MIMO_SCORE tier. "
                    "The target is not a true future CVD outcome."
                ),
            }
        ]
    )
    comparison.to_csv(comparison_dir / "logistic_vs_rule_score_comparison.csv", index=False)

    summary = {
        "model": "logistic_regression",
        "target": "risk_tier == High from the current rule-based MIMO_SCORE",
        "clinical_outcome_warning": (
            "This model predicts the existing rule-based high-risk tier. "
            "It is not trained on future cardiovascular events."
        ),
        "rows": int(len(df)),
        "train_rows": int(len(train_idx)),
        "test_rows": int(len(test_idx)),
        "features": [{"column": col, "label": label} for col, label in features],
        "intercept": round(float(weights[0]), 6),
        "low_tier_probability_threshold": round(float(low_threshold), 6),
        "high_tier_probability_threshold": round(float(high_threshold), 6),
        "test_metrics": metrics,
        "outputs": {
            "scored_rows": str(scored_path),
            "coefficients": str(out_dir / "logistic_model_coefficients.csv"),
            "comparison": str(comparison_dir / "logistic_vs_rule_score_comparison.csv"),
        },
    }
    with open(out_dir / "logistic_model_summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)

    write_report(summary, coefficients, tier_matrix, out_dir)
    plot_outputs(scored, coefficients, calib, tier_matrix, fpr, tpr, metrics, out_dir)
    return summary


def write_report(
    summary: dict,
    coefficients: pd.DataFrame,
    tier_matrix: pd.DataFrame,
    out_dir: Path,
) -> None:
    top = coefficients.head(8)
    lines = [
        "# Logistic Risk Model Comparison",
        "",
        "This model predicts the current rule-based `High` MIMO_SCORE tier from NHANES features.",
        "It is a comparison model, not a validated future CVD outcome model.",
        "",
        "## Test Metrics",
        "",
    ]
    for key, value in summary["test_metrics"].items():
        lines.append(f"- {key}: {value}")

    lines.extend(["", "## Strongest Standardized Coefficients", ""])
    for row in top.to_dict(orient="records"):
        lines.append(
            f"- {row['label']}: coefficient {row['coefficient_standardized']}, "
            f"OR per SD {row['odds_ratio_per_sd']}"
        )

    lines.extend(["", "## Rule Tier vs Logistic Tier", "", "```text", tier_matrix.to_string(), "```"])
    lines.extend(
        [
            "",
            "## Generated Images",
            "",
            "- `logistic_roc_curve.png`",
            "- `logistic_calibration_curve.png`",
            "- `logistic_coefficients.png`",
            "- `logistic_probability_by_rule_tier.png`",
            "- `logistic_rule_score_scatter.png`",
            "- `logistic_confusion_matrix.png`",
            "- `logistic_tier_distribution_comparison.png`",
        ]
    )
    (out_dir / "logistic_model_report.md").write_text("\n".join(lines))


def plot_outputs(
    scored: pd.DataFrame,
    coefficients: pd.DataFrame,
    calibration: pd.DataFrame,
    tier_matrix: pd.DataFrame,
    fpr: np.ndarray,
    tpr: np.ndarray,
    metrics: dict,
    out_dir: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.plot(fpr, tpr, color="#185FA5", linewidth=2, label=f"AUC = {metrics['auc']}")
    ax.plot([0, 1], [0, 1], color="#777777", linestyle="--", linewidth=1)
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.set_title("Logistic Model ROC Curve")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "logistic_roc_curve.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 5))
    ax.plot(
        calibration["mean_probability"],
        calibration["observed_rate"],
        marker="o",
        color="#6CAEA3",
        linewidth=2,
    )
    ax.plot([0, 1], [0, 1], color="#777777", linestyle="--", linewidth=1)
    ax.set_xlabel("Mean predicted probability")
    ax.set_ylabel("Observed high-risk rate")
    ax.set_title("Logistic Model Calibration")
    ax.xaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "logistic_calibration_curve.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    ordered = coefficients.sort_values("coefficient_standardized")
    fig, ax = plt.subplots(figsize=(9, 7))
    colors = np.where(ordered["coefficient_standardized"] >= 0, "#D85A30", "#185FA5")
    ax.barh(ordered["label"], ordered["coefficient_standardized"], color=colors)
    ax.axvline(0, color="#333333", linewidth=0.8)
    ax.set_xlabel("Standardized coefficient")
    ax.set_title("Logistic Model Feature Coefficients")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "logistic_coefficients.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5))
    data = [
        scored.loc[scored["risk_tier"] == tier, "logistic_probability_high"].dropna()
        for tier in TIER_ORDER
    ]
    boxes = ax.boxplot(data, tick_labels=TIER_ORDER, patch_artist=True, showfliers=False)
    for patch, tier in zip(boxes["boxes"], TIER_ORDER):
        patch.set_facecolor(TIER_COLORS[tier])
        patch.set_alpha(0.75)
    ax.set_ylabel("Predicted probability of rule-based high risk")
    ax.set_title("Logistic Probability By Rule Tier")
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "logistic_probability_by_rule_tier.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 5))
    x = pd.to_numeric(scored["risk_score"], errors="coerce")
    y = scored["logistic_probability_high"]
    ax.scatter(x, y, s=14, alpha=0.35, color="#185FA5", edgecolors="none")
    ax.set_xlabel("Rule-based MIMO_SCORE")
    ax.set_ylabel("Logistic probability of high risk")
    ax.set_title("Rule Score vs Logistic Probability")
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "logistic_rule_score_scatter.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    cm = np.array([[metrics["tn"], metrics["fp"]], [metrics["fn"], metrics["tp"]]])
    fig, ax = plt.subplots(figsize=(5, 4.5))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Pred not high", "Pred high"])
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Rule not high", "Rule high"])
    ax.set_title("High-Risk Confusion Matrix")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", color="#111111")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(out_dir / "logistic_confusion_matrix.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    rule_counts = scored["risk_tier"].value_counts().reindex(TIER_ORDER).fillna(0)
    logistic_counts = scored["logistic_tier"].value_counts().reindex(TIER_ORDER).fillna(0)
    fig, ax = plt.subplots(figsize=(7, 5))
    xloc = np.arange(len(TIER_ORDER))
    width = 0.36
    ax.bar(xloc - width / 2, rule_counts.values, width, label="Rule score", color="#8FBAD9")
    ax.bar(xloc + width / 2, logistic_counts.values, width, label="Logistic model", color="#D6A441")
    ax.set_xticks(xloc)
    ax.set_xticklabels(TIER_ORDER)
    ax.set_ylabel("Rows")
    ax.set_title("Risk Tier Distribution Comparison")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out_dir / "logistic_tier_distribution_comparison.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


def run_logistic_model(
    input_path: Path = NHANES_PATH,
    out_dir: Path = OUT_DIR,
    comparison_dir: Path = COMPARISON_DIR,
    test_size: float = 0.25,
    seed: int = 42,
    learning_rate: float = 0.08,
    max_iter: int = 6000,
    l2: float = 1.0,
) -> dict:
    df, features = load_training_frame(input_path)
    raw_x = numeric_features(df, features)
    y = (df["risk_tier"].astype(str) == "High").astype(int).to_numpy()

    train_idx, test_idx = stratified_split(y, test_size=test_size, seed=seed)
    medians, means, stds = fit_preprocessor(raw_x, train_idx)
    x_all = transform_features(raw_x, medians, means, stds)
    weights = fit_logistic_regression(
        x_train=x_all[train_idx],
        y_train=y[train_idx],
        learning_rate=learning_rate,
        max_iter=max_iter,
        l2=l2,
    )
    probabilities = predict_probabilities(x_all, weights)

    train_probs = probabilities[train_idx]
    train_tiers = df.iloc[train_idx]["risk_tier"].astype(str)
    low_share = float((train_tiers == "Low").mean())
    high_share = float((train_tiers == "High").mean())
    low_threshold = float(np.quantile(train_probs, low_share))
    high_threshold = float(np.quantile(train_probs, 1 - high_share))

    return save_outputs(
        df=df,
        features=features,
        weights=weights,
        medians=medians,
        means=means,
        stds=stds,
        probabilities=probabilities,
        train_idx=train_idx,
        test_idx=test_idx,
        y=y,
        low_threshold=low_threshold,
        high_threshold=high_threshold,
        out_dir=out_dir,
        comparison_dir=comparison_dir,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Train logistic MIMO_SCORE comparison model")
    parser.add_argument("--input", type=Path, default=NHANES_PATH, help="Processed NHANES CSV")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR, help="Model output directory")
    parser.add_argument(
        "--comparison-dir",
        type=Path,
        default=COMPARISON_DIR,
        help="Comparison output directory",
    )
    parser.add_argument("--test-size", type=float, default=0.25, help="Holdout test fraction")
    parser.add_argument("--seed", type=int, default=42, help="Random seed")
    parser.add_argument("--learning-rate", type=float, default=0.08, help="Gradient descent rate")
    parser.add_argument("--max-iter", type=int, default=6000, help="Gradient descent iterations")
    parser.add_argument("--l2", type=float, default=1.0, help="L2 regularization strength")
    args = parser.parse_args()

    summary = run_logistic_model(
        input_path=args.input,
        out_dir=args.out_dir,
        comparison_dir=args.comparison_dir,
        test_size=args.test_size,
        seed=args.seed,
        learning_rate=args.learning_rate,
        max_iter=args.max_iter,
        l2=args.l2,
    )
    print(f"Logistic model outputs saved -> {args.out_dir}")
    print(json.dumps(summary["test_metrics"], indent=2, default=str))


if __name__ == "__main__":
    main()
