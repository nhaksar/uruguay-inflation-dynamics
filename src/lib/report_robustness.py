"""Robustness tables and the prose built on them: DSGE premium counterfactuals and related checks."""

from __future__ import annotations

import pandas as pd

from .report_tables import DSGE

BASAL_TAGS = {"basal_taylor": "Taylor", "basal_mccallum": "McCallum", "basal_taylor_splice": "spliced-rate Taylor"}
ESTIMATED = "Estimated (posterior mean)"
PAPER_PSI1 = "psi1 = 0.01 (paper mode)"
QUARTER_OF = {"impact": 0, "6 months": 1, "12 months": 3, "24 months": 7}  # last quarter of each window


def premium_counterfactuals(tag: str) -> pd.DataFrame:
    """Cumulative risk-premium responses (%) by scenario and quarter, from dynare/premium_counterfactuals.m."""
    cf = pd.read_csv(DSGE / tag / "premium_counterfactuals.csv")
    for column in ("cum_pi", "cum_piS", "cum_piF"):
        cf[column] = 100 * cf[column]
    return cf


def counterfactual_table(tag: str = "basal_taylor") -> pd.DataFrame:
    cf = premium_counterfactuals(tag)
    rows = []
    for scenario, sub in cf.groupby("scenario", sort=False):
        path = sub.set_index("horizon")
        rows.append({"Scenario": scenario,
                     **{f"Peso, {w}": round(path.at[q, "cum_piS"], 2) + 0.0 for w, q in QUARTER_OF.items()},
                     **{f"CPI, {w}": round(path.at[q, "cum_pi"], 2) + 0.0 for w, q in QUARTER_OF.items() if w != "impact"}})
    return pd.DataFrame(rows)


def counterfactual_facts() -> dict:
    """Cumulative risk-premium paths by scenario, per Basal variant."""
    facts = {}
    for tag, label in BASAL_TAGS.items():
        cf = premium_counterfactuals(tag)
        paths = {s: sub.set_index("horizon") for s, sub in cf.groupby("scenario", sort=False)}
        facts[tag] = {"label": label, "paths": paths}
    return facts


def unwound_share(path: pd.DataFrame, quarter: int = QUARTER_OF["12 months"]) -> float:
    """Share of the impact depreciation gone by `quarter` (above 1 once the peso is stronger than before the shock)."""
    return 1 - path.at[quarter, "cum_piS"] / path.at[0, "cum_piS"]


def path_summary(path: pd.DataFrame) -> str:
    q12, q24 = QUARTER_OF["12 months"], QUARTER_OF["24 months"]
    return (f"peso {path.at[0, 'cum_piS']:+.2f}% on impact, {path.at[q12, 'cum_piS']:+.2f}% at 12 months and "
            f"{path.at[q24, 'cum_piS']:+.2f}% at 24; CPI {path.at[q12, 'cum_pi']:+.2f}% at 12 months")


