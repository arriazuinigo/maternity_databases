"""Download, merge, and clean NHANES data for MIMO_score."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import pyreadstat
import requests


NHANES_CYCLES = {
    "2017-2018": {
        "demo": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DEMO_J.xpt",
        "repro": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/RHQ_J.xpt",
        "bpq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/BPQ_J.xpt",
        "bpx": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/BPX_J.xpt",
        "tchol": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/TCHOL_J.xpt",
        "hdl": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/HDL_J.xpt",
        "diq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DIQ_J.xpt",
        "bmx": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/BMX_J.xpt",
        "dpq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DPQ_J.xpt",
    },
    "2015-2016": {
        "demo": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/DEMO_I.xpt",
        "repro": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/RHQ_I.xpt",
        "bpq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/BPQ_I.xpt",
        "bpx": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/BPX_I.xpt",
        "tchol": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/TCHOL_I.xpt",
        "hdl": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/HDL_I.xpt",
        "diq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/DIQ_I.xpt",
        "bmx": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/BMX_I.xpt",
        "dpq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2015/DataFiles/DPQ_I.xpt",
    },
    "2017-March 2020": {
        "demo": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_DEMO.xpt",
        "repro": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_RHQ.xpt",
        "bpq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_BPQ.xpt",
        "bpx": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_BPXO.xpt",
        "tchol": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_TCHOL.xpt",
        "hdl": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_HDL.xpt",
        "diq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_DIQ.xpt",
        "bmx": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_BMX.xpt",
        "dpq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_DPQ.xpt",
    },
    "2021-2023": {
        "demo": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/DEMO_L.xpt",
        "repro": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/RHQ_L.xpt",
        "bpq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/BPQ_L.xpt",
        "bpx": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/BPXO_L.xpt",
        "tchol": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/TCHOL_L.xpt",
        "hdl": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/HDL_L.xpt",
        "diq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/DIQ_L.xpt",
        "bmx": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/BMX_L.xpt",
        "dpq": "https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles/DPQ_L.xpt",
    },
}

NHANES_CYCLE_YEARS = {
    "2015-2016": (2015, 2016),
    "2017-2018": (2017, 2018),
    "2017-March 2020": (2017, 2020),
    "2021-2023": (2021, 2023),
}

NHANES_UNAVAILABLE_WINDOWS = [
    {
        "cycle": "2023-2024",
        "start_year": 2023,
        "end_year": 2024,
        "status": "not_public_in_checked_cdc_xpt_path",
    },
    {
        "cycle": "2025-2026",
        "start_year": 2025,
        "end_year": 2026,
        "status": "not_public_in_checked_cdc_xpt_path",
    },
]

RAW_DIR = Path(__file__).resolve().parent / "raw"

NHANES_KEEP = {
    "demo": [
        "SEQN",
        "RIAGENDR",
        "RIDAGEYR",
        "RIDRETH3",
        "DMDMARTL",
        "INDFMPIR",
        "WTMEC2YR",
        "SDMVPSU",
        "SDMVSTRA",
    ],
    "repro": ["SEQN", "RHQ131", "RHQ160", "RHQ162", "RHQ171", "RHQ197"],
    "bpq": ["SEQN", "BPQ020", "BPQ030", "BPQ040A", "BPQ050A"],
    "bpx": [
        "SEQN",
        "BPXSY1",
        "BPXDI1",
        "BPXSY2",
        "BPXDI2",
        "BPXSY3",
        "BPXDI3",
        "BPXSY4",
        "BPXDI4",
        "BPXPLS",
        "BPXOSY1",
        "BPXODI1",
        "BPXOSY2",
        "BPXODI2",
        "BPXOSY3",
        "BPXODI3",
        "BPXOPLS1",
        "BPXOPLS2",
        "BPXOPLS3",
    ],
    "tchol": ["SEQN", "LBXTC"],
    "hdl": ["SEQN", "LBDHDD"],
    "diq": ["SEQN", "DIQ010"],
    "bmx": ["SEQN", "BMXBMI", "BMXWAIST"],
    "dpq": [
        "SEQN",
        "DPQ010",
        "DPQ020",
        "DPQ030",
        "DPQ040",
        "DPQ050",
        "DPQ060",
        "DPQ070",
        "DPQ080",
        "DPQ090",
        "DPQ100",
    ],
}

NHANES_MISSING = [7, 9, 77, 99, 777, 999]


def _fetch_xpt(url: str, retries: int = 3) -> Optional[pd.DataFrame]:
    """Download an XPT file and return a DataFrame, or None on failure."""
    for attempt in range(1, retries + 1):
        try:
            print(f"    GET {url.split('/')[-1]} ... ", end="", flush=True)
            response = requests.get(
                url,
                timeout=60,
                headers={"User-Agent": "MIMO_score-Research/1.0"},
            )
            response.raise_for_status()
            with tempfile.NamedTemporaryFile(suffix=".XPT") as tmp:
                tmp.write(response.content)
                tmp.flush()
                try:
                    df, _ = pyreadstat.read_xport(tmp.name)
                except UnicodeDecodeError:
                    df = pd.read_sas(tmp.name, format="xport", encoding="latin1")
            print(f"OK ({len(df):,} rows)")
            return df
        except Exception as exc:
            print(f"attempt {attempt} failed: {exc}")
            if attempt < retries:
                time.sleep(2**attempt)
    return None


def _slug(text: str) -> str:
    return (
        text.lower()
        .replace(" ", "_")
        .replace("-", "_")
        .replace("/", "_")
        .replace("march", "mar")
    )


def export_nhanes_raw_csv(
    start_year: int = 2015,
    end_year: int = 2026,
    raw_dir: Path = RAW_DIR,
) -> tuple[list[Path], Path]:
    """Export available raw NHANES XPT modules to per-module CSV files."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    manifest_rows: list[dict] = []

    for cycle, urls in NHANES_CYCLES.items():
        cycle_start, cycle_end = NHANES_CYCLE_YEARS[cycle]
        if cycle_end < start_year or cycle_start > end_year:
            continue

        for module, url in urls.items():
            df = _fetch_xpt(url)
            filename = f"nhanes_{_slug(cycle)}_{module}_raw.csv"
            path = raw_dir / filename
            status = "download_failed"
            row_count = 0

            if df is not None:
                df = df.copy()
                df.insert(0, "nhanes_cycle", cycle)
                df.insert(1, "nhanes_module", module)
                df.to_csv(path, index=False)
                written.append(path)
                status = "saved"
                row_count = len(df)

            manifest_rows.append(
                {
                    "source": "nhanes",
                    "cycle": cycle,
                    "start_year": cycle_start,
                    "end_year": cycle_end,
                    "module": module,
                    "url": url,
                    "csv_path": str(path if status == "saved" else ""),
                    "rows": row_count,
                    "status": status,
                }
            )

    for row in NHANES_UNAVAILABLE_WINDOWS:
        if row["end_year"] >= start_year and row["start_year"] <= end_year:
            manifest_rows.append({"source": "nhanes", "module": "", "url": "", **row})

    manifest_path = raw_dir / "nhanes_raw_manifest_2015_2026.csv"
    pd.DataFrame(manifest_rows).to_csv(manifest_path, index=False)
    return written, manifest_path


