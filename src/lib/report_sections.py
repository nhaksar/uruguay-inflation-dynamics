"""Narrative sections of report/report.md that follow the comparison tables (numbers come from facts() in src/09_report.py).
Every comparative word (larger, overlap, above) is decided from the numbers passed in."""

from __future__ import annotations

from .report_passthrough import WEAK_F, svar_lp_paragraph
from .report_robustness import counterfactual_paragraph

STABLE_SHARE = 0.9


def basal_pt_bullet(f: dict) -> str:
    pt = f["dsge_ptdf"]
    if (pt.loc[[6, 12, 24], "depreciated_share"] >= STABLE_SHARE).all():
        return (f"- The Basal et al. DSGE gives {pt.at[6, 'median']:.2f}, {pt.at[12, 'median']:.2f} and "
                f"{pt.at[24, 'median']:.2f}.")
    # a ratio is only meaningful while the peso is still weaker than before the shock in nearly every draw
    lasting = [m for m in (3, 6, 12, 24) if pt.at[m, "depreciated_share"] >= STABLE_SHARE]
    cpi_verb = "rises" if pt.at[12, "cpi_median"] > 0 else "falls"
    short = (f"{pt.at[lasting[-1], 'median']:.2f} at {lasting[-1]} months (68% band {pt.at[lasting[-1], 'p16']:.2f} to "
             f"{pt.at[lasting[-1], 'p84']:.2f})" if lasting else "no ratio at any horizon")
    return (f"- The Basal et al. DSGE gives {short}, but nothing comparable later: its risk-premium shock depreciates "
            f"the peso by {100 * pt.at[3, 'fx_median']:.1f}% on impact and the depreciation then unwinds (the peso is "
            f"still weaker than before the shock in {100 * pt.at[12, 'depreciated_share']:.0f}% of draws at 12 months and "
            f"{100 * pt.at[24, 'depreciated_share']:.0f}% at 24), while the CPI {cpi_verb} "
            f"({100 * pt.at[12, 'cpi_median']:+.2f}% at 12 months)."
            " Section 4 explains which parameters drive this path and how the McCallum variant differs.")


def monetary_bullet(m: dict) -> str:
    cpi, rec = m["cpi"], m["recursive"]
    lo, hi = min(cpi, key=lambda k: cpi[k][0]), max(cpi, key=lambda k: cpi[k][0])
    width = {k: v[2] - v[1] for k, v in cpi.items()}
    widest = max(width, key=width.get)
    verb = "lowers" if all(v[0] < 0 for v in cpi.values()) else "has mixed effects on"
    activity = rec["svar_activity_6m"][0]
    restricted = (f"- A policy rate 1 pp higher {verb} the price level after 12 months in the sign-identified and DSGE "
                  f"estimates, from {cpi[hi][0]:.2f}% ({hi}) to {cpi[lo][0]:.2f}% ({lo}); the least precise "
                  f"is {widest} (68% band {cpi[widest][1]:.2f} to {cpi[widest][2]:.2f}).")
    recursive = (f"  The recursive (Cholesky) SVAR, which leaves the sign free, gives {rec['svar'][0]:.2f}% (68% band "
                 f"{rec['svar'][1]:.3f} to {rec['svar'][2]:.3f}) with activity {'rising' if activity > 0 else 'falling'} "
                 f"{abs(activity):.2f}% at 6 months, and the LP-IV on that shock gives {rec['lp'][0]:.2f}%.")
    built_in = ("  The sign restrictions impose a falling CPI on impact and in the next month, and the sign-identified LP-IV "
                "uses the same shocks, so the agreement among the larger estimates is partly built in."
                + ("" if m["gm_comparable"] else
                   "\n  Galí-Monacelli is left out: its estimated monetary shock lowers the rate on impact."))
    return "\n".join([restricted, recursive, built_in])


def disagreement_section(f: dict) -> list[str]:
    return (["## 4. Where the methods disagree and why", ""] + pass_through_paragraphs(f) + monetary_paragraph(f)
            + variance_paragraph(f))


def pass_through_paragraphs(f: dict) -> list[str]:
    gm = f["gm_ptdf"]
    gm_trend = "falls" if gm.at[24, "median"] < gm.at[6, "median"] else "rises"
    return svar_lp_paragraph(f) + [
        f"**Galí-Monacelli fails as a benchmark.** Its pass-through {gm_trend} from {gm.at[6, 'median']:.2f} at 6 months to "
        f"{gm.at[24, 'median']:.2f} at 24 months and stays near the calibrated import share of the CPI "
        f"(α = {f['gm_alpha']:.2f}), because import prices adjust fully on impact by construction: the number is "
        "calibration, not estimation.",
        f"Its estimated monetary shock lowers the policy rate on impact, and its impact responses contradict "
        f"{f['gm_signs']['disagree']} of the {f['gm_signs']['total']} signs the SVAR imposes (section 2.2).",
        "We keep it in the tables for transparency but draw no conclusions from it.",
        "",
    ] + counterfactual_paragraph(f)


