"""K-means exploratory risk clustering for MIMO_SCORE features."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from models.common import (
    MODEL_ROOT,
    NHANES_PATH,
    TIER_ORDER,
    fit_preprocessor,
    load_nhanes,
    multiclass_confusion,
    multiclass_metrics,
    plot_confusion_matrix,
    plot_tier_distribution,
    save_json,
    stratified_split,
    transform_features,
    update_model_comparison,
)


OUT_DIR = MODEL_ROOT / "kmeans"


def kmeans_plus_plus_init(x: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    centers = [x[rng.integers(len(x))]]
    for _ in range(1, k):
        distances = np.min(((x[:, None, :] - np.array(centers)[None, :, :]) ** 2).sum(axis=2), axis=1)
        probabilities = distances / distances.sum()
        centers.append(x[rng.choice(len(x), p=probabilities)])
    return np.array(centers)


def fit_kmeans(
    x: np.ndarray,
    k: int = 3,
    seed: int = 42,
    max_iter: int = 200,
) -> tuple[np.ndarray, np.ndarray, float]:
    rng = np.random.default_rng(seed)
    centers = kmeans_plus_plus_init(x, k, rng)
    labels = np.zeros(len(x), dtype=int)

    for _ in range(max_iter):
        distances = ((x[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        new_labels = distances.argmin(axis=1)
        if np.array_equal(new_labels, labels):
            break
        labels = new_labels
        for cluster in range(k):
            mask = labels == cluster
            if mask.any():
                centers[cluster] = x[mask].mean(axis=0)

    inertia = float(((x - centers[labels]) ** 2).sum())
    return labels, centers, inertia


def map_clusters_to_tiers(labels: np.ndarray, risk_score: pd.Series) -> dict[int, int]:
    means = []
    for cluster in sorted(np.unique(labels)):
        means.append((cluster, float(risk_score.iloc[np.where(labels == cluster)[0]].mean())))
    ordered = [cluster for cluster, _ in sorted(means, key=lambda item: item[1])]
    return {cluster: tier_code for tier_code, cluster in enumerate(ordered)}


def pca_2d(x: np.ndarray) -> np.ndarray:
    centered = x - x.mean(axis=0)
    _, _, vt = np.linalg.svd(centered, full_matrices=False)
    return centered @ vt[:2].T


def fit_kmeans_model(
    input_path: Path = NHANES_PATH,
    out_dir: Path = OUT_DIR,
    seed: int = 42,
    k: int = 3,
) -> dict:
    df, raw_x, y, features = load_nhanes(input_path)
    train_idx, test_idx = stratified_split(y, test_size=0.25, seed=seed)
    medians, means, stds = fit_preprocessor(raw_x, train_idx)
    x = transform_features(raw_x, medians, means, stds)

    labels, centers, inertia = fit_kmeans(x, k=k, seed=seed)
    cluster_to_tier = map_clusters_to_tiers(labels, pd.to_numeric(df["risk_score"], errors="coerce"))
    y_pred = np.array([cluster_to_tier[label] for label in labels])

    out_dir.mkdir(parents=True, exist_ok=True)
    predictions = pd.DataFrame(
        {
            "SEQN": df.get("SEQN"),
            "rule_risk_score": df.get("risk_score"),
            "rule_risk_tier": df.get("risk_tier"),
            "cluster": labels,
            "mapped_cluster_tier": [TIER_ORDER[i] for i in y_pred],
        }
    )
    predictions.to_csv(out_dir / "kmeans_predictions.csv", index=False)

    metrics = multiclass_metrics(y, y_pred)
    matrix = multiclass_confusion(y, y_pred)
    pd.DataFrame(matrix, index=TIER_ORDER, columns=TIER_ORDER).to_csv(out_dir / "kmeans_confusion_matrix.csv")

    profile = cluster_profile(df, raw_x, labels, y_pred, features)
    profile.to_csv(out_dir / "kmeans_cluster_profiles.csv", index=False)
    centers_df = pd.DataFrame(centers, columns=[col for col, _ in features])
    centers_df.insert(0, "cluster", range(k))
    centers_df["mapped_tier"] = centers_df["cluster"].map(lambda cluster: TIER_ORDER[cluster_to_tier[cluster]])
    centers_df.to_csv(out_dir / "kmeans_cluster_centers_standardized.csv", index=False)

    summary = {
        "model": "kmeans",
        "target": "unsupervised_clusters_mapped_to_rule_tiers",
        "rows": int(len(df)),
        "k": k,
        "inertia": round(inertia, 4),
        "metrics_after_cluster_to_tier_mapping": metrics,
        "cluster_to_tier": {str(k): TIER_ORDER[v] for k, v in cluster_to_tier.items()},
        "clinical_outcome_warning": (
            "K-means is unsupervised and exploratory. Cluster-to-tier labels are assigned "
            "after fitting by average rule score, not learned from future outcomes."
        ),
    }
    save_json(out_dir / "kmeans_summary.json", summary)

    plot_confusion_matrix(matrix, "K-Means Cluster-To-Tier Matrix", out_dir / "kmeans_confusion_matrix.png")
    plot_tier_distribution(y, y_pred, "K-Means Mapped Tier Distribution", out_dir / "kmeans_tier_distribution.png")
    plot_pca_clusters(x, labels, y_pred, out_dir / "kmeans_pca_clusters.png")
    plot_cluster_profiles(profile, out_dir / "kmeans_cluster_profiles.png")

    update_model_comparison(
        {
            "model": "kmeans",
            "target": "unsupervised_clusters_mapped_to_rule_tiers",
            "rows": len(df),
            "test_rows": "",
            "accuracy": metrics["accuracy"],
            "macro_f1": metrics["macro_f1"],
            "mean_absolute_tier_error": metrics["mean_absolute_tier_error"],
            "brier_score_multiclass": "",
            "output_dir": str(out_dir),
        }
    )
    return summary


def cluster_profile(
    df: pd.DataFrame,
    raw_x: pd.DataFrame,
    labels: np.ndarray,
    y_pred: np.ndarray,
    features: list[tuple[str, str]],
) -> pd.DataFrame:
    rows = []
    for cluster in sorted(np.unique(labels)):
        mask = labels == cluster
        row = {
            "cluster": int(cluster),
            "mapped_tier": TIER_ORDER[int(pd.Series(y_pred[mask]).mode().iloc[0])],
            "n": int(mask.sum()),
            "mean_rule_score": round(float(pd.to_numeric(df.loc[mask, "risk_score"], errors="coerce").mean()), 3),
            "majority_rule_tier": df.loc[mask, "risk_tier"].astype(str).mode().iloc[0],
        }
        for col, label in features:
            row[f"mean_{col}"] = round(float(pd.to_numeric(raw_x.loc[mask, col], errors="coerce").mean()), 3)
        rows.append(row)
    return pd.DataFrame(rows)


def plot_pca_clusters(x: np.ndarray, labels: np.ndarray, y_pred: np.ndarray, path: Path) -> None:
    coords = pca_2d(x)
    colors = ["#1D9E75", "#EF9F27", "#D85A30"]
    fig, ax = plt.subplots(figsize=(8, 6))
    for tier_code, tier in enumerate(TIER_ORDER):
        mask = y_pred == tier_code
        ax.scatter(coords[mask, 0], coords[mask, 1], s=9, alpha=0.35, color=colors[tier_code], label=tier)
    ax.set_xlabel("PC1")
    ax.set_ylabel("PC2")
    ax.set_title("K-Means Clusters Mapped To Risk Tiers")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_cluster_profiles(profile: pd.DataFrame, path: Path) -> None:
    keep = [
        "mean_RIDAGEYR",
        "mean_systolic_bp_mean",
        "mean_diastolic_bp_mean",
        "mean_BMXBMI",
        "mean_LBXTC",
        "mean_LBDHDD",
        "mean_phq9_score",
        "mean_heart_rate_bpm_mean",
    ]
    cols = [col for col in keep if col in profile.columns]
    display = profile.set_index("mapped_tier")[cols]
    normalized = (display - display.mean()) / display.std().replace(0, 1)

    fig, ax = plt.subplots(figsize=(10, 4.8))
    im = ax.imshow(normalized, cmap="RdBu_r", vmin=-2, vmax=2)
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels([col.replace("mean_", "") for col in cols], rotation=35, ha="right")
    ax.set_yticks(range(len(normalized.index)))
    ax.set_yticklabels(normalized.index)
    ax.set_title("K-Means Cluster Profiles (standardized means)")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run k-means MIMO_SCORE risk clustering")
    parser.add_argument("--input", type=Path, default=NHANES_PATH)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--k", type=int, default=3)
    args = parser.parse_args()

    summary = fit_kmeans_model(args.input, args.out_dir, args.seed, args.k)
    print(f"K-means outputs saved -> {args.out_dir}")
    print(summary["metrics_after_cluster_to_tier_mapping"])


if __name__ == "__main__":
    main()