def _keep_cols(df: pd.DataFrame, module: str) -> pd.DataFrame:
    wanted = [col for col in NHANES_KEEP[module] if col in df.columns]
    return df[wanted].copy()


def _recode_missing(df: pd.DataFrame) -> pd.DataFrame:
    num_cols = df.select_dtypes(include="number").columns
    for col in num_cols:
        df[col] = df[col].replace(NHANES_MISSING, np.nan)
    return df


def _yes_flag(df: pd.DataFrame, col: str) -> pd.Series:
    """Return nullable yes/no flag where NHANES code 1 means yes."""
    if col not in df.columns:
        return pd.Series(pd.NA, index=df.index, dtype="Int64")
    return (df[col] == 1).astype("Int64")


def _present_cols(df: pd.DataFrame, cols: list[str]) -> list[str]:
    return [col for col in cols if col in df.columns]


def _measurement_summary(df: pd.DataFrame, cols: list[str], prefix: str) -> None:
    present = _present_cols(df, cols)
    if not present:
        df[f"{prefix}_low"] = np.nan
        df[f"{prefix}_mean"] = np.nan
        df[f"{prefix}_high"] = np.nan
        return

    values = df[present]
    df[f"{prefix}_low"] = values.min(axis=1)
    df[f"{prefix}_mean"] = values.mean(axis=1)
    df[f"{prefix}_high"] = values.max(axis=1)


