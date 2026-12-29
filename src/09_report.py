"""Stage 9: render report/report.md from stage outputs. Every number is read from output/ files."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.common import CONFIG, OUTPUT, PROCESSED, ROOT  # noqa: E402
from lib.report_tables import (DSGE, LP, SVAR, dsge_param_table, dsge_pass_through, fmt, load_json,  # noqa: E402
                               lp_row, monetary_table, pass_through_footnote, pass_through_table, variance_table)
from lib.report_facts import monetary_facts, share_facts, shock_path  # noqa: E402
from lib.report_convergence import (  # noqa: E402
    convergence_table, kept_draws_sentence, mdd_sentence, shift_sentence, stage3_sentence)
from lib.report_expectations import expectations_section, forecast_bias, target_comparison  # noqa: E402
from lib.report_facts import svar_irf  # noqa: E402
from lib.report_robustness import counterfactual_facts, me_sensitivity_lines  # noqa: E402
from lib.report_sections import disagreement_section, limitations_section  # noqa: E402
from lib.report_tldr import tldr_lines  # noqa: E402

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
    f["exp_bias"] = forecast_bias(m.exp_analysts_12m, yoy)
    f["exp_target"] = target_comparison(m.exp_analysts_12m, yoy)
    svar = pd.read_csv(SVAR / "baseline" / "pass_through.csv")
    f["svar_ptdf"] = svar[(svar.identification == "sign") & (svar.shock == "risk_premium")].set_index("horizon")
    f["svar_pt"] = f["svar_ptdf"]["median"].to_dict()
    f["lp_ptdf"] = {h: lp_row("cpi", "pt_rp_iv", h) for h in (6, 12, 24)}
    f["lp_pt"] = {h: r.coef for h, r in f["lp_ptdf"].items()}
    f["pt_first_stage"] = {h: r.first_stage_f for h, r in f["lp_ptdf"].items()}
    f["svar_rp_cpi"] = {h: tuple(svar_irf("baseline", "sign", "risk_premium", "cpi", h)[["median", "p16", "p84"]])
                        for h in (6, 12, 24)}
    f["dsge_ptdf"], f["gm_ptdf"] = dsge_pass_through("basal_taylor"), dsge_pass_through("gm")
    f["gm_pt"] = f["gm_ptdf"]["median"].to_dict()
    f["gm_alpha"] = gm_openness()
    signs = gm_sign_check()
    f["gm_signs"] = {"disagree": int((signs.Agrees != "yes").sum()), "total": len(signs)}
    f["basal_params"] = pd.read_csv(DSGE / "basal_taylor" / "posterior_params.csv").set_index("name")
    f["paper_params"] = yaml.safe_load((CONFIG / "basal2016_estimates.yaml").read_text(encoding="utf-8"))["taylor"]
    f["basal_rp_path"] = shock_path("basal_taylor")
    f["premium_cf"] = counterfactual_facts()
    f["monetary"] = monetary_facts()
    f["shares"] = share_facts()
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


def aggregates_share(start: str = "2005-04", end: str = "2026-06") -> float:
    """Share of the DSGE sample months (2005Q2-2026Q2) in regimes steered by monetary aggregates."""
    months = pd.period_range(start, end, freq="M")
    regimes = yaml.safe_load((CONFIG / "regimes.yaml").read_text(encoding="utf-8"))["regimes"]
    in_aggregates = pd.Series(False, index=months)
    for regime in regimes:
        if regime["policy_instrument"] != "aggregates":
            continue
        regime_end = pd.Period(str(regime["end"]), "M") if regime["end"] else months[-1]
        in_aggregates |= (months >= pd.Period(str(regime["start"]), "M")) & (months <= regime_end)
    return float(in_aggregates.mean())


def gm_openness() -> float:
    """Calibrated imported-goods share of the CPI in the Galí-Monacelli model (alphaO)."""
    text = (ROOT / "dynare" / "common" / "gm_calibration.inc").read_text(encoding="utf-8")
    match = re.search(r"alphaO\s*=\s*([0-9.]+)", text)
    if match is None:
        raise ValueError("alphaO not found in dynare/common/gm_calibration.inc")
    return float(match.group(1))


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
        *tldr_lines(f, conv_ok, failed),
        "## 1. Data and regime history",
        "",
        f"Sample: January 2005 to the latest common month ({f['svar_meta']['baseline']['sample'][1][:7]} for the SVAR, 2026Q2 for the DSGE); the rate-instrument era from September 2007 is the robustness sample.",
        f"Headline inflation averaged {f['infl_mean']:.1f}% a year since 2005 and was {f['infl_last']:.1f}% in {f['infl_last_date']:%B %Y}.",
        f"Analysts' 12-month expectations (median) were {f['exp_last']:.1f}% in the latest survey and were {abs(f['exp_bias']['mean']):.1f} pp {'above' if f['exp_bias']['mean'] > 0 else 'below'} the inflation outturn 12 months later on average (Newey-West s.e. {f['exp_bias']['se']:.2f}; section 5).",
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
        "In the first estimation (ψ1 prior mean 0.5; section 4) the plan was to keep only stage 3, and the burn-in was widened to keep stages 2 and 3 after the stage-3 draws failed the multivariate test.",
        "For the re-estimation with the paper's ψ1 prior, the burn-in (keep stages 2 and 3) and the stage-3 proposal scales were fixed before the chains ran, and were not changed after seeing the results.",
        kept_draws_sentence(s),
        stage3_sentence(s),
        "",
        md(convergence_table(s)),
        "",
        "PSRF is the Gelman-Rubin potential scale reduction factor per parameter; MPSRF is the Brooks-Gelman multivariate version. Both should be below 1.1.",
        "ESS is the effective sample size of the least well-mixed parameter, summed over both chains, in units of the stored draws (every 10th).",
        "The stage shift is the largest change in a chain's mean between stages 2 and 3, in posterior standard deviations; it catches drift that both chains share, which PSRF cannot see.",
        shift_sentence(s),
        "The log marginal data density (MDD) compares the Taylor and McCallum variants on identical data (the splice variant uses a different rate series, so its MDD is not comparable).",
        mdd_sentence(s, aggregates_share()),
        "",
        *me_sensitivity_lines(),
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
        "Sign restrictions (impact and next month) follow the textbook Galí-Monacelli model: monetary tightening raises the rate and lowers prices, activity and the exchange rate; a risk-premium shock depreciates the peso and raises prices and the rate; demand raises activity, prices and the rate and appreciates the peso; supply raises activity and lowers prices.",
        f"Our estimated Galí-Monacelli benchmark contradicts {f['gm_signs']['disagree']} of these {f['gm_signs']['total']} signs, so the restrictions rest on theory, not on that estimate:",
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
        f"The table runs {len(f['states'])} equality tests, so a p-value near the smallest here ({f['states'].equality_p.min():.2f}) can arise by chance; a Bonferroni threshold for 5% across all of them would be {0.05 / len(f['states']):.4f}, which {'none meets' if f['states'].equality_p.min() > 0.05 / len(f['states']) else 'only some meet'}.",
        "The one pattern that repeats across horizons is the depreciation/appreciation gap: appreciations are followed by larger price changes than depreciations, and the gap survives dropping the 2008-09 crisis months.",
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
        pass_through_footnote(),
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


def main() -> int:
    REPORT.write_text(build(), encoding="utf-8")
    print(f"wrote {REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
