"""Run the NHANES-only MIMO_score pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from analysis import analyse_nhanes, plot_nhanes
from nhanes import build_nhanes, export_nhanes_raw_csv


def main() -> None:
    parser = argparse.ArgumentParser(description="Run NHANES processing only")
    parser.add_argument(
        "--cycles",
        nargs="+",
        default=["2017-2018"],
        help="NHANES cycles to download",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("MIMO_score_output"),
        help="Output directory",
    )
    parser.add_argument("--no-plots", action="store_true", help="Skip charts")
    parser.add_argument(
        "--export-raw",
        action="store_true",
        help="Export available 2015-2026 raw NHANES modules to nhanes/raw",
    )
    args = parser.parse_args()

    args.output_dir.mkdir(exist_ok=True)

    if args.export_raw:
        files, manifest = export_nhanes_raw_csv()
        print(f"Raw NHANES CSV files saved: {len(files)}")
        print(f"Raw manifest saved -> {manifest}")

    df = build_nhanes(cycles=args.cycles)
    stats = analyse_nhanes(df)
    df.to_csv(args.output_dir / "nhanes_processed.csv", index=False)
    df[df["risk_tier"] == "High"].to_csv(args.output_dir / "nhanes_high_risk.csv", index=False)

    print("\nNHANES Summary")
    print(
        f"  Adult women with pregnancy hx: "
        f"{stats['total_adult_women_with_pregnancy_hx']:,}"
    )
    print(
        f"  Gestational diabetes history : "
        f"{stats['gest_dm_n']:,} ({stats['gest_dm_pct']}%)"
    )
    print(f"  Current hypertension         : {stats['current_htn_n']:,} ({stats['current_htn_pct']}%)")
    print(
        f"  PHQ-9 depression >=10        : "
        f"{stats['depression_phq9_moderate_n']:,} ({stats['depression_phq9_moderate_pct']}%)"
    )
    print(
        f"  Elevated heart rate >100 bpm : "
        f"{stats['elevated_heart_rate_n']:,} ({stats['elevated_heart_rate_pct']}%)"
    )
    print("  HDP history availability     : not available in current NHANES extract")
    print(f"  Risk tiers                   : {stats['risk_tier_counts']}")

    if not args.no_plots:
        plot_nhanes(df, args.output_dir)


if __name__ == "__main__":
    main()