def _derive_phq9(df: pd.DataFrame) -> None:
    """Derive PHQ-9 depression score fields from NHANES DPQ items."""
    item_cols = [
        "DPQ010",
        "DPQ020",
        "DPQ030",
        "DPQ040",
        "DPQ050",
        "DPQ060",
        "DPQ070",
        "DPQ080",
        "DPQ090",
    ]
    present = _present_cols(df, item_cols)
    if len(present) < len(item_cols):
        df["phq9_score"] = np.nan
        df["phq9_complete"] = 0
        df["phq9_severity"] = pd.NA
        df["depression_phq9_moderate"] = pd.Series(pd.NA, index=df.index, dtype="Int64")
        return

    item_values = df[item_cols]
    complete = item_values.notna().all(axis=1)
    df["phq9_complete"] = complete.astype("Int64")
    df["phq9_score"] = item_values.sum(axis=1).where(complete)
    df["depression_phq9_moderate"] = (df["phq9_score"] >= 10).astype("Int64")
    df.loc[df["phq9_score"].isna(), "depression_phq9_moderate"] = pd.NA
    df["phq9_severity"] = pd.cut(
        df["phq9_score"],
        bins=[-1, 4, 9, 14, 19, 27],
        labels=["minimal", "mild", "moderate", "moderately_severe", "severe"],
    )


