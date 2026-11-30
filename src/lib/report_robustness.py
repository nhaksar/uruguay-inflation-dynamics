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


def lasting_depreciation(path: pd.DataFrame, quarter: int = QUARTER_OF["12 months"]) -> bool:
    return path.at[quarter, "cum_piS"] > 0


def counterfactual_facts() -> dict:
    """Which scenarios restore a depreciation that lasts to 12 months, per Basal variant."""
    facts = {}
    for tag, label in BASAL_TAGS.items():
        cf = premium_counterfactuals(tag)
        paths = {s: sub.set_index("horizon") for s, sub in cf.groupby("scenario", sort=False)}
        facts[tag] = {"label": label, "paths": paths,
                      "lasting": {s: lasting_depreciation(p) for s, p in paths.items()}}
    return facts


def counterfactual_paragraph(f: dict) -> list[str]:
    cf, params, paper = f["premium_cf"], f["basal_params"], f["paper_params"]
    taylor = cf["basal_taylor"]
    est, fixed = taylor["paths"][ESTIMATED], taylor["paths"][PAPER_PSI1]
    others_fixed = [s for s, ok in taylor["lasting"].items() if ok and "psi1" not in s]
    same_pattern = [v["label"] for tag, v in cf.items() if tag != "basal_taylor"
                    and not v["lasting"][ESTIMATED] and v["lasting"][PAPER_PSI1]]
    q12, q24 = QUARTER_OF["12 months"], QUARTER_OF["24 months"]
    lines = [
        f"**Basal et al.** In the estimated model a risk-premium shock depreciates the peso by {est.at[0, 'cum_piS']:.1f}% in "
        f"the impact quarter, but the peso is {'back below' if est.at[1, 'cum_piS'] < 0 else 'still above'} its starting "
        f"level by the second quarter ({est.at[1, 'cum_piS']:+.1f}% cumulative) and the CPI falls.",
        f"The cause is the premium's debt elasticity ψ1. Its prior has mean 0.5, 100 times the paper's 0.005 "
        f"(`notes/dsge_deviations.md` item 30), and the posterior mean is {params.at['psi1', 'post_mean']:.2f} against the "
        f"paper's mode of {paper['psi1']:.2f}.",
        "Steady-state net foreign assets are about 11 quarters of GDP (item 27), and the premium responds to the percentage "
        "change in their peso value, which is close to the percentage depreciation itself; with a large ψ1, a depreciation "
        "lowers the premium at once and pulls the peso back.",
        "",
        "Risk-premium shock in the Basal et al. (Taylor) model re-solved at the posterior mean with one parameter changed at "
        "a time (one-s.d. shock; cumulative % change; no re-estimation, `output/dsge/basal_taylor/premium_counterfactuals.csv`):",
        "",
        counterfactual_table().to_markdown(index=False),
        "",
        f"With ψ1 = 0.01 the peso is still {fixed.at[q12, 'cum_piS']:.1f}% weaker after 12 months and the CPI is "
        f"{fixed.at[q12, 'cum_pi']:+.2f}% (24 months: {fixed.at[q24, 'cum_pi']:+.2f}%), against {est.at[q12, 'cum_piS']:+.1f}% "
        f"and {est.at[q12, 'cum_pi']:+.2f}% as estimated.",
        ("Removing the rate response to depreciation (α_πS = 0) or setting import-price stickiness to the paper's θF = 0.73 "
         "does not restore a lasting depreciation, so neither is the cause." if not others_fixed else
         f"Other scenarios that also restore a lasting depreciation: {', '.join(others_fixed)}."),
        (f"The {' and '.join(same_pattern)} variant{'s show' if len(same_pattern) > 1 else ' shows'} the same pattern."
         if same_pattern else "The other Basal variants do not show the same pattern; see their counterfactual files."),
        "With ψ1 = 0.01 the 12-month pass-through ratio would be "
        f"{fixed.at[q12, 'cum_pi'] / fixed.at[q12, 'cum_piS']:.2f}, but that is one parameter moved at the other estimates, "
        "not an estimate: the model needs re-estimating with the paper's prior before it can give a pass-through number.",
        "",
    ]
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
    anomaly_everywhere = bool((me.rp_fx_12m_pct < 0).all())
    best = me.log_mdd_laplace.idxmax()
    return [
        "Measurement errors are calibrated, not estimated (10% of each domestic observable's sample variance). "
        "Re-finding the Taylor mode with half and double that variance, every search starting from the posterior mean "
        "(mode only, no MCMC; `output/dsge/basal_taylor/me_sensitivity.csv`):",
        "",
        me_sensitivity_table(tag).to_markdown(index=False),
        "",
        f"The 12-month price response to a 1 pp rate rise stays between {mon.max():.2f}% and {mon.min():.2f}%, and the "
        + ("risk-premium shock leaves the peso stronger after 12 months at every scale, so neither result hinges on the "
           "calibration." if anomaly_everywhere else "risk-premium result changes sign across scales, so it depends on the calibration."),
        ("The data prefer the largest measurement error tried (highest log MDD), which argues for estimating the "
         "measurement-error variances rather than fixing them." if best == me.index.max() else
         f"The log MDD is highest at {10 * best:g}% of sample variance."),
        "",
    ]
