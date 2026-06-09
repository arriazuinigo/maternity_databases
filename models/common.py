"""Shared utilities for MIMO_SCORE model comparisons."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker


NHANES_PATH = Path("MIMO_score_output/nhanes_processed.csv")
MODEL_ROOT = Path("MIMO_score_output/models")
COMPARISON_DIR = Path("comparison")

TIER_ORDER = ["Low", "Moderate", "High"]
TIER_TO_CODE = {tier: i for i, tier in enumerate(TIER_ORDER)}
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
    return 1 / (1 + np.exp(-np.clip(values, -500, 500)))


def softmax(logits: np.ndarray, temperature: float = 1.0) -> np.ndarray:
    scaled = logits / max(temperature, 1e-6)
    shifted = scaled - scaled.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


def one_hot(y: np.ndarray, n_classes: int = 3) -> np.ndarray:
    out = np.zeros((len(y), n_classes))
    out[np.arange(len(y)), y] = 1
    return out


def load_nhanes(path: Path = NHANES_PATH) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray, list[tuple[str, str]]]:
    df = pd.read_csv(path, low_memory=False)
    if "risk_tier" not in df.columns:
        raise ValueError("Input file must contain risk_tier.")
    features = [(col, label) for col, label in FEATURES if col in df.columns]
    raw_x = pd.DataFrame(index=df.index)
    for col, _ in features:
        raw_x[col] = pd.to_numeric(df[col], errors="coerce")
    y = df["risk_tier"].astype(str).map(TIER_TO_CODE).to_numpy()
    if np.isnan(y).any():
        raise ValueError("risk_tier contains values outside Low/Moderate/High.")
    return df, raw_x, y.astype(int), features


def stratified_split(y: np.ndarray, test_size: float = 0.25, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    train_parts: list[np.ndarray] = []
    test_parts: list[np.ndarray] = []
    for cls in sorted(np.unique(y)):
        idx = np.where(y == cls)[0]
        rng.shuffle(idx)
        n_test = max(1, int(round(len(idx) * test_size)))
        test_parts.append(idx[:n_test])
        train_parts.append(idx[n_test:])
    train = np.concatenate(train_parts)
    test = np.concatenate(test_parts)
    rng.shuffle(train)
    rng.shuffle(test)
    return train, test


def stratified_three_way_split(
    y: np.ndarray,
    test_size: float = 0.2,
    calibration_size: float = 0.2,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    train_val, test = stratified_split(y, test_size=test_size, seed=seed)
    relative_cal = calibration_size / (1 - test_size)
    train_sub, cal_sub = stratified_split(y[train_val], test_size=relative_cal, seed=seed + 1)
    return train_val[train_sub], train_val[cal_sub], test


def fit_preprocessor(raw_x: pd.DataFrame, train_idx: np.ndarray) -> tuple[pd.Series, pd.Series, pd.Series]:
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
    return ((raw_x.fillna(medians) - means) / stds).to_numpy(dtype=float)


def fit_binary_logistic(
    x_train: np.ndarray,
    y_train: np.ndarray,
    learning_rate: float = 0.08,
    max_iter: int = 4000,
    l2: float = 1.0,
) -> np.ndarray:
    x_design = np.column_stack([np.ones(len(x_train)), x_train])
    weights = np.zeros(x_design.shape[1])
    for _ in range(max_iter):
        probs = sigmoid(x_design @ weights)
        gradient = x_design.T @ (probs - y_train) / len(y_train)
        gradient[1:] += (l2 / len(y_train)) * weights[1:]
        weights -= learning_rate * gradient
    return weights


def predict_binary_logistic(x: np.ndarray, weights: np.ndarray) -> np.ndarray:
    x_design = np.column_stack([np.ones(len(x)), x])
    return sigmoid(x_design @ weights)


def multiclass_confusion(y_true: np.ndarray, y_pred: np.ndarray, n_classes: int = 3) -> np.ndarray:
    matrix = np.zeros((n_classes, n_classes), dtype=int)
    for true, pred in zip(y_true, y_pred):
        matrix[int(true), int(pred)] += 1
    return matrix


def multiclass_metrics(y_true: np.ndarray, y_pred: np.ndarray, probs: np.ndarray | None = None) -> dict:
    matrix = multiclass_confusion(y_true, y_pred)
    accuracy = float(np.trace(matrix) / matrix.sum()) if matrix.sum() else 0
    per_class: dict = {}
    f1_values = []
    for i, tier in enumerate(TIER_ORDER):
        tp = matrix[i, i]
        fp = matrix[:, i].sum() - tp
        fn = matrix[i, :].sum() - tp
        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
        f1_values.append(f1)
        per_class[tier] = {
            "precision": round(float(precision), 4),
            "recall": round(float(recall), 4),
            "f1": round(float(f1), 4),
        }

    out = {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(float(np.mean(f1_values)), 4),
        "mean_absolute_tier_error": round(float(np.mean(np.abs(y_true - y_pred))), 4),
        "per_class": per_class,
    }
    if probs is not None:
        y_one_hot = one_hot(y_true, probs.shape[1])
        out["brier_score_multiclass"] = round(float(np.mean(np.sum((probs - y_one_hot) ** 2, axis=1))), 4)
    return out


def save_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(payload, f, indent=2, default=str)


def save_predictions(
    path: Path,
    df: pd.DataFrame,
    y_pred: np.ndarray,
    probs: np.ndarray,
    prefix: str,
) -> pd.DataFrame:
    out = pd.DataFrame(
        {
            "SEQN": df.get("SEQN"),
            "rule_risk_score": df.get("risk_score"),
            "rule_risk_tier": df.get("risk_tier"),
            f"{prefix}_pred_tier": [TIER_ORDER[i] for i in y_pred],
            f"{prefix}_prob_low": probs[:, 0],
            f"{prefix}_prob_moderate": probs[:, 1],
            f"{prefix}_prob_high": probs[:, 2],
        }
    )
    out.to_csv(path, index=False)
    return out


def plot_confusion_matrix(matrix: np.ndarray, title: str, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(5.6, 5))
    im = ax.imshow(matrix, cmap="Blues")
    ax.set_xticks(range(len(TIER_ORDER)))
    ax.set_xticklabels(TIER_ORDER)
    ax.set_yticks(range(len(TIER_ORDER)))
    ax.set_yticklabels(TIER_ORDER)
    ax.set_xlabel("Predicted tier")
    ax.set_ylabel("Rule tier")
    ax.set_title(title)
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            ax.text(j, i, str(matrix[i, j]), ha="center", va="center", color="#111111")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_tier_distribution(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    title: str,
    path: Path,
) -> None:
    true_counts = pd.Series(y_true).value_counts().reindex(range(3)).fillna(0)
    pred_counts = pd.Series(y_pred).value_counts().reindex(range(3)).fillna(0)
    fig, ax = plt.subplots(figsize=(7, 5))
    xloc = np.arange(3)
    width = 0.36
    ax.bar(xloc - width / 2, true_counts.values, width, label="Rule score", color="#8FBAD9")
    ax.bar(xloc + width / 2, pred_counts.values, width, label="Model", color="#D6A441")
    ax.set_xticks(xloc)
    ax.set_xticklabels(TIER_ORDER)
    ax.set_ylabel("Rows")
    ax.set_title(title)
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_probability_by_tier(
    df: pd.DataFrame,
    probs: np.ndarray,
    title: str,
    path: Path,
) -> None:
    fig, ax = plt.subplots(figsize=(7, 5))
    data = [
        pd.Series(probs[:, 2]).loc[df["risk_tier"].astype(str) == tier].dropna()
        for tier in TIER_ORDER
    ]
    boxes = ax.boxplot(data, tick_labels=TIER_ORDER, patch_artist=True, showfliers=False)
    for patch, tier in zip(boxes["boxes"], TIER_ORDER):
        patch.set_facecolor(TIER_COLORS[tier])
        patch.set_alpha(0.75)
    ax.set_ylabel("Model probability of High")
    ax.set_title(title)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(1.0))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def update_model_comparison(row: dict, comparison_dir: Path = COMPARISON_DIR) -> Path:
    comparison_dir.mkdir(exist_ok=True)
    path = comparison_dir / "model_suite_comparison.csv"
    existing = pd.read_csv(path) if path.exists() else pd.DataFrame()
    current = pd.DataFrame([row])
    if not existing.empty and "model" in existing.columns:
        existing = existing[existing["model"] != row["model"]]
    out = pd.concat([existing, current], ignore_index=True, sort=False)
    out.to_csv(path, index=False)
    return path