def counterfactual_paragraph(f: dict) -> list[str]:
    cf, paper = f["premium_cf"], f["paper_params"]
    paths = {tag: v["paths"] for tag, v in cf.items()}
    est = paths["basal_taylor"][ESTIMATED]
    mcc = paths["basal_mccallum"][ESTIMATED]
    psi1 = {tag: p[ESTIMATED].at[0, "psi1"] for tag, p in paths.items()}
    q12 = QUARTER_OF["12 months"]
    cpi_rises = est.at[q12, "cum_pi"] > 0
    mcc_reversed = (mcc["cum_piS"] < 0).idxmax() if (mcc["cum_piS"] < 0).any() else None
    lines = [
        "**Basal et al.** The first estimation used an inverse-gamma prior on the premium's debt elasticity ψ1 with mean "
        "0.5, 100 times the paper's 0.005 (`notes/dsge_deviations.md` item 30).",
        "Its posterior means (0.19 to 0.32) made the premium fall as soon as the peso depreciated: a risk-premium shock "
        "depreciated the peso for one quarter, then left it stronger than before, and the CPI fell.",
        "Re-solving that posterior at ψ1 = 0.01 restored a lasting depreciation, so all three variants were re-estimated "
        "with the paper's prior; everything in this report comes from that re-estimation.",
        "A small ψ1 matters because steady-state net foreign assets are about 11 quarters of GDP (item 27) and the premium "
        "responds to the percentage change in their peso value, which is close to the percentage depreciation itself.",
        f"The posterior mean of ψ1 is now {psi1['basal_taylor']:.3f} (Taylor), {psi1['basal_mccallum']:.3f} (McCallum) "
        f"and {psi1['basal_taylor_splice']:.3f} (spliced-rate Taylor), against the paper's mode of {paper['psi1']:.2f}.",
        "",
        "Risk-premium shock in the Basal et al. (Taylor) model re-solved at the posterior mean with one parameter changed at "
        "a time (one-s.d. shock; cumulative % change; no re-estimation, `output/dsge/basal_taylor/premium_counterfactuals.csv`):",
        "",
        counterfactual_table().to_markdown(index=False),
        "",
        f"In the Taylor model the CPI now {'rises' if cpi_rises else 'still falls'}, but the depreciation still unwinds: "
        f"{100 * unwound_share(est):.0f}% of the impact depreciation is gone after 12 months ({path_summary(est)}).",
        f"The spliced-rate variant is similar ({path_summary(paths['basal_taylor_splice'][ESTIMATED])}).",
        "With so little depreciation left at 12 and 24 months, the pass-through ratio at those horizons divides by a number "
        "near zero, so the DSGE gives a comparable ratio only at short horizons.",
        f"Moving ψ1 to 0.01 slows the unwinding ({100 * unwound_share(paths['basal_taylor'][PAPER_PSI1]):.0f}% gone at "
        f"12 months), and removing the rate response to depreciation (α_πS = 0) speeds it up.",
    ]
    if mcc_reversed is not None:
        lines.append(
            f"The McCallum variant still shows the old pattern: the peso is stronger than before the shock from "
            f"{mcc_reversed} quarters after the impact quarter and the CPI falls ({path_summary(mcc)}).")
        lines.append(
            "Moving its ψ1 to 0.01 does not change that "
            f"({paths['basal_mccallum'][PAPER_PSI1].at[q12, 'cum_piS']:+.2f}% at 12 months), so the cause there is not "
            f"the prior; its policy rate rises {mcc.at[0, 'R'] / est.at[0, 'R']:.1f} times as much on impact as in the "
            "Taylor model, but we have not established the cause.")
    lines.append("")
    return lines


def me_sensitivity_table(tag: str = "basal_taylor") -> pd.DataFrame:
    me = pd.read_csv(DSGE / tag / "me_sensitivity.csv").sort_values("me_scale")
    return pd.DataFrame({
        "Measurement-error variance": [f"{10 * s:g}% of sample variance" for s in me.me_scale],
        "Log MDD (Laplace)": me.log_mdd_laplace.round(1),
        "ψ1": me.psi1.round(3), "θF": me.thetaF.round(3), "α_π": me.alphaPi.round(2), "α_πS": me.alphaPiS.round(2),
        "CPI, 12m, per +1 pp rate": me.monetary_cpi_12m_per_pp.round(2),
        "Risk premium: peso, impact": me.rp_fx_impact_pct.round(2),
        "Risk premium: peso, 12m": me.rp_fx_12m_pct.round(2),
    })


def me_sensitivity_lines(tag: str = "basal_taylor") -> list[str]:
    me = pd.read_csv(DSGE / tag / "me_sensitivity.csv").set_index("me_scale").sort_index()
    mon = me.monetary_cpi_12m_per_pp
    fx_12m = me.rp_fx_12m_pct
    same_sign = "weaker" if (fx_12m > 0).all() else "stronger" if (fx_12m < 0).all() else None
    best = me.log_mdd_laplace.idxmax()
    return [
        "Measurement errors are calibrated, not estimated (10% of each domestic observable's sample variance).",
        "Re-finding the Taylor mode with half and double that variance, every search starting from the posterior mean "
        "(mode only, no MCMC; `output/dsge/basal_taylor/me_sensitivity.csv`):",
        "",
        me_sensitivity_table(tag).to_markdown(index=False),
        "",
        f"The 12-month price response to a 1 pp rate rise stays between {mon.max():.2f}% and {mon.min():.2f}%, and the "
        + (f"risk-premium shock leaves the peso {same_sign} after 12 months at every scale "
           f"({fx_12m.min():.2f}% to {fx_12m.max():.2f}%), so neither result hinges on the calibration."
           if same_sign else "risk-premium result changes sign across scales, so it depends on the calibration."),
        ("The data prefer the largest measurement error tried (highest log MDD), which argues for estimating the "
         "measurement-error variances rather than fixing them." if best == me.index.max() else
         f"The log MDD is highest at {10 * best:g}% of sample variance."),
        "",
    ]
