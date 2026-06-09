"""Generate images and tables explaining the NHANES risk-score population."""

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


NHANES_PATH = Path("MIMO_score_output/nhanes_processed.csv")
OUT_DIR = Path("MIMO_score_output/risk_analysis")

TIER_ORDER = ["Low", "Moderate", "High"]
TIER_COLORS = {"Low": "#1D9E75", "Moderate": "#EF9F27", "High": "#D85A30"}

FACTOR_CONFIG = {
    "current_htn": {
        "label": "Current hypertension",
        "points": 2,
        "definition": "SBP mean >=130, DBP mean >=80, or current HBP medication",
    },
    "diabetes_hx": {
        "label": "Diabetes history",
        "points": 1,
        "definition": "DIQ010 == 1",
    },
    "gest_dm_hx": {
        "label": "Gestational diabetes history",
        "points": 1,
        "definition": "RHQ162 == 1",
    },
    "obese": {
        "label": "Obesity",
        "points": 1,
        "definition": "BMI >=30",
    },
    "dyslipidemia": {
        "label": "Dyslipidemia",
        "points": 1,
        "definition": "Total cholesterol >=240 or HDL <50",
    },
    "depression_phq9_moderate": {
        "label": "PHQ-9 depression >=10",
        "points": 1,
        "definition": "Complete PHQ-9 score >=10 from DPQ010-DPQ090",
    },
    "elevated_heart_rate": {
        "label": "Heart rate >100 bpm",
        "points": 1,
        "definition": "Mean pulse / heart rate >100 bpm",
    },
    "age_35_44": {
        "label": "Age 35-44",
        "points": 1,
        "definition": "RIDAGEYR between 35 and 44",
    },
    "age_45_plus": {
        "label": "Age 45+",
        "points": 2,
        "definition": "RIDAGEYR >=45",
    },
}


def tier_from_score(score: pd.Series) -> pd.Series:
    return pd.cut(score, bins=[-1, 2, 5, 100], labels=TIER_ORDER)


def load_data(path: Path = NHANES_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, low_memory=False)
    df["risk_tier"] = pd.Categorical(df["risk_tier"], categories=TIER_ORDER, ordered=True)
    df["age_35_44"] = df["RIDAGEYR"].between(35, 44).astype(int)
    df["age_45_plus"] = (df["RIDAGEYR"] >= 45).astype(int)
    df["age_group"] = pd.cut(
        df["RIDAGEYR"],
        bins=[19, 34, 44, 54, 64, 120],
        labels=["20-34", "35-44", "45-54", "55-64", "65+"],
    )
    return df


