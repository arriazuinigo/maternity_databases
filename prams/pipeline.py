"""Fetch and clean PRAMS aggregate surveillance data for HeartBloom."""

from __future__ import annotations

import time
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests


PRAMS_API = "https://data.cdc.gov/resource/ese6-rqpq.json"
PRAMS_MCH_BASE_URL = "https://www.cdc.gov"
RAW_DIR = Path(__file__).resolve().parent / "raw"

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

PRAMS_MCH_INDICATOR_FILES = {
    2016: "/prams/docs/mch-indicators/PRAMS-MCH-Indicators-2016-508.xlsx",
    2017: "/prams/docs/mch-indicators/PRAMS-MCH-Indicators-2017-508.xlsx",
    2018: "/prams/docs/mch-indicators/PRAMS-MCH-Indicators-2018-508.xlsx",
    2019: "/prams/docs/mch-indicators/PRAMS-MCH-Indicators-2019-508.xlsx",
    2020: "/prams/docs/mch-indicators/PRAMS-MCH-Indicators-2020-508.xlsx",
    2021: "/prams/docs/mch-indicators/PRAMS-MCH-Indicators-2021-508.xlsx",
    2022: "/prams/media/files/2024/08/PRAMS-MCH-Indicators-2022-508.xlsx",
}

PRAMS_UNAVAILABLE_YEARS = {
    2015: "not_available_in_selected_mch_indicator_workbooks",
    2023: "not_public_in_selected_mch_indicator_workbooks",
    2024: "not_public_in_selected_mch_indicator_workbooks",
    2025: "not_public_in_selected_mch_indicator_workbooks",
    2026: "not_public_in_selected_mch_indicator_workbooks",
}


def _slug(text: str) -> str:
    safe = []
    for char in text.lower().strip():
        safe.append(char if char.isalnum() else "_")
    return "_".join("".join(safe).split("_")) or "sheet"


def _download_file(url: str, path: Path) -> None:
    response = requests.get(url, timeout=60, headers={"User-Agent": "HeartBloom-Research/1.0"})
    response.raise_for_status()
    path.write_bytes(response.content)


def export_prams_raw_csv(
    start_year: int = 2015,
    end_year: int = 2026,
    raw_dir: Path = RAW_DIR,
) -> tuple[list[Path], Path]:
    """Download CDC PRAMS MCH indicator workbooks and convert sheets to CSV."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    manifest_rows: list[dict] = []

    for year, relative_url in PRAMS_MCH_INDICATOR_FILES.items():
        if year < start_year or year > end_year:
            continue

        url = urljoin(PRAMS_MCH_BASE_URL, relative_url)
        workbook_path = raw_dir / f"prams_mch_indicators_{year}.xlsx"
        status = "download_failed"

        try:
            _download_file(url, workbook_path)
            workbook = pd.ExcelFile(workbook_path)
            for sheet in workbook.sheet_names:
                df = pd.read_excel(workbook, sheet_name=sheet)
                df.insert(0, "prams_year", year)
                df.insert(1, "source_sheet", sheet)
                csv_path = raw_dir / f"prams_mch_indicators_{year}_{_slug(sheet)}.csv"
                df.to_csv(csv_path, index=False)
                written.append(csv_path)
                manifest_rows.append(
                    {
                        "source": "prams",
                        "year": year,
                        "sheet": sheet,
                        "url": url,
                        "csv_path": str(csv_path),
                        "rows": len(df),
                        "status": "saved",
                    }
                )
            status = "saved"
        except Exception as exc:
            manifest_rows.append(
                {
                    "source": "prams",
                    "year": year,
                    "sheet": "",
                    "url": url,
                    "csv_path": "",
                    "rows": 0,
                    "status": f"{status}: {exc}",
                }
            )

    for year, status in PRAMS_UNAVAILABLE_YEARS.items():
        if start_year <= year <= end_year:
            manifest_rows.append(
                {
                    "source": "prams",
                    "year": year,
                    "sheet": "",
                    "url": "",
                    "csv_path": "",
                    "rows": 0,
                    "status": status,
                }
            )

    manifest_path = raw_dir / "prams_raw_manifest_2015_2026.csv"
    pd.DataFrame(manifest_rows).to_csv(manifest_path, index=False)
    return written, manifest_path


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
