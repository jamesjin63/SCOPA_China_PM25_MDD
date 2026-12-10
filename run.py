"""Run the main-text analysis from the site series and participant survey."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--data-dir", type=Path, default=root / "data")
parser.add_argument("--output-dir", type=Path, default=root / "results")
args = parser.parse_args()
data, out = args.data_dir.resolve(), args.output_dir.resolve()
if data == out or data in out.parents or out in data.parents:
    parser.error("Use separate, non-nested input and output directories.")
files = [
    "df.csv",
    "site_geocoded.csv",
    "100000_full.json",
    "site_daily_series_2015-12-15_2019-04-14.csv",
    "site_monthly_pm25_2013-2019.csv",
]
missing = [f for f in files if not (data / f).is_file()]
if missing:
    parser.error("Missing inputs (see data/README.md): " + ", ".join(missing))
out.mkdir(parents=True, exist_ok=True)
with TemporaryDirectory() as temporary:
    work = Path(temporary)
    subprocess.run([sys.executable, root / "src/prepare.py", data, work], check=True)
    subprocess.run(["Rscript", "--vanilla", root / "src/models.R", work], check=True)
    subprocess.run(
        [sys.executable, root / "src/figures_tables.py", data, work, out], check=True
    )
    models = out / "models"
    models.mkdir(exist_ok=True)
    for f in [
        "main_windows",
        "spline_curves",
        "spline_tests",
        "change_annual",
        "change_annual_quartiles",
    ]:
        shutil.copyfile(work / (f + ".csv"), models / (f + ".csv"))