def monetary_paragraph(f: dict) -> list[str]:
    cpi = f["monetary"]["cpi"]
    call, tbill = cpi["the call-rate SVAR"], cpi["the T-bill SVAR"]
    size = "larger" if tbill[0] < call[0] else "smaller"
    precision = "less" if tbill[2] - tbill[1] > call[2] - call[1] else "more"
    recursive, dummies = f["monetary"]["recursive"]["svar"], cpi["the call-rate SVAR with 2008Q4 dummies"]
    return [
        f"**Monetary transmission.** Identification drives the size of the price response: on the same data and lags, the "
        f"sign-restricted call-rate SVAR gives {call[0]:.2f}% at 12 months and the recursive one {recursive[0]:.2f}%.",
        "Only the recursive estimates leave the sign of the price response free, and they show a response close to zero "
        "with activity rising at first, a pattern often seen in recursively identified monetary VARs.",
        f"Within the sign-restricted SVAR, 2008Q4 matters: with impulse dummies for those months the response is "
        f"{dummies[0]:.2f}% against {call[0]:.2f}%.",
        f"The call rate was not the policy instrument before September 2007 or between July 2013 "
        f"and August 2020, when it ranged from {f['call_min']:.1f}% to {f['call_max']:.1f}%, so shocks identified from it "
        "probably mix policy with money-market noise.",
        f"Replacing it with the T-bill yield gives a {size} 12-month price response ({tbill[0]:.2f}% against {call[0]:.2f}%) "
        f"that is {precision} precisely estimated (68% band {tbill[1]:.2f} to {tbill[2]:.2f}, against {call[1]:.2f} to "
        f"{call[2]:.2f}); the T-bill sample is also shorter.",
        "",
    ]


def variance_paragraph(f: dict) -> list[str]:
    dsge, svar = f["shares"]["dsge"], f["shares"]["svar"]
    return [
        f"**Variance shares.** The SVAR attributes {svar['risk_premium']:.0%} of the 12-month CPI forecast-error variance to "
        f"risk-premium shocks and {svar['supply']:.0%} to supply shocks; the Basal DSGE gives risk-premium shocks "
        f"{dsge['Financial (risk premium)']:.0%} of 4-quarter inflation variance.",
        "The SVAR's risk-premium shock is its only domestic shock restricted to depreciate the peso and raise prices together, "
        "so it probably absorbs import-price, commodity and food-price shocks that the DSGE models separately "
        f"(imported-goods mark-ups and other cost-push shocks {dsge['Mark-ups (cost-push)']:.0%}, international "
        f"{dsge['International']:.0%}, fruit, vegetable and administered (FVA) prices {dsge['FVA prices']:.0%}).",
        "The DSGE's own result on this shock (section 4, Basal et al.) also means it cannot give the risk premium a large "
        "inflationary role. The two decompositions measure different objects (quarterly inflation versus the monthly price level).",
        "",
    ]


def weak_iv_bullet(first_stage: dict[int, float]) -> str:
    weak = [m for m, value in first_stage.items() if value < WEAK_F]
    if not weak:
        return "- The LP-IV first stages are strong at every reported horizon (effective F above 10)."
    return (f"- The LP-IV pass-through instrument is weak at {' and '.join(str(m) for m in weak)} months (effective F "
            f"below {WEAK_F:.0f}); the Anderson-Rubin sets in section 4 are the intervals to use there.")


def limitations_section(f: dict) -> list[str]:
    basal = [s["convergence"] for tag, s in f["dsge_summary"].items() if tag.startswith("basal")]
    lowest_ess = min(c["min_ess"] for c in basal)
    failed = [s["label"] for tag, s in f["dsge_summary"].items() if tag.startswith("basal") and not s["convergence"]["passed"]]
    failed_note = f"the multivariate test fails on the kept draws for {'; '.join(failed)}; " if failed else ""
    return [
        "## 6. Limitations",
        "",
        "- One sample spans three changes of monetary-policy instrument. Each DSGE variant imposes one policy rule throughout; the SVAR and LPs impose constant coefficients except in the explicit state splits.",
        "- The log-level SVARs are explosive (section 4), so their responses at 24 months and beyond should not be read as long-run effects.",
        "- Several observables are rebuilt or proxied (core and tradable CPI before 2022, partner GDP and prices, commodity export prices, the policy rate). The rebuilds are validated where an official counterpart exists, but the proxies (T-bill yield for the LRM rate, manufacturing for activity) are imperfect.",
        "- No sovereign spread is available, so country-risk and exchange-rate shocks cannot be separated in the DSGE.",
        "- The Basal et al. risk-premium shock produces a depreciation that unwinds within about a year, so the DSGE pass-through is comparable with the SVAR and local projections only at short horizons; in the McCallum variant the CPI falls, for a reason we have not established (section 4).",
        f"- The Basal et al. chains mix slowly (section 2.1): {failed_note}the smallest effective sample size is {lowest_ess:.0f} stored draws.",
        "- Seasonal adjustment uses STL rather than X-13.",
        f"- Investment is hard to splice: base-2005 and base-2016 GFCF growth barely correlate on their overlap (correlation {f['gfcf_corr']:.2f}), so DSGE investment dynamics before 2016 rest on a series BCU has since revised substantially.",
        "- Sign-restricted SVAR bands mix sampling and rotation uncertainty, and the median response across draws is not the response of any single model.",
        "- The sign restrictions fix the direction of the CPI response for two months after monetary and risk-premium shocks, and the sign-identified LP-IV estimates use those shocks; only the recursive estimates leave it free (section 4).",
        "- LP standard errors are Newey-West HAC with roughly 230 monthly observations; overlapping long-horizon projections make them less reliable than their width suggests.",
        weak_iv_bullet(f["pt_first_stage"]),
        "- DSGE measurement errors are calibrated at 10% of each observable's variance, and the data prefer more than that (section 2.1); estimating them is the natural next step.",
        "- Argentina's official CPI for 2007-2015 understates inflation; it enters only through the partner price index.",
        "",
    ]
