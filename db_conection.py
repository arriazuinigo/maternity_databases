"""MIMO_score CDC data pipeline coordinator.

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
    analyse_finngen,
    analyse_nhanes,
    analyse_prams,
    demo_patients,
    plot_nhanes,
    plot_prams,
    score_patients,
)
from combine_datasources import save_combined
from finngen import build_finngen, export_finngen_raw_csv
from nhanes import build_nhanes, export_nhanes_raw_csv
from prams import export_prams_raw_csv, fetch_prams


OUT = Path("MIMO_score_output")
OUT.mkdir(exist_ok=True)


def export_raw_datasources(
    source: str,
    finngen_raw_dir: Path,
    finngen_pvalue_threshold: float,
    finngen_top_n: int,
) -> None:
    """Export available 2015-2026 raw CSVs into each datasource folder."""
    if source in ("nhanes", "both"):
        files, manifest = export_nhanes_raw_csv()
        print(f"\nRaw NHANES CSV files saved: {len(files)}")
        print(f"Raw NHANES manifest saved -> {manifest}")

    if source in ("prams", "both"):
        files, manifest = export_prams_raw_csv()
        print(f"\nRaw PRAMS CSV files saved: {len(files)}")
        print(f"Raw PRAMS manifest saved -> {manifest}")

    if source in ("finngen", "both"):
        files, manifest = export_finngen_raw_csv(
            raw_dir=finngen_raw_dir,
            pvalue_threshold=finngen_pvalue_threshold,
            top_n=finngen_top_n,
        )
        print(f"\nRaw FinnGen CSV files saved: {len(files)}")
        print(f"Raw FinnGen manifest saved -> {manifest}")


def run_nhanes(cycles: list[str], no_plots: bool = False) -> tuple[object, dict]:
    """Run the NHANES pipeline and save processed outputs."""
    nhanes_df = build_nhanes(cycles=cycles)
    stats = analyse_nhanes(nhanes_df)

    print("\nNHANES Summary")
    print(
        f"  Adult women with pregnancy hx: "
        f"{stats['total_adult_women_with_pregnancy_hx']:,}"
    )
    print(
        f"  Recent postpartum <=12 mo    : "
        f"{stats['recent_postpartum_12mo_n']:,} ({stats['recent_postpartum_12mo_pct']}%)"
    )
    print(
        f"  Gestational diabetes history : "
        f"{stats['gest_dm_n']:,} ({stats['gest_dm_pct']}%)"
    )
    print(f"  Current hypertension         : {stats['current_htn_n']:,} ({stats['current_htn_pct']}%)")
    print(f"  Obesity                      : {stats['obese_n']:,} ({stats['obese_pct']}%)")
    print(f"  Dyslipidemia                 : {stats['dyslipidemia_n']:,} ({stats['dyslipidemia_pct']}%)")
    print(
        f"  PHQ-9 depression >=10        : "
        f"{stats['depression_phq9_moderate_n']:,} ({stats['depression_phq9_moderate_pct']}%)"
    )
    print(
        f"  Elevated heart rate >100 bpm : "
        f"{stats['elevated_heart_rate_n']:,} ({stats['elevated_heart_rate_pct']}%)"
    )
    print(f"  HDP history availability     : not available in current NHANES extract")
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


def run_finngen(
    raw_dir: Path,
    pvalue_threshold: float,
    top_n: int,
) -> tuple[object, dict]:
    """Run FinnGen endpoint metadata and local GWAS summary-stat processing."""
    metadata, variants, _ = build_finngen(
        raw_dir=raw_dir,
        pvalue_threshold=pvalue_threshold,
        top_n=top_n,
    )
    stats = analyse_finngen(metadata, variants)

    manifest_path = OUT / "finngen_endpoint_manifest.csv"
    processed_path = OUT / "finngen_processed.csv"
    summary_path = OUT / "finngen_summary.json"

    metadata.to_csv(manifest_path, index=False)
    processed = variants if not variants.empty else metadata.assign(record_level="gwas_endpoint")
    processed.to_csv(processed_path, index=False)

    with open(summary_path, "w") as f:
        json.dump(stats, f, indent=2, default=str)

    print("\nFinnGen Summary")
    print(f"  Endpoints tracked            : {stats['endpoint_count']:,}")
    print(f"  Variant rows extracted       : {stats['variant_rows']:,}")
    print(f"  Endpoint manifest saved -> {manifest_path}")
    print(f"  Processed data saved -> {processed_path}")

    return processed, stats


def run_demo_scorer() -> None:
    """Run the MIMO_score batch scorer demo."""
    print("\n-- MIMO_score Batch Scorer (demo) --")
    scored = score_patients(demo_patients())
    print(scored[["id", "age", "risk_score", "risk_tier", "followup_months"]].to_string(index=False))
    scored.to_csv(OUT / "scored_patients_demo.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="MIMO_score CDC data pipeline")
    parser.add_argument(
        "--source",
        choices=["nhanes", "prams", "finngen", "both"],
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
        "--finngen-raw-dir",
        type=Path,
        default=Path("finngen/raw"),
        help="Folder containing downloaded FinnGen summary-stat files",
    )
    parser.add_argument(
        "--finngen-pvalue-threshold",
        type=float,
        default=5e-8,
        help="P-value threshold for FinnGen variant extraction",
    )
    parser.add_argument(
        "--finngen-top-n",
        type=int,
        default=500,
        help="Top FinnGen variants to retain per endpoint when raw files exist",
    )
    parser.add_argument(
        "--skip-combine",
        action="store_true",
        help="Do not write the harmonized combined datasource table",
    )
    parser.add_argument(
        "--export-raw",
        action="store_true",
        help="Export available 2015-2026 raw CSVs into each datasource folder",
    )
    parser.add_argument(
        "--raw-only",
        action="store_true",
        help="Only export raw CSVs; skip processed pipeline execution",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("  MIMO_score CDC Data Pipeline")
    print("=" * 60)

    if args.export_raw or args.raw_only:
        export_raw_datasources(
            source=args.source,
            finngen_raw_dir=args.finngen_raw_dir,
            finngen_pvalue_threshold=args.finngen_pvalue_threshold,
            finngen_top_n=args.finngen_top_n,
        )
        if args.raw_only:
            print("\nDone.")
            return

    summary: dict = {}

    if args.source in ("nhanes", "both"):
        _, summary["nhanes"] = run_nhanes(cycles=args.cycles, no_plots=args.no_plots)

    if args.source in ("prams", "both"):
        _, summary["prams"] = run_prams(
            limit=args.prams_limit,
            no_plots=args.no_plots,
            max_rows=args.prams_max_rows,
        )

    if args.source in ("finngen", "both"):
        _, summary["finngen"] = run_finngen(
            raw_dir=args.finngen_raw_dir,
            pvalue_threshold=args.finngen_pvalue_threshold,
            top_n=args.finngen_top_n,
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
