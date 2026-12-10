# Input files

Request the survey export, site lookup and matching site-level environmental extracts from the study data custodian under the applicable access agreement. Use the original UTF-8 headers, survey coding and site names across files. CSV files may have a UTF-8 byte-order mark.

| File | Observation and required fields |
| --- | --- |
| `df.csv` | One survey record per unique `label`. Requires `site_name`, `enroll_date`, `birth_date`, `sex`, `education`, `income`, the questionnaire items in [scoring.py](../src/scoring.py) and the M3 fields listed in `COVARIATES` in [prepare.py](../src/prepare.py). Dates are year-month-day. Income is annual household income in units of 10,000 CNY. |
| `site_geocoded.csv` | One row per `site_name`, with `province`, `latitude_wgs84`, `longitude_wgs84`. Coordinates represent the survey district or county. Province names must match the boundary file. |
| `site_daily_series_2015-12-15_2019-04-14.csv` | One row per `site_name` and `exposure_date` for the 56 sites. Requires `pm25_daily_ug_m3`, `no2_daily_ug_m3`, `o3_mda8_daily_ug_m3` and `temperature_daily_mean_c`. Ozone is the daily maximum 8-hour average. |
| `site_monthly_pm25_2013-2019.csv` | One row per `site_name` and `year_month` (YYYY-MM), January 2013 through December 2019, with `pm25_monthly_ug_m3`. The annual decline analysis uses this monthly product. |
| `100000_full.json` | Study boundary GeoJSON FeatureCollection with province polygons or multipolygons, `properties.name`, six-digit `properties.adcode`, and the `100000_JD` inset geometry. |

The daily extracts use the CHAP grid cell nearest each site. Temperature is in degrees Celsius and pollutants are in µg/m³. For NO2, the 2015–2018 10-km values are divided by 1.09375 when preparing the extract. The 2019 product uses a 1-km grid. Supply harmonized values to the runner. Product records: [PM2.5 V4](https://zenodo.org/records/6398971), [TEMavg V1](https://zenodo.org/records/14189258), [NO2 V1](https://zenodo.org/records/10476183), [NO2 V2](https://zenodo.org/records/21774207), [O3 V3](https://zenodo.org/records/21811088).

## Selection and scoring

Age is computed on the survey date and retained between 18 and 110 years. The analytic sample requires a valid date matched to a site, observed age, education and income, and observed 14-day PM2.5 and temperature. Household income quartiles are formed before sample selection. Education levels 5 and 6 are pooled. Urban status is derived from the administrative district suffix of the source site name.

PHQ-9 and GAD-7 require all items, each coded 1–4 and rescored 0–3. The MMSE-like score counts responses coded 1 across 30 complete items. The PSQI-like score sums seven available components. These scoring rules reflect the study export and include inferred item coding. Supplement indicators assume 1 for yes and 2 for no. Original questionnaire documentation should be consulted when interpreting these variables.

All eight windows end the day before the survey. Daily windows average the previous 1, 3, 7 or 14 days. Month windows average daily observations back to the same day 1, 3, 6 or 12 calendar months earlier, clipping to month-end when necessary. A window requires at least 80% valid daily observations. Daily moving averages retain four decimal places and calendar-month averages retain six, as in the survey exposure linkage.
