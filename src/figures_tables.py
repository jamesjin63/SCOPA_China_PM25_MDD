"""Generate the four study figures and participant characteristics table."""
from pathlib import Path
import json
import sys
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from matplotlib.collections import PolyCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from scipy import stats

ROOT, MO, DEST = map(Path, sys.argv[1:])
FIG, TAB, SD = [DEST / k for k in ("figures", "tables", "source_data")]
for folder in (FIG, TAB, SD):
    folder.mkdir(parents=True, exist_ok=True)
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 8,
        "axes.titlesize": 8.5,
        "axes.labelsize": 8,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 7,
        "axes.unicode_minus": False,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "pdf.fonttype": 42,
        "savefig.dpi": 300,
        "figure.facecolor": "white",
    }
)
INK, GREY, LIGHT = "#222222", "#8a8a8a", "#d9d9d9"

WIN = [
    "cum_month12",
    "cum_month06",
    "cum_month03",
    "cum_month01",
    "ma1_14",
    "ma1_7",
    "ma1_3",
    "lag1",
]
WLAB = dict(
    zip(
        WIN,
        [
            "1 year",
            "6 months",
            "3 months",
            "1 month",
            "2 weeks",
            "1 week",
            "3 days",
            "1 day",
        ],
    )
)
WSHORT = dict(zip(WIN, ["1 y", "6 m", "3 m", "1 m", "2 wk", "1 wk", "3 d", "1 d"]))
SEG = ["seg_m7_12", "seg_m4_6", "seg_m2_3", "seg_d15_30", "seg_d8_14", "seg_d1_7"]
SLAB = dict(
    zip(
        SEG,
        [
            "Months 7–12",
            "Months 4–6",
            "Months 2–3",
            "Days 15–30",
            "Days 8–14",
            "Days 1–7",
        ],
    )
)
POLL = ["pm25", "no2", "o3"]
PLAB = {"pm25": "PM₂.₅", "no2": "NO₂", "o3": "O₃", "temperature": "Temperature"}
PTXT = {"pm25": "PM2.5", "no2": "NO2", "o3": "O3", "temperature": "Temperature"}
PCOL = {"pm25": "#B2182B", "no2": "#2166AC", "o3": "#1B7837"}
B5 = ["phq_ge5", "gad_ge5"]
YSHORT = {"phq_ge5": "Depression", "gad_ge5": "Anxiety"}
LETTERS = "abcdefghijklmnopqrstuvwxyz"


def rd(name):
    return pd.read_csv(MO / name, encoding="utf-8-sig")


main = rd("main_windows.csv")
curves, stests = rd("spline_curves.csv"), rd("spline_tests.csv")
chg, chgq = rd("change_annual.csv"), rd("change_annual_quartiles.csv")
site, pmy, dat = rd("site_summary.csv"), rd("pm25_site_year.csv"), rd("descriptive.csv")
G, N = len(site), len(dat)
info = {"provinces": site.province.nunique()}
EV = dat[B5].sum().astype(int)


def sel(df, **k):
    m = np.ones(len(df), bool)
    for a, b in k.items():
        m &= (df[a] == b).values
    return df[m]


def one(df, **k):
    r = sel(df, **k)
    assert len(r) == 1, (k, len(r))
    return r.iloc[0]


NICE = [0.1, 0.2, 0.3, 0.5, 0.7, 1, 1.5, 2, 3, 5, 10]
NICE_SPARSE = [0.1, 0.2, 0.5, 1, 2, 5, 10]


def _logticks(fig):
    for ax in fig.axes:
        if getattr(ax, "_keep_ticks", False):
            continue
        for a, sc in ((ax.xaxis, ax.get_xscale()), (ax.yaxis, ax.get_yscale())):
            if sc == "log":
                lo, hi = ax.get_xlim() if a is ax.xaxis else ax.get_ylim()
                tk = [t for t in NICE if lo <= t <= hi]
                if len(tk) > 6:
                    tk = [t for t in NICE_SPARSE if lo <= t <= hi]
                a.set_major_locator(matplotlib.ticker.FixedLocator(tk))
                a.set_major_formatter(
                    matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}")
                )
                a.set_minor_formatter(matplotlib.ticker.NullFormatter())


