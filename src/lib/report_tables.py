"""Collect numbers from stage outputs into the comparison tables used by src/09_report.py."""

from __future__ import annotations

import json

import pandas as pd

from .common import OUTPUT
from .dsge_post import SHOCK_GROUPS

DSGE, SVAR, LP = OUTPUT / "dsge", OUTPUT / "svar", OUTPUT / "lp"
MONTHS = (6, 12, 24)


def fmt(median: float, low: float | None = None, high: float | None = None, digits: int = 2) -> str:
    if pd.isna(median):
        return "n/a"
    if low is None or pd.isna(low):
        return f"{median:.{digits}f}"
    return f"{median:.{digits}f} [{low:.{digits}f}, {high:.{digits}f}]"


def lp_row(outcome: str, spec: str, months: int) -> pd.Series:
    d = pd.read_csv(LP / "lp_responses.csv")
    return d[(d.outcome == outcome) & (d.spec == spec) & (d.horizon == months)].iloc[0]


def pass_through_table() -> pd.DataFrame:
    rows = []
    for tag, label, shock in (("basal_taylor", "DSGE Basal et al. (Taylor), risk-premium shock", "e_zeta"),
                              ("basal_mccallum", "DSGE Basal et al. (McCallum), risk-premium shock", "e_zeta"),
                              ("gm", "DSGE Galí-Monacelli, risk-sharing wedge", "e_zeta")):
        pt = pd.read_csv(DSGE / tag / "pass_through.csv")
        sub = pt[pt.shock == shock].set_index("months")
        rows.append({"Method": label, **{f"{m} months": fmt(sub.at[m, "median"], sub.at[m, "p16"], sub.at[m, "p84"]) for m in MONTHS}})
    pt = pd.read_csv(SVAR / "baseline" / "pass_through.csv")
    for ident, shock, label in (("sign", "risk_premium", "SVAR, sign restrictions, risk-premium shock"),
                                ("cholesky", "exchange_rate", "SVAR, Cholesky, exchange-rate shock")):
        sub = pt[(pt.identification == ident) & (pt.shock == shock)].set_index("horizon")
        rows.append({"Method": label, **{f"{m} months": fmt(sub.at[m, "median"], sub.at[m, "p16"], sub.at[m, "p84"]) for m in MONTHS}})
    for spec, label in (("pt_rp_iv", "LP-IV, instrument = SVAR risk-premium shock"),
                        ("pt_fx_obs_iv", "LP, observed exchange-rate change")):
        cells = {}
        for m in MONTHS:
            r = lp_row("cpi", spec, m)
            cells[f"{m} months"] = fmt(r.coef, r.coef - r.se, r.coef + r.se)
        rows.append({"Method": label, **cells})
    return pd.DataFrame(rows)


def monetary_table() -> pd.DataFrame:
    rows = []
    for tag, label in (("basal_taylor", "DSGE Basal et al. (Taylor)"), ("gm", "DSGE Galí-Monacelli")):
        mt = pd.read_csv(DSGE / tag / "monetary_transmission.csv")
        cells = {}
        for m in (12, 24):
            for resp, name in (("cpi_level_pct", "CPI"), ("gdp_level_pct", "GDP")):
                r = mt[(mt.response == resp) & (mt.months == m)].iloc[0]
                cells[f"{name}, {m}m"] = fmt(r["median"], r.p16, r.p84)
        rows.append({"Method": f"{label} [{mt.normalisation.iloc[0]}]", **cells})
    for tag, label in (("baseline", "SVAR sign, call rate (2005-)"), ("tbill_rate", "SVAR sign, T-bill rate (2008-12-)")):
        irf = pd.read_csv(SVAR / tag / "irf_sign.csv")
        cells = {}
        for m in (12, 24):
            for var, name in (("cpi", "CPI"), ("activity", "Activity (manufacturing)")):
                r = irf[(irf.shock == "monetary") & (irf.variable == var) & (irf.horizon == m)].iloc[0]
                cells[f"{name}, {m}m"] = fmt(r["median"], r.p16, r.p84)
        rows.append({"Method": label, **cells})
    cells = {}
    for m in (12, 24):
        r = lp_row("cpi", "monetary_sign_iv", m)
        cells[f"CPI, {m}m"] = fmt(r.coef, r.coef - r.se, r.coef + r.se)
    rows.append({"Method": "LP-IV, instrument = SVAR monetary shock (call rate)", **cells})
    return pd.DataFrame(rows)


def variance_table() -> pd.DataFrame:
    rows = []
    for tag, label in (("basal_taylor", "DSGE Basal et al. (Taylor)"), ("gm", "DSGE Galí-Monacelli")):
        vd = pd.read_csv(DSGE / tag / "inflation_variance_shares.csv")
        at = vd[vd.horizon_q == 4].set_index("shock")["mean"]
        total = at.sum()
        cells = {"Risk premium / FX": at.get("e_zeta", float("nan")) / total,
                 "Monetary": (at.get("e_R", 0) + at.get("e_nu", 0)) / total,
                 "Foreign": sum(at.get(s, 0) for s in SHOCK_GROUPS["International"]) / total,
                 "Mark-ups / cost-push": sum(at.get(s, 0) for s in SHOCK_GROUPS["Mark-ups (cost-push)"]) / total}
        rows.append({"Method": label + " (CPI inflation, 4 quarters)", **{k: f"{100 * v:.0f}%" for k, v in cells.items()}})
    fevd = pd.read_csv(SVAR / "baseline" / "fevd.csv")
    for ident, fx_shock, mon in (("sign", "risk_premium", "monetary"), ("cholesky", "chol_fx", "chol_rate")):
        sub = fevd[(fevd.identification == ident) & (fevd.horizon == 12)].set_index("shock")["median"]
        foreign = sub[[s for s in sub.index if s.startswith("foreign_")]].sum()
        rows.append({"Method": f"SVAR {ident} (CPI level, 12 months)",
                     "Risk premium / FX": f"{100 * sub[fx_shock]:.0f}%", "Monetary": f"{100 * sub[mon]:.0f}%",
                     "Foreign": f"{100 * foreign:.0f}%", "Mark-ups / cost-push": "n/a"})
    return pd.DataFrame(rows)


def dsge_param_table(tag: str, names: list[str]) -> pd.DataFrame:
    p = pd.read_csv(DSGE / tag / "posterior_params.csv").set_index("name")
    rows = []
    for name in names:
        if name in p.index:
            r = p.loc[name]
            rows.append({"Parameter": name, "Prior mean (s.d.)": f"{r.prior_mean:.3g} ({r.prior_sd:.3g})",
                         "Mode": f"{r['mode']:.3f}", "Posterior mean [90% HPD]": fmt(r.post_mean, r.hpd_low, r.hpd_high, 3)})
    return pd.DataFrame(rows)


def load_json(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
