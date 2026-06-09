"""Create comparison-ready CSVs for NHANES, PRAMS, and FinnGen.

The raw files are intentionally preserved in each source folder. This script
creates one cleaner per-source comparison file and one normalized cross-source
file for quick side-by-side review.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


OUTPUT_DIR = Path("MIMO_score_output")
NHANES_DIR = Path("nhanes")
PRAMS_DIR = Path("prams")
FINNGEN_DIR = Path("finngen")
COMPARISON_DIR = Path("comparison")

COMMON_COLUMNS = [
    "source",
    "comparison_level",
    "period",
    "year_start",
    "year_end",
    "geography",
    "population",
    "phenotype",
    "measure",
    "value",
    "value_unit",
    "n_records",
    "n_cases",
    "source_detail",
    "notes",
]


def _read_csv(path: Path, **kwargs) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False, **kwargs)


def _cycle_years(cycle: str) -> tuple[int | None, int | None]:
    mapping = {
        "2015-2016": (2015, 2016),
        "2017-2018": (2017, 2018),
        "2017-March 2020": (2017, 2020),
        "2021-2023": (2021, 2023),
    }
    return mapping.get(str(cycle), (None, None))


def _percent(numerator: float, denominator: float) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator * 100, 2)


def build_nhanes_comparison(
    output_dir: Path = OUTPUT_DIR,
    source_dir: Path = NHANES_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create NHANES comparison rows from processed data and raw manifest."""
    df = _read_csv(output_dir / "nhanes_processed.csv")
    manifest = _read_csv(source_dir / "raw" / "nhanes_raw_manifest_2015_2026.csv")

    if df.empty:
        return pd.DataFrame(), pd.DataFrame()

    rows: list[dict] = []
    for cycle, group in df.groupby("cycle", dropna=False):
        year_start, year_end = _cycle_years(str(cycle))
        total = len(group)
        gest_dm_n = int(group.get("gest_dm_hx", pd.Series(dtype=float)).fillna(0).sum())
        current_htn_n = int(group.get("current_htn", pd.Series(dtype=float)).fillna(0).sum())
        obese_n = int(group.get("obese", pd.Series(dtype=float)).fillna(0).sum())
        dyslipidemia_n = int(group.get("dyslipidemia", pd.Series(dtype=float)).fillna(0).sum())
        elevated_hr_n = int(
            group.get("elevated_heart_rate", pd.Series(dtype=float)).fillna(0).sum()
        )
        depression_n = int(
            group.get("depression_phq9_moderate", pd.Series(dtype=float)).fillna(0).sum()
        )
        phq9_complete_n = int(
            group.get("phq9_complete", pd.Series(dtype=float)).fillna(0).sum()
        )
        recent_postpartum_n = int(
            group.get("recent_postpartum_12mo", pd.Series(dtype=float)).fillna(0).sum()
        )

        base = {
            "source": "NHANES",
            "comparison_level": "person_level_cycle_summary",
            "period": cycle,
            "year_start": year_start,
            "year_end": year_end,
            "geography": "United States",
            "population": "Female respondents with pregnancy history",
            "n_records": total,
            "source_detail": "NHANES processed person-level file",
        }

        metrics = [
            (
                "Recent postpartum <=12 months",
                "prevalence",
                _percent(recent_postpartum_n, total),
                "%",
                recent_postpartum_n,
            ),
            ("Gestational diabetes history", "prevalence", _percent(gest_dm_n, total), "%", gest_dm_n),
            ("Current hypertension", "prevalence", _percent(current_htn_n, total), "%", current_htn_n),
            ("Obesity", "prevalence", _percent(obese_n, total), "%", obese_n),
            ("Dyslipidemia", "prevalence", _percent(dyslipidemia_n, total), "%", dyslipidemia_n),
            ("Elevated heart rate >100 bpm", "prevalence", _percent(elevated_hr_n, total), "%", elevated_hr_n),
            ("PHQ-9 complete", "prevalence", _percent(phq9_complete_n, total), "%", phq9_complete_n),
            (
                "PHQ-9 depression >=10",
                "prevalence",
                _percent(depression_n, total),
                "%",
                depression_n,
            ),
            (
                "PHQ-9 score",
                "mean",
                round(group["phq9_score"].mean(), 2) if "phq9_score" in group.columns else None,
                "score",
                None,
            ),
            ("Risk score", "mean", round(group["risk_score"].mean(), 2), "score", None),
            ("Age", "mean", round(group["RIDAGEYR"].mean(), 2), "years", None),
            ("BMI", "mean", round(group["BMXBMI"].mean(), 2), "kg/m2", None),
            ("Systolic BP", "low", round(group["systolic_bp_low"].min(), 2), "mmHg", None),
            ("Systolic BP", "average", round(group["systolic_bp_mean"].mean(), 2), "mmHg", None),
            ("Systolic BP", "high", round(group["systolic_bp_high"].max(), 2), "mmHg", None),
            ("Diastolic BP", "low", round(group["diastolic_bp_low"].min(), 2), "mmHg", None),
            ("Diastolic BP", "average", round(group["diastolic_bp_mean"].mean(), 2), "mmHg", None),
            ("Diastolic BP", "high", round(group["diastolic_bp_high"].max(), 2), "mmHg", None),
            ("Heart rate", "low", round(group["heart_rate_bpm_low"].min(), 2), "bpm", None),
            ("Heart rate", "average", round(group["heart_rate_bpm_mean"].mean(), 2), "bpm", None),
            ("Heart rate", "high", round(group["heart_rate_bpm_high"].max(), 2), "bpm", None),
        ]

        for phenotype, measure, value, unit, n_cases in metrics:
            rows.append(
                {
                    **base,
                    "phenotype": phenotype,
                    "measure": measure,
                    "value": value,
                    "value_unit": unit,
                    "n_cases": n_cases,
                    "notes": (
                        "Derived from NHANES modules merged by SEQN. "
                        "Depression is derived from DPQ/PHQ-9 when complete. "
                        "Preeclampsia and gestational hypertension history are unavailable "
                        "in the current NHANES extract."
                    ),
                }
            )

        for tier, count in group["risk_tier"].value_counts(dropna=False).items():
            rows.append(
                {
                    **base,
                    "phenotype": f"Risk tier: {tier}",
                    "measure": "count",
                    "value": int(count),
                    "value_unit": "persons",
                    "n_cases": int(count),
                    "notes": "MIMO_score risk tier derived in pipeline.",
                }
            )

    source_specific = pd.DataFrame(rows)

    if not manifest.empty:
        saved_modules = manifest[manifest["status"] == "saved"].copy()
        module_summary = (
            saved_modules.groupby(["cycle", "module"], dropna=False)["rows"]
            .sum()
            .reset_index()
            .rename(columns={"rows": "raw_rows"})
        )
        source_specific = source_specific.merge(
            module_summary.groupby("cycle")["raw_rows"].sum().rename("raw_module_rows"),
            left_on="period",
            right_index=True,
            how="left",
        )

    return source_specific, source_specific[COMMON_COLUMNS]