def add_factor_points(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for factor, config in FACTOR_CONFIG.items():
        factor_values = df[factor] if factor in df.columns else pd.Series(0, index=df.index)
        df[f"{factor}_points"] = factor_values.fillna(0).astype(int) * config["points"]
    point_cols = [f"{factor}_points" for factor in FACTOR_CONFIG]
    df["recomputed_risk_score"] = df[point_cols].sum(axis=1)
    df["risk_score_without_heart_rate"] = df["risk_score"] - df["elevated_heart_rate"].fillna(0).astype(int)
    df["risk_tier_without_heart_rate"] = tier_from_score(df["risk_score_without_heart_rate"])
    df["tier_changed_by_heart_rate"] = (
        df["risk_tier_without_heart_rate"].astype(str) != df["risk_tier"].astype(str)
    )
    depression_points = df.get("depression_phq9_moderate", pd.Series(0, index=df.index)).fillna(0).astype(int)
    df["risk_score_without_depression"] = df["risk_score"] - depression_points
    df["risk_tier_without_depression"] = tier_from_score(df["risk_score_without_depression"])
    df["tier_changed_by_depression"] = (
        df["risk_tier_without_depression"].astype(str) != df["risk_tier"].astype(str)
    )
    return df


def factor_impact_table(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    total = len(df)
    for factor, config in FACTOR_CONFIG.items():
        yes = df[df[factor].fillna(0).astype(int) == 1]
        no = df[df[factor].fillna(0).astype(int) == 0]
        high_yes = (yes["risk_tier"] == "High").mean() * 100 if len(yes) else 0
        high_no = (no["risk_tier"] == "High").mean() * 100 if len(no) else 0
        mean_yes = yes["risk_score"].mean() if len(yes) else 0
        mean_no = no["risk_score"].mean() if len(no) else 0
        rows.append(
            {
                "factor": factor,
                "label": config["label"],
                "definition": config["definition"],
                "points": config["points"],
                "n_with_factor": int(len(yes)),
                "prevalence_pct": round(len(yes) / total * 100, 1) if total else 0,
                "mean_score_with_factor": round(mean_yes, 2),
                "mean_score_without_factor": round(mean_no, 2),
                "mean_score_difference": round(mean_yes - mean_no, 2),
                "high_risk_pct_with_factor": round(high_yes, 1),
                "high_risk_pct_without_factor": round(high_no, 1),
                "high_risk_pct_difference": round(high_yes - high_no, 1),
            }
        )
    return pd.DataFrame(rows)


def population_summary(df: pd.DataFrame) -> dict:
    tier_counts = df["risk_tier"].value_counts().reindex(TIER_ORDER).fillna(0).astype(int)
    transition = (
        df[df["tier_changed_by_heart_rate"]]
        .groupby(["risk_tier_without_heart_rate", "risk_tier"], observed=True)
        .size()
        .reset_index(name="count")
    )
    depression_transition = (
        df[df["tier_changed_by_depression"]]
        .groupby(["risk_tier_without_depression", "risk_tier"], observed=True)
        .size()
        .reset_index(name="count")
    )
    return {
        "rows": int(len(df)),
        "risk_score_min": int(df["risk_score"].min()),
        "risk_score_mean": round(df["risk_score"].mean(), 2),
        "risk_score_max": int(df["risk_score"].max()),
        "risk_tier_counts": tier_counts.to_dict(),
        "risk_tier_pct": (tier_counts / len(df) * 100).round(1).to_dict(),
        "mean_systolic_bp": round(df["systolic_bp_mean"].mean(), 2),
        "mean_diastolic_bp": round(df["diastolic_bp_mean"].mean(), 2),
        "mean_heart_rate_bpm": round(df["heart_rate_bpm_mean"].mean(), 2),
        "mean_phq9_score": round(df["phq9_score"].mean(), 2) if "phq9_score" in df.columns else None,
        "phq9_complete_rows": int(df.get("phq9_complete", pd.Series(0, index=df.index)).fillna(0).astype(int).sum()),
        "depression_phq9_moderate_rows": int(
            df.get("depression_phq9_moderate", pd.Series(0, index=df.index)).fillna(0).astype(int).sum()
        ),
        "depression_points_added": int(
            df.get("depression_phq9_moderate", pd.Series(0, index=df.index)).fillna(0).astype(int).sum()
        ),
        "risk_tier_changes_due_to_depression": int(df["tier_changed_by_depression"].sum()),
        "depression_tier_transitions": depression_transition.to_dict(orient="records"),
        "elevated_heart_rate_rows": int(df["elevated_heart_rate"].fillna(0).astype(int).sum()),
        "heart_rate_points_added": int(df["elevated_heart_rate"].fillna(0).astype(int).sum()),
        "risk_tier_changes_due_to_heart_rate": int(df["tier_changed_by_heart_rate"].sum()),
        "heart_rate_tier_transitions": transition.to_dict(orient="records"),
        "score_recalculation_mismatches": int((df["risk_score"] != df["recomputed_risk_score"]).sum()),
    }


def save_table_outputs(df: pd.DataFrame, out_dir: Path) -> tuple[pd.DataFrame, dict]:
    impact = factor_impact_table(df)
    summary = population_summary(df)
    impact.to_csv(out_dir / "risk_factor_impact.csv", index=False)
    with open(out_dir / "risk_population_summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    return impact, summary


def _save(fig, path: Path) -> None:
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_overview(df: pd.DataFrame, impact: pd.DataFrame, out_dir: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    fig.suptitle("NHANES Risk Score Population Overview", fontsize=15, fontweight="bold")

    ax = axes[0, 0]
    counts = df["risk_tier"].value_counts().reindex(TIER_ORDER).fillna(0)
    bars = ax.bar(counts.index, counts.values, color=[TIER_COLORS[t] for t in counts.index], width=0.55)
    ax.bar_label(bars, labels=[f"{int(v)}\n{v / len(df) * 100:.1f}%" for v in counts.values], padding=3)
    ax.set_ylim(0, counts.max() * 1.18)
    ax.set_title("Risk tier distribution")
    ax.set_ylabel("Women")
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[0, 1]
    bins = range(int(df["risk_score"].min()), int(df["risk_score"].max()) + 2)
    ax.hist(df["risk_score"], bins=bins, color="#8FBAD9", edgecolor="white")
    ax.axvline(2.5, color=TIER_COLORS["Low"], linestyle="--", linewidth=1)
    ax.axvline(5.5, color=TIER_COLORS["Moderate"], linestyle="--", linewidth=1)
    ax.set_title("Risk score distribution")
    ax.set_xlabel("Risk score")
    ax.set_ylabel("Women")
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[1, 0]
    ordered = impact.sort_values("prevalence_pct", ascending=True)
    ax.barh(ordered["label"], ordered["prevalence_pct"], color="#6CAEA3")
    ax.xaxis.set_major_formatter(mticker.PercentFormatter())
    ax.set_title("Risk factor prevalence")
    ax.set_xlabel("Population prevalence")
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[1, 1]
    age_tier = (
        df.groupby(["age_group", "risk_tier"], observed=True)
        .size()
        .unstack(fill_value=0)
        .reindex(columns=TIER_ORDER)
    )
    age_pct = age_tier.div(age_tier.sum(axis=1), axis=0) * 100
    bottom = pd.Series(0, index=age_pct.index)
    for tier in TIER_ORDER:
        ax.bar(age_pct.index.astype(str), age_pct[tier], bottom=bottom, label=tier, color=TIER_COLORS[tier])
        bottom = bottom + age_pct[tier]
    ax.yaxis.set_major_formatter(mticker.PercentFormatter())
    ax.set_title("Risk tier mix by age group")
    ax.set_ylabel("Within age group")
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    _save(fig, out_dir / "risk_population_overview.png")


def plot_factor_impact(impact: pd.DataFrame, out_dir: Path) -> None:
    ordered = impact.sort_values("high_risk_pct_difference", ascending=True)
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.suptitle("How Risk Factors Shift The Score And High-Risk Share", fontsize=14, fontweight="bold")

    ax = axes[0]
    ax.barh(ordered["label"], ordered["mean_score_difference"], color="#7EA6C8")
    ax.axvline(0, color="#333333", linewidth=0.8)
    ax.set_title("Mean score increase when factor is present")
    ax.set_xlabel("Score points")
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[1]
    ax.barh(ordered["label"], ordered["high_risk_pct_difference"], color="#D85A30")
    ax.axvline(0, color="#333333", linewidth=0.8)
    ax.set_title("High-risk percentage-point increase")
    ax.set_xlabel("Percentage points")
    ax.xaxis.set_major_formatter(mticker.PercentFormatter())
    ax.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    _save(fig, out_dir / "risk_factor_impact.png")


def plot_factor_points_by_tier(df: pd.DataFrame, out_dir: Path) -> None:
    point_cols = [f"{factor}_points" for factor in FACTOR_CONFIG]
    labels = [FACTOR_CONFIG[factor]["label"] for factor in FACTOR_CONFIG]
    means = df.groupby("risk_tier", observed=True)[point_cols].mean().reindex(TIER_ORDER)

    fig, ax = plt.subplots(figsize=(12, 6))
    bottom = pd.Series(0.0, index=means.index)
    colors = [
        "#185FA5",
        "#6CAEA3",
        "#92BF55",
        "#D6A441",
        "#C96D49",
        "#B65F8A",
        "#A4506D",
        "#8076B8",
        "#5E6673",
    ]
    for col, label, color in zip(point_cols, labels, colors):
        ax.bar(means.index, means[col], bottom=bottom, label=label, color=color)
        bottom = bottom + means[col]
    ax.set_title("Average score composition by risk tier")
    ax.set_ylabel("Average score contribution")
    ax.legend(frameon=False, bbox_to_anchor=(1.02, 1), loc="upper left", fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save(fig, out_dir / "risk_score_composition_by_tier.png")


def plot_vitals_by_tier(df: pd.DataFrame, out_dir: Path) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle("Vital Signs By Risk Tier", fontsize=14, fontweight="bold")

    configs = [
        ("systolic_bp_mean", "Systolic BP", "mmHg", 130),
        ("diastolic_bp_mean", "Diastolic BP", "mmHg", 80),
        ("heart_rate_bpm_mean", "Heart rate", "bpm", 100),
    ]
    for ax, (col, title, unit, threshold) in zip(axes, configs):
        data = [df.loc[df["risk_tier"] == tier, col].dropna() for tier in TIER_ORDER]
        bp = ax.boxplot(data, tick_labels=TIER_ORDER, patch_artist=True, showfliers=False)
        for patch, tier in zip(bp["boxes"], TIER_ORDER):
            patch.set_facecolor(TIER_COLORS[tier])
            patch.set_alpha(0.75)
        ax.axhline(threshold, color="#D85A30", linestyle="--", linewidth=1)
        ymin, ymax = ax.get_ylim()
        ax.set_ylim(ymin, max(ymax, threshold * 1.06))
        ax.set_title(title)
        ax.set_ylabel(unit)
        ax.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    _save(fig, out_dir / "vitals_by_risk_tier.png")


def plot_correlation_heatmap(df: pd.DataFrame, out_dir: Path) -> None:
    pairs = [
        ("risk_score", "Risk score"),
        ("systolic_bp_mean", "Systolic BP"),
        ("diastolic_bp_mean", "Diastolic BP"),
        ("heart_rate_bpm_mean", "Heart rate"),
        ("BMXBMI", "BMI"),
        ("LBXTC", "Total cholesterol"),
        ("LBDHDD", "HDL cholesterol"),
        ("phq9_score", "PHQ-9 score"),
        ("RIDAGEYR", "Age"),
    ]
    pairs = [(col, label) for col, label in pairs if col in df.columns]
    cols = [col for col, _ in pairs]
    labels = [label for _, label in pairs]
    corr = df[cols].corr(numeric_only=True)

    fig, ax = plt.subplots(figsize=(8, 7))
    im = ax.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_yticks(range(len(cols)))
    ax.set_yticklabels(labels)
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{corr.iloc[i, j]:.2f}", ha="center", va="center", fontsize=8)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    ax.set_title("Correlation With Risk Score And Clinical Markers")
    fig.tight_layout()
    _save(fig, out_dir / "risk_marker_correlation_heatmap.png")


def plot_heart_rate_effect(df: pd.DataFrame, out_dir: Path) -> None:
    before = (
        df["risk_tier_without_heart_rate"]
        .value_counts()
        .reindex(TIER_ORDER)
        .fillna(0)
        .rename("Without heart-rate point")
    )
    after = (
        df["risk_tier"]
        .value_counts()
        .reindex(TIER_ORDER)
        .fillna(0)
        .rename("With heart-rate point")
    )
    tier_compare = pd.concat([before, after], axis=1)
    moved = df[df["tier_changed_by_heart_rate"]]

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("Effect Of Adding Heart Rate >100 bpm To The Risk Score", fontsize=14, fontweight="bold")

    ax = axes[0]
    x = range(len(TIER_ORDER))
    width = 0.36
    ax.bar([i - width / 2 for i in x], tier_compare["Without heart-rate point"], width, label="Without HR", color="#8FBAD9")
    ax.bar([i + width / 2 for i in x], tier_compare["With heart-rate point"], width, label="With HR", color="#A4506D")
    ax.set_xticks(list(x))
    ax.set_xticklabels(TIER_ORDER)
    ax.set_title("Risk tier counts before vs after")
    ax.set_ylabel("Women")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[1]
    if len(moved):
        move_counts = (
            moved.assign(
                transition=moved["risk_tier_without_heart_rate"].astype(str)
                + " to "
                + moved["risk_tier"].astype(str)
            )["transition"]
            .value_counts()
            .sort_index()
        )
        bars = ax.bar(move_counts.index, move_counts.values, color="#A4506D", width=0.45)
        ax.bar_label(bars, padding=3)
        ax.set_ylim(0, max(move_counts.values) * 1.18)
    else:
        ax.text(0.5, 0.5, "No tier changes", ha="center", va="center", transform=ax.transAxes)
        ax.set_xticks([])
    ax.set_title("Tier changes caused by HR point")
    ax.set_ylabel("Women")
    ax.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    _save(fig, out_dir / "heart_rate_score_effect.png")


def plot_depression_effect(df: pd.DataFrame, out_dir: Path) -> None:
    before = (
        df["risk_tier_without_depression"]
        .value_counts()
        .reindex(TIER_ORDER)
        .fillna(0)
        .rename("Without depression point")
    )
    after = (
        df["risk_tier"]
        .value_counts()
        .reindex(TIER_ORDER)
        .fillna(0)
        .rename("With depression point")
    )
    tier_compare = pd.concat([before, after], axis=1)
    moved = df[df["tier_changed_by_depression"]]

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    fig.suptitle("Effect Of Adding PHQ-9 Depression >=10 To The Risk Score", fontsize=14, fontweight="bold")

    ax = axes[0]
    x = range(len(TIER_ORDER))
    width = 0.36
    ax.bar(
        [i - width / 2 for i in x],
        tier_compare["Without depression point"],
        width,
        label="Without depression",
        color="#8FBAD9",
    )
    ax.bar(
        [i + width / 2 for i in x],
        tier_compare["With depression point"],
        width,
        label="With depression",
        color="#B65F8A",
    )
    ax.set_xticks(list(x))
    ax.set_xticklabels(TIER_ORDER)
    ax.set_title("Risk tier counts before vs after")
    ax.set_ylabel("Women")
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)

    ax = axes[1]
    if len(moved):
        move_counts = (
            moved.assign(
                transition=moved["risk_tier_without_depression"].astype(str)
                + " to "
                + moved["risk_tier"].astype(str)
            )["transition"]
            .value_counts()
            .sort_index()
        )
        bars = ax.bar(move_counts.index, move_counts.values, color="#B65F8A", width=0.45)
        ax.bar_label(bars, padding=3)
        ax.set_ylim(0, max(move_counts.values) * 1.18)
    else:
        ax.text(0.5, 0.5, "No tier changes", ha="center", va="center", transform=ax.transAxes)
        ax.set_xticks([])
    ax.set_title("Tier changes caused by depression point")
    ax.set_ylabel("Women")
    ax.spines[["top", "right"]].set_visible(False)

    fig.tight_layout()
    _save(fig, out_dir / "depression_score_effect.png")


def write_markdown_report(df: pd.DataFrame, impact: pd.DataFrame, summary: dict, out_dir: Path) -> None:
    top = impact.sort_values("high_risk_pct_difference", ascending=False).head(5)
    lines = [
        "# NHANES Risk Score Population Analysis",
        "",
        "This report analyzes adult female NHANES respondents with pregnancy history.",
        "",
        "## Population",
        "",
        f"- Rows: {summary['rows']:,}",
        f"- Mean risk score: {summary['risk_score_mean']}",
        f"- Risk score range: {summary['risk_score_min']} to {summary['risk_score_max']}",
        f"- Mean systolic BP: {summary['mean_systolic_bp']} mmHg",
        f"- Mean diastolic BP: {summary['mean_diastolic_bp']} mmHg",
        f"- Mean heart rate: {summary['mean_heart_rate_bpm']} bpm",
        f"- Mean PHQ-9 score: {summary['mean_phq9_score']}",
        f"- Complete PHQ-9 rows: {summary['phq9_complete_rows']:,}",
        f"- PHQ-9 depression >=10 rows: {summary['depression_phq9_moderate_rows']:,}",
        f"- Risk tier changes due to depression point: {summary['risk_tier_changes_due_to_depression']:,}",
        f"- Elevated heart rate rows: {summary['elevated_heart_rate_rows']:,}",
        f"- Risk tier changes due to heart-rate point: {summary['risk_tier_changes_due_to_heart_rate']:,}",
        f"- Score recalculation mismatches: {summary['score_recalculation_mismatches']}",
        "",
        "## Risk Tiers",
        "",
    ]
    for tier in TIER_ORDER:
        lines.append(
            f"- {tier}: {summary['risk_tier_counts'][tier]:,} "
            f"({summary['risk_tier_pct'][tier]}%)"
        )

    lines.extend(["", "## Strongest High-Risk Separators", ""])
    for row in top.to_dict(orient="records"):
        lines.append(
            f"- {row['label']}: high-risk share is {row['high_risk_pct_difference']} "
            f"percentage points higher when present; mean score difference {row['mean_score_difference']}."
        )

    lines.extend(
        [
            "",
            "## Generated Images",
            "",
            "- `risk_population_overview.png`",
            "- `risk_factor_impact.png`",
            "- `risk_score_composition_by_tier.png`",
            "- `vitals_by_risk_tier.png`",
            "- `risk_marker_correlation_heatmap.png`",
            "- `heart_rate_score_effect.png`",
            "- `depression_score_effect.png`",
        ]
    )

    (out_dir / "risk_population_analysis.md").write_text("\n".join(lines))


def generate_analysis(input_path: Path = NHANES_PATH, out_dir: Path = OUT_DIR) -> dict:
    if not HAS_MPL:
        raise RuntimeError("matplotlib is required to generate images")

    out_dir.mkdir(parents=True, exist_ok=True)
    df = add_factor_points(load_data(input_path))
    impact, summary = save_table_outputs(df, out_dir)
    plot_overview(df, impact, out_dir)
    plot_factor_impact(impact, out_dir)
    plot_factor_points_by_tier(df, out_dir)
    plot_vitals_by_tier(df, out_dir)
    plot_correlation_heatmap(df, out_dir)
    plot_heart_rate_effect(df, out_dir)
    plot_depression_effect(df, out_dir)
    write_markdown_report(df, impact, summary, out_dir)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate NHANES risk-score population images")
    parser.add_argument("--input", type=Path, default=NHANES_PATH, help="Processed NHANES CSV")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR, help="Output directory")
    args = parser.parse_args()

    summary = generate_analysis(args.input, args.out_dir)
    print(f"Risk analysis saved -> {args.out_dir}")
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