def save(fig, folder, name):
    _logticks(fig)
    fig.savefig(folder / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(folder / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def source_data(name, panels):
    with pd.ExcelWriter(SD / f"{name}_SourceData.xlsx") as xw:
        for k, df in panels.items():
            df.to_excel(xw, sheet_name=k, index=False)
    pd.concat(
        [df.assign(panel=k) for k, df in panels.items()], ignore_index=True
    ).to_csv(SD / f"{name}_SourceData.csv", index=False, encoding="utf-8-sig")


def plet(ax, i, title="", x=-0.02, y=1.04):
    ax.text(
        x,
        y,
        LETTERS[i],
        transform=ax.transAxes,
        fontsize=10,
        fontweight="bold",
        va="bottom",
        ha="right",
    )
    if title:
        ax.text(
            x + 0.03,
            y,
            title,
            transform=ax.transAxes,
            fontsize=8.5,
            va="bottom",
            ha="left",
        )


fp = lambda p: "<0.001" if p < 0.001 else f"{p:.3f}"


def write_table(df, folder, name, title, note):
    df.to_csv(folder / f"{name}.csv", index=False, encoding="utf-8-sig")
    md = [
        f"# {title}",
        "",
        note,
        "",
        "| " + " | ".join(df.columns) + " |",
        "|" + "---|" * len(df.columns),
    ]
    md += [
        "| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |"
        for r in df.itertuples(index=False)
    ]
    (folder / f"{name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")


GEO = json.loads((ROOT / "100000_full.json").read_text(encoding="utf-8"))["features"]
LAT1, LAT2, LAT0, LON0 = np.radians(25), np.radians(47), np.radians(0), np.radians(105)
_n = (np.sin(LAT1) + np.sin(LAT2)) / 2
_C = np.cos(LAT1) ** 2 + 2 * _n * np.sin(LAT1)
_r0 = np.sqrt(_C - 2 * _n * np.sin(LAT0)) / _n


def proj(lon, lat):
    lon, lat = np.radians(np.asarray(lon, float)), np.radians(np.asarray(lat, float))
    r = np.sqrt(_C - 2 * _n * np.sin(lat)) / _n
    th = _n * (lon - LON0)
    return r * np.sin(th), _r0 - r * np.cos(th)


def rings(geom):
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    return [
        np.column_stack(proj(*np.asarray(pl[0]).T)) for pl in polys if len(pl[0]) >= 3
    ]


PROV = [
    rg
    for f in GEO
    if f["properties"].get("adcode") != "100000_JD"
    for rg in rings(f["geometry"])
]
JD = [
    rg
    for f in GEO
    if f["properties"].get("adcode") == "100000_JD"
    for rg in rings(f["geometry"])
]
_main = np.vstack([r for r in PROV if r[:, 1].min() > proj(110, 17.0)[1]])
MX0, MX1 = _main[:, 0].min() - 0.01, _main[:, 0].max() + 0.11
MY0, MY1 = proj(110, 17.0)[1], _main[:, 1].max() + 0.01
IX0, IY0 = proj(105.5, 3)[0], proj(112, 2.5)[1]
IX1, IY1 = proj(122.5, 10)[0], proj(116, 24.5)[1]


def china_base(ax):
    ax.add_collection(
        PolyCollection(PROV, fc="#f2f2ef", ec="#b5b5ae", lw=0.3, zorder=1)
    )
    ax.add_collection(PolyCollection(JD, fc="#8c8c8c", ec="#8c8c8c", lw=0.4, zorder=1))
    ax.set_xlim(MX0, MX1)
    ax.set_ylim(MY0, MY1)
    ax.set_aspect("equal")
    ax.axis("off")
    ia = ax.inset_axes([0.845, 0.0, 0.155, 0.27])
    ia.add_collection(PolyCollection(PROV, fc="#f2f2ef", ec="#b5b5ae", lw=0.25))
    ia.add_collection(PolyCollection(JD, fc="#8c8c8c", ec="#8c8c8c", lw=0.4))
    ia.set_xlim(IX0, IX1)
    ia.set_ylim(IY0, IY1)
    ia.set_aspect("equal")
    ia.set_xticks([])
    ia.set_yticks([])
    for s in ia.spines.values():
        s.set_visible(True)
        s.set_linewidth(0.5)
        s.set_color(GREY)


SIZE = 6 + 40 * (site.n / site.n.max())


REG_EN = {
    k: k
    for k in (
        "North",
        "Northeast",
        "East",
        "Central",
        "South",
        "Southwest",
        "Northwest",
    )
}
REGCOL = dict(
    zip(
        REG_EN.values(),
        ["#4E79A7", "#76B7B2", "#F28E2B", "#E15759", "#59A14F", "#B07AA1", "#9C755F"],
    )
)


def fig1():
    fig = plt.figure(figsize=(7.2, 6.9))
    gs = fig.add_gridspec(2, 1, height_ratios=[1.35, 1], hspace=0.18)
    ax = fig.add_subplot(gs[0])
    china_base(ax)
    x, y = proj(site.lon, site.lat)
    for rg, col in REGCOL.items():
        m = site.region.map(REG_EN) == rg
        ax.scatter(
            np.asarray(x)[m],
            np.asarray(y)[m],
            s=SIZE[m],
            color=col,
            ec="#333333",
            lw=0.35,
            zorder=3,
            label=f"{rg} ({int(site.n[m].sum()):,})",
        )
    ax.legend(
        title="Region (participants)",
        loc="lower left",
        frameon=False,
        fontsize=6,
        title_fontsize=6.5,
        markerscale=0.8,
        bbox_to_anchor=(-0.17, 0.0),
    )
    plet(
        ax,
        0,
        f"{G} survey sites in {info['provinces']} provinces, {N:,} participants (Dec 2016 – Mar 2019)",
        x=0.02,
        y=0.98,
    )
    # Cumulative and non-overlapping exposure windows.
    ax = fig.add_subplot(gs[1])
    WDAYS = dict(zip(WIN, [365, 182.5, 91.25, 30.4, 14, 7, 3, 1]))
    SEG_DAYS = dict(
        zip(
            SEG,
            [(365, 182.5), (182.5, 91.25), (91.25, 30.4), (30, 14), (14, 7), (7, 1)],
        )
    )
    C_LONG, C_SHORT = "#D08C60", "#2A9D8F"
    for i, w in enumerate(WIN):
        lo, hi = 0.85, WDAYS[w]
        ax.add_patch(
            Rectangle(
                (lo, i - 0.32),
                hi - lo,
                0.64,
                color=C_LONG if w in WIN[:3] else C_SHORT,
                alpha=0.9,
                lw=0,
            )
        )
        ax.text(hi * 1.12, i, WLAB[w], va="center", ha="right", fontsize=7)
    segcol = ["#F4DCC8", "#E7B892", "#D08C60", "#B9E0DB", "#6FBFB3", "#2A9D8F"]
    for j, s_ in enumerate(SEG):
        a, b_ = SEG_DAYS[s_]
        left = b_ if b_ > 1 else 0.85
        ax.add_patch(
            Rectangle(
                (left, len(WIN) + 0.1), a - left, 0.8, fc=segcol[j], lw=0.8, ec="white"
            )
        )
        ax.text(
            np.sqrt(a * left),
            len(WIN) + 0.5,
            SLAB[s_].replace("Months", "M").replace("Days", "D"),
            ha="center",
            va="center",
            fontsize=6,
            color="white" if j in (2, 5) else INK,
        )
    ax.set_xscale("log")
    ax.set_xlim(800, 0.6)
    ax.set_ylim(len(WIN) + 1.1, -0.7)
    ax._keep_ticks = True
    ax.set_yticks(list(range(len(WIN))) + [len(WIN) + 0.5])
    ax.set_yticklabels(
        ["Cumulative"] + [""] * (len(WIN) - 1) + ["Non-overlapping\nsegments"],
        fontsize=7,
    )
    ax.set_xticks([365, 182.5, 91.25, 30.4, 14, 7, 3, 1])
    ax.set_xticklabels(["1 y", "6 m", "3 m", "1 m", "2 wk", "1 wk", "3 d", "1 d"])
    ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.set_xlabel("Time before survey day (log scale; survey day itself excluded)")
    ax.axvline(0.85, color=INK, lw=0.8)
    ax.text(0.8, -0.55, "Survey", fontsize=7, ha="left", va="center")
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.legend(
        handles=[
            Rectangle((0, 0), 1, 1, color=C_LONG),
            Rectangle((0, 0), 1, 1, color=C_SHORT),
        ],
        labels=["≥3 months (mainly between-site contrast)", "≤1 month"],
        loc="upper left",
        frameon=False,
        bbox_to_anchor=(0.0, 0.62),
    )
    plet(ax, 1, "Exposure windows relative to the survey day")
    cum = [(WDAYS[w], WLAB[w]) for w in WIN]
    segs = [(SEG_DAYS[s_][0], SEG_DAYS[s_][1], SLAB[s_]) for s_ in SEG]
    save(fig, FIG, "Fig1_study_sites_and_exposure_windows")
    source_data(
        "Fig1",
        {
            "a": site[
                [
                    "site_name",
                    "province",
                    "region",
                    "lat",
                    "lon",
                    "n",
                    "first",
                    "last",
                    "n_days",
                ]
            ],
            "b": pd.DataFrame(
                {
                    "window_or_segment": [c[1] for c in cum] + [s[2] for s in segs],
                    "type": ["cumulative"] * 8 + ["segment"] * 6,
                    "days_before_start": [c[0] for c in cum] + [s[0] for s in segs],
                    "days_before_end": [1] * 8 + [s[1] for s in segs],
                }
            ),
        },
    )


MODELS = [
    ("Model 0", "M0", "^", "#B0B0B0"),
    ("Model 1", "M1", "v", "#6BAED6"),
    ("Model 2", "M2", "o", "#2171B5"),
    ("Model 3", "M3", "s", "#08306B"),
]
MODEL_TXT = {
    "M0": "M0: site random intercept only",
    "M1": "M1: + survey year-month, day of week, temperature",
    "M2": "M2: + region, urban/rural, age, education, income, sex",
    "M3": "M3: + smoking, alcohol, supplements, occupation, marital status, household energy",
}


def fig2():
    """Figure 2: the four DAG-based nested models M0–M3, drawn with equal weight."""
    fig, axes = plt.subplots(
        2,
        3,
        figsize=(7.2, 5.0),
        sharey="row",
        gridspec_kw={"hspace": 0.42, "wspace": 0.12},
    )
    src = {}
    offs = [-0.3, -0.1, 0.1, 0.3]
    for r_, b in enumerate(B5):
        for c_, p in enumerate(POLL):
            ax = axes[r_, c_]
            ax.axhline(1, color=INK, lw=0.6)
            ax.axvspan(-0.5, 2.5, color="#f0f0f0", lw=0, zorder=0)
            out = pd.DataFrame({"window": [WLAB[w] for w in WIN]})
            for (mname, lab, mk, col), o in zip(MODELS, offs):
                d_ = (
                    sel(main, model=mname, family="binomial", outcome=b, pollutant=p)
                    .set_index("w")
                    .loc[WIN]
                )
                for i, w in enumerate(WIN):
                    r = d_.loc[w]
                    ax.plot([i + o] * 2, [r.lo, r.hi], color=col, lw=0.9, zorder=2)
                    ax.plot(
                        i + o,
                        r.est,
                        mk,
                        ms=3.4,
                        color=col,
                        mfc=col if r.p < 0.05 else "white",
                        mew=0.9,
                        zorder=3,
                    )
                    if pd.notna(r.q_fdr) and r.q_fdr < 0.05:
                        ax.text(
                            i + o,
                            r.hi,
                            "*",
                            ha="center",
                            va="bottom",
                            fontsize=8,
                            color=col,
                        )
                (
                    out[f"{lab}_or"],
                    out[f"{lab}_lo"],
                    out[f"{lab}_hi"],
                    out[f"{lab}_p"],
                    out[f"{lab}_q"],
                    out[f"{lab}_n"],
                ) = (
                    d_.est.values,
                    d_.lo.values,
                    d_.hi.values,
                    d_.p.values,
                    d_.q_fdr.values,
                    d_.n.values,
                )
            ax.set_yscale("log")
            ax.yaxis.set_major_formatter(
                matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}")
            )
            ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
            ax.set_xticks(range(len(WIN)))
            ax.set_xticklabels(
                [WSHORT[w] for w in WIN],
                rotation=45,
                ha="right",
                rotation_mode="anchor",
            )
            ax.set_xlim(-0.5, len(WIN) - 0.5)
            ax.set_ylabel(
                f"OR for {YSHORT[b].lower()} symptoms\nper IQR (95% CI)"
                if c_ == 0
                else ""
            )
            k = r_ * 3 + c_
            plet(ax, k, f"{PLAB[p]} – {YSHORT[b].lower()}")
            src[LETTERS[k]] = out
    fig.legend(
        [
            Line2D([], [], marker=mk, color=col, mfc=col, ls="-", ms=4)
            for _, _, mk, col in MODELS
        ],
        [MODEL_TXT[l] for _, l, _, _ in MODELS],
        loc="lower center",
        ncol=2,
        frameon=False,
        bbox_to_anchor=(0.5, -0.07),
        fontsize=6.3,
    )
    save(fig, FIG, "Fig2_window_associations_OR")
    source_data("Fig2", src)


C1_SPECS = [
    ("Change + baseline (Model 0)", "^", "M0"),
    ("Change + baseline (Model 1)", "v", "M1"),
    ("Change + baseline (Model 2)", "o", "M2"),
    ("Change + baseline (Model 3)", "s", "M3"),
]
C1_COL = dict(
    zip([c[0] for c in C1_SPECS], ["#B0B0B0", "#6BAED6", "#2171B5", "#08306B"])
)


def fig4():
    fig = plt.figure(figsize=(7.2, 6.9))
    gs = fig.add_gridspec(2, 2, hspace=0.5, wspace=0.32)
    src = {}
    ax = fig.add_subplot(gs[0, 0])
    P = pmy.pivot(index="year", columns="site_name", values="pm25")
    q = P.quantile([0.25, 0.5, 0.75], axis=1).T
    ax.plot(P.index, P.values, color=LIGHT, lw=0.5, zorder=1)
    ax.fill_between(
        P.index, q[0.25], q[0.75], color=PCOL["pm25"], alpha=0.2, lw=0, zorder=2
    )
    ax.plot(P.index, q[0.5], "-o", color=PCOL["pm25"], lw=1.5, ms=3.5, zorder=3)
    for lim, lab in [
        (35, "China grade II annual standard, 35"),
        (5, "WHO 2021 annual guideline, 5"),
    ]:
        ax.axhline(lim, color=INK, lw=0.7, ls="--")
        ax.text(2019.1, lim + 1.5, lab, ha="right", va="bottom", fontsize=6)
    ax.axvspan(2016.96, 2019.25, color="#f0f0f0", lw=0, zorder=0)
    ax.text(
        2018.1,
        0.97,
        "Survey period",
        transform=ax.get_xaxis_transform(),
        ha="center",
        va="top",
        fontsize=6,
        color=GREY,
    )
    ax.set_ylim(0, None)
    ax.set_xlim(2012.8, 2019.3)
    ax.set_ylabel("Annual mean PM₂.₅ (µg/m³)")
    ax.set_xlabel("Calendar year")
    plet(ax, 0, f"Annual PM₂.₅ at the {G} sites, 2013–2019")
    src["a"] = pmy[["site_name", "year", "pm25"]].round(2)
    # b: dumbbell — each site's previous-year (Y1) and recent-year (Y0) mean, ordered by the decline Δ1 = Y1 − Y0
    ax = fig.add_subplot(gs[0, 1])
    z = site.sort_values("pm25_chg1").reset_index(drop=True)
    C_DEC, C_INC = "#2166AC", "#B2182B"
    for i_, r in z.iterrows():
        col = C_DEC if r.pm25_chg1 > 0 else C_INC
        ax.plot(
            [r.pm25_y1, r.pm25_y0], [i_, i_], color=col, lw=0.8, alpha=0.7, zorder=1
        )
        ax.plot(r.pm25_y1, i_, "o", ms=3.2, mfc="white", mec=GREY, mew=0.8, zorder=2)
        ax.plot(r.pm25_y0, i_, "o", ms=3.2, color=col, mec=col, zorder=3)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_ylim(-1, len(z))
    nd = int((z.pm25_chg1 > 0).sum())
    ax.set_xlabel("12-month mean PM₂.₅ (µg/m³)")
    ax.set_ylabel(
        f"{len(z)} sites, ordered by decline\n(top = largest; {nd} declined)",
        fontsize=7,
    )
    ax.legend(
        handles=[
            Line2D(
                [],
                [],
                marker="o",
                ls="",
                mfc="white",
                mec=GREY,
                ms=4,
                label="Y1 (months 13–24)",
            ),
            Line2D(
                [],
                [],
                marker="o",
                ls="",
                color=C_DEC,
                ms=4,
                label="Y0 (months 1–12), declined",
            ),
            Line2D([], [], marker="o", ls="", color=C_INC, ms=4, label="Y0, increased"),
        ],
        frameon=False,
        fontsize=5.8,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.17),
        ncol=3,
        handletextpad=0.1,
        columnspacing=0.6,
    )
    plet(ax, 1, "Previous vs recent year at each site (Δ1 = Y1 − Y0)")
    src["b"] = z[
        [
            "site_name",
            "province",
            "n",
            "pm25_y0",
            "pm25_y1",
            "pm25_y2",
            "pm25_chg1",
            "pm25_chg2",
        ]
    ].round(2)
    # c: linear (per IQR of decline)
    ax = fig.add_subplot(gs[1, 0])
    ax.axvline(1, color=INK, lw=0.6)
    rows = [(c, b) for c in ["pm25_chg1", "pm25_chg2"] for b in B5]
    for i, (c, b) in enumerate(rows):
        for j, (sp, mk, _) in enumerate(C1_SPECS):
            r = one(chg, outcome=b, change=c, spec=sp, term="change")
            yy = i + (j - 1.5) * 0.17
            col = C1_COL[sp]
            ax.plot([r.lo, r.hi], [yy, yy], color=col, lw=0.9)
            ax.plot(
                r.est,
                yy,
                mk,
                ms=3.6,
                color=col,
                mfc=col if r.p < 0.05 else "white",
                mew=0.9,
            )
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_yticks(range(4))
    ax.set_yticklabels(
        [f"{'Δ1' if c.endswith('1') else 'Δ2'} – {YSHORT[b].lower()}" for c, b in rows]
    )
    ax.invert_yaxis()
    ax.set_xlabel(
        "OR per IQR larger decline (95% CI)\n(OR > 1: larger decline, higher odds of symptoms)"
    )
    ax.legend(
        handles=[
            Line2D(
                [],
                [],
                marker=mk,
                color=C1_COL[sp],
                mfc=C1_COL[sp],
                ls="-",
                ms=3.5,
                label=lab,
            )
            for sp, mk, lab in C1_SPECS
        ],
        frameon=False,
        fontsize=5.8,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.3),
        ncol=4,
    )
    plet(ax, 2, "Decline as a continuous variable")
    src["c"] = chg[chg.outcome.isin(B5) & chg.term.eq("change")][
        [
            "outcome",
            "change",
            "spec",
            "term",
            "iqr",
            "est",
            "lo",
            "hi",
            "p",
            "q_fdr",
            "est10",
            "lo10",
            "hi10",
            "n",
        ]
    ]
    # d: categorical (quartiles of decline; ref Q1 = smallest decline) — checks whether the association is graded
    ax = fig.add_subplot(gs[1, 1])
    ax.axhline(1, color=INK, lw=0.6)
    for j, (c, b) in enumerate(rows):
        qd = (
            sel(chgq, outcome=b, change=c).set_index("contrast").loc[["Q2", "Q3", "Q4"]]
        )
        xs = np.arange(4) + (j - 1.5) * 0.12
        est = [1.0] + list(qd.est)
        lo = [1.0] + list(qd.lo)
        hi = [1.0] + list(qd.hi)
        col = [PCOL["pm25"], "#e08080", "#555555", "#aaaaaa"][j]
        ax.vlines(xs, lo, hi, color=col, lw=0.9)
        ax.plot(
            xs,
            est,
            "o",
            ms=3.5,
            color=col,
            label=f"{'Δ1' if c.endswith('1') else 'Δ2'} – {YSHORT[b].lower()}",
        )
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xticks(range(4))
    ax.set_xticklabels(
        ["Q1 (ref.)\nsmallest decline", "Q2", "Q3", "Q4\nlargest decline"], fontsize=6.5
    )
    ax.set_ylabel("OR vs Q1 (95% CI)")
    ax.legend(frameon=False, fontsize=6, loc="upper left")
    plet(ax, 3, "Decline in quartiles, M2 covariates (is there a gradient?)")
    src["d"] = chgq[chgq.outcome.isin(B5)]
    save(fig, FIG, "Fig4_PM25_annual_change")
    source_data("Fig4", src)