def build_prams_comparison(
    output_dir: Path = OUTPUT_DIR,
    source_dir: Path = PRAMS_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create PRAMS comparison rows from processed indicators and raw manifest."""
    df = _read_csv(output_dir / "prams_processed.csv")
    manifest = _read_csv(source_dir / "raw" / "prams_raw_manifest_2015_2026.csv")

    if df.empty:
        filtered = pd.DataFrame()
    else:
        df = df.copy()
        df["year"] = pd.to_numeric(df["year"], errors="coerce")
        filtered = df[df["year"].between(2015, 2026, inclusive="both")]

    if filtered.empty:
        return build_prams_raw_workbook_comparison(source_dir)

    group_cols = ["year", "class", "topic"]
    summary = (
        filtered.groupby(group_cols, dropna=False)
        .agg(
            indicator_rows=("data_value", "count"),
            mean_percent=("data_value", "mean"),
            median_percent=("data_value", "median"),
            min_percent=("data_value", "min"),
            max_percent=("data_value", "max"),
            total_sample_size=("sample_size", "sum") if "sample_size" in df.columns else ("data_value", "count"),
        )
        .reset_index()
    )

    rows: list[dict] = []
    for item in summary.to_dict(orient="records"):
        year = int(item["year"]) if pd.notna(item["year"]) else None
        for measure, value, unit in [
            ("mean prevalence", item["mean_percent"], "%"),
            ("median prevalence", item["median_percent"], "%"),
            ("min prevalence", item["min_percent"], "%"),
            ("max prevalence", item["max_percent"], "%"),
            ("indicator row count", item["indicator_rows"], "rows"),
        ]:
            rows.append(
                {
                    "source": "PRAMS",
                    "comparison_level": "aggregate_indicator_topic_year",
                    "period": str(year),
                    "year_start": year,
                    "year_end": year,
                    "geography": "United States PRAMS sites",
                    "population": "Postpartum survey respondents, aggregate indicators",
                    "phenotype": item["topic"],
                    "measure": measure,
                    "value": round(value, 2) if pd.notna(value) else None,
                    "value_unit": unit,
                    "n_records": int(item["indicator_rows"]) if pd.notna(item["indicator_rows"]) else None,
                    "n_cases": None,
                    "source_detail": item["class"],
                    "notes": "Aggregated from PRAMS processed indicator rows.",
                    "total_sample_size": item["total_sample_size"],
                }
            )

    source_specific = pd.DataFrame(rows)

    if not manifest.empty:
        raw_saved = manifest[manifest["status"] == "saved"].groupby("year").size().rename("raw_sheet_count")
        source_specific = source_specific.merge(
            raw_saved,
            left_on="year_start",
            right_index=True,
            how="left",
        )

    return source_specific, source_specific[COMMON_COLUMNS]


def _first_text_values(df: pd.DataFrame, limit: int = 3) -> str:
    values: list[str] = []
    for col in df.columns:
        if col in {"prams_year", "source_sheet"}:
            continue
        series = df[col].dropna().astype(str).str.strip()
        for value in series:
            if value and value.lower() != "nan" and value not in values:
                values.append(value)
            if len(values) >= limit:
                return " | ".join(values)
    return ""


def build_prams_raw_workbook_comparison(
    source_dir: Path = PRAMS_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create PRAMS comparison rows from raw 2016-2022 workbook sheet CSVs."""
    raw_dir = source_dir / "raw"
    files = sorted(raw_dir.glob("prams_mch_indicators_*_*.csv"))
    files = [path for path in files if "manifest" not in path.name]

    rows: list[dict] = []
    for path in files:
        df = _read_csv(path)
        if df.empty:
            continue

        year = pd.to_numeric(df.get("prams_year", pd.Series([None])).iloc[0], errors="coerce")
        year = int(year) if pd.notna(year) else None
        sheet = str(df.get("source_sheet", pd.Series([path.stem])).iloc[0])
        indicator_preview = _first_text_values(df)

        rows.append(
            {
                "source": "PRAMS",
                "comparison_level": "raw_workbook_sheet",
                "period": str(year),
                "year_start": year,
                "year_end": year,
                "geography": "United States PRAMS sites",
                "population": "Postpartum survey respondents, MCH indicators",
                "phenotype": sheet,
                "measure": "raw sheet row count",
                "value": len(df),
                "value_unit": "rows",
                "n_records": len(df),
                "n_cases": None,
                "source_detail": path.name,
                "notes": indicator_preview,
                "column_count": len(df.columns),
            }
        )

    source_specific = pd.DataFrame(rows)
    if source_specific.empty:
        source_specific = pd.DataFrame(columns=[*COMMON_COLUMNS, "column_count"])

    return source_specific, source_specific[COMMON_COLUMNS]


def build_finngen_comparison(
    output_dir: Path = OUTPUT_DIR,
    source_dir: Path = FINNGEN_DIR,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create FinnGen comparison rows from endpoint metadata or variant extracts."""
    processed = _read_csv(output_dir / "finngen_processed.csv")
    raw_metadata = _read_csv(source_dir / "raw" / "finngen_hdp_endpoints_2015_2026_raw.csv")
    df = processed if not processed.empty else raw_metadata

    if df.empty:
        return pd.DataFrame(), pd.DataFrame()

    rows: list[dict] = []
    for item in df.to_dict(orient="records"):
        record_level = item.get("record_level", "gwas_endpoint")
        if record_level == "gwas_variant":
            phenotype = item.get("endpoint_name")
            measure = "variant p-value"
            value = item.get("pval")
            unit = "p-value"
            detail = item.get("nearest_genes")
            n_cases = None
            notes = f"Variant {item.get('rsids', '')}".strip()
        else:
            phenotype = item.get("endpoint_name")
            measure = "FinnGen female cases"
            value = item.get("finnGen_female_cases_risteys")
            unit = "cases"
            detail = item.get("endpoint_id")
            n_cases = item.get("finnGen_female_cases_risteys")
            notes = "Release-based GWAS endpoint metadata; not annual 2015-2026 observations."

        rows.append(
            {
                "source": "FinnGen",
                "comparison_level": record_level,
                "period": item.get("release", "DF13"),
                "year_start": item.get("requested_start_year", None),
                "year_end": item.get("requested_end_year", None),
                "geography": "Finland",
                "population": "FinnGen GWAS participants",
                "phenotype": phenotype,
                "measure": measure,
                "value": value,
                "value_unit": unit,
                "n_records": 1,
                "n_cases": n_cases,
                "source_detail": detail,
                "notes": notes,
                "condition_group": item.get("condition_group"),
                "icd10_codes": item.get("icd10_codes"),
                "access_url": item.get("access_url"),
                "pheweb_url": item.get("pheweb_url"),
            }
        )

        if record_level != "gwas_variant" and pd.notna(item.get("period_prevalence_pct_risteys")):
            rows.append(
                {
                    "source": "FinnGen",
                    "comparison_level": "gwas_endpoint",
                    "period": item.get("release", "DF13"),
                    "year_start": item.get("requested_start_year", None),
                    "year_end": item.get("requested_end_year", None),
                    "geography": "Finland",
                    "population": "FinnGen GWAS participants",
                    "phenotype": phenotype,
                    "measure": "period prevalence",
                    "value": item.get("period_prevalence_pct_risteys"),
                    "value_unit": "%",
                    "n_records": 1,
                    "n_cases": n_cases,
                    "source_detail": detail,
                    "notes": "Risteys endpoint metadata.",
                    "condition_group": item.get("condition_group"),
                    "icd10_codes": item.get("icd10_codes"),
                    "access_url": item.get("access_url"),
                    "pheweb_url": item.get("pheweb_url"),
                }
            )

    source_specific = pd.DataFrame(rows)
    return source_specific, source_specific[COMMON_COLUMNS]


def save_comparison_datasets(
    comparison_dir: Path = COMPARISON_DIR,
    output_dir: Path = OUTPUT_DIR,
) -> dict:
    """Save source-specific and all-source comparison CSVs."""
    comparison_dir.mkdir(exist_ok=True)

    builders = {
        "nhanes": build_nhanes_comparison,
        "prams": build_prams_comparison,
        "finngen": build_finngen_comparison,
    }

    normalized_frames: list[pd.DataFrame] = []
    summary: dict = {}

    for source, builder in builders.items():
        source_specific, normalized = builder(output_dir=output_dir)
        source_path = comparison_dir / f"{source}_comparison.csv"
        if source_specific.empty:
            source_specific = pd.DataFrame(columns=COMMON_COLUMNS)
        source_specific.to_csv(source_path, index=False)

        normalized_path = comparison_dir / f"{source}_comparison_normalized.csv"
        if normalized.empty:
            normalized = pd.DataFrame(columns=COMMON_COLUMNS)
        normalized.to_csv(normalized_path, index=False)

        if not normalized.empty:
            normalized_frames.append(normalized)

        summary[source] = {
            "source_specific_path": str(source_path),
            "normalized_path": str(normalized_path),
            "source_specific_rows": int(len(source_specific)),
            "normalized_rows": int(len(normalized)),
        }

    all_sources = (
        pd.concat(normalized_frames, ignore_index=True, sort=False)
        if normalized_frames
        else pd.DataFrame(columns=COMMON_COLUMNS)
    )
    all_sources_path = comparison_dir / "all_databases_comparison.csv"
    all_sources.to_csv(all_sources_path, index=False)

    summary["all_databases"] = {
        "path": str(all_sources_path),
        "rows": int(len(all_sources)),
        "rows_by_source": {
            str(key): int(value)
            for key, value in all_sources["source"].value_counts().to_dict().items()
        }
        if not all_sources.empty
        else {},
    }

    summary_path = comparison_dir / "comparison_summary.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    summary["summary_path"] = str(summary_path)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Build comparison-ready datasource CSVs")
    parser.add_argument(
        "--comparison-dir",
        type=Path,
        default=COMPARISON_DIR,
        help="Directory where comparison CSVs are written",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=OUTPUT_DIR,
        help="Directory containing processed MIMO_score CSVs",
    )
    args = parser.parse_args()

    summary = save_comparison_datasets(args.comparison_dir, args.output_dir)
    print(f"Comparison summary saved -> {summary['summary_path']}")
    for source, info in summary.items():
        if source == "summary_path":
            continue
        print(f"{source}: {info}")


if __name__ == "__main__":
    main()
