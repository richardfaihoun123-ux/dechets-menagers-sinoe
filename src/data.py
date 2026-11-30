"""Data ingestion, cleaning, validation and transformation for the SINOE OMA dataset.

Source: ADEME / SINOE - "Performance de collecte OMA par type de dechet et par departement"
https://www.data.gouv.fr/datasets/sinoe-r-performance-de-collecte-oma-par-type-de-dechet-et-par-departement
Raw file: https://data.ademe.fr/data-fair/api/v1/datasets/performances-collecte-oma-par-type-dechet-par-dept/convert
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
RAW_CSV = ROOT / "data" / "sinoe_oma_dept.csv"
GEOJSON = ROOT / "data" / "departements.geojson"
SOURCE_URL = (
    "https://www.data.gouv.fr/datasets/"
    "sinoe-r-performance-de-collecte-oma-par-type-de-dechet-et-par-departement"
)
RAW_URL = (
    "https://data.ademe.fr/data-fair/api/v1/datasets/"
    "performances-collecte-oma-par-type-dechet-par-dept/convert"
)

# Waste streams: SINOE code -> short English label used in the app
STREAMS = {
    "08A": "Ordures résiduelles (OMR)",
    "08B": "Emballages & papiers",
    "08C": "Verre",
    "08D": "Biodéchets alimentaires",
}
STREAM_COLS = {"08A": "omr", "08B": "pack", "08C": "glass", "08D": "food"}
SEPARATE = ["pack", "glass", "food"]  # separately collected streams

# Indicators users can map / rank. (column, label, higher_is_better)
INDICATORS = {
    "omr_kg": ("Ordures ménagères résiduelles (OMR), kg/hab", False),
    "oma_kg": ("Total des déchets collectés (OMA), kg/hab", False),
    "sep_rate": ("Taux de collecte séparée, % des OMA", True),
    "pack_kg": ("Emballages & papiers, kg/hab", True),
    "glass_kg": ("Verre, kg/hab", True),
    "food_kg": ("Biodéchets alimentaires, kg/hab", True),
    "omr_chg_prev": ("Évolution des OMR vs enquête précédente, %", False),
    "omr_chg_2009": ("Évolution des OMR vs première enquête, %", False),
}

OVERSEAS_REGION = "97"


def _to_float(s: pd.Series) -> pd.Series:
    """French decimal comma -> float."""
    return pd.to_numeric(s.astype(str).str.replace(",", ".", regex=False).str.strip(), errors="coerce")


@st.cache_data(show_spinner="Chargement des données SINOE...")
def load_raw() -> pd.DataFrame:
    df = pd.read_csv(RAW_CSV, dtype=str, encoding="utf-8")
    return df


@st.cache_data
def load_geojson() -> dict:
    with open(GEOJSON, encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner="Nettoyage et validation...")
def clean_long() -> tuple[pd.DataFrame, dict]:
    """Return the cleaned long table (one row = year x department x stream) and a quality report."""
    raw = load_raw()
    report: dict = {"raw_rows": len(raw), "raw_columns": list(raw.columns)}

    df = raw.copy()
    for c in df.columns:
        df[c] = df[c].str.strip()
    df["year"] = pd.to_numeric(df["ANNEE"], errors="coerce").astype("Int64")
    df["tonnes"] = _to_float(df["TONNAGE_T"])
    df["population"] = pd.to_numeric(df["VA_POPANNEE"], errors="coerce")
    df["kg_hab_source"] = _to_float(df["RATIO_KG_HAB"])
    df = df.rename(
        columns={
            "C_REGION": "region_code",
            "L_REGION": "region",
            "C_DEPT": "dept_code",
            "N_DEPT": "dept",
            "C_TYP_REG_DECHET": "stream_code",
        }
    )
    df["stream"] = df["stream_code"].map(STREAMS)

    # --- validation --------------------------------------------------------
    report["missing_values"] = int(df[["year", "tonnes", "population", "kg_hab_source"]].isna().sum().sum())
    report["duplicates"] = int(df.duplicated(["year", "dept_code", "stream_code"]).sum())
    report["unknown_stream_codes"] = sorted(set(df["stream_code"]) - set(STREAMS))
    df = df.drop_duplicates(["year", "dept_code", "stream_code"])
    df = df.dropna(subset=["year", "tonnes", "population"])

    # Recompute the ratio from tonnage & population and compare to the published one
    df["kg_hab"] = df["tonnes"] * 1000 / df["population"]
    gap = (df["kg_hab"] - df["kg_hab_source"]).abs()
    report["ratio_max_abs_gap"] = float(gap.max())
    report["ratio_mismatches"] = int((gap > 0.01).sum())

    # Population must be identical across streams of one department-year
    pop_var = df.groupby(["year", "dept_code"])["population"].nunique()
    report["inconsistent_population"] = int((pop_var > 1).sum())

    report["zero_tonnage_rows"] = df.loc[df["tonnes"] == 0, ["year", "dept", "stream"]].to_dict("records")
    report["negative_rows"] = int((df["tonnes"] < 0).sum())
    report["years"] = sorted(df["year"].dropna().astype(int).unique().tolist())
    report["clean_rows"] = len(df)

    df["is_overseas"] = df["region_code"] == OVERSEAS_REGION
    df["year"] = df["year"].astype(int)
    keep = ["year", "region_code", "region", "dept_code", "dept", "is_overseas",
            "stream_code", "stream", "tonnes", "population", "kg_hab"]
    return df[keep].reset_index(drop=True), report


@st.cache_data
def dept_year() -> pd.DataFrame:
    """Wide table: one row per department x survey year with all KPIs."""
    long, _ = clean_long()
    long = long.assign(col=long["stream_code"].map(STREAM_COLS))
    t = long.pivot_table(index=["year", "dept_code"], columns="col", values="tonnes", aggfunc="sum")
    # Assumption: a stream not reported for a department-year = no separate collection reported (0 t)
    t = t.reindex(columns=list(STREAM_COLS.values())).fillna(0.0)
    t.columns = [f"{c}_t" for c in t.columns]
    meta = (long.groupby(["year", "dept_code"])
            .agg(dept=("dept", "first"), region=("region", "first"), region_code=("region_code", "first"),
                 is_overseas=("is_overseas", "first"), population=("population", "first"),
                 food_reported=("stream_code", lambda s: "08D" in set(s))))
    w = meta.join(t).reset_index()
    w["oma_t"] = w[["omr_t", "pack_t", "glass_t", "food_t"]].sum(axis=1)
    for c in ["omr", "pack", "glass", "food", "oma"]:
        w[f"{c}_kg"] = w[f"{c}_t"] * 1000 / w["population"]
    w["sep_t"] = w[["pack_t", "glass_t", "food_t"]].sum(axis=1)
    w["sep_rate"] = np.where(w["oma_t"] > 0, 100 * w["sep_t"] / w["oma_t"], np.nan)

    # Change vs previous available survey of the same department, and vs its first survey
    w = w.sort_values(["dept_code", "year"])
    g = w.groupby("dept_code")
    w["prev_year"] = g["year"].shift(1)
    w["omr_kg_prev"] = g["omr_kg"].shift(1)
    w["omr_chg_prev"] = 100 * (w["omr_kg"] / w["omr_kg_prev"] - 1)
    w["first_year"] = g["year"].transform("min")
    w["omr_kg_first"] = g["omr_kg"].transform("first")
    w["omr_chg_2009"] = np.where(w["year"] > w["first_year"], 100 * (w["omr_kg"] / w["omr_kg_first"] - 1), np.nan)

    # Anomaly flags
    # 1) statistical outlier on OMR kg/hab within the year (Tukey 1.5 IQR, metropolitan reference)
    def _iqr_flag(x: pd.Series) -> pd.Series:
        q1, q3 = x.quantile([0.25, 0.75])
        iqr = q3 - q1
        return (x < q1 - 1.5 * iqr) | (x > q3 + 1.5 * iqr)

    w["outlier_omr"] = w.groupby("year")["omr_kg"].transform(_iqr_flag)
    # 2) suspicious jump between two surveys (> 20 % either way) -> possible perimeter change
    w["jump_flag"] = w["omr_chg_prev"].abs() > 20
    return w.reset_index(drop=True)


def filter_scope(w: pd.DataFrame, include_overseas: bool, regions: list[str] | None) -> pd.DataFrame:
    out = w if include_overseas else w[~w["is_overseas"]]
    if regions:
        out = out[out["region"].isin(regions)]
    return out


def aggregate(w: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    """Population-weighted aggregation (sum tonnes / sum population) - never average ratios."""
    cols = ["omr_t", "pack_t", "glass_t", "food_t", "oma_t", "sep_t", "population"]
    a = w.groupby(by, as_index=False)[cols].sum()
    for c in ["omr", "pack", "glass", "food", "oma"]:
        a[f"{c}_kg"] = a[f"{c}_t"] * 1000 / a["population"]
    a["sep_rate"] = 100 * a["sep_t"] / a["oma_t"]
    a["n_depts"] = w.groupby(by)["dept_code"].nunique().values
    return a


def years_available(w: pd.DataFrame) -> list[int]:
    return sorted(w["year"].unique().tolist())
