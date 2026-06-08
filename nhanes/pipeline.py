"""Download, merge, and clean NHANES data for HeartBloom."""

from __future__ import annotations

import tempfile
import time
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
    },
}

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
    "repro": ["SEQN", "RHQ031", "RHQ160", "RHQ197", "RHQ171", "RHQ074"],
    "bpq": ["SEQN", "BPQ020", "BPQ030", "BPQ040A"],
    "bpx": ["SEQN", "BPXSY1", "BPXDI1", "BPXSY2", "BPXDI2", "BPXSY3", "BPXDI3"],
    "tchol": ["SEQN", "LBXTC"],
    "hdl": ["SEQN", "LBDHDD"],
    "diq": ["SEQN", "DIQ010"],
    "bmx": ["SEQN", "BMXBMI", "BMXWAIST"],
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
                headers={"User-Agent": "HeartBloom-Research/1.0"},
            )
            response.raise_for_status()
            with tempfile.NamedTemporaryFile(suffix=".XPT") as tmp:
                tmp.write(response.content)
                tmp.flush()
                df, _ = pyreadstat.read_xport(tmp.name)
            print(f"OK ({len(df):,} rows)")
            return df
        except Exception as exc:
            print(f"attempt {attempt} failed: {exc}")
            if attempt < retries:
                time.sleep(2**attempt)
    return None


def _keep_cols(df: pd.DataFrame, module: str) -> pd.DataFrame:
    wanted = [col for col in NHANES_KEEP[module] if col in df.columns]
    return df[wanted].copy()


def _recode_missing(df: pd.DataFrame) -> pd.DataFrame:
    num_cols = df.select_dtypes(include="number").columns
    for col in num_cols:
        df[col] = df[col].replace(NHANES_MISSING, np.nan)
    return df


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
        for module in ["repro", "bpq", "bpx", "tchol", "hdl", "diq", "bmx"]:
            if module in frames:
                merged = merged.merge(frames[module], on="SEQN", how="left")

        merged["cycle"] = cycle
        all_cycles.append(merged)

    if not all_cycles:
        raise RuntimeError("No NHANES data could be downloaded.")

    df = pd.concat(all_cycles, ignore_index=True)
    df = df[(df["RIAGENDR"] == 2) & (df["RHQ031"] == 1)].copy()
    print(f"\nNHANES: {len(df):,} female respondents with pregnancy history")

    df["preeclampsia_hx"] = (df.get("RHQ197", pd.Series(dtype=float)) == 1).astype(int)
    df["gest_htn_hx"] = (df.get("RHQ171", pd.Series(dtype=float)) == 1).astype(int)
    df["gest_dm_hx"] = (df.get("RHQ074", pd.Series(dtype=float)) == 1).astype(int)
    df["hdp_any"] = ((df["preeclampsia_hx"] == 1) | (df["gest_htn_hx"] == 1)).astype(int)

    sbp_cols = [col for col in ["BPXSY1", "BPXSY2", "BPXSY3"] if col in df.columns]
    dbp_cols = [col for col in ["BPXDI1", "BPXDI2", "BPXDI3"] if col in df.columns]
    df["mean_sbp"] = df[sbp_cols].mean(axis=1) if sbp_cols else np.nan
    df["mean_dbp"] = df[dbp_cols].mean(axis=1) if dbp_cols else np.nan

    df["current_htn"] = (
        (df["mean_sbp"] >= 130)
        | (df["mean_dbp"] >= 80)
        | (df.get("BPQ040A", pd.Series(dtype=float)) == 1)
    ).astype(int)
    df["diabetes_hx"] = (df.get("DIQ010", pd.Series(dtype=float)) == 1).astype(int)
    df["obese"] = (df.get("BMXBMI", pd.Series(dtype=float)) >= 30).astype(int)
    df["dyslipidemia"] = (
        (df.get("LBXTC", pd.Series(dtype=float)) >= 240)
        | (df.get("LBDHDD", pd.Series(dtype=float)) < 50)
    ).astype(int)

    df["risk_score"] = (
        df["preeclampsia_hx"] * 3
        + df["gest_htn_hx"] * 2
        + df["current_htn"] * 2
        + df["diabetes_hx"] * 1
        + df["gest_dm_hx"] * 1
        + df["dyslipidemia"] * 1
        + df["obese"] * 1
        + (df["RIDAGEYR"].between(35, 44)).astype(int) * 1
        + (df["RIDAGEYR"] >= 45).astype(int) * 2
    )

    df["risk_tier"] = pd.cut(
        df["risk_score"],
        bins=[-1, 2, 5, 100],
        labels=["Low", "Moderate", "High"],
    )

    return df
