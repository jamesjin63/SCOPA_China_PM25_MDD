# Air pollution exposure windows and depressive and anxiety symptoms

This analysis relates site-level PM2.5, NO2 and ozone to depressive symptoms (PHQ-9 ≥5) and anxiety symptoms (GAD-7 ≥5) in 10,568 survey participants at 56 sites in China. The survey ran from December 2016 to March 2019.

## Run

Use Python 3.11 and R with the packages below. Place the five study inputs described in [the input specification](data/README.md) together in a directory. From the repository root, run:

```sh
python3 -m pip install -r requirements.txt
Rscript -e 'install.packages(c("data.table", "lme4", "lubridate"), repos="https://cloud.r-project.org")'
python3 run.py --data-dir data --output-dir results
```

The runner scores questionnaire items, constructs participant-specific exposure windows from daily site series, fits the models, and exports aggregate results. Participant-level working files are temporary. The tested R environment used R 4.2.2, data.table 1.17.0, lme4 1.1-35.1 and lubridate 1.9.3.

## Main-text outputs

| Item | Content |
| --- | --- |
| Figure 1 | Site distribution, participant counts and exposure-window definitions |
| Figure 2 | M0–M3 odds ratios per interquartile range (IQR) for eight cumulative exposure windows |
| Figure 3 | M2 restricted cubic spline curves for the 1-week and 2-week windows |
| Figure 4 | Annual site PM2.5 concentrations, site-specific declines, and continuous and quartile associations with symptoms |
| Table 1 | Participant characteristics overall and by each symptom threshold, with descriptive group comparisons |

The output directory contains figures in PNG and PDF, the table in CSV and Markdown, panel source data in CSV and XLSX, and numerical model results in CSV. Site identifiers in figure source data are numbered in the sorted order of the source site names. Province identifiers are administrative codes.

## Model specification

All four logistic mixed models include a site random intercept and use `glmer` with `nAGQ = 0`. M0 includes exposure alone. M1 adds survey year-month, weekday and a natural spline for same-window temperature (3 degrees of freedom). M2 also includes region, urban district, age, sex, education and household income quartile. M3 adds occupation, marriage, active and passive smoking, alcohol use, five supplement indicators and three household energy or ventilation variables. Each fit uses participants with observed outcome and covariates for that model.

Exposure IQRs use the analytic cohort. Intervals and two-sided coefficient tests use 55 degrees of freedom. For Figure 2, Benjamini–Hochberg adjustment is applied within each model across 48 pollutant–window–outcome tests. For Figure 3, knots are at the 10th, 50th and 90th percentiles of the available exposure distribution for each outcome. The 5th percentile is the reference, and curves span the 1st to 99th percentiles.

For Figure 4, Y0, Y1 and Y2 average the 12 complete calendar months ending 1, 13 and 25 months before the survey month, respectively. Decline equals Y1 minus Y0 or Y2 minus Y0. Models include the corresponding earlier concentration and use the daily-derived 12-month temperature window where temperature is included. The continuous analysis uses one IQR of decline, with multiplicity adjustment across four outcome–decline combinations within model. The quartile analysis uses M2 covariates and compares Q2–Q4 with the smallest decline (Q1). These cross-sectional contrasts do not estimate within-person symptom change.
