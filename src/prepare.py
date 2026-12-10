"""Score the survey and match site-level exposures to enrollment dates."""
import csv
import json
import math
from datetime import datetime, timedelta
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scoring import GAD7, PHQ9, symptom_score, mmse_score, psqi

DAILY = {
    "pm25": "pm25_daily_ug_m3",
    "no2": "no2_daily_ug_m3",
    "o3": "o3_mda8_daily_ug_m3",
    "temperature": "temperature_daily_mean_c",
}
REGIONS = {
    "North": [11, 12, 13, 14],
    "Northeast": [23],
    "East": [32, 33, 37],
    "Central": [41, 42, 43],
    "South": [44, 45],
    "Southwest": [50, 51],
    "Northwest": [61, 62],
}
COVARIATES = """occupation marriage current_smoking past_smoking others_smoke_Last_12_months
drinking_times fish_oil VitaminB VitaminD Compound_vitamin mineral_element cook Cooking_fuel_4
Cooking_fuel_5 kitchen_ventilator heating_way""".split()


def window_mean(values, digits):
    valid = [v for v in values if math.isfinite(v)]
    if len(valid) >= math.ceil(len(values) * 0.8):
        return round(sum(valid) / len(valid), digits)
    return np.nan


def exposure_windows(daily, pairs):
    result = []
    day = timedelta(days=1)
    for site, date in pairs:
        series = daily[site]
        record = {"site_name": site, "date": date}
        for kind, values in series.items():
            record[f"{kind}_lag1"] = values[date - day]
            for length in (3, 7, 14):
                recent = [values[date - day * i] for i in range(1, length + 1)]
                record[f"{kind}_ma1_{length}"] = window_mean(recent, 4)
            for months in (1, 3, 6, 12):
                start = (pd.Timestamp(date) - pd.DateOffset(months=months)).date()
                history = [values[start + i * day] for i in range((date - start).days)]
                record[f"{kind}_cum_month{months:02}"] = window_mean(history, 6)
        result.append(record)
    return pd.DataFrame(result)


def prepare(root, work):
    sites = pd.read_csv(root / "site_geocoded.csv").set_index(
        "site_name", verify_integrity=True
    )
    ids = {s: f"Site-{i:02}" for i, s in enumerate(sorted(sites.index), 1)}
    features = json.loads((root / "100000_full.json").read_text(encoding="utf-8"))[
        "features"
    ]
    provinces = {
        f["properties"]["name"]: str(f["properties"]["adcode"]) for f in features
    }
    sites["province"] = sites.province.map(provinces)
    region = {str(p) + "0000": k for k, ps in REGIONS.items() for p in ps}
    daily = pd.read_csv(
        root / "site_daily_series_2015-12-15_2019-04-14.csv",
        usecols=["site_name", "exposure_date", *DAILY.values()],
    )
    daily["date"] = pd.to_datetime(daily.pop("exposure_date")).dt.date
    series = {
        s: g.set_index("date", verify_integrity=True)[list(DAILY.values())]
        .rename(columns={v: k for k, v in DAILY.items()})
        .to_dict()
        for s, g in daily.groupby("site_name")
    }
    records = []
    with (root / "df.csv").open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            r = {
                k: row[k]
                for k in [
                    "label",
                    "site_name",
                    "sex",
                    "birth_date",
                    "education",
                    "income",
                    *COVARIATES,
                ]
            }
            try:
                date = datetime.strptime(row["enroll_date"], "%Y-%m-%d").date()
            except ValueError:
                date = None
            r.update(
                date=date,
                gad7_score_0_21=symptom_score(row, GAD7),
                phq9_score_0_27=symptom_score(row, PHQ9),
                mmse_cov=mmse_score(row),
                psqi_cov=psqi(row)[1],
            )
            records.append(r)
    d = pd.DataFrame(records).replace({"NA": np.nan, "": np.nan})
    if (
        d.label.isna().any()
        or d.label.duplicated().any()
        or not d.site_name.isin(ids).all()
    ):
        raise ValueError("Invalid participant or site identifiers")
    pairs = d.loc[d.date.notna(), ["site_name", "date"]].drop_duplicates()
    windows = exposure_windows(series, pairs.itertuples(index=False, name=None))
    d = d.merge(windows, how="left", on=["site_name", "date"], validate="many_to_one")
    date = pd.to_datetime(d.date)
    birth = pd.to_datetime(d.pop("birth_date"), errors="coerce")
    age = (
        date.dt.year
        - birth.dt.year
        - (
            (date.dt.month < birth.dt.month)
            | ((date.dt.month == birth.dt.month) & (date.dt.day < birth.dt.day))
        )
    )
    d["age"] = age.where(age.between(18, 110))
    d["female"] = (d.pop("sex") == "\N{CJK UNIFIED IDEOGRAPH-5973}").astype(int)
    d["edu"] = pd.to_numeric(d.pop("education")).clip(upper=5)
    d["income"] = pd.to_numeric(d.income)
    d["income_q"] = pd.qcut(d.income, 4, labels=False, duplicates="drop") + 1
    d["ym"] = date.dt.strftime("%Y-%m")
    d["dow"] = date.dt.dayofweek
    d["season"] = date.dt.month.map(
        {m: ("Winter", "Spring", "Summer", "Autumn")[m % 12 // 3] for m in range(1, 13)}
    )
    d["region"] = d.site_name.map(sites.province).map(region)
    if d.region.isna().any():
        raise ValueError("Missing administrative region for survey site")
    d["urban"] = d.site_name.str.endswith("\N{CJK UNIFIED IDEOGRAPH-533A}").astype(int)
    d["site_name"] = d.site_name.map(ids)
    d.dropna(
        subset=["date", "age", "edu", "income", "pm25_ma1_14", "temperature_ma1_14"]
    ).to_csv(work / "participants.csv", index=False)
    sites.index = sites.index.map(ids).rename("site_name")
    sites.rename(columns={"latitude_wgs84": "lat", "longitude_wgs84": "lon"})[
        ["province", "lat", "lon"]
    ].to_csv(work / "sites.csv")
    monthly = pd.read_csv(
        root / "site_monthly_pm25_2013-2019.csv",
        usecols=["site_name", "year_month", "pm25_monthly_ug_m3"],
    )
    monthly["site_name"] = monthly.site_name.map(ids)
    if (
        monthly.isna().any().any()
        or monthly.duplicated(["site_name", "year_month"]).any()
    ):
        raise ValueError("Missing values or duplicate site-months in monthly PM2.5")
    monthly.to_csv(work / "monthly.csv", index=False)


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
