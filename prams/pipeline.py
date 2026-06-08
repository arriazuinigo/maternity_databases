"""Fetch and clean PRAMS aggregate surveillance data for HeartBloom."""

from __future__ import annotations

import time

import pandas as pd
import requests


PRAMS_API = "https://data.cdc.gov/resource/ese6-rqpq.json"

PRAMS_RELEVANT_TOPICS = [
    "High Blood Pressure",
    "Hypertension",
    "Preeclampsia",
    "Gestational Hypertension",
    "Cardiovascular",
    "Heart",
    "Postpartum",
    "Preterm",
]

PRAMS_KEEP_COLS = [
    "year",
    "locationabbr",
    "location_abbr",
    "locationdesc",
    "location_desc",
    "class",
    "topic",
    "question",
    "response",
    "data_value",
    "data_value_unit",
    "sample_size",
    "confidence_limit_low",
    "confidence_limit_high",
    "break_out",
    "break_out_category",
    "stratification1",
    "stratificationcategory1",
]

PRAMS_RENAME_COLS = {
    "locationabbr": "location_abbr",
    "locationdesc": "location_desc",
    "break_out": "stratification1",
    "break_out_category": "stratificationcategory1",
}


def fetch_prams(
    limit: int = 5_000,
    topics: list[str] | None = None,
    year_min: int = 2000,
    max_rows: int | None = None,
) -> pd.DataFrame:
    """
    Fetch PRAMS aggregate surveillance data from the CDC Socrata API.

    ``limit`` is the page size. Socrata supports up to 50,000 rows per request
    for this endpoint. ``max_rows`` is an optional development cap.
    """
    params: dict = {
        "$limit": limit,
        "$offset": 0,
        "$order": "year DESC",
    }

    all_rows: list[dict] = []
    print("\n-- PRAMS (Socrata API) --")

    while True:
        try:
            print(f"  Fetching offset={params['$offset']} ... ", end="", flush=True)
            response = requests.get(
                PRAMS_API,
                params=params,
                timeout=30,
                headers={"User-Agent": "HeartBloom-Research/1.0"},
            )
            response.raise_for_status()
            batch = response.json()
        except requests.RequestException as exc:
            print(f"FAILED: {exc}")
            break

        if not batch:
            print("done (no more rows)")
            break

        all_rows.extend(batch)
        print(f"{len(batch)} rows")

        if max_rows is not None and len(all_rows) >= max_rows:
            all_rows = all_rows[:max_rows]
            print(f"  Stopping at development cap: {max_rows:,} rows")
            break

        params["$offset"] += limit

        if len(batch) < limit:
            break

        time.sleep(0.3)

    if not all_rows:
        raise RuntimeError("No PRAMS data returned. Check network or API endpoint.")

    df = pd.DataFrame(all_rows)
    print(f"PRAMS: {len(df):,} total rows fetched")

    keep = [col for col in PRAMS_KEEP_COLS if col in df.columns]
    df = df[keep].copy()
    df = df.rename(columns=PRAMS_RENAME_COLS)
    df = df.loc[:, ~df.columns.duplicated()]

    for col in [
        "data_value",
        "sample_size",
        "confidence_limit_low",
        "confidence_limit_high",
    ]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    if "year" in df.columns:
        df["year"] = pd.to_numeric(df["year"], errors="coerce")
        df = df[df["year"] >= year_min]

    if topics is None:
        topics = PRAMS_RELEVANT_TOPICS

    if topics:
        pattern = "|".join(topics)
        searchable_cols = [
            col for col in ["class", "topic", "question", "response"] if col in df.columns
        ]
        if not searchable_cols:
            return df

        mask = pd.Series(False, index=df.index)
        for col in searchable_cols:
            mask = mask | df[col].astype("string").str.contains(pattern, case=False, na=False)

        df_filtered = df[mask].copy()
        print(
            f"  Cardiovascular-relevant rows: {len(df_filtered):,} "
            f"(of {len(df):,} total)"
        )
        return df_filtered

    return df
