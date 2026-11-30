"""Numbers behind the report's prose on monetary transmission and variance shares."""

from __future__ import annotations

import pandas as pd

from .report_tables import DSGE, SVAR, lp_row

RATE_NORMALISED = "rate +1 pp on impact"


def monetary_facts(months: int = 12) -> dict:
    """CPI level response (%) to a policy rate 1 pp higher, for every estimate normalised that way."""
    rows = {}
    for tag, label in (("basal_taylor", "the Basal et al. DSGE"), ("gm", "Galí-Monacelli")):
        mt = pd.read_csv(DSGE / tag / "monetary_transmission.csv")
        r = mt[(mt.response == "cpi_level_pct") & (mt.months == months)].iloc[0]
        if mt.normalisation.iloc[0] == RATE_NORMALISED:
            rows[label] = (r["median"], r.p16, r.p84)
    for tag, label in (("baseline", "the call-rate SVAR"), ("tbill_rate", "the T-bill SVAR")):
        irf = pd.read_csv(SVAR / tag / "irf_sign.csv")
        r = irf[(irf.shock == "monetary") & (irf.variable == "cpi") & (irf.horizon == months)].iloc[0]
        rows[label] = (r["median"], r.p16, r.p84)
    r = lp_row("cpi", "monetary_sign_iv", months)
    rows["local projections"] = (r.coef, r.coef - r.se, r.coef + r.se)
    gm = pd.read_csv(DSGE / "gm" / "monetary_transmission.csv").normalisation.iloc[0]
    return {"cpi": rows, "gm_normalisation": gm, "gm_comparable": gm == RATE_NORMALISED}


def shock_path(tag: str, shock: str = "e_zeta") -> pd.DataFrame:
    """Posterior-median cumulative responses (%) by quarter after a shock; R is the rate deviation in pp."""
    draws = pd.read_csv(DSGE / tag / "irf_draws_cumulative.csv")
    sub = draws[draws.shock == shock].drop(columns=["draw", "shock"])
    return 100 * sub.groupby("horizon").median()


def share_facts() -> dict:
    """Shares of inflation forecast-error variance: Basal (Taylor) by shock group at 4 quarters, SVAR sign at 12 months."""
    vd = pd.read_csv(DSGE / "basal_taylor" / "inflation_variance_shares.csv")
    at = vd[vd.horizon_q == 4].groupby("group")["mean"].sum()
    fevd = pd.read_csv(SVAR / "baseline" / "fevd.csv")
    svar = fevd[(fevd.identification == "sign") & (fevd.horizon == 12)].set_index("shock")["median"]
    foreign = svar[[s for s in svar.index if s.startswith("foreign_")]].sum()
    svar = pd.concat([svar[[s for s in svar.index if not s.startswith("foreign_")]], pd.Series({"foreign": foreign})])
    return {"dsge": (at / at.sum()).to_dict(), "svar": svar.to_dict()}
