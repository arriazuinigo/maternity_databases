"""Run the PRAMS-only HeartBloom pipeline."""

from __future__ import annotations

import argparse
from pathlib import Path

from analysis import analyse_prams, plot_prams
from prams import export_prams_raw_csv, fetch_prams


def main() -> None:
    parser = argparse.ArgumentParser(description="Run PRAMS processing only")
    parser.add_argument(
        "--prams-limit",
        type=int,
        default=5_000,
        help="Rows per PRAMS API page",
    )
    parser.add_argument(
        "--prams-max-rows",
        type=int,
        default=None,
        help="Optional development cap for total rows fetched",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("heartbloom_output"),
        help="Output directory",
    )
    parser.add_argument("--no-plots", action="store_true", help="Skip charts")
    parser.add_argument(
        "--export-raw",
        action="store_true",
        help="Export available 2015-2026 raw PRAMS indicator workbooks to prams/raw",
    )
    args = parser.parse_args()

    args.output_dir.mkdir(exist_ok=True)

    if args.export_raw:
        files, manifest = export_prams_raw_csv()
        print(f"Raw PRAMS CSV files saved: {len(files)}")
        print(f"Raw manifest saved -> {manifest}")

    df = fetch_prams(limit=args.prams_limit, max_rows=args.prams_max_rows)
    stats = analyse_prams(df)
    df.to_csv(args.output_dir / "prams_processed.csv", index=False)

    print("\nPRAMS Summary")
    print(f"  Filtered rows: {len(df):,}")
    if "by_topic" in stats:
        print(f"  Topics: {len(stats['by_topic']):,}")

    if not args.no_plots:
        plot_prams(df, args.output_dir)


if __name__ == "__main__":
    main()