def build_nhanes(cycles: list[str] | None = None) -> pd.DataFrame:
    """
    Download, merge, and clean NHANES data for the requested cycles.

    Returns female respondents with pregnancy history and derived
    cardiovascular risk variables.
    """
    if cycles is None:
        cycles = list(NHANES_CYCLES.keys())

    all_cycles: list[pd.DataFrame] = []

    for cycle in cycles:
        if cycle not in NHANES_CYCLES:
            print(f"  [WARN] Unknown cycle '{cycle}', skipping.")
            continue

        print(f"\n-- NHANES {cycle} --")
        frames: dict[str, pd.DataFrame] = {}

        for module, url in NHANES_CYCLES[cycle].items():
            raw = _fetch_xpt(url)
            if raw is not None:
                frames[module] = _keep_cols(_recode_missing(raw), module)

        if "demo" not in frames:
            print(f"  [SKIP] Demographics missing for {cycle}")
            continue

        merged = frames["demo"]
        for module in ["repro", "bpq", "bpx", "tchol", "hdl", "diq", "bmx", "dpq"]:
            if module in frames:
                merged = merged.merge(frames[module], on="SEQN", how="left")

        merged["cycle"] = cycle
        all_cycles.append(merged)

    if not all_cycles:
        raise RuntimeError("No NHANES data could be downloaded.")

    df = pd.concat(all_cycles, ignore_index=True)
    df["pregnancy_history"] = _yes_flag(df, "RHQ131")
    df = df[
        (df["RIAGENDR"] == 2)
        & (df["RIDAGEYR"] >= 20)
        & (df["pregnancy_history"] == 1)
    ].copy()
    print(f"\nNHANES: {len(df):,} adult female respondents with pregnancy history")

    df["live_birth_count"] = df.get("RHQ171", pd.Series(pd.NA, index=df.index))
    df["months_since_delivery"] = df.get("RHQ197", pd.Series(pd.NA, index=df.index))
    df["recent_postpartum_12mo"] = (
        df["months_since_delivery"].notna() & (df["months_since_delivery"] <= 12)
    ).astype("Int64")

    df["gest_dm_hx"] = _yes_flag(df, "RHQ162")

    # These HDP fields are clinically important, but the downloaded public
    # NHANES RHQ columns do not directly measure them.
    df["preeclampsia_hx"] = pd.Series(pd.NA, index=df.index, dtype="Int64")
    df["gest_htn_hx"] = pd.Series(pd.NA, index=df.index, dtype="Int64")
    df["hdp_any"] = pd.Series(pd.NA, index=df.index, dtype="Int64")
    df["preeclampsia_hx_source"] = "not_available_in_current_nhanes_extract"
    df["gest_htn_hx_source"] = "not_available_in_current_nhanes_extract"

    _measurement_summary(
        df,
        ["BPXSY1", "BPXSY2", "BPXSY3", "BPXSY4", "BPXOSY1", "BPXOSY2", "BPXOSY3"],
        "systolic_bp",
    )
    _measurement_summary(
        df,
        ["BPXDI1", "BPXDI2", "BPXDI3", "BPXDI4", "BPXODI1", "BPXODI2", "BPXODI3"],
        "diastolic_bp",
    )
    _measurement_summary(df, ["BPXPLS", "BPXOPLS1", "BPXOPLS2", "BPXOPLS3"], "heart_rate_bpm")
    df["elevated_heart_rate"] = (df["heart_rate_bpm_mean"] > 100).fillna(False).astype(int)

    df["mean_sbp"] = df["systolic_bp_mean"]
    df["mean_dbp"] = df["diastolic_bp_mean"]

    if "BPQ050A" in df.columns:
        bp_med_col = "BPQ050A"
    elif "BPQ040A" in df.columns:
        bp_med_col = "BPQ040A"
    else:
        bp_med_col = None
    df["hbp_medication_current"] = (
        (df[bp_med_col] == 1).astype("Int64")
        if bp_med_col
        else pd.Series(pd.NA, index=df.index, dtype="Int64")
    )
    df["hbp_medication_source"] = bp_med_col or "not_available"

    df["current_htn"] = (
        (df["mean_sbp"] >= 130)
        | (df["mean_dbp"] >= 80)
        | (df["hbp_medication_current"] == 1)
    ).astype(int)
    df["diabetes_hx"] = _yes_flag(df, "DIQ010").fillna(0).astype(int)
    df["obese"] = (df.get("BMXBMI", pd.Series(dtype=float)) >= 30).astype(int)
    df["dyslipidemia"] = (
        (df.get("LBXTC", pd.Series(dtype=float)) >= 240)
        | (df.get("LBDHDD", pd.Series(dtype=float)) < 50)
    ).astype(int)
    _derive_phq9(df)

    df["risk_score"] = (
        df["current_htn"] * 2
        + df["diabetes_hx"] * 1
        + df["gest_dm_hx"].fillna(0).astype(int) * 1
        + df["dyslipidemia"] * 1
        + df["obese"] * 1
        + df["elevated_heart_rate"] * 1
        + df["depression_phq9_moderate"].fillna(0).astype(int) * 1
        + (df["RIDAGEYR"].between(35, 44)).astype(int) * 1
        + (df["RIDAGEYR"] >= 45).astype(int) * 2
    )

    df["risk_tier"] = pd.cut(
        df["risk_score"],
        bins=[-1, 2, 5, 100],
        labels=["Low", "Moderate", "High"],
    )

    return df