def fig3():
    wins = ("ma1_7", "ma1_14")
    nr = 2 * len(wins)
    fig, axes = plt.subplots(
        nr,
        3,
        figsize=(7.2, 2.2 * nr),
        gridspec_kw={"hspace": 0.62, "wspace": 0.3},
        squeeze=False,
    )
    src = {}
    k = 0
    for b in B5:
        for w in wins:
            for c_, p in enumerate(POLL):
                ax = axes[k // 3, c_]
                cv = sel(curves, outcome=b, pollutant=p, w=w)
                t = one(stests, outcome=b, pollutant=p, w=w)
                ax.fill_between(cv.x, cv.lo, cv.hi, color=PCOL[p], alpha=0.18, lw=0)
                ax.plot(cv.x, cv["or"], color=PCOL[p], lw=1.3)
                ax.axhline(1, color=INK, lw=0.5, ls=":")
                ax.set_yscale("log")
                ax.yaxis.set_major_formatter(
                    matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}")
                )
                ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
                x = dat[f"{p}_{w}"]
                ax.vlines(
                    np.percentile(x, np.arange(5, 100, 5)),
                    0,
                    0.04,
                    transform=ax.get_xaxis_transform(),
                    color=GREY,
                    lw=0.5,
                )
                lo_, hi_ = cv.lo.min(), cv.hi.max()
                ax.set_ylim(lo_ / 1.15, hi_ * 1.9)
                ax.text(
                    0.03,
                    0.97,
                    f"P overall {fp(t.p_overall)}; P nonlinear {fp(t.p_nonlinear)}",
                    transform=ax.transAxes,
                    fontsize=5.8,
                    va="top",
                )
                ax.set_xlabel(f"{PLAB[p]}, {WLAB[w]} (µg/m³)", fontsize=7)
                if c_ == 0:
                    ax.set_ylabel(f"OR, {YSHORT[b].lower()}")
                plet(ax, k, f"{PLAB[p]}, {WLAB[w]} – {YSHORT[b].lower()}")
                src[LETTERS[k]] = cv
                k += 1
    save(fig, FIG, "Fig3_exposure_response_RCS")
    source_data("Fig3", src)


