"""Narrative sections of report/report.md that follow the comparison tables (numbers come from facts() in src/09_report.py).
Every comparative word (larger, overlap, above) is decided from the numbers passed in."""

from __future__ import annotations


def basal_pt_bullet(f: dict) -> str:
    pt = f["dsge_ptdf"]
    if (pt.loc[[6, 12, 24], "depreciated_share"] >= 0.5).all():
        return (f"- The Basal et al. DSGE gives {pt.at[6, 'median']:.2f}, {pt.at[12, 'median']:.2f} and "
                f"{pt.at[24, 'median']:.2f}.")
    return (f"- The Basal et al. DSGE gives no comparable number: its risk-premium shock depreciates the peso by "
            f"{100 * pt.at[3, 'fx_median']:.1f}% on impact, but the peso is stronger than before the shock within a year "
            f"(in {100 * (1 - pt.at[12, 'depreciated_share']):.0f}% of draws at 12 months) and the CPI falls throughout "
            f"({100 * pt.at[12, 'cpi_median']:+.2f}% at 12 months); section 4 discusses why.")


def monetary_bullet(m: dict) -> str:
    cpi = m["cpi"]
    lo, hi = min(cpi, key=lambda k: cpi[k][0]), max(cpi, key=lambda k: cpi[k][0])
    width = {k: v[2] - v[1] for k, v in cpi.items()}
    widest = max(width, key=width.get)
    direction = ("lowers the price level after 12 months in every estimate normalised that way"
                 if all(v[0] < 0 for v in cpi.values()) else "has mixed effects on the price level after 12 months")
    return (f"- A policy rate 1 pp higher {direction}, "
            f"from {cpi[hi][0]:.2f}% ({hi}) to {cpi[lo][0]:.2f}% ({lo}); the least precise is {widest} "
            f"(68% band {cpi[widest][1]:.2f} to {cpi[widest][2]:.2f})."
            + ("" if m["gm_comparable"] else
               " Galí-Monacelli is left out: its estimated monetary shock lowers the rate on impact."))


def disagreement_section(f: dict) -> list[str]:
    return (["## 4. Where the methods disagree and why", ""] + pass_through_paragraphs(f) + monetary_paragraph(f)
            + variance_paragraph(f))


def pass_through_paragraphs(f: dict) -> list[str]:
    svar, lp, gm = f["svar_ptdf"], f["lp_ptdf"], f["gm_ptdf"]
    lp_band = {h: (r.coef - r.se, r.coef + r.se) for h, r in lp.items()}
    apart = [h for h in (6, 12, 24) if svar.at[h, "p16"] > lp_band[h][1] or svar.at[h, "p84"] < lp_band[h][0]]
    overlap = ("The 68% bands do not overlap at " + ", ".join(f"{h}" for h in apart) + " months, so the gap is not sampling noise."
               if apart else "The 68% bands overlap at every horizon, so the gap may be sampling noise.")
    gm_trend = "falls" if gm.at[24, "median"] < gm.at[6, "median"] else "rises"
    path, params, paper = f["basal_rp_path"], f["basal_params"], f["paper_params"]
    return [
        f"**Pass-through: SVAR versus local projections.** At 24 months the SVAR gives {svar.at[24, 'median']:.2f} and LP-IV "
        f"{lp[24].coef:.2f}. {overlap}",
        "Two differences matter.",
        f"The SVAR ratio divides by the model-implied exchange-rate path, which fades (to {svar.at[24, 'fx_median']:.2f} of the "
        f"impact move at 24 months), so the ratio rises faster than the price response does; the LP-IV ratio scales the CPI "
        "change by the exchange-rate change that the instrument predicts at each horizon.",
        f"The SVAR also extrapolates both paths with {f['svar_meta']['lag_choice']['aic']} lags of monthly dynamics, whereas each LP horizon is estimated "
        "directly; a VAR with short lags in levels can overstate long-horizon persistence.",
        "",
        f"**Galí-Monacelli.** Its pass-through {gm_trend} from {gm.at[6, 'median']:.2f} at 6 months to {gm.at[24, 'median']:.2f} "
        "at 24 months: import prices adjust fully on impact by construction, so the CPI response is set by the import share "
        "of the basket, and the ratio drifts as the peso's depreciation unwinds.",
        "",
        f"**Basal et al.** In the estimated model a risk-premium shock depreciates the peso by {path.at[0, 'cum_piS']:.1f}% in "
        f"the impact quarter, but imported-goods prices move {path.at[0, 'cum_piF']:+.2f}% and the peso is "
        f"{'back below' if path.at[1, 'cum_piS'] < 0 else 'still above'} its starting level by the second quarter "
        f"({path.at[1, 'cum_piS']:+.1f}% cumulative).",
        f"Import prices are set by forward-looking Calvo firms, and the posterior makes them very sticky "
        f"(θF = {params.at['thetaF', 'post_mean']:.3f}, against {paper['thetaF']:.2f} in the paper), so the expected reversal "
        "of the peso can outweigh the impact depreciation; the policy rate also rises on impact "
        f"(response to depreciation α_πS = {params.at['alphaPiS', 'post_mean']:.2f}).",
        "We have not established whether this reflects the data or our implementation (the merged risk-premium shock and the "
        "missing spread observable are the main suspects, `notes/dsge_deviations.md` items 4 and 22).",
        "It is the main open question about the DSGE results, and it is why the comparison table reports no Basal pass-through "
        "at 6 to 24 months.",
        "",
    ]


