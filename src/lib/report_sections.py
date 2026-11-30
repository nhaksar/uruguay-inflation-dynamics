"""Narrative sections of report/report.md that follow the comparison tables (numbers come from facts() in src/09_report.py)."""

from __future__ import annotations


def disagreement_section(f: dict) -> list[str]:
    svar24, lp24, dsge24, gm24 = f["svar_pt"][24], f["lp_pt"][24], f["dsge_pt"][24], f["gm_pt"][24]
    return [
        "## 4. Where the methods disagree and why",
        "",
        f"**Pass-through speed.** At 24 months the SVAR gives {svar24:.2f}, local projections {lp24:.2f}, the Basal DSGE {dsge24:.2f} and Galí-Monacelli {gm24:.2f}.",
        "The SVAR extrapolates the CPI response with the VAR's own dynamics, so a slowly rising price level keeps rising at long horizons; local projections estimate each horizon directly and lose precision as the horizon grows, which pulls long-horizon estimates towards the data's noisier co-movement.",
        "The two also condition differently: the LP-IV ratio scales the CPI change by the realised exchange-rate path in the data, whereas the SVAR ratio uses the model-implied path.",
        "Galí-Monacelli has complete and immediate pass-through to import prices by construction, so its CPI response is governed by the import share of the basket rather than by estimated price stickiness; Basal et al. add Calvo pricing of imports and indexation, which slows pass-through.",
        "",
        f"**Monetary transmission.** The call rate was not the policy instrument before September 2007 or between July 2013 and August 2020, when it ranged from {f['call_min']:.1f}% to {f['call_max']:.1f}%.",
        "Shocks identified from the call rate are therefore short-lived and partly noise; the SVAR with the T-bill yield and the DSGE (which also uses the T-bill yield) find more persistent rate responses and larger price effects.",
        "",
        "**Variance shares.** The DSGE attributes a large share of inflation variance to mark-up (cost-push) shocks, which absorb any inflation movement the model's structure cannot explain; the SVAR has no such shock and spreads that variance across demand, supply and foreign shocks.",
        "The two decompositions also measure different objects (quarterly inflation versus the monthly price level).",
        "",
    ]


def expectations_section(f: dict) -> list[str]:
    return [
        "## 5. The role of expectations",
        "",
        f"Analysts' expectations move with the shocks that move inflation: +{f['exp_rp'].coef:.2f} pp at 6 months after a 1% risk-premium depreciation and {f['exp_mon'].coef:.2f} pp at 12 months after a 1 pp call-rate rise (local projections, table data in `output/lp/lp_responses.csv`).",
        f"Expectations sat above realised inflation on average ({f['exp_gap_mean']:.1f} pp), consistent with the imperfect-credibility findings of Cuitiño, Medina and Zacheo (2021) and Carballo (2024) in `notes/literature.md`.",
        "The Basal et al. DSGE has rational expectations and no expectations observable, so it cannot speak to this channel; adding the survey as an observable is the natural extension.",
        "",
    ]


def limitations_section(f: dict) -> list[str]:
    return [
        "## 6. Limitations",
        "",
        "- One sample spans three monetary regimes. Each DSGE variant imposes one policy rule throughout; the SVAR and LPs impose constant coefficients except in the explicit state splits.",
        "- Several observables are rebuilt or proxied (core and tradable CPI before 2022, partner GDP and prices, commodity export prices, the policy rate). The rebuilds are validated where an official counterpart exists, but the proxies (T-bill yield for the LRM rate, manufacturing for activity) are imperfect.",
        "- No sovereign spread is available, so country-risk and exchange-rate shocks cannot be separated in the DSGE.",
        "- Seasonal adjustment uses STL rather than X-13.",
        f"- Investment is hard to splice: base-2005 and base-2016 GFCF growth barely correlate on their overlap (correlation {f['gfcf_corr']:.2f}), so DSGE investment dynamics before 2016 rest on a series BCU has since revised substantially.",
        "- Sign-restricted SVAR bands mix sampling and rotation uncertainty, and the median response across draws is not the response of any single model.",
        "- LP pass-through ratios are IV estimates with HAC standard errors; with roughly 230 monthly observations the long horizons are imprecise.",
        "- Argentina's official CPI for 2007-2015 understates inflation; it enters only through the partner price index.",
        "",
    ]
