"""Combine processed NHANES, PRAMS, and FinnGen outputs into one table."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


DEFAULT_OUT = Path("MIMO_score_output")


def _empty_frame() -> pd.DataFrame:
    return pd.DataFrame()


def load_processed(
    output_dir: Path = DEFAULT_OUT,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load processed datasource CSVs when they exist."""
    nhanes_path = output_dir / "nhanes_processed.csv"
    prams_path = output_dir / "prams_processed.csv"
    finngen_path = output_dir / "finngen_processed.csv"

    nhanes_df = pd.read_csv(nhanes_path) if nhanes_path.exists() else _empty_frame()
    prams_df = pd.read_csv(prams_path) if prams_path.exists() else _empty_frame()
    finngen_df = pd.read_csv(finngen_path) if finngen_path.exists() else _empty_frame()
    return nhanes_df, prams_df, finngen_df


def harmonize_nhanes(df: pd.DataFrame) -> pd.DataFrame:
    """Map person-level NHANES rows into the shared datasource schema."""
    if df.empty:
        return _empty_frame()

    out = pd.DataFrame(
        {
            "source": "nhanes",
            "record_level": "person",
            "record_id": df.get("SEQN"),
            "year": df.get("cycle"),
            "location_abbr": pd.NA,
            "location_desc": pd.NA,
            "topic": "Individual cardiovascular risk",
            "question": "MIMO_score risk score",
            "response": df.get("risk_tier"),
            "value": df.get("risk_score"),
            "value_unit": "score",
            "sample_size": 1,
            "age": df.get("RIDAGEYR"),
            "bmi": df.get("BMXBMI"),
            "systolic_bp_low": df.get("systolic_bp_low"),
            "systolic_bp_mean": df.get("systolic_bp_mean"),
            "systolic_bp_high": df.get("systolic_bp_high"),
            "diastolic_bp_low": df.get("diastolic_bp_low"),
            "diastolic_bp_mean": df.get("diastolic_bp_mean"),
            "diastolic_bp_high": df.get("diastolic_bp_high"),
            "mean_sbp": df.get("mean_sbp"),
            "mean_dbp": df.get("mean_dbp"),
            "heart_rate_bpm_low": df.get("heart_rate_bpm_low"),
            "heart_rate_bpm_mean": df.get("heart_rate_bpm_mean"),
            "heart_rate_bpm_high": df.get("heart_rate_bpm_high"),
            "elevated_heart_rate": df.get("elevated_heart_rate"),
            "phq9_score": df.get("phq9_score"),
            "phq9_complete": df.get("phq9_complete"),
            "phq9_severity": df.get("phq9_severity"),
            "depression_phq9_moderate": df.get("depression_phq9_moderate"),
            "total_cholesterol": df.get("LBXTC"),
            "hdl_cholesterol": df.get("LBDHDD"),
            "hdp_any": df.get("hdp_any"),
            "preeclampsia_hx": df.get("preeclampsia_hx"),
            "gest_htn_hx": df.get("gest_htn_hx"),
            "gest_dm_hx": df.get("gest_dm_hx"),
            "current_htn": df.get("current_htn"),
            "diabetes_hx": df.get("diabetes_hx"),
            "obese": df.get("obese"),
            "dyslipidemia": df.get("dyslipidemia"),
            "confidence_limit_low": pd.NA,
            "confidence_limit_high": pd.NA,
            "stratification1": pd.NA,
            "stratificationcategory1": pd.NA,
        }
    )
    return out


def harmonize_prams(df: pd.DataFrame) -> pd.DataFrame:
    """Map aggregate PRAMS rows into the shared datasource schema."""
    if df.empty:
        return _empty_frame()

    out = pd.DataFrame(
        {
            "source": "prams",
            "record_level": "aggregate_indicator",
            "record_id": pd.NA,
            "year": df.get("year"),
            "location_abbr": df.get("location_abbr"),
            "location_desc": df.get("location_desc"),
            "topic": df.get("topic"),
            "question": df.get("question"),
            "response": df.get("response"),
            "value": df.get("data_value"),
            "value_unit": df.get("data_value_unit"),
            "sample_size": df.get("sample_size"),
            "age": pd.NA,
            "bmi": pd.NA,
            "systolic_bp_low": pd.NA,
            "systolic_bp_mean": pd.NA,
            "systolic_bp_high": pd.NA,
            "diastolic_bp_low": pd.NA,
            "diastolic_bp_mean": pd.NA,
            "diastolic_bp_high": pd.NA,
            "mean_sbp": pd.NA,
            "mean_dbp": pd.NA,
            "heart_rate_bpm_low": pd.NA,
            "heart_rate_bpm_mean": pd.NA,
            "heart_rate_bpm_high": pd.NA,
            "elevated_heart_rate": pd.NA,
            "phq9_score": pd.NA,
            "phq9_complete": pd.NA,
            "phq9_severity": pd.NA,
            "depression_phq9_moderate": pd.NA,
            "total_cholesterol": pd.NA,
            "hdl_cholesterol": pd.NA,
            "hdp_any": pd.NA,
            "preeclampsia_hx": pd.NA,
            "gest_htn_hx": pd.NA,
            "gest_dm_hx": pd.NA,
            "current_htn": pd.NA,
            "diabetes_hx": pd.NA,
            "obese": pd.NA,
            "dyslipidemia": pd.NA,
            "confidence_limit_low": df.get("confidence_limit_low"),
            "confidence_limit_high": df.get("confidence_limit_high"),
            "stratification1": df.get("stratification1"),
            "stratificationcategory1": df.get("stratificationcategory1"),
        }
    )
    return out


