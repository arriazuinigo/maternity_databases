"""Generate comparison tables and charts for the MIMO_SCORE model suite."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


COMPARISON_PATH = Path("comparison/model_suite_comparison.csv")
OUT_DIR = Path("MIMO_score_output/models")

DISPLAY_NAMES = {
    "ordinal_logistic": "Ordinal logistic",
    "calibrated_gradient_boosting": "Calibrated gradient boosting",
    "explainable_gam": "Explainable GAM-like",
    "kmeans": "K-means",
}


def load_comparison(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Model comparison file not found: {path}")
    df = pd.read_csv(path)
    df["display_name"] = df["model"].map(DISPLAY_NAMES).fillna(df["model"])
    for col in ["accuracy", "macro_f1", "mean_absolute_tier_error", "brier_score_multiclass"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def plot_metric(df: pd.DataFrame, metric: str, title: str, ylabel: str, path: Path, higher_is_better: bool) -> None:
    ordered = df.sort_values(metric, ascending=not higher_is_better)
    colors = ["#1D9E75" if i == 0 else "#8FBAD9" for i in range(len(ordered))]
    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.bar(ordered["display_name"], ordered[metric], color=colors, width=0.55)
    ax.bar_label(bars, fmt="%.4f", padding=3, fontsize=9)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.tick_params(axis="x", rotation=18)
    ax.spines[["top", "right"]].set_visible(False)
    ymax = ordered[metric].max()
    if pd.notna(ymax):
        ax.set_ylim(0, ymax * 1.18 if ymax > 0 else 1)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def write_report(df: pd.DataFrame, out_dir: Path) -> Path:
    best_accuracy = df.sort_values("accuracy", ascending=False).iloc[0]
    best_f1 = df.sort_values("macro_f1", ascending=False).iloc[0]
    best_error = df.sort_values("mean_absolute_tier_error", ascending=True).iloc[0]

    lines = [
        "# MIMO_SCORE Model Suite Comparison",
        "",
        "These models are evaluated against the current rule-based Low / Moderate / High MIMO_SCORE tiers.",
        "They are not trained on future cardiovascular outcomes.",
        "",
        "## Winner Summary",
        "",
        f"- Best accuracy: {best_accuracy['display_name']} ({best_accuracy['accuracy']:.4f})",
        f"- Best macro F1: {best_f1['display_name']} ({best_f1['macro_f1']:.4f})",
        f"- Lowest mean absolute tier error: {best_error['display_name']} ({best_error['mean_absolute_tier_error']:.4f})",
        "",
        "## Model Comparison Table",
        "",
        "| Model | Accuracy | Macro F1 | Mean absolute tier error | Multiclass Brier score | Role |",
        "|---|---:|---:|---:|---:|---|",
    ]

    role = {
        "ordinal_logistic": "Ordered 3-tier supervised classifier",
        "calibrated_gradient_boosting": "Nonlinear supervised benchmark",
        "explainable_gam": "Interpretable nonlinear additive classifier",
        "kmeans": "Exploratory unsupervised clustering",
    }

    for row in df.sort_values("accuracy", ascending=False).to_dict(orient="records"):
        brier = row.get("brier_score_multiclass")
        brier_text = "" if pd.isna(brier) else f"{brier:.4f}"
        lines.append(
            f"| {row['display_name']} | {row['accuracy']:.4f} | {row['macro_f1']:.4f} | "
            f"{row['mean_absolute_tier_error']:.4f} | {brier_text} | {role.get(row['model'], '')} |"
        )

    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "- The explainable GAM-like model is currently the strongest 3-tier comparison model.",
            "- Ordinal logistic is the best simpler model because it respects the Low < Moderate < High order.",
            "- Gradient boosting underperformed in this lightweight implementation and should be revisited with XGBoost/LightGBM if those dependencies are allowed.",
            "- K-means is useful for exploratory phenotype discovery but should not be the main clinical risk classifier.",
            "",
            "## Generated Charts",
            "",
            "- `model_suite_accuracy.png`",
            "- `model_suite_macro_f1.png`",
            "- `model_suite_tier_error.png`",
            "- `model_suite_brier_score.png`",
        ]
    )

    path = out_dir / "model_suite_comparison_report.md"
    path.write_text("\n".join(lines))
    return path


def generate_comparison(
    comparison_path: Path = COMPARISON_PATH,
    out_dir: Path = OUT_DIR,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    df = load_comparison(comparison_path)
    df.to_csv(out_dir / "model_suite_comparison.csv", index=False)

    plot_metric(
        df,
        metric="accuracy",
        title="MIMO_SCORE Model Accuracy",
        ylabel="Accuracy",
        path=out_dir / "model_suite_accuracy.png",
        higher_is_better=True,
    )
    plot_metric(
        df,
        metric="macro_f1",
        title="MIMO_SCORE Model Macro F1",
        ylabel="Macro F1",
        path=out_dir / "model_suite_macro_f1.png",
        higher_is_better=True,
    )
    plot_metric(
        df,
        metric="mean_absolute_tier_error",
        title="MIMO_SCORE Mean Absolute Tier Error",
        ylabel="Mean absolute tier error",
        path=out_dir / "model_suite_tier_error.png",
        higher_is_better=False,
    )
    brier_df = df.dropna(subset=["brier_score_multiclass"])
    if not brier_df.empty:
        plot_metric(
            brier_df,
            metric="brier_score_multiclass",
            title="MIMO_SCORE Multiclass Brier Score",
            ylabel="Brier score",
            path=out_dir / "model_suite_brier_score.png",
            higher_is_better=False,
        )

    report_path = write_report(df, out_dir)
    best = df.sort_values(["accuracy", "macro_f1"], ascending=False).iloc[0]
    return {
        "report": str(report_path),
        "best_model": best["model"],
        "best_accuracy": float(best["accuracy"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate MIMO_SCORE model suite comparison report")
    parser.add_argument("--comparison", type=Path, default=COMPARISON_PATH)
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    result = generate_comparison(args.comparison, args.out_dir)
    print(f"Model comparison report saved -> {result['report']}")
    print(f"Best model by accuracy -> {result['best_model']} ({result['best_accuracy']:.4f})")


if __name__ == "__main__":
    main()
