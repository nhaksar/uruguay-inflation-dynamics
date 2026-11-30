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


DSGE_PT = (("basal_taylor", "DSGE Basal et al. (Taylor), risk-premium shock"),
           ("basal_mccallum", "DSGE Basal et al. (McCallum), risk-premium shock"),
           ("gm", "DSGE Galí-Monacelli, risk-sharing wedge (mostly the calibrated import share)"))


def dsge_pass_through(tag: str) -> pd.DataFrame:
    pt = pd.read_csv(DSGE / tag / "pass_through.csv")
    return pt[pt.shock == "e_zeta"].set_index("months")


def pt_cell(row: pd.Series) -> str:
    """A ratio is pass-through only if the peso is still weaker than before the shock in most draws."""
    if row["depreciated_share"] < 0.5:
        return "n/m†"
    return fmt(row["median"], row["p16"], row["p84"])


def pass_through_footnote() -> str:
    """Explain each n/m cell with the cumulative responses behind it."""
    notes = []
    for tag, label in DSGE_PT:
        sub = dsge_pass_through(tag)
        unmeasured = [m for m in MONTHS if sub.at[m, "depreciated_share"] < 0.5]
        if not unmeasured:
            continue
        first = unmeasured[0]
        notes.append(f"{label}: the shock depreciates the peso by {100 * sub.at[3, 'fx_median']:.1f}% in the impact quarter, "
                     f"when the CPI moves {100 * sub.at[3, 'cpi_median']:+.2f}% (ratio {sub.at[3, 'median']:.2f}); "
                     f"by {first} months the peso is stronger than before the shock in "
                     f"{100 * (1 - sub.at[first, 'depreciated_share']):.0f}% of draws "
                     f"(cumulative {100 * sub.at[first, 'fx_median']:+.1f}%), and at 24 months the CPI is "
                     f"{100 * sub.at[24, 'cpi_median']:+.2f}% and the peso {100 * sub.at[24, 'fx_median']:+.1f}%.")
    if not notes:
        return ""
    return ("† Not meaningful: the ratio divides by a cumulative depreciation that has turned into an appreciation "
            "in most draws, so it does not measure pass-through from a depreciation. " + " ".join(notes))


def pass_through_table() -> pd.DataFrame:
    rows = []
    for tag, label in DSGE_PT:
        sub = dsge_pass_through(tag)
        rows.append({"Method": label, **{f"{m} months": pt_cell(sub.loc[m]) for m in MONTHS}})
    pt = pd.read_csv(SVAR / "baseline" / "pass_through.csv")
    for ident, shock, label in (("sign", "risk_premium", "SVAR, sign restrictions, risk-premium shock"),
                                ("cholesky", "exchange_rate", "SVAR, Cholesky, exchange-rate shock")):
        sub = pt[(pt.identification == ident) & (pt.shock == shock)].set_index("horizon")
        rows.append({"Method": label, **{f"{m} months": pt_cell(sub.loc[m]) for m in MONTHS}})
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
    for tag, ident, shock, label in (
            ("baseline", "sign", "monetary", "SVAR sign, call rate (2005-)"),
            ("tbill_rate", "sign", "monetary", "SVAR sign, T-bill rate (2008-12-)"),
            ("dummies_2008q4", "sign", "monetary", "SVAR sign, call rate, 2008Q4 dummies"),
            ("baseline", "chol", "chol_rate", "SVAR Cholesky, call rate (2005-) [CPI sign not restricted]")):
        irf = pd.read_csv(SVAR / tag / f"irf_{ident}.csv")
        cells = {}
        for m in (12, 24):
            for var, name in (("cpi", "CPI"), ("activity", "Activity (manufacturing)")):
                r = irf[(irf.shock == shock) & (irf.variable == var) & (irf.horizon == m)].iloc[0]
                cells[f"{name}, {m}m"] = fmt(r["median"], r.p16, r.p84)
        rows.append({"Method": label, **cells})
    for spec, label in (("monetary_sign_iv", "LP-IV, instrument = SVAR sign monetary shock (call rate)"),
                        ("monetary_sign_iv_ex2008q4", "LP-IV, sign monetary shock, 2008Q4 dropped"),
                        ("monetary_chol_iv", "LP-IV, instrument = SVAR Cholesky monetary shock")):
        cells = {}
        for m in (12, 24):
            r = lp_row("cpi", spec, m)
            cells[f"CPI, {m}m"] = fmt(r.coef, r.coef - r.se, r.coef + r.se)
        rows.append({"Method": label, **cells})
    return pd.DataFrame(rows).fillna("")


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
