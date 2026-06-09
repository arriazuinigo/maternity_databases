"""Prepare FinnGen GWAS endpoint metadata and local summary-stat extracts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


FINNGEN_RELEASE = "DF13"
FINNGEN_BROWSER = "https://r13.finngen.fi"
FINNGEN_ACCESS_URL = "https://www.finngen.fi/en/access_results"
FINNGEN_RESULTS_FORMAT_URL = (
    "https://docs.finngen.fi/finngen-data-specifics/green-library-data-aggregate-data/"
    "core-analysis-results-files/gwas-results-format"
)

RAW_DIR = Path(__file__).resolve().parent / "raw"

FINNGEN_ENDPOINTS = [
    {
        "endpoint_id": "O15_PREECLAMPS",
        "endpoint_name": "Pre-eclampsia",
        "condition_group": "preeclampsia",
        "icd10_codes": "O14",
        "risteys_url": "https://risteys.finngen.fi/endpoints/O15_PREECLAMPS",
        "pheweb_url": "https://r13.finngen.fi/pheno/O15_PREECLAMPS",
        "expected_summary_filename": "O15_PREECLAMPS.gz",
        "finnGen_female_cases_risteys": 9256,
        "period_prevalence_pct_risteys": 3.29,
    },
    {
        "endpoint_id": "O15_GESTAT_HYPERT",
        "endpoint_name": "Gestational [pregnancy-induced] hypertension",
        "condition_group": "gestational_hypertension",
        "icd10_codes": "O13",
        "risteys_url": "https://risteys.finngen.fi/endpoints/O15_GESTAT_HYPERT",
        "pheweb_url": "https://r13.finngen.fi/pheno/O15_GESTAT_HYPERT",
        "expected_summary_filename": "O15_GESTAT_HYPERT.gz",
        "finnGen_female_cases_risteys": 12482,
        "period_prevalence_pct_risteys": 4.43,
    },
    {
        "endpoint_id": "O15_PRE_OR_ECLAMPSIA",
        "endpoint_name": "Pre-eclampsia or eclampsia",
        "condition_group": "preeclampsia_or_eclampsia",
        "icd10_codes": "O11, O14, O15",
        "risteys_url": "https://risteys.finngen.fi/endpoints/O15_PRE_OR_ECLAMPSIA",
        "pheweb_url": "https://r13.finngen.fi/pheno/O15_PRE_OR_ECLAMPSIA",
        "expected_summary_filename": "O15_PRE_OR_ECLAMPSIA.gz",
        "finnGen_female_cases_risteys": 9956,
        "period_prevalence_pct_risteys": 3.53,
    },
]

SUMMARY_COLUMNS = [
    "#chrom",
    "pos",
    "ref",
    "alt",
    "rsids",
    "nearest_genes",
    "pval",
    "mlogp",
    "beta",
    "sebeta",
    "af_alt",
    "af_alt_cases",
    "af_alt_controls",
]


def endpoint_manifest() -> pd.DataFrame:
    """Return FinnGen HDP endpoint metadata."""
    df = pd.DataFrame(FINNGEN_ENDPOINTS)
    df["source"] = "finngen"
    df["release"] = FINNGEN_RELEASE
    df["browser"] = FINNGEN_BROWSER
    df["access_url"] = FINNGEN_ACCESS_URL
    df["results_format_url"] = FINNGEN_RESULTS_FORMAT_URL
    return df


def _candidate_files(raw_dir: Path, endpoint_id: str) -> list[Path]:
    patterns = [
        f"*{endpoint_id}*.tsv.gz",
        f"*{endpoint_id}*.gz",
        f"*{endpoint_id}*.tsv",
        f"*{endpoint_id}*.csv",
    ]
    files: list[Path] = []
    for pattern in patterns:
        files.extend(raw_dir.glob(pattern))
    return sorted(set(files))


def _read_table(path: Path, chunksize: int | None = None):
    sep = "," if path.suffix == ".csv" else "\t"
    return pd.read_csv(path, sep=sep, chunksize=chunksize, low_memory=False)


def _normalize_variant_columns(df: pd.DataFrame) -> pd.DataFrame:
    rename = {
        "chrom": "#chrom",
        "chr": "#chrom",
        "position": "pos",
        "se": "sebeta",
        "stderr": "sebeta",
        "p": "pval",
        "p_value": "pval",
        "gene_most_severe": "nearest_genes",
    }
    df = df.rename(columns={key: value for key, value in rename.items() if key in df.columns})

    for col in ["pval", "mlogp", "beta", "sebeta", "af_alt", "af_alt_cases", "af_alt_controls"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    return df


def _extract_endpoint_variants(
    path: Path,
    endpoint: dict,
    pvalue_threshold: float,
    top_n: int,
    chunksize: int,
) -> pd.DataFrame:
    selected: list[pd.DataFrame] = []

    for chunk in _read_table(path, chunksize=chunksize):
        chunk = _normalize_variant_columns(chunk)
        if "pval" not in chunk.columns:
            continue

        sig = chunk[chunk["pval"] <= pvalue_threshold].copy()
        if not sig.empty:
            selected.append(sig)

        if top_n:
            selected.append(chunk.nsmallest(top_n, "pval"))

    if not selected:
        return pd.DataFrame()

    out = pd.concat(selected, ignore_index=True)
    if "pval" in out.columns:
        out = out.sort_values("pval").drop_duplicates().head(top_n)

    keep = [col for col in SUMMARY_COLUMNS if col in out.columns]
    out = out[keep].copy()
    out["endpoint_id"] = endpoint["endpoint_id"]
    out["endpoint_name"] = endpoint["endpoint_name"]
    out["condition_group"] = endpoint["condition_group"]
    out["release"] = FINNGEN_RELEASE
    out["source_file"] = str(path)
    out["record_level"] = "gwas_variant"
    return out


def load_local_summary_stats(
    raw_dir: Path = RAW_DIR,
    pvalue_threshold: float = 5e-8,
    top_n: int = 500,
    chunksize: int = 250_000,
) -> pd.DataFrame:
    """Parse local FinnGen summary-stat files placed in ``raw_dir``."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    variant_frames: list[pd.DataFrame] = []

    for endpoint in FINNGEN_ENDPOINTS:
        files = _candidate_files(raw_dir, endpoint["endpoint_id"])
        if not files:
            continue

        variants = _extract_endpoint_variants(
            files[0],
            endpoint=endpoint,
            pvalue_threshold=pvalue_threshold,
            top_n=top_n,
            chunksize=chunksize,
        )
        if not variants.empty:
            variant_frames.append(variants)

    if not variant_frames:
        return pd.DataFrame()

    return pd.concat(variant_frames, ignore_index=True, sort=False)