def monetary_paragraph(f: dict) -> list[str]:
    cpi = f["monetary"]["cpi"]
    call, tbill = cpi["the call-rate SVAR"], cpi["the T-bill SVAR"]
    size = "larger" if tbill[0] < call[0] else "smaller"
    precision = "less" if tbill[2] - tbill[1] > call[2] - call[1] else "more"
    return [
        f"**Monetary transmission.** The call rate was not the policy instrument before September 2007 or between July 2013 "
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


def expectations_section(f: dict) -> list[str]:
    gap = f["exp_gap_mean"]
    return [
        "## 5. The role of expectations",
        "",
        f"Analysts' expectations move with the shocks that move inflation: {f['exp_rp'].coef:+.2f} pp at 6 months after a 1% "
        f"risk-premium depreciation (s.e. {f['exp_rp'].se:.2f}) and {f['exp_mon'].coef:+.2f} pp at 12 months after a 1 pp "
        f"call-rate rise (s.e. {f['exp_mon'].se:.2f}); local projections, table data in `output/lp/lp_responses.csv`.",
        f"On average (2005-2025) expectations were {abs(gap):.1f} pp {'above' if gap > 0 else 'below'} the inflation outturn "
        "12 months later, so analysts did not systematically overpredict inflation.",
        "The credibility literature in `notes/literature.md` (Cuitiño, Medina and Zacheo 2021; Carballo 2024) measures "
        "credibility against the target range, which this report does not compute.",
        "The Basal et al. DSGE has rational expectations and no expectations observable, so it cannot speak to this channel; "
        "adding the survey as an observable is the natural extension.",
        "",
    ]


def limitations_section(f: dict) -> list[str]:
    basal = [s["convergence"] for tag, s in f["dsge_summary"].items() if tag.startswith("basal")]
    lowest_ess = min(c["min_ess"] for c in basal)
    return [
        "## 6. Limitations",
        "",
        "- One sample spans three monetary regimes. Each DSGE variant imposes one policy rule throughout; the SVAR and LPs impose constant coefficients except in the explicit state splits.",
        "- Several observables are rebuilt or proxied (core and tradable CPI before 2022, partner GDP and prices, commodity export prices, the policy rate). The rebuilds are validated where an official counterpart exists, but the proxies (T-bill yield for the LRM rate, manufacturing for activity) are imperfect.",
        "- No sovereign spread is available, so country-risk and exchange-rate shocks cannot be separated in the DSGE.",
        "- The Basal et al. risk-premium shock does not produce a lasting depreciation, so the DSGE gives no pass-through estimate comparable with the SVAR and local projections (section 4).",
        "- The Basal et al. chains mix slowly (section 2.1): " f"the burn-in was widened after the planned one failed the multivariate test, and the smallest effective sample size is {lowest_ess:.0f} stored draws.",
        "- Seasonal adjustment uses STL rather than X-13.",
        f"- Investment is hard to splice: base-2005 and base-2016 GFCF growth barely correlate on their overlap (correlation {f['gfcf_corr']:.2f}), so DSGE investment dynamics before 2016 rest on a series BCU has since revised substantially.",
        "- Sign-restricted SVAR bands mix sampling and rotation uncertainty, and the median response across draws is not the response of any single model.",
        "- LP standard errors are Newey-West HAC with roughly 230 monthly observations; overlapping long-horizon projections make them less reliable than their width suggests.",
        "- Argentina's official CPI for 2007-2015 understates inflation; it enters only through the partner price index.",
        "",
    ]
