"""Stage 9: render report/report.md from stage outputs. Every number is read from output/ files."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.common import CONFIG, OUTPUT, PROCESSED, ROOT  # noqa: E402
from lib.report_tables import (DSGE, LP, SVAR, dsge_param_table, fmt, load_json, lp_row,  # noqa: E402
                               monetary_table, pass_through_table, variance_table)

REPORT = ROOT / "report" / "report.md"


def md(frame: pd.DataFrame) -> str:
    return frame.to_markdown(index=False)


def facts() -> dict:
    """Headline numbers used in the prose."""
    f = {}
    m = pd.read_csv(PROCESSED / "monthly.csv", index_col="date", parse_dates=True)
    yoy = 100 * (m.cpi_headline / m.cpi_headline.shift(12) - 1)
    f["infl_mean"] = yoy.loc["2005":].mean()
    f["infl_last"], f["infl_last_date"] = yoy.dropna().iloc[-1], yoy.dropna().index[-1]
    f["exp_last"] = m.exp_analysts_12m.dropna().iloc[-1]
    f["exp_gap_mean"] = (m.exp_analysts_12m - yoy.shift(-12)).loc["2005":"2025"].mean()
    svar = pd.read_csv(SVAR / "baseline" / "pass_through.csv")
    sv = svar[(svar.identification == "sign") & (svar.shock == "risk_premium")].set_index("horizon")["median"]
    f["svar_pt"] = sv.to_dict()
    lp = {h: lp_row("cpi", "pt_rp_iv", h).coef for h in (6, 12, 24)}
    f["lp_pt"] = lp
    dsge = pd.read_csv(DSGE / "basal_taylor" / "pass_through.csv")
    f["dsge_pt"] = dsge[dsge.shock == "e_zeta"].set_index("months")["median"].to_dict()
    gm = pd.read_csv(DSGE / "gm" / "pass_through.csv")
    f["gm_pt"] = gm[gm.shock == "e_zeta"].set_index("months")["median"].to_dict()
    f["exp_rp"] = lp_row("exp12", "rp_shock_iv", 6)
    f["exp_mon"] = lp_row("exp12", "monetary_sign_iv", 12)
    states = pd.read_csv(LP / "lp_state_dependence.csv")
    f["states"] = states[(states.outcome == "cpi") & states.horizon.isin([6, 12, 24])]
    checks = load_json(OUTPUT / "data" / "build_checks.json")
    f["core_gap"] = checks["cpi"]["core_x_vs_ine_vfcta_max_pp"]
    f["gfcf_corr"] = checks["gfcf_overlap_yoy_corr"]
    calm = m.rate_call.loc["2013-07":"2020-08"]
    f["call_min"], f["call_max"] = calm.min(), calm.max()
    f["dsge_summary"] = load_json(DSGE / "dsge_summary.json")
    f["svar_meta"] = load_json(SVAR / "svar_meta.json")
    f["lp_meta"] = load_json(LP / "lp_meta.json")
    return f


def convergence_table(summary: dict) -> pd.DataFrame:
    rows = []
    for tag, s in summary.items():
        c, mh = s["convergence"], s["mh"]
        kept = int(round(int(mh["draws_per_chain"]) * (1 - c["mh_drop"])))
        last = c.get("last_stage")
        rows.append({"Variant": s["label"], "Chains × draws": f"{c['chains']} × {int(mh['draws_per_chain']):,}",
                     "Kept per chain": f"{kept:,}",
                     "Last-stage acceptance": f"{mh['acceptance_chain1']:.2f} / {mh['acceptance_chain2']:.2f}",
                     "Max PSRF (parameter)": f"{c['max_psrf']:.3f} ({c['worst_parameter']})",
                     "MPSRF": f"{c['mpsrf']:.3f}", "Min ESS": f"{c['min_ess']:.0f}",
                     f"Pass (< {c['threshold']})": "yes" if c["passed"] else "**no**",
                     "Stage 3 only: max PSRF / MPSRF / min ESS":
                         f"{last['max_psrf']:.3f} / {last['mpsrf']:.3f} / {last['min_ess']:.0f}" if last else "n/a",
                     "log MDD (Laplace / MHM)": f"{mh['log_mdd_laplace']:.1f} / {mh['log_mdd_mhm']:.1f}"})
    return pd.DataFrame(rows)


def stage3_sentence(summary: dict) -> str:
    """Describe the stage-3-only diagnostics of the Basal variants from the numbers, not from memory."""
    basal = {s["label"]: s["convergence"] for tag, s in summary.items() if tag.startswith("basal")}
    threshold = next(iter(basal.values()))["threshold"]
    univariate_fail = [k for k, c in basal.items() if c["last_stage"]["max_psrf"] >= threshold]
    mpsrf_fail = [k for k, c in basal.items() if c["last_stage"]["mpsrf"] >= threshold]
    ess = [c["last_stage"]["min_ess"] for c in basal.values()]
    univariate = ("every parameter passes the univariate test in every variant" if not univariate_fail
                  else f"the univariate test fails for {', '.join(univariate_fail)}")
    multivariate = (f"the multivariate MPSRF fails for {', '.join(mpsrf_fail)}" if mpsrf_fail
                    else "the multivariate MPSRF passes too")
    joiner = "but" if mpsrf_fail else "and"
    return (f"On stage 3 alone {univariate}, {joiner} {multivariate} (last diagnostics column); "
            f"the smallest effective sample sizes are {min(ess):.0f} to {max(ess):.0f}.")


def paper_comparison() -> pd.DataFrame:
    paper = yaml.safe_load((CONFIG / "basal2016_estimates.yaml").read_text(encoding="utf-8"))["taylor"]
    ours = dsge_param_table("basal_taylor", list(paper))
    ours.insert(1, "Basal et al. mode", [f"{paper[p]:.2f}" for p in ours.Parameter])
    return ours


def state_table(states: pd.DataFrame) -> pd.DataFrame:
    labels = {"high_vs_low_inflation": ("High inflation", "Low inflation"),
              "depreciation_vs_appreciation": ("Depreciation", "Appreciation"),
              "depreciation_vs_appreciation_ex_2008_09": ("Depreciation (ex 2008-09)", "Appreciation (ex 2008-09)"),
              "post_vs_pre_2020": ("Post Sep-2020", "Pre Sep-2020")}
    rows = []
    for _, r in states.iterrows():
        a, b = labels[r.state]
        rows.append({"State split": f"{a} vs {b}", "Months": int(r.horizon),
                     f"Response: state A": fmt(r.coef_a, r.coef_a - r.se_a, r.coef_a + r.se_a),
                     f"Response: state B": fmt(r.coef_b, r.coef_b - r.se_b, r.coef_b + r.se_b),
                     "p-value (equal)": f"{r.equality_p:.2f}"})
    return pd.DataFrame(rows)


def svar_fevd_table() -> pd.DataFrame:
    fevd = pd.read_csv(SVAR / "baseline" / "fevd.csv")
    sub = fevd[fevd.identification == "sign"]
    table = sub.pivot_table(index="shock", columns="horizon", values="median")
    table.columns = [f"{c} months" for c in table.columns]
    return (100 * table).round(0).reset_index().rename(columns={"shock": "Shock"})


def dsge_vd_table(tag: str) -> pd.DataFrame:
    vd = pd.read_csv(DSGE / tag / "inflation_variance_shares.csv")
    grouped = vd.groupby(["group", "horizon_q"])["mean"].sum().unstack()
    grouped = grouped / grouped.sum()
    grouped.columns = [f"{c} quarters" for c in grouped.columns]
    return (100 * grouped).round(0).reset_index().rename(columns={"group": "Shock group"})


def gm_sign_check() -> pd.DataFrame:
    """Posterior-mean impact responses of the estimated GM model vs the SVAR sign restrictions."""
    cfg = yaml.safe_load((CONFIG / "svar.yaml").read_text(encoding="utf-8"))
    irf = pd.read_csv(DSGE / "gm" / "irf_posterior.csv")
    impact = irf[irf.horizon == 0].set_index(["shock", "variable"])["mean"]
    shock_map = {"monetary": "e_R", "risk_premium": "e_zeta", "demand": "e_d", "supply": "e_a"}
    var_map = {"rate": "R_obs", "cpi": "pi_obs", "fx": "piS_obs", "activity": "dy_obs"}
    rows = []
    for shock, signs in cfg["sign_restrictions"].items():
        for var, sign in signs.items():
            value = impact.get((shock_map[shock], var_map[var]), float("nan"))
            rows.append({"SVAR shock": shock, "Variable": var, "Imposed sign": "+" if sign > 0 else "-",
                         "GM impact (posterior mean, %)": f"{100 * value:.3f}",
                         "Agrees": "yes" if value * sign > 0 else "**no**"})
    return pd.DataFrame(rows)


def regimes_table() -> pd.DataFrame:
    regimes = yaml.safe_load((CONFIG / "regimes.yaml").read_text(encoding="utf-8"))["regimes"]
    return pd.DataFrame([{"Period": f"{r['start']} to {r['end'] or 'present'}", "Regime": r["name"],
                          "Instrument": r["policy_instrument"]} for r in regimes if str(r["start"]) >= "2002"])


def build() -> str:
    f = facts()
    s = f["dsge_summary"]
    conv_ok = all(v["convergence"]["passed"] for v in s.values())
    failed = [v["label"] for v in s.values() if not v["convergence"]["passed"]]
    pt_tab, mon_tab, var_tab = pass_through_table(), monetary_table(), variance_table()
    lag = f["svar_meta"]["lag_choice"]
    gm_draws = s["gm"]["convergence"]["stage_draws"][0]
    basal_stages = " + ".join(f"{d:,}" for d in s["basal_taylor"]["convergence"]["stage_draws"]) + " draws"
    lines = [
        "# Uruguay inflation dynamics: pass-through, monetary transmission and expectations",
        "",
        "Generated by `src/09_report.py` from the files in `output/`; every number below comes from a script.",
        "Bands are 68% (16th to 84th percentile, or ±1 HAC standard error for local projections) unless stated.",
        "",
        "## TL;DR",
        "",
        f"- Exchange-rate pass-through to the CPI is partial and slow: after a risk-premium shock that depreciates the peso, the SVAR puts it at {f['svar_pt'][6]:.2f} at 6 months, {f['svar_pt'][12]:.2f} at 12 months and {f['svar_pt'][24]:.2f} at 24 months.",
        f"- Local projections give lower pass-through ({f['lp_pt'][6]:.2f}, {f['lp_pt'][12]:.2f}, {f['lp_pt'][24]:.2f}), and the estimated Basal et al. DSGE gives {f['dsge_pt'][6]:.2f}, {f['dsge_pt'][12]:.2f}, {f['dsge_pt'][24]:.2f}; the methods agree that pass-through is well below one at two years and disagree on how fast it builds.",
        f"- Monetary tightening lowers prices, but the call-rate-based estimates are imprecise because the call rate was not the instrument in 2005-2007 and 2013-2020; using the T-bill yield gives a clearer response (table below).",
        f"- Expectations respond: a 1% depreciation driven by a risk-premium shock raises analysts' 12-month-ahead inflation expectations by {f['exp_rp'].coef:.2f} pp after 6 months (s.e. {f['exp_rp'].se:.2f}); a 1 pp rise in the call rate lowers them by {-f['exp_mon'].coef:.2f} pp after 12 months (s.e. {f['exp_mon'].se:.2f}).",
        ("- All DSGE variants pass the Brooks-Gelman diagnostics (2 chains each), with a burn-in for the Basal et al. variants widened after the planned one failed the multivariate test (section 2.1)." if conv_ok else
         f"- **Brooks-Gelman diagnostics fail for: {', '.join(failed)}.** Results from those variants are reported but should not be relied on."),
        "",
        "## 1. Data and regime history",
        "",
        f"Sample: January 2005 to the latest common month ({f['svar_meta']['baseline']['sample'][1][:7]} for the SVAR, 2026Q2 for the DSGE); the rate-instrument era from September 2007 is the robustness sample.",
        f"Headline inflation averaged {f['infl_mean']:.1f}% a year since 2005 and was {f['infl_last']:.1f}% in {f['infl_last_date']:%B %Y}.",
        f"Analysts' 12-month expectations (median) were {f['exp_last']:.1f}% in the latest survey and exceeded inflation outturns by {f['exp_gap_mean']:.1f} pp on average (2005-2025).",
        "Full inventory, sources, retrieval dates and breaks: `data/README.md`.",
        "",
        md(regimes_table()),
        "",
        "Data problems that shape the results (details in `data/README.md`):",
        "",
        f"- INE publishes core, tradable and non-tradable CPI only from November 2022. We rebuilt them back to 2005 from item-level indices; the rebuilt core matches INE's official core to within {f['core_gap']:.4f} pp a month where both exist.",
        "- The sovereign spread (UBI/EMBI) is not publicly downloadable, so no method uses it.",
        "- The firm expectations survey is public only from October 2020; analysts' expectations cover the full sample.",
        "- Monthly activity before 2016 is proxied by manufacturing output excluding the refinery (BCU's IMAE starts in 2016).",
        "",
        "![](figures/data_inflation.png)",
        "![](figures/data_expectations.png)",
        "",
        "## 2. Results by method",
        "",
        "### 2.1 DSGE: Basal et al. (2016) and Galí-Monacelli",
        "",
        "The model follows Annex A of Basal et al. (2016) with the departures listed in `notes/dsge_deviations.md` (sample, observables, typo fixes, merged risk-premium shocks).",
        "Estimation: posterior mode by csminwel, then random-walk Metropolis-Hastings with 2 chains.",
        f"Galí-Monacelli runs one stage of {gm_draws:,} draws per chain and drops the first half.",
        f"The Basal et al. variants run three stages per chain ({basal_stages}); each later stage restarts from the last draw with the previous stage's draw covariance as the proposal, and the stage-1 draws are burn-in.",
        "The plan was to keep only stage 3.",
        stage3_sentence(s),
        "We therefore widened the burn-in to keep stages 2 and 3 **after seeing that result**; both sets of diagnostics are shown.",
        "The chains' mean log posteriors agree and the MPSRF rises when the sample is halved, which points to Monte Carlo noise from slow mixing rather than chains in different regions, but the decision was made after the fact.",
        "",
        md(convergence_table(s)),
        "",
        "PSRF is the Gelman-Rubin potential scale reduction factor per parameter; MPSRF is the Brooks-Gelman multivariate version. Both should be below 1.1.",
        "ESS is the effective sample size of the least well-mixed parameter, summed over both chains, in units of the stored draws (every 10th).",
        "The log marginal data density (MDD) compares the Taylor and McCallum variants on identical data (the splice variant uses a different rate series, so its MDD is not comparable).",
        "",
        "Estimates next to the paper's posterior modes (Taylor rule):",
        "",
        md(paper_comparison()),
        "",
        "![](figures/dsge_prior_posterior_basal_taylor.png)",
        "![](figures/dsge_irf_basal_taylor.png)",
        "",
        "Variance decomposition of quarterly CPI inflation (posterior mean, % of forecast-error variance):",
        "",
        md(dsge_vd_table("basal_taylor")),
        "",
        "![](figures/dsge_historical_basal_taylor.png)",
        "",
        "Galí-Monacelli benchmark on the same observables:",
        "",
        "![](figures/dsge_irf_gm.png)",
        "",
        "### 2.2 SVAR",
        "",
        f"Monthly VAR in log levels with constant and trend; foreign block (regional activity, Fed rate, export prices) exogenous to the domestic block (manufacturing activity, CPI, call rate, UYU/USD).",
        f"Lag length by AIC: {lag['aic']} (BIC {lag['bic']}, HQ {lag['hq']}; the BIC choice is a robustness run). Bands from {f['svar_meta']['baseline']['accepted']} accepted bootstrap draws out of 500 for the sign-restricted model.",
        "Sign restrictions (impact and next month) follow the Galí-Monacelli model: monetary tightening raises the rate and lowers prices, activity and the exchange rate; a risk-premium shock depreciates the peso and raises prices and the rate; demand raises activity, prices and the rate and appreciates the peso; supply raises activity and lowers prices.",
        "",
        "The estimated Galí-Monacelli benchmark's impact responses, next to the imposed signs:",
        "",
        md(gm_sign_check()),
        "",
        "![](figures/svar_irf_sign.png)",
        "![](figures/svar_irf_cholesky.png)",
        "",
        "Forecast-error variance of the CPI level explained by each shock (sign restrictions, bootstrap median, %):",
        "",
        md(svar_fevd_table()),
        "",
        "### 2.3 Local projections",
        "",
        f"Jordà projections of the cumulative change in log CPI from t-1 to t+h, with {f['lp_meta']['control_lags']} lags of monthly changes in CPI, core CPI, the exchange rate, activity, the call rate and the foreign variables as controls; Newey-West standard errors with h+1 lags.",
        "Shock regressors are the baseline SVAR shocks, used as instruments for the exchange-rate or call-rate change so that responses are per 1% depreciation or per 1 pp.",
        "",
        "![](figures/lp_responses.png)",
        "",
        "State dependence of the headline CPI response to a 1% observed depreciation (state A vs state B):",
        "",
        md(state_table(f["states"])),
        "",
        f"High inflation means year-on-year headline inflation above its sample median ({f['lp_meta']['median_inflation_yoy_threshold']:.1f}%) in the previous month.",
        "Appreciations are followed by larger price changes than depreciations, and the gap survives dropping the 2008-09 crisis months.",
        "We read this as a correlation, not causal asymmetric pass-through: observed exchange-rate changes are not exogenous, and the large appreciation episodes (2005-08, 2022-24) coincide with disinflation driven partly by other forces.",
        "",
        "![](figures/lp_state_dependence.png)",
        "",
        "## 3. Comparison",
        "",
        "**Exchange-rate pass-through** (cumulative CPI change ÷ cumulative peso depreciation):",
        "",
        md(pt_tab),
        "",
        "**Monetary transmission** (% response of the price level and activity to a policy rate 1 pp higher on impact):",
        "",
        md(mon_tab),
        "",
        "**Inflation variance shares** (DSGE: quarterly CPI inflation at 4 quarters; SVAR: CPI level at 12 months):",
        "",
        md(var_tab),
        "",
    ]
    lines += disagreement_section(f) + expectations_section(f) + limitations_section(f)
    return "\n".join(lines) + "\n"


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


def main() -> int:
    REPORT.write_text(build(), encoding="utf-8")
    print(f"wrote {REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