def export_finngen_raw_csv(
    start_year: int = 2015,
    end_year: int = 2026,
    raw_dir: Path = RAW_DIR,
    pvalue_threshold: float = 5e-8,
    top_n: int = 500,
    chunksize: int = 250_000,
) -> tuple[list[Path], Path]:
    """Save FinnGen raw endpoint/access metadata and optional local variant CSVs."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    manifest_rows: list[dict] = []

    metadata = endpoint_manifest().copy()
    metadata["requested_start_year"] = start_year
    metadata["requested_end_year"] = end_year
    metadata["year_scope_note"] = (
        "FinnGen GWAS summary statistics are release-based, not annual 2015-2026 files."
    )

    metadata_path = raw_dir / "finngen_hdp_endpoints_2015_2026_raw.csv"
    metadata.to_csv(metadata_path, index=False)
    written.append(metadata_path)

    for row in metadata.to_dict(orient="records"):
        files = _candidate_files(raw_dir, row["endpoint_id"])
        manifest_rows.append(
            {
                "source": "finngen",
                "release": FINNGEN_RELEASE,
                "requested_start_year": start_year,
                "requested_end_year": end_year,
                "endpoint_id": row["endpoint_id"],
                "endpoint_name": row["endpoint_name"],
                "raw_summary_stats_present": bool(files),
                "expected_summary_filename": row["expected_summary_filename"],
                "local_summary_stats_file": str(files[0]) if files else "",
                "csv_path": str(metadata_path),
                "status": "endpoint_metadata_saved",
                "access_url": FINNGEN_ACCESS_URL,
                "pheweb_url": row["pheweb_url"],
                "risteys_url": row["risteys_url"],
            }
        )

    variants = load_local_summary_stats(
        raw_dir=raw_dir,
        pvalue_threshold=pvalue_threshold,
        top_n=top_n,
        chunksize=chunksize,
    )
    if not variants.empty:
        variants_path = raw_dir / "finngen_hdp_variants_2015_2026_raw_extract.csv"
        variants.to_csv(variants_path, index=False)
        written.append(variants_path)
        manifest_rows.append(
            {
                "source": "finngen",
                "release": FINNGEN_RELEASE,
                "requested_start_year": start_year,
                "requested_end_year": end_year,
                "endpoint_id": "all_available_local_summary_stats",
                "endpoint_name": "Top/significant local GWAS variant extract",
                "raw_summary_stats_present": True,
                "expected_summary_filename": "",
                "local_summary_stats_file": "",
                "csv_path": str(variants_path),
                "status": "variant_extract_saved",
                "access_url": FINNGEN_ACCESS_URL,
                "pheweb_url": FINNGEN_BROWSER,
                "risteys_url": "https://risteys.finngen.fi/",
            }
        )

    manifest_path = raw_dir / "finngen_raw_manifest_2015_2026.csv"
    pd.DataFrame(manifest_rows).to_csv(manifest_path, index=False)
    return written, manifest_path


def build_finngen(
    raw_dir: Path = RAW_DIR,
    pvalue_threshold: float = 5e-8,
    top_n: int = 500,
    chunksize: int = 250_000,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Return endpoint metadata, local variant extracts, and run summary."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    metadata = endpoint_manifest()
    variants = load_local_summary_stats(
        raw_dir=raw_dir,
        pvalue_threshold=pvalue_threshold,
        top_n=top_n,
        chunksize=chunksize,
    )

    summary = {
        "release": FINNGEN_RELEASE,
        "endpoint_count": int(len(metadata)),
        "variant_rows": int(len(variants)),
        "raw_dir": str(raw_dir),
        "access_url": FINNGEN_ACCESS_URL,
        "browser": FINNGEN_BROWSER,
        "notes": (
            "FinnGen summary statistics are free, but download instructions are "
            "sent after completing the FinnGen access form. Place downloaded "
            "endpoint .gz/.tsv.gz files in finngen/raw/ to extract variants."
        ),
    }

    return metadata, variants, summary


def save_finngen(
    output_dir: Path = Path("MIMO_score_output"),
    raw_dir: Path = RAW_DIR,
    pvalue_threshold: float = 5e-8,
    top_n: int = 500,
    chunksize: int = 250_000,
) -> tuple[Path, Path, Path]:
    """Save FinnGen endpoint manifest, processed rows, and summary metadata."""
    output_dir.mkdir(exist_ok=True)
    metadata, variants, summary = build_finngen(
        raw_dir=raw_dir,
        pvalue_threshold=pvalue_threshold,
        top_n=top_n,
        chunksize=chunksize,
    )

    manifest_path = output_dir / "finngen_endpoint_manifest.csv"
    processed_path = output_dir / "finngen_processed.csv"
    summary_path = output_dir / "finngen_summary.json"

    metadata.to_csv(manifest_path, index=False)
    if variants.empty:
        processed = metadata.copy()
        processed["record_level"] = "gwas_endpoint"
    else:
        processed = variants
    processed.to_csv(processed_path, index=False)

    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    return manifest_path, processed_path, summary_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare FinnGen HDP GWAS summary stats")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("MIMO_score_output"),
        help="Output directory",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=RAW_DIR,
        help="Folder containing downloaded FinnGen .gz/.tsv.gz files",
    )
    parser.add_argument(
        "--pvalue-threshold",
        type=float,
        default=5e-8,
        help="Genome-wide significance threshold for extracted variants",
    )
    parser.add_argument("--top-n", type=int, default=500, help="Top variants to keep per endpoint")
    parser.add_argument("--chunksize", type=int, default=250_000, help="Rows per read chunk")
    parser.add_argument(
        "--export-raw",
        action="store_true",
        help="Export FinnGen endpoint/access metadata to finngen/raw CSVs",
    )
    args = parser.parse_args()

    if args.export_raw:
        files, manifest = export_finngen_raw_csv(
            raw_dir=args.raw_dir,
            pvalue_threshold=args.pvalue_threshold,
            top_n=args.top_n,
            chunksize=args.chunksize,
        )
        print(f"Raw FinnGen CSV files saved: {len(files)}")
        print(f"Raw manifest saved -> {manifest}")

    manifest_path, processed_path, summary_path = save_finngen(
        output_dir=args.output_dir,
        raw_dir=args.raw_dir,
        pvalue_threshold=args.pvalue_threshold,
        top_n=args.top_n,
        chunksize=args.chunksize,
    )
    print(f"FinnGen endpoint manifest saved -> {manifest_path}")
    print(f"FinnGen processed data saved -> {processed_path}")
    print(f"FinnGen summary saved -> {summary_path}")


if __name__ == "__main__":
    main()
