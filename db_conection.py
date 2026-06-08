"""HeartBloom CDC data pipeline coordinator.

This file keeps the original entrypoint working while the implementation lives
in datasource-specific packages:

- nhanes/pipeline.py for NHANES
- prams/pipeline.py for PRAMS
- analysis.py for scoring, summaries, and plots
- combine_datasources.py for harmonized outputs
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from analysis import (
    analyse_nhanes,
    analyse_prams,
    demo_patients,
    plot_nhanes,
    plot_prams,
    score_patients,
)
from combine_datasources import save_combined
from nhanes import build_nhanes
from prams import fetch_prams


OUT = Path("heartbloom_output")
OUT.mkdir(exist_ok=True)


def run_nhanes(cycles: list[str], no_plots: bool = False) -> tuple[object, dict]:
    """Run the NHANES pipeline and save processed outputs."""
    nhanes_df = build_nhanes(cycles=cycles)
    stats = analyse_nhanes(nhanes_df)

    print("\nNHANES Summary")
    print(f"  Women with pregnancy history : {stats['total_women_with_pregnancy_hx']:,}")
    print(f"  Any HDP                      : {stats['hdp_any_n']:,} ({stats['hdp_any_pct']}%)")
    print(
        f"  Preeclampsia history         : "
        f"{stats['preeclampsia_n']:,} ({stats['preeclampsia_pct']}%)"
    )
    print(
        f"  Gestational hypertension     : "
        f"{stats['gest_htn_n']:,} ({stats['gest_htn_pct']}%)"
    )
    print(f"  Risk tiers                   : {stats['risk_tier_counts']}")

    nhanes_path = OUT / "nhanes_processed.csv"
    high_risk_path = OUT / "nhanes_high_risk.csv"
    nhanes_df.to_csv(nhanes_path, index=False)
    print(f"\n  Processed data saved -> {nhanes_path}")

    high_risk = nhanes_df[nhanes_df["risk_tier"] == "High"]
    high_risk.to_csv(high_risk_path, index=False)
    print(f"  High-risk subset saved -> {high_risk_path} ({len(high_risk):,} rows)")

    if not no_plots:
        plot_nhanes(nhanes_df, OUT)

    return nhanes_df, stats


def run_prams(
    limit: int,
    no_plots: bool = False,
    max_rows: int | None = None,
) -> tuple[object, dict]:
    """Run the PRAMS pipeline and save processed outputs."""
    prams_df = fetch_prams(limit=limit, max_rows=max_rows)
    stats = analyse_prams(prams_df)

    if "by_topic" in stats:
        print("\nPRAMS - Rows by relevant topic:")
        for topic, values in list(stats["by_topic"].items())[:8]:
            print(f"  {topic[:55]:<55} n={values['count']:>5}  mean={values['mean_pct']:.1f}%")

    if "top10_states_mean_pct" in stats:
        print("\nPRAMS - Top 10 states by mean indicator prevalence:")
        for state, value in stats["top10_states_mean_pct"].items():
            print(f"  {state:<4} {value:.1f}%")

    prams_path = OUT / "prams_processed.csv"
    prams_df.to_csv(prams_path, index=False)
    print(f"\n  Processed data saved -> {prams_path}")

    if not no_plots:
        plot_prams(prams_df, OUT)

    return prams_df, stats


def run_demo_scorer() -> None:
    """Run the HeartBloom batch scorer demo."""
    print("\n-- HeartBloom Batch Scorer (demo) --")
    scored = score_patients(demo_patients())
    print(scored[["id", "age", "risk_score", "risk_tier", "followup_months"]].to_string(index=False))
    scored.to_csv(OUT / "scored_patients_demo.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="HeartBloom CDC data pipeline")
    parser.add_argument(
        "--source",
        choices=["nhanes", "prams", "both"],
        default="both",
        help="Which dataset to process (default: both)",
    )
    parser.add_argument(
        "--cycles",
        nargs="+",
        default=["2017-2018"],
        help="NHANES cycles to download (default: 2017-2018)",
    )
    parser.add_argument(
        "--prams-limit",
        type=int,
        default=5_000,
        help="Rows per PRAMS API page (default: 5000; max recommended: 50000)",
    )
    parser.add_argument(
        "--prams-max-rows",
        type=int,
        default=None,
        help="Optional development cap for total PRAMS rows fetched",
    )
    parser.add_argument(
        "--no-plots",
        action="store_true",
        help="Skip chart generation",
    )
    parser.add_argument(
        "--skip-combine",
        action="store_true",
        help="Do not write the harmonized combined datasource table",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("  HeartBloom CDC Data Pipeline")
    print("=" * 60)

    summary: dict = {}

    if args.source in ("nhanes", "both"):
        _, summary["nhanes"] = run_nhanes(cycles=args.cycles, no_plots=args.no_plots)

    if args.source in ("prams", "both"):
        _, summary["prams"] = run_prams(
            limit=args.prams_limit,
            no_plots=args.no_plots,
            max_rows=args.prams_max_rows,
        )

    run_demo_scorer()

    with open(OUT / "pipeline_summary.json", "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(f"\nFull summary saved -> {OUT / 'pipeline_summary.json'}")

    if not args.skip_combine:
        combined_path, combined_summary_path = save_combined(OUT)
        print(f"Combined datasource saved -> {combined_path}")
        print(f"Combined summary saved -> {combined_summary_path}")

    print("\nDone.")


if __name__ == "__main__":
    main()
