"""Combine processed NHANES and PRAMS outputs into a shared datasource table."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


DEFAULT_OUT = Path("heartbloom_output")


def _empty_frame() -> pd.DataFrame:
    return pd.DataFrame()


def load_processed(output_dir: Path = DEFAULT_OUT) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load processed NHANES and PRAMS CSVs when they exist."""
    nhanes_path = output_dir / "nhanes_processed.csv"
    prams_path = output_dir / "prams_processed.csv"

    nhanes_df = pd.read_csv(nhanes_path) if nhanes_path.exists() else _empty_frame()
    prams_df = pd.read_csv(prams_path) if prams_path.exists() else _empty_frame()
    return nhanes_df, prams_df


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
            "question": "HeartBloom risk score",
            "response": df.get("risk_tier"),
            "value": df.get("risk_score"),
            "value_unit": "score",
            "sample_size": 1,
            "age": df.get("RIDAGEYR"),
            "bmi": df.get("BMXBMI"),
            "mean_sbp": df.get("mean_sbp"),
            "mean_dbp": df.get("mean_dbp"),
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
            "mean_sbp": pd.NA,
            "mean_dbp": pd.NA,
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


def combine_datasources(
    nhanes_df: pd.DataFrame,
    prams_df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict]:
    """Return a harmonized long-format table and summary metadata."""
    combined = pd.concat(
        [harmonize_nhanes(nhanes_df), harmonize_prams(prams_df)],
        ignore_index=True,
        sort=False,
    )

    summary = {
        "nhanes_input_rows": int(len(nhanes_df)),
        "prams_input_rows": int(len(prams_df)),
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

    return combined, summary


def save_combined(output_dir: Path = DEFAULT_OUT) -> tuple[Path, Path]:
    """Load, combine, and save datasource outputs."""
    output_dir.mkdir(exist_ok=True)
    nhanes_df, prams_df = load_processed(output_dir)
    combined, summary = combine_datasources(nhanes_df, prams_df)

    combined_path = output_dir / "heartbloom_combined_long.csv"
    summary_path = output_dir / "combined_datasource_summary.json"

    combined.to_csv(combined_path, index=False)
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)

    return combined_path, summary_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Combine processed HeartBloom datasources")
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