def harmonize_finngen(df: pd.DataFrame) -> pd.DataFrame:
    """Map FinnGen endpoint/variant rows into the shared datasource schema."""
    if df.empty:
        return _empty_frame()

    record_level = (
        df.get("record_level")
        if "record_level" in df.columns
        else pd.Series("gwas_endpoint", index=df.index)
    )
    value = df.get("pval") if "pval" in df.columns else df.get("period_prevalence_pct_risteys")
    value_unit = pd.Series("p_value", index=df.index) if "pval" in df.columns else "period_prevalence_pct"

    out = pd.DataFrame(
        {
            "source": "finngen",
            "record_level": record_level,
            "record_id": df.get("endpoint_id"),
            "year": df.get("release"),
            "location_abbr": "FI",
            "location_desc": "Finland",
            "topic": df.get("endpoint_name"),
            "question": "GWAS summary statistic",
            "response": df.get("condition_group"),
            "value": value,
            "value_unit": value_unit,
            "sample_size": df.get("finnGen_female_cases_risteys"),
            "age": pd.NA,
            "bmi": pd.NA,
            "systolic_bp_low": pd.NA,
            "systolic_bp_mean": pd.NA,
            "systolic_bp_high": pd.NA,
            "diastolic_bp_low": pd.NA,
            "diastolic_bp_mean": pd.NA,
            "diastolic_bp_high": pd.NA,
            "mean_sbp": pd.NA,
            "mean_dbp": pd.NA,
            "heart_rate_bpm_low": pd.NA,
            "heart_rate_bpm_mean": pd.NA,
            "heart_rate_bpm_high": pd.NA,
            "elevated_heart_rate": pd.NA,
            "phq9_score": pd.NA,
            "phq9_complete": pd.NA,
            "phq9_severity": pd.NA,
            "depression_phq9_moderate": pd.NA,
            "total_cholesterol": pd.NA,
            "hdl_cholesterol": pd.NA,
            "hdp_any": pd.NA,
            "preeclampsia_hx": df.get("condition_group").astype("string").str.contains(
                "preeclampsia", na=False
            )
            if "condition_group" in df.columns
            else pd.NA,
            "gest_htn_hx": df.get("condition_group").astype("string").str.contains(
                "gestational_hypertension", na=False
            )
            if "condition_group" in df.columns
            else pd.NA,
            "gest_dm_hx": pd.NA,
            "current_htn": pd.NA,
            "diabetes_hx": pd.NA,
            "obese": pd.NA,
            "dyslipidemia": pd.NA,
            "confidence_limit_low": pd.NA,
            "confidence_limit_high": pd.NA,
            "stratification1": df.get("nearest_genes"),
            "stratificationcategory1": df.get("rsids"),
        }
    )
    return out


def combine_datasources(
    nhanes_df: pd.DataFrame,
    prams_df: pd.DataFrame,
    finngen_df: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Return a harmonized long-format table and summary metadata."""
    finngen_df = finngen_df if finngen_df is not None else _empty_frame()
    combined = pd.concat(
        [harmonize_nhanes(nhanes_df), harmonize_prams(prams_df), harmonize_finngen(finngen_df)],
        ignore_index=True,
        sort=False,
    )

    summary = {
        "nhanes_input_rows": int(len(nhanes_df)),
        "prams_input_rows": int(len(prams_df)),
        "finngen_input_rows": int(len(finngen_df)),
        "combined_rows": int(len(combined)),
        "rows_by_source": {
            str(key): int(value)
            for key, value in combined["source"].value_counts().to_dict().items()
        }
        if not combined.empty and "source" in combined.columns
        else {},
    }

    if not nhanes_df.empty and "risk_tier" in nhanes_df.columns:
        summary["nhanes_risk_tiers"] = {
            str(key): int(value)
            for key, value in nhanes_df["risk_tier"].value_counts().to_dict().items()
        }

    if not prams_df.empty and "topic" in prams_df.columns:
        summary["prams_topics"] = {
            str(key): int(value)
            for key, value in prams_df["topic"].value_counts().head(20).to_dict().items()
        }

    if not finngen_df.empty and "endpoint_id" in finngen_df.columns:
        summary["finngen_endpoints"] = {
            str(key): int(value)
            for key, value in finngen_df["endpoint_id"].value_counts().to_dict().items()
        }

    return combined, summary


def save_combined(output_dir: Path = DEFAULT_OUT) -> tuple[Path, Path]:
    """Load, combine, and save datasource outputs."""
    output_dir.mkdir(exist_ok=True)
    nhanes_df, prams_df, finngen_df = load_processed(output_dir)
    combined, summary = combine_datasources(nhanes_df, prams_df, finngen_df)

    combined_path = output_dir / "MIMO_score_combined_long.csv"
    summary_path = output_dir / "combined_datasource_summary.json"

    combined.to_csv(combined_path, index=False)
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    return combined_path, summary_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Combine processed MIMO_score datasources")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUT,
        help="Directory containing processed datasource CSVs",
    )
    args = parser.parse_args()

    combined_path, summary_path = save_combined(args.output_dir)
    print(f"Combined datasource saved -> {combined_path}")
    print(f"Combined summary saved -> {summary_path}")


if __name__ == "__main__":
    main()
