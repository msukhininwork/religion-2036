"""Religion in 2036: believing, belonging and practice by birth cohort and wave.

Usage
-----
    python analysis.py --data <IVS/EVS/WVS trend file> --country 578 --label Norway

Input: an EVS/WVS trend file (Integrated Values Surveys 1981-2022, or the EVS /
WVS trend files) in .dta, .sav, .csv or .parquet. Default variable names follow the
IVS trend file; override any of them with --var-* if your codebook differs.

What it does
------------
1. Descriptives: weighted shares of the three dimensions per survey and per
   10-year birth cohort x survey (results/by_wave.csv, results/by_cohort_wave.csv).
2. Model: for each dimension a weighted logit  y ~ birth cohort + linear period.
   Age is not in the model: age = period - birth year, so age, period and cohort
   cannot all be estimated freely. Assumption: differences are carried by cohort
   (people keep the religiosity of their generation) plus a common period drift.
3. Forecast for 2036: the adult population of 2036 is built from the birth-year
   mix of the last survey, aged forward with a Gompertz survival curve, plus new
   adult cohorts (born after the last survey's youngest adults), which are given
   the youngest observed cohort's effect. Two scenarios:
     frozen - only cohort replacement; period effect stays at the last survey;
     trend  - the linear period drift continues to 2036.
   Uncertainty: bootstrap (respondents resampled within survey). The reported
   range is the 5th-95th percentile over both scenarios' bootstrap draws.
4. Back-cast: refit on all surveys except the last one and "predict" the last
   survey for its actual respondents; compare with what was observed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DIMS = ["believing", "belonging", "practice"]
DIM_LABEL = {
    "believing": "Believing: believes in God",
    "belonging": "Belonging: has a religious denomination",
    "practice": "Practice: attends services at least monthly",
}
# Validated categorical palette (light surface), fixed order.
COLOR = {"believing": "#257de0", "belonging": "#f47230", "practice": "#00b894"}
MARKER = {"believing": "o", "belonging": "s", "practice": "^"}
TEXT = "#191919"
TEXT2 = "#666666"
GRID = "#e6e6e6"
TARGET_YEAR = 2036
ADULT_AGE = 18


# ----------------------------------------------------------------------------- io
def read_any(path: Path, columns: list[str] | None) -> pd.DataFrame:
    suf = path.suffix.lower()
    if suf == ".dta":
        return pd.read_stata(path, columns=columns, convert_categoricals=False)
    if suf in (".sav", ".zsav"):
        import pyreadstat

        df, _ = pyreadstat.read_sav(str(path), usecols=columns, apply_value_formats=False)
        return df
    if suf == ".csv":
        return pd.read_csv(path, usecols=lambda c: columns is None or c in columns)
    if suf == ".parquet":
        return pd.read_parquet(path, columns=columns)
    sys.exit(f"Unsupported file type: {suf}")


def available_columns(path: Path) -> list[str]:
    suf = path.suffix.lower()
    if suf == ".dta":
        with pd.io.stata.StataReader(path) as r:
            return list(r.variable_labels().keys())
    if suf in (".sav", ".zsav"):
        import pyreadstat

        _, meta = pyreadstat.read_sav(str(path), metadataonly=True)
        return list(meta.column_names)
    if suf == ".csv":
        return list(pd.read_csv(path, nrows=0).columns)
    return list(pd.read_parquet(path).columns)


def pick(cols_lower: dict[str, str], name: str | None) -> str | None:
    if name is None:
        return None
    return cols_lower.get(name.lower())


# ---------------------------------------------------------------------- recoding
def parse_codes(s: str) -> set[float]:
    return {float(x) for x in s.split(",") if x.strip() != ""}


def recode(df: pd.DataFrame, a: argparse.Namespace, v: dict[str, str | None]) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    num = lambda c: pd.to_numeric(df[c], errors="coerce")  # noqa: E731

    year = num(v["year"])
    out["year"] = year
    out["survey"] = (num(v["study"]).astype("Int64").astype(str) + "-" if v["study"] else "") + year.astype("Int64").astype(str)

    by = num(v["birth"]) if v["birth"] else pd.Series(np.nan, index=df.index)
    by = by.where(by > 1850)
    if v["age"]:
        age = num(v["age"]).where(lambda x: (x >= 15) & (x < 110))
        by = by.fillna(year - age)
    out["birth"] = by

    out["w"] = num(v["weight"]).where(lambda x: x > 0) if v["weight"] else 1.0
    out["w"] = out["w"].fillna(1.0)

    # believing
    x = num(v["believe"])
    yes, no = parse_codes(a.believe_yes), parse_codes(a.believe_no)
    out["believing"] = np.where(x.isin(yes), 1.0, np.where(x.isin(no), 0.0, np.nan))

    # belonging
    x = num(v["denom"])
    none = parse_codes(a.denom_none)
    out["belonging"] = np.where(x.isin(none), 0.0, np.where(x > 0, 1.0, np.nan))
    out.loc[x < 0, "belonging"] = np.nan

    # practice
    x = num(v["attend"])
    valid = x.between(1, a.attend_max_valid)
    out["practice"] = np.where(valid, (x <= a.attend_monthly_max).astype(float), np.nan)
    return out


# ------------------------------------------------------------------------ helpers
def wmean(y: pd.Series, w: pd.Series) -> float:
    m = y.notna()
    return float(np.average(y[m], weights=w[m])) if m.any() else np.nan


def cohort_bins(birth: pd.Series, min_n: int = 50) -> tuple[int, int]:
    dec = (birth // 10 * 10).dropna().astype(int)
    counts = dec.value_counts().sort_index()
    ok = counts[counts >= min_n]
    return int(ok.index.min()), int(ok.index.max())


def to_cohort(birth: pd.Series | np.ndarray, lo: int, hi: int) -> np.ndarray:
    dec = np.floor(np.asarray(birth, dtype=float) / 10) * 10
    return np.clip(dec, lo, hi)


def design(coh: np.ndarray, period: np.ndarray, levels: list[int]) -> np.ndarray:
    X = np.zeros((len(coh), len(levels) + 1))
    for j, lev in enumerate(levels):
        X[:, j] = coh == lev
    X[:, -1] = period
    return X


def fit(d: pd.DataFrame, dim: str, levels: list[int], ref_year: float):
    m = d[dim].notna()
    dd = d[m]
    X = design(dd["coh"].to_numpy(), ((dd["year"] - ref_year) / 10).to_numpy(), levels)
    model = sm.GLM(dd[dim].to_numpy(), X, family=sm.families.Binomial(), var_weights=dd["w"].to_numpy())
    try:
        return model.fit().params
    except Exception:  # perfect separation etc.
        return model.fit_regularized(alpha=1e-4, L1_wt=0.0).params


def predict_share(params, coh, weights, period_dec, levels) -> float:
    X = design(coh, np.full(len(coh), period_dec), levels)
    p = 1 / (1 + np.exp(-(X @ params)))
    return float(np.average(p, weights=weights))


def gompertz_survival(age: np.ndarray, a: float, b: float) -> np.ndarray:
    # S(x) = exp(-a/b (e^{bx} - 1)); hazard h(x) = a e^{bx}
    return np.exp(-a / b * (np.exp(b * np.asarray(age, dtype=float)) - 1))


def population_2036(last: pd.DataFrame, last_year: int, lo: int, hi: int, a: argparse.Namespace):
    """Return birth cohorts (10-yr, clipped) and population weights for adults in TARGET_YEAR."""
    w_by = last.groupby(last["birth"].round().astype(int))["w"].sum()
    # smooth single years into decade densities so sampling noise does not drive weights
    dec_density = w_by.groupby((w_by.index // 10) * 10).sum() / 10
    youngest_obs = int(w_by.index.max())
    years = np.arange(TARGET_YEAR - a.max_age, TARGET_YEAR - ADULT_AGE + 1)
    dens = np.array([dec_density.get((y // 10) * 10, np.nan) for y in years], dtype=float)
    # new cohorts (not yet adult at the last survey): same size as the youngest observed decade
    young_dec = dec_density.loc[(youngest_obs // 10) * 10 - 10 : (youngest_obs // 10) * 10].mean()
    dens = np.where(years > youngest_obs, young_dec, dens)
    dens = np.nan_to_num(dens, nan=0.0)
    age_last = np.maximum(last_year - years, 0)
    age_tgt = TARGET_YEAR - years
    surv = gompertz_survival(age_tgt, a.gompertz_a, a.gompertz_b) / gompertz_survival(age_last, a.gompertz_a, a.gompertz_b)
    surv = np.where(years > youngest_obs, gompertz_survival(age_tgt, a.gompertz_a, a.gompertz_b), surv)
    pop = dens * surv
    return to_cohort(years, lo, hi), pop, years


# ---------------------------------------------------------------------------- run
def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", required=True, type=Path)
    p.add_argument("--country", required=True, help="country code as stored in --var-country (Norway: 578)")
    p.add_argument("--label", default=None, help="country name for titles")
    p.add_argument("--out", type=Path, default=Path("results"))
    p.add_argument("--boot", type=int, default=300)
    p.add_argument("--seed", type=int, default=2036)
    p.add_argument("--max-age", type=int, default=95)
    # variable names (IVS trend file 1981-2022 defaults)
    p.add_argument("--var-country", default="S003")
    p.add_argument("--var-study", default="S001", help="1=EVS, 2=WVS; set to '' to ignore")
    p.add_argument("--var-year", default="S020")
    p.add_argument("--var-birth", default="X002")
    p.add_argument("--var-age", default="X003")
    p.add_argument("--var-weight", default="S017")
    p.add_argument("--var-believe", default="F050")
    p.add_argument("--var-denom", default="F025")
    p.add_argument("--var-attend", default="F028")
    # codes
    p.add_argument("--believe-yes", default="1")
    p.add_argument("--believe-no", default="0,2")
    p.add_argument("--denom-none", default="0")
    p.add_argument("--attend-monthly-max", type=float, default=3, help="F028: 1 >weekly, 2 weekly, 3 monthly")
    p.add_argument("--attend-max-valid", type=float, default=8)
    # survival curve (rough; replace with national life tables if available)
    p.add_argument("--gompertz-a", type=float, default=1.5e-5)
    p.add_argument("--gompertz-b", type=float, default=0.10)
    a = p.parse_args()

    out = a.out
    (out / "figures").mkdir(parents=True, exist_ok=True)
    label = a.label or str(a.country)

    cols = available_columns(a.data)
    lower = {c.lower(): c for c in cols}
    names = {
        "country": a.var_country, "study": a.var_study or None, "year": a.var_year,
        "birth": a.var_birth, "age": a.var_age, "weight": a.var_weight,
        "believe": a.var_believe, "denom": a.var_denom, "attend": a.var_attend,
    }
    v = {k: pick(lower, n) for k, n in names.items()}
    missing = [names[k] for k in ("country", "year", "believe", "denom", "attend") if v[k] is None]
    if missing or (v["birth"] is None and v["age"] is None):
        sys.exit(f"Variables not found in file: {missing or 'birth year/age'}. Check the codebook and pass --var-*.")
    raw = read_any(a.data, [c for c in v.values() if c])

    cvals = raw[v["country"]]
    try:
        sel = pd.to_numeric(cvals, errors="coerce") == float(a.country)
    except ValueError:
        sel = cvals.astype(str).str.strip().str.lower() == str(a.country).lower()
    if not sel.any():
        sel = cvals.astype(str).str.strip().str.lower() == str(a.country).lower()
    raw = raw[sel]
    if raw.empty:
        sys.exit(f"No rows for country {a.country} in {v['country']}.")

    d = recode(raw, a, v)
    d = d[d["year"].notna() & d["birth"].notna()].copy()
    surveys = d.groupby("survey")["year"].first().sort_values()
    if len(surveys) < 3:
        sys.exit(f"Only {len(surveys)} survey(s) for this country; the task needs >= 3.")

    # --- 1. descriptives
    rows = []
    for s, g in d.groupby("survey"):
        r = {"survey": s, "year": int(g["year"].iloc[0]), "n": len(g)}
        for dim in DIMS:
            r[dim] = wmean(g[dim], g["w"])
            r[f"n_{dim}"] = int(g[dim].notna().sum())
        rows.append(r)
    by_wave = pd.DataFrame(rows).sort_values("year")
    by_wave.to_csv(out / "by_wave.csv", index=False, float_format="%.4f")

    d["coh10"] = (d["birth"] // 10 * 10).astype(int)
    rows = []
    for (s, c), g in d.groupby(["survey", "coh10"]):
        r = {"survey": s, "year": int(g["year"].iloc[0]), "cohort": f"{c}-{c + 9}", "cohort_start": c, "n": len(g)}
        for dim in DIMS:
            r[dim] = wmean(g[dim], g["w"])
        rows.append(r)
    by_coh = pd.DataFrame(rows).sort_values(["year", "cohort_start"])
    by_coh["small_n(<30)"] = by_coh["n"] < 30
    by_coh.to_csv(out / "by_cohort_wave.csv", index=False, float_format="%.4f")

    # --- 2/3. model + forecast with bootstrap
    lo, hi = cohort_bins(d["birth"])
    levels = list(range(lo, hi + 1, 10))
    d["coh"] = to_cohort(d["birth"], lo, hi)
    last_survey = surveys.index[-1]
    last_year = int(surveys.iloc[-1])
    last = d[d["survey"] == last_survey]
    pop_coh, pop_w, pop_years = population_2036(last, last_year, lo, hi, a)
    ref = float(last_year)

    rng = np.random.default_rng(a.seed)
    groups = {s: g.index.to_numpy() for s, g in d.groupby("survey")}

    def forecast(dd: pd.DataFrame) -> dict:
        res = {}
        for dim in DIMS:
            prm = fit(dd, dim, levels, ref)
            res[(dim, "frozen")] = predict_share(prm, pop_coh, pop_w, 0.0, levels)
            res[(dim, "trend")] = predict_share(prm, pop_coh, pop_w, (TARGET_YEAR - ref) / 10, levels)
            res[(dim, "period_per_decade")] = float(prm[-1])
        return res

    point = forecast(d)
    draws = []
    for _ in range(a.boot):
        idx = np.concatenate([rng.choice(ix, size=len(ix), replace=True) for ix in groups.values()])
        draws.append(forecast(d.loc[idx]))
    rows = []
    for dim in DIMS:
        fr = np.array([x[(dim, "frozen")] for x in draws])
        tr = np.array([x[(dim, "trend")] for x in draws])
        both = np.concatenate([fr, tr])
        obs_last = by_wave.iloc[-1][dim]
        rows.append({
            "dimension": dim,
            f"observed_{last_year}": obs_last,
            "frozen_2036": point[(dim, "frozen")],
            "frozen_p05": np.percentile(fr, 5), "frozen_p95": np.percentile(fr, 95),
            "trend_2036": point[(dim, "trend")],
            "trend_p05": np.percentile(tr, 5), "trend_p95": np.percentile(tr, 95),
            "range_low_p05": np.percentile(both, 5), "range_high_p95": np.percentile(both, 95),
            "period_logit_per_decade": point[(dim, "period_per_decade")],
        })
    fc = pd.DataFrame(rows)
    fc.to_csv(out / "forecast_2036.csv", index=False, float_format="%.4f")

    pd.DataFrame({"birth_year": pop_years, "cohort_bin": pop_coh, "pop_weight": pop_w / pop_w.sum()}).to_csv(
        out / "population_2036_weights.csv", index=False, float_format="%.5f")

    # --- 4. back-cast
    train = d[d["survey"] != last_survey]
    prev_year = float(surveys.iloc[-2])
    ho = last
    bc_rows = []
    rng_bc = np.random.default_rng(a.seed + 1)
    gtrain = {s: g.index.to_numpy() for s, g in train.groupby("survey")}
    for dim in DIMS:
        hh = ho[ho[dim].notna()]
        coh_h, w_h = hh["coh"].to_numpy(), hh["w"].to_numpy()

        def bc(dd):
            prm = fit(dd, dim, levels, prev_year)
            return (predict_share(prm, coh_h, w_h, 0.0, levels),
                    predict_share(prm, coh_h, w_h, (last_year - prev_year) / 10, levels))

        f0, t0 = bc(train)
        bs = [bc(train.loc[np.concatenate([rng_bc.choice(ix, size=len(ix), replace=True) for ix in gtrain.values()])])
              for _ in range(max(a.boot // 2, 50))]
        both = np.array(bs).ravel()
        obs = wmean(hh[dim], hh["w"])
        lo5, hi95 = np.percentile(both, [5, 95])
        bc_rows.append({
            "dimension": dim, "heldout_survey": last_survey, "observed": obs,
            "pred_frozen": f0, "pred_trend": t0, "range_low_p05": lo5, "range_high_p95": hi95,
            "error_frozen_pp": 100 * (f0 - obs), "error_trend_pp": 100 * (t0 - obs),
            "observed_inside_range": bool(lo5 <= obs <= hi95),
        })
    bcdf = pd.DataFrame(bc_rows)
    bcdf.to_csv(out / "backcast.csv", index=False, float_format="%.4f")

    meta = {
        "country": label, "country_code": str(a.country), "file": a.data.name,
        "variables": v, "surveys": {k: int(x) for k, x in surveys.items()},
        "n_respondents": int(len(d)), "cohort_bins": [lo, hi], "bootstrap": a.boot,
        "gompertz": [a.gompertz_a, a.gompertz_b],
    }
    (out / "run_info.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))

    make_figures(by_wave, by_coh, fc, bcdf, label, last_year, out / "figures")
    print_summary(by_wave, fc, bcdf, label)


# ------------------------------------------------------------------------ figures
def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(TEXT2)
    ax.tick_params(colors=TEXT2, labelsize=9)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))


def make_figures(by_wave, by_coh, fc, bcdf, label, last_year, fdir: Path):
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TEXT, "axes.labelcolor": TEXT2})

    # Fig 1: trends + 2036 range
    fig, ax = plt.subplots(figsize=(9, 5.2), dpi=150)
    style(ax)
    for dim in DIMS:
        ax.plot(by_wave["year"], by_wave[dim], color=COLOR[dim], lw=2, marker=MARKER[dim], ms=7,
                markeredgecolor="white", markeredgewidth=1.5, label=DIM_LABEL[dim], zorder=3)
        r = fc[fc.dimension == dim].iloc[0]
        y0 = by_wave[dim].iloc[-1]
        mid = (r["frozen_2036"] + r["trend_2036"]) / 2
        ax.plot([last_year, TARGET_YEAR], [y0, mid], color=COLOR[dim], lw=1.5, ls=(0, (4, 3)))
        ax.fill_between([last_year, TARGET_YEAR], [y0, r["range_low_p05"]], [y0, r["range_high_p95"]],
                        color=COLOR[dim], alpha=0.15, lw=0)
        ax.errorbar(TARGET_YEAR, mid, yerr=[[mid - r["range_low_p05"]], [r["range_high_p95"] - mid]],
                    color=COLOR[dim], lw=2, capsize=4, zorder=4)
        ax.annotate(f"{r['range_low_p05']:.0%}–{r['range_high_p95']:.0%}", (TARGET_YEAR + 0.6, mid),
                    va="center", fontsize=9, color=TEXT)
    ax.axvline(last_year, color=TEXT2, lw=0.8, ls=":")
    ax.text(last_year, ax.get_ylim()[1], "  forecast", color=TEXT2, fontsize=8, va="top")
    ax.set_ylim(0, 1)
    ax.set_xlim(by_wave["year"].min() - 2, TARGET_YEAR + 6)
    ax.set_title(f"{label}: religion by survey wave, with 2036 forecast range (5–95%)", loc="left", fontsize=12)
    ax.legend(frameon=False, fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3)
    ax.set_xlabel("Survey year")
    fig.tight_layout()
    fig.savefig(fdir / "fig1_trends_forecast.png")
    plt.close(fig)

    # Fig 2: cohort curves per survey, small multiples (sequential blue ramp: older survey = lighter)
    ramp = ["#b6d5f8", "#84b9f3", "#519ced", "#257de0", "#2370cd", "#1757ac", "#0f4a96", "#0e3d7e"]
    years = sorted(by_coh["year"].unique())
    cols = ramp[-len(years):] if len(years) <= len(ramp) else plt.cm.Blues(np.linspace(0.35, 1, len(years)))
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4), dpi=150, sharey=True)
    for ax, dim in zip(axes, DIMS):
        style(ax)
        for yr, c in zip(years, cols):
            g = by_coh[(by_coh.year == yr) & (by_coh.n >= 30)]
            ax.plot(g["cohort_start"] + 5, g[dim], color=c, lw=2, marker="o", ms=4, label=str(yr))
        ax.set_title(DIM_LABEL[dim], loc="left", fontsize=10)
        ax.set_xlabel("Birth cohort (decade)")
        ax.set_ylim(0, 1)
    axes[-1].legend(title="Survey", frameon=False, fontsize=8, title_fontsize=8, loc="upper right")
    fig.suptitle(f"{label}: younger cohorts vs older cohorts, each line one survey (cells n ≥ 30)",
                 x=0.01, ha="left", fontsize=12)
    fig.tight_layout()
    fig.savefig(fdir / "fig2_cohorts.png")
    plt.close(fig)

    # Fig 3: back-cast
    fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
    style(ax)
    ax.yaxis.set_major_formatter(matplotlib.ticker.NullFormatter())
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.grid(axis="x", color=GRID)
    for i, dim in enumerate(DIMS):
        r = bcdf[bcdf.dimension == dim].iloc[0]
        yy = len(DIMS) - 1 - i
        ax.plot([r["range_low_p05"], r["range_high_p95"]], [yy, yy], color=COLOR[dim], lw=8, alpha=0.3,
                solid_capstyle="round")
        ax.plot([r["pred_frozen"], r["pred_trend"]], [yy, yy], "|", color=COLOR[dim], ms=14, mew=2)
        ax.plot(r["observed"], yy, "D", color=TEXT, ms=8, markeredgecolor="white")
        ax.text(-0.01, yy, DIM_LABEL[dim].split(":")[0], ha="right", va="center", fontsize=10,
                transform=ax.get_yaxis_transform())
        ax.text(r["range_high_p95"] + 0.015, yy,
                f"observed {r['observed']:.1%} · predicted {min(r['pred_frozen'], r['pred_trend']):.1%}–"
                f"{max(r['pred_frozen'], r['pred_trend']):.1%}", va="center", fontsize=8.5, color=TEXT)
    ax.set_yticks([])
    ax.set_ylim(-0.7, len(DIMS) - 0.3)
    ax.set_xlim(0, 1.3)
    ax.set_xticks(np.linspace(0, 1, 6))
    ax.spines["bottom"].set_bounds(0, 1)
    ax.set_title(f"Back-cast of {int(bcdf.heldout_survey.iloc[0].split('-')[-1])} from earlier surveys "
                 "(◆ observed, | scenarios, band 5–95%)", loc="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(fdir / "fig3_backcast.png")
    plt.close(fig)


def print_summary(by_wave, fc, bcdf, label):
    pd.set_option("display.width", 160)
    print(f"\n=== {label}: shares by survey ===")
    print(by_wave[["survey", "year", "n"] + DIMS].to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    print("\n=== 2036 forecast ===")
    print(fc.round(3).to_string(index=False))
    print("\n=== back-cast ===")
    print(bcdf.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
