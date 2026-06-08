"""Analysis, scoring, and reporting helpers for HeartBloom datasets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

try:
    import matplotlib.pyplot as plt
    import matplotlib.ticker as mticker

    HAS_MPL = True
except ImportError:
    HAS_MPL = False


def score_patients(patients: list[dict]) -> pd.DataFrame:
    """
    Apply the HeartBloom risk score to a list of patient dictionaries.

    Returns a DataFrame with risk_score, risk_tier, and followup_months.
    """
    rows = []
    for patient in patients:
        score = 0

        if patient.get("preeclampsia_hx"):
            score += 3
        if patient.get("gest_htn_hx"):
            score += 2
        if patient.get("gest_dm_hx"):
            score += 1

        sbp = patient.get("mean_sbp") or patient.get("sbp")
        dbp = patient.get("mean_dbp") or patient.get("dbp")
        on_meds = patient.get("antihypertensive_meds")
        if (sbp and sbp >= 130) or (dbp and dbp >= 80) or on_meds:
            score += 2
        elif patient.get("current_htn"):
            score += 2

        if patient.get("diabetes_hx"):
            score += 1

        bmi = patient.get("bmi") or patient.get("BMXBMI")
        if (bmi and bmi >= 30) or patient.get("obese"):
            score += 1

        total_cholesterol = patient.get("total_cholesterol")
        hdl_cholesterol = patient.get("hdl_cholesterol")
        if (total_cholesterol and total_cholesterol >= 240) or (
            hdl_cholesterol and hdl_cholesterol < 50
        ):
            score += 1

        age = patient.get("age") or patient.get("RIDAGEYR", 30)
        if age >= 45:
            score += 2
        elif age >= 35:
            score += 1

        if patient.get("n_pregnancies", 1) >= 2 and patient.get("hdp_any"):
            score += 1

        if score <= 2:
            tier, followup_months = "Low", 12
        elif score <= 5:
            tier, followup_months = "Moderate", 6
        else:
            tier, followup_months = "High", 3

        rows.append(
            {
                **patient,
                "risk_score": score,
                "risk_tier": tier,
                "followup_months": followup_months,
            }
        )

    return pd.DataFrame(rows)


def analyse_nhanes(df: pd.DataFrame) -> dict:
    """Compute summary statistics for the processed NHANES dataset."""
    total = len(df)
    hdp_n = df["hdp_any"].sum()
    preeclampsia_n = df["preeclampsia_hx"].sum()
    gest_htn_n = df["gest_htn_hx"].sum()
    tier_counts = df["risk_tier"].value_counts().to_dict()

    markers = ["mean_sbp", "mean_dbp", "LBXTC", "LBDHDD", "BMXBMI", "risk_score"]
    present = [marker for marker in markers if marker in df.columns]
    comparison = df.groupby("hdp_any")[present].mean().round(2).to_dict()

    return {
        "total_women_with_pregnancy_hx": int(total),
        "hdp_any_n": int(hdp_n),
        "hdp_any_pct": round(hdp_n / total * 100, 1) if total else 0,
        "preeclampsia_n": int(preeclampsia_n),
        "preeclampsia_pct": round(preeclampsia_n / total * 100, 1) if total else 0,
        "gest_htn_n": int(gest_htn_n),
        "gest_htn_pct": round(gest_htn_n / total * 100, 1) if total else 0,
        "risk_tier_counts": {str(key): int(value) for key, value in tier_counts.items()},
        "mean_markers_by_hdp": comparison,
    }


def analyse_prams(df: pd.DataFrame) -> dict:
    """Compute PRAMS summary by topic, year, and state."""
    if df.empty:
        return {}

    output: dict = {}

    if "topic" in df.columns and "data_value" in df.columns:
        output["by_topic"] = (
            df.groupby("topic")["data_value"]
            .agg(count="count", mean_pct="mean", min_pct="min", max_pct="max")
            .round(2)
            .to_dict(orient="index")
        )

    if "year" in df.columns and "data_value" in df.columns:
        trend = df.groupby("year")["data_value"].mean().round(2).to_dict()
        output["trend_by_year"] = {str(key): value for key, value in trend.items()}

    if "location_abbr" in df.columns and "data_value" in df.columns:
        output["top10_states_mean_pct"] = (
            df.groupby("location_abbr")["data_value"]
            .mean()
            .round(2)
            .sort_values(ascending=False)
            .head(10)
            .to_dict()
        )

    return output


def analyse_finngen(metadata: pd.DataFrame, variants: pd.DataFrame | None = None) -> dict:
    """Compute FinnGen endpoint and optional GWAS variant summary."""
    variants = variants if variants is not None else pd.DataFrame()
    output = {
        "endpoint_count": int(len(metadata)),
        "variant_rows": int(len(variants)),
    }

    if not metadata.empty and "condition_group" in metadata.columns:
        output["endpoints_by_condition"] = {
            str(key): int(value)
            for key, value in metadata["condition_group"].value_counts().to_dict().items()
        }

    if not variants.empty and "endpoint_id" in variants.columns:
        output["variants_by_endpoint"] = {
            str(key): int(value)
            for key, value in variants["endpoint_id"].value_counts().to_dict().items()
        }

    if not variants.empty and "pval" in variants.columns:
        output["min_pvalue_by_endpoint"] = {
            str(key): value
            for key, value in variants.groupby("endpoint_id")["pval"].min().to_dict().items()
        }

    return output


def plot_nhanes(df: pd.DataFrame, out_dir: Path) -> None:
    """Generate a NHANES cardiovascular risk dashboard."""
    if not HAS_MPL:
        print("  matplotlib not installed; skipping NHANES plots")
        return

    palette = {"Low": "#1D9E75", "Moderate": "#EF9F27", "High": "#D85A30"}
    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    fig.suptitle(
        "HeartBloom - NHANES Postpartum CV Risk Dashboard",
        fontsize=14,
        fontweight="bold",
        y=0.98,
    )

    ax = axes[0, 0]
    tiers = df["risk_tier"].value_counts().reindex(["Low", "Moderate", "High"])
    bars = ax.bar(
        tiers.index,
        tiers.values,
        color=[palette[tier] for tier in tiers.index],
        width=0.5,
    )
    ax.bar_label(bars, fmt="%d", padding=3, fontsize=10)
    ax.set_title("Risk tier distribution")
    ax.set_ylabel("Women (n)")
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[0, 1]
    if "mean_sbp" in df.columns:
        grouped = df.groupby("hdp_any")["mean_sbp"].mean()
        bars = ax.bar(
            ["No HDP", "HDP history"],
            [grouped.get(0, 0), grouped.get(1, 0)],
            color=["#9FE1CB", "#F5C4B3"],
            width=0.4,
        )
        ax.bar_label(bars, fmt="%.1f", padding=3, fontsize=10)
        ax.set_title("Mean systolic BP by HDP status")
        ax.set_ylabel("mmHg")
        ax.axhline(130, linestyle="--", color="#D85A30", linewidth=0.8, label="AHA 130")
        ax.legend(fontsize=8)
        ax.spines[["top", "right"]].set_visible(False)

    ax = axes[1, 0]
    ax.hist(
        df["risk_score"].dropna(),
        bins=range(0, 14),
        color="#B5D4F4",
        edgecolor="white",
        linewidth=0.5,
    )
    ax.axvline(2.5, color="#1D9E75", linestyle="--", linewidth=1, label="Low/Moderate")
    ax.axvline(5.5, color="#EF9F27", linestyle="--", linewidth=1, label="Moderate/High")
    ax.set_title("HeartBloom risk score distribution")
    ax.set_xlabel("Score")
    ax.set_ylabel("Count")
    ax.legend(fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[1, 1]
    if "RIDAGEYR" in df.columns:
        df = df.copy()
        df["age_group"] = pd.cut(
            df["RIDAGEYR"],
            bins=[17, 24, 34, 44, 100],
            labels=["18-24", "25-34", "35-44", "45+"],
        )
        prevalence = df.groupby("age_group", observed=True)["hdp_any"].mean() * 100
        ax.bar(prevalence.index.astype(str), prevalence.values, color="#AFA9EC", width=0.5)
        ax.yaxis.set_major_formatter(mticker.PercentFormatter())
        ax.set_title("HDP prevalence by age group")
        ax.set_ylabel("Prevalence (%)")
        ax.spines[["top", "right"]].set_visible(False)

    plt.tight_layout()
    path = out_dir / "nhanes_dashboard.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    print(f"  Chart saved -> {path}")
    plt.close(fig)


def plot_prams(df: pd.DataFrame, out_dir: Path) -> None:
    """Generate PRAMS trend charts."""
    if not HAS_MPL or df.empty:
        return
    if "year" not in df.columns or "data_value" not in df.columns:
        return

    fig, ax = plt.subplots(figsize=(10, 5))
    fig.suptitle(
        "PRAMS - Postpartum Cardiovascular Indicators Over Time",
        fontsize=12,
        fontweight="bold",
    )

    trend = df.groupby("year")["data_value"].mean()
    ax.plot(trend.index, trend.values, marker="o", color="#185FA5", linewidth=2, markersize=5)
    ax.fill_between(trend.index, trend.values, alpha=0.12, color="#185FA5")
    ax.set_xlabel("Survey year")
    ax.set_ylabel("Mean prevalence (%)")
    ax.spines[["top", "right"]].set_visible(False)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter())

    path = out_dir / "prams_trend.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    print(f"  Chart saved -> {path}")
    plt.close(fig)


def demo_patients() -> list[dict]:
    """Return example patients for the batch scorer demo."""
    return [
        {
            "id": "P001",
            "age": 32,
            "preeclampsia_hx": True,
            "current_htn": True,
            "diabetes_hx": False,
            "bmi": 27,
            "total_cholesterol": 220,
            "hdl_cholesterol": 48,
        },
        {
            "id": "P002",
            "age": 28,
            "gest_htn_hx": True,
            "current_htn": False,
            "diabetes_hx": False,
            "bmi": 24,
            "total_cholesterol": 185,
            "hdl_cholesterol": 62,
        },
        {
            "id": "P003",
            "age": 44,
            "preeclampsia_hx": True,
            "current_htn": True,
            "diabetes_hx": True,
            "bmi": 33,
            "total_cholesterol": 255,
            "hdl_cholesterol": 42,
            "n_pregnancies": 3,
            "hdp_any": True,
        },
        {
            "id": "P004",
            "age": 25,
            "preeclampsia_hx": False,
            "current_htn": False,
            "diabetes_hx": False,
            "bmi": 22,
            "total_cholesterol": 175,
            "hdl_cholesterol": 70,
        },
    ]


def analyse_processed_outputs(
    output_dir: Path = Path("heartbloom_output"),
    no_plots: bool = False,
) -> dict:
    """Analyze processed datasource CSVs already present on disk."""
    summary: dict = {}

    nhanes_path = output_dir / "nhanes_processed.csv"
    if nhanes_path.exists():
        nhanes_df = pd.read_csv(nhanes_path)
        summary["nhanes"] = analyse_nhanes(nhanes_df)
        if not no_plots:
            plot_nhanes(nhanes_df, output_dir)

    prams_path = output_dir / "prams_processed.csv"
    if prams_path.exists():
        prams_df = pd.read_csv(prams_path)
        summary["prams"] = analyse_prams(prams_df)
        if not no_plots:
            plot_prams(prams_df, output_dir)

    finngen_manifest_path = output_dir / "finngen_endpoint_manifest.csv"
    finngen_processed_path = output_dir / "finngen_processed.csv"
    if finngen_manifest_path.exists():
        metadata = pd.read_csv(finngen_manifest_path)
        variants = pd.DataFrame()
        if finngen_processed_path.exists():
            processed = pd.read_csv(finngen_processed_path)
            if "record_level" in processed.columns:
                variants = processed[processed["record_level"] == "gwas_variant"].copy()
        summary["finngen"] = analyse_finngen(metadata, variants)

    summary_path = output_dir / "pipeline_summary.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze processed HeartBloom outputs")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("heartbloom_output"),
        help="Directory containing processed datasource CSVs",
    )
    parser.add_argument("--no-plots", action="store_true", help="Skip chart generation")
    args = parser.parse_args()

    summary = analyse_processed_outputs(args.output_dir, no_plots=args.no_plots)
    print(f"Analysis summary saved -> {args.output_dir / 'pipeline_summary.json'}")
    print(f"Sources analyzed: {', '.join(summary) if summary else 'none'}")


if __name__ == "__main__":
    main()