def table1():
    groups = {
        "Overall": dat,
        "PHQ-9 ≥5": dat[dat.phq_ge5 == 1],
        "PHQ-9 <5": dat[dat.phq_ge5 == 0],
        "GAD-7 ≥5": dat[dat.gad_ge5 == 1],
        "GAD-7 <5": dat[dat.gad_ge5 == 0],
    }
    edu = {
        1: "Below primary school",
        2: "Primary school",
        3: "Junior high school",
        4: "Senior high or technical school",
        5: "College or above",
    }
    sea = {
        "Spring": "Spring (Mar–May)",
        "Summer": "Summer (Jun–Aug)",
        "Autumn": "Autumn (Sep–Nov)",
        "Winter": "Winter (Dec–Feb)",
    }
    rows = []

    def ptest(kind, y, f):
        """kind: mean (Welch t), med (Wilcoxon rank-sum), cat (χ² over all levels of f(dat)), None."""
        if kind is None:
            return ""
        g = dat[dat[y].notna()]
        if kind == "cat":
            ct = pd.crosstab(f(g), g[y])
            return fp(stats.chi2_contingency(ct)[1])
        x = f(g)
        a, b_ = x[g[y] == 1].dropna(), x[g[y] == 0].dropna()
        return fp(
            stats.ttest_ind(a, b_, equal_var=False).pvalue
            if kind == "mean"
            else stats.mannwhitneyu(a, b_).pvalue
        )

    def add(lab, f, kind=None, pf=None):
        r = {"Characteristic": lab, **{k: f(g) for k, g in groups.items()}}
        r["P (PHQ-9)"] = ptest(kind, "phq_ge5", pf or f)
        r["P (GAD-7)"] = ptest(kind, "gad_ge5", pf or f)
        rows.append(r)

    npct = lambda c: f"{int(c.sum()):,} ({100 * c.mean():.1f})"
    miq = (
        lambda x, dg=1: f"{np.nanmedian(x):.{dg}f} ({np.nanpercentile(x, 25):.{dg}f}–{np.nanpercentile(x, 75):.{dg}f})"
    )
    add("No. of participants", lambda g: f"{len(g):,}")
    add(
        "Age, mean (SD), years",
        lambda g: f"{g.age.mean():.1f} ({g.age.std():.1f})",
        "mean",
        lambda g: g.age,
    )
    add(
        "Age ≥65 years, n (%)",
        lambda g: npct(g.age >= 65),
        "cat",
        lambda g: g.age >= 65,
    )
    add("Women, n (%)", lambda g: npct(g.female == 1), "cat", lambda g: g.female)
    add("Education, n (%)", lambda g: "", "cat", lambda g: g.edu)
    for k, v in edu.items():
        add(f"  {v}", lambda g, k=k: npct(g.edu == k))
    add(
        "Household income, median (IQR), 10,000 CNY/year",
        lambda g: miq(g.income),
        "med",
        lambda g: g.income,
    )
    add("Urban district, n (%)", lambda g: npct(g.urban == 1), "cat", lambda g: g.urban)
    add("Region, n (%)", lambda g: "", "cat", lambda g: g.region)
    for k, v in REG_EN.items():
        add(f"  {v}", lambda g, k=k: npct(g.region == k))
    add("Survey season, n (%)", lambda g: "", "cat", lambda g: g.season)
    for k, v in sea.items():
        add(f"  {v}", lambda g, k=k: npct(g.season == k))
    add(
        "MMSE score, median (IQR)",
        lambda g: miq(g.mmse_cov, 0),
        "med",
        lambda g: g.mmse_cov,
    )
    add(
        "PSQI score, median (IQR)",
        lambda g: miq(g.psqi_cov, 0),
        "med",
        lambda g: g.psqi_cov,
    )
    add("PHQ-9 score, median (IQR)", lambda g: miq(g.phq9_score_0_27, 0))
    add("GAD-7 score, median (IQR)", lambda g: miq(g.gad7_score_0_21, 0))
    for w in ["cum_month12", "cum_month01", "ma1_14", "ma1_7"]:
        add(f"Mean exposure, {WLAB[w]} before survey, median (IQR)", lambda g: "")
        for p in POLL + ["temperature"]:
            unit = "°C" if p == "temperature" else "µg/m³"
            add(
                f"  {PTXT[p]}{' (MDA8)' if p == 'o3' else ''}, {unit}",
                lambda g, p=p, w=w: miq(g[f"{p}_{w}"]),
                "med",
                lambda g, p=p, w=w: g[f"{p}_{w}"],
            )
    add("PM2.5, 12-month mean and decline, median (IQR), µg/m³", lambda g: "")
    add(
        "  Months 1–12 before survey month (Y0)",
        lambda g: miq(g.pm25_y0),
        "med",
        lambda g: g.pm25_y0,
    )
    add("  Months 13–24 (Y1)", lambda g: miq(g.pm25_y1), "med", lambda g: g.pm25_y1)
    add(
        "  Decline from the previous year (Δ1 = Y1 − Y0)",
        lambda g: miq(g.pm25_chg1),
        "med",
        lambda g: g.pm25_chg1,
    )
    add(
        "  Decline from two years earlier (Δ2 = Y2 − Y0)",
        lambda g: miq(g.pm25_chg2),
        "med",
        lambda g: g.pm25_chg2,
    )
    t = pd.DataFrame(rows)
    t = t[
        [
            "Characteristic",
            "Overall",
            "PHQ-9 ≥5",
            "PHQ-9 <5",
            "P (PHQ-9)",
            "GAD-7 ≥5",
            "GAD-7 <5",
            "P (GAD-7)",
        ]
    ]
    t.columns = ["Characteristic"] + [
        f"{c} (n = {len(groups[c]):,})" if c in groups else c for c in t.columns[1:]
    ]
    write_table(
        t,
        TAB,
        "Table1_characteristics",
        "Table 1 | Characteristics of participants by depressive and anxiety symptom status",
        f"Analytic sample of {N:,} adults at {G} sites in {info['provinces']} provinces. Depressive symptoms: PHQ-9 ≥5; anxiety symptoms: GAD-7 ≥5 "
        f"({EV['phq_ge5']} and {EV['gad_ge5']} participants). Exposure windows end on the day before the survey; O3 is the daily maximum 8-hour average (MDA8). "
        f"PSQI was missing for {int(dat.psqi_cov.isna().sum()):,} participants. P values compare participants with and without symptoms: χ² test for categorical variables "
        "(one P per variable), Welch t test for age, Wilcoxon rank-sum test for medians. Tests are at the individual level and ignore clustering by site, so P values for "
        "site-level characteristics (region, season, exposure) are optimistic and descriptive only.",
    )


fig1()
fig2()
fig3()
fig4()
table1()
