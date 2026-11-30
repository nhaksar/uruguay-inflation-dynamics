"""Stage 6: DSGE posterior analysis from the CSVs written by dynare/export_results.m.

For each estimated variant: Brooks-Gelman convergence diagnostics (fails loudly in the summary, never
silently), parameter table, pass-through ratios from draw-level IRFs, monetary transmission,
inflation variance decomposition, historical decomposition. Figures for the baseline and GM.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.common import OUTPUT  # noqa: E402
from lib.dsge_post import (PSRF_THRESHOLD, SHOCK_GROUPS, SHOCK_LABELS, drop_burn_in, group_of,  # noqa: E402
                           interval_psrf, min_ess, mpsrf, prior_pdf, psrf, stage_shift)
from lib.plotting import BAND_FILL, SERIES, TEXT_2, apply_style, plt, save  # noqa: E402

DSGE = OUTPUT / "dsge"
VARIANTS = {"basal_taylor": "Basal et al., Taylor rule (baseline)", "basal_mccallum": "Basal et al., McCallum rule",
            "basal_taylor_splice": "Basal et al., Taylor rule, spliced policy rate", "gm": "Galí-Monacelli"}
PT_QUARTERS = {3: 1, 6: 2, 12: 4, 24: 8}
IRF_SHOCKS = {"e_R": "Monetary policy", "e_zeta": "Risk premium", "e_ys": "Foreign demand",
              "e_pCos": "Commodity prices", "e_muF": "Cost-push (imports)"}
IRF_VARS = {"pi_obs": "CPI inflation", "piH_obs": "Home-goods inflation", "piF_obs": "Imported-goods inflation",
            "dy_obs": "GDP growth", "R_obs": "Policy rate", "piS_obs": "Depreciation"}
SAMPLE_START = pd.Period("2005Q2", "Q")


def convergence(tag: str) -> dict:
    columns = pd.read_csv(DSGE / tag / "draws_columns.csv").iloc[:, 0].tolist()
    columns = ["logpost"] + columns
    # Same burn-in as Dynare's posterior analysis (mh_drop): 0.5 for one-stage runs, the stage-1 draws for Basal.
    mh = pd.read_csv(DSGE / tag / "mh_info.csv", dtype={"stage_draws": str}).iloc[0]
    mh_drop = float(mh["mh_drop"])
    stage_draws = [int(d) for d in mh["stage_draws"].split(";")]
    full = []
    for path in sorted((DSGE / tag).glob("draws_chain*.csv")):
        full.append(pd.read_csv(path, header=None, names=columns).iloc[:, 1:].to_numpy())
    chains = [drop_burn_in(c, mh_drop) for c in full]
    params = columns[1:]
    per_param = pd.Series(psrf(chains), index=params, name="psrf")
    path_table = interval_psrf(chains)
    path_table.to_csv(DSGE / tag / "convergence_path.csv", index=False)
    per_param.to_csv(DSGE / tag / "convergence_psrf.csv")
    result = {"chains": len(chains), "kept_draws_per_chain_thinned": int(min(len(c) for c in chains)),
              "stage_draws": stage_draws, "mh_drop": mh_drop,
              "max_psrf": float(per_param.max()), "worst_parameter": per_param.idxmax(),
              "mpsrf": mpsrf(chains), "min_ess": float(min_ess(chains)), "threshold": PSRF_THRESHOLD,
              "n_params_above_threshold": int((per_param > PSRF_THRESHOLD).sum())}
    result["passed"] = bool(result["max_psrf"] < PSRF_THRESHOLD and result["mpsrf"] < PSRF_THRESHOLD and len(chains) >= 2)
    if len(stage_draws) > 1:
        # Diagnostics on the last stage alone, the burn-in planned before the results were seen.
        last_only = [drop_burn_in(c, 1 - stage_draws[-1] / sum(stage_draws)) for c in full]
        result["last_stage"] = {"max_psrf": float(psrf(last_only).max()), "mpsrf": mpsrf(last_only),
                                "min_ess": float(min_ess(last_only))}
        # Drift that both chains share is invisible to PSRF, so compare each chain's last two stages.
        shifts = pd.Series(stage_shift(full, stage_draws), index=params)
        result["max_stage_shift_sd"], result["max_stage_shift_parameter"] = float(shifts.max()), shifts.idxmax()
    return result, chains, params


def pass_through(tag: str) -> pd.DataFrame:
    draws = pd.read_csv(DSGE / tag / "irf_draws_cumulative.csv")
    rows = []
    for shock in ("e_zeta", "e_R", "e_pFs", "e_pis", "e_ys"):
        sub = draws[draws.shock == shock]
        if sub.empty or sub.cum_piS.abs().max() == 0:
            continue
        for months, q in PT_QUARTERS.items():
            at = sub[sub.horizon == q - 1]  # horizon index 0 = impact quarter; q quarters cumulated
            ratio = at.cum_pi / at.cum_piS
            # A ratio is pass-through only while the peso is still weaker than before the shock.
            rows.append(dict(shock=shock, months=months, median=ratio.median(), p05=ratio.quantile(0.05),
                             p16=ratio.quantile(0.16), p84=ratio.quantile(0.84), p95=ratio.quantile(0.95),
                             fx_median=at.cum_piS.median(), cpi_median=at.cum_pi.median(),
                             depreciated_share=float((at.cum_piS > 0).mean())))
    return pd.DataFrame(rows)


def monetary_transmission(tag: str) -> pd.DataFrame:
    """CPI and output level responses to a monetary shock.

    Scaled to a policy rate +1 pp (annualised) higher on impact when the rate rises on impact in at least
    95% of draws; otherwise (e.g. when the rule's response to output outweighs the innovation) reported per
    one-standard-deviation shock and flagged, because the +1 pp normalisation would flip signs."""
    draws = pd.read_csv(DSGE / tag / "irf_draws_cumulative.csv")
    sub = draws[draws.shock == "e_R"].copy()
    impact = sub[sub.horizon == 0].set_index("draw").R * 400
    per_pp = (impact > 0).mean() >= 0.95
    sub["scale"] = sub.draw.map(1 / impact) if per_pp else 1.0
    normalisation = "rate +1 pp on impact" if per_pp else "one-s.d. shock (rate falls on impact)"
    rows = []
    for months, q in PT_QUARTERS.items():
        at = sub[sub.horizon == q - 1]
        for name, column in (("cpi_level_pct", "cum_pi"), ("gdp_level_pct", "dy_cum")):
            values = 100 * at[column] * at.scale
            rows.append(dict(response=name, months=months, normalisation=normalisation,
                             impact_rate_pp_median=float(impact.median()), median=values.median(), p05=values.quantile(0.05),
                             p16=values.quantile(0.16), p84=values.quantile(0.84), p95=values.quantile(0.95)))
    return pd.DataFrame(rows)


def variance_shares(tag: str) -> pd.DataFrame:
    cvd = pd.read_csv(DSGE / tag / "cvd_posterior.csv")
    cvd = cvd[cvd.variable == "pi_obs"].copy()
    cvd["group"] = cvd.shock.map(group_of)
    cvd["label"] = cvd.shock.map(lambda s: SHOCK_LABELS.get(s, s))
    return cvd


def historical(tag: str) -> pd.DataFrame:
    hd = pd.read_csv(DSGE / tag / "historical_decomposition.csv")
    hd = hd[hd.variable == "pi_obs"].copy()
    hd["quarter"] = hd.t.map(lambda t: SAMPLE_START + int(t) - 1)
    hd["group"] = hd.component.map(lambda c: c if c in ("initial_values", "smoothed") else group_of(c))
    return hd


def plot_prior_posterior(tag: str, chains: list[np.ndarray], params: list[str]) -> str:
    table = pd.read_csv(DSGE / tag / "posterior_params.csv").set_index("name")
    draws = np.vstack(chains)
    n = len(params)
    cols = 6
    rows = int(np.ceil(n / cols))
    apply_style()
    fig, axes = plt.subplots(rows, cols, figsize=(13, 1.9 * rows))
    for ax, (j, name) in zip(axes.ravel(), enumerate(params)):
        x = draws[:, j]
        lo, hi = np.quantile(x, [0.001, 0.999])
        pad = 0.5 * (hi - lo) + 1e-6
        grid = np.linspace(lo - pad, hi + pad, 300)
        ax.hist(x, bins=50, density=True, color=SERIES[0], alpha=0.35, lw=0)
        ax.plot(grid, prior_pdf(table.loc[name], grid), color=TEXT_2, lw=1.2, ls="--")
        ax.axvline(table.loc[name, "mode"], color=SERIES[1], lw=1.2)
        ax.set_title(name, loc="left", fontsize=8)
        ax.tick_params(labelsize=6)
        ax.set_yticks([])
    for ax in axes.ravel()[n:]:
        ax.axis("off")
    fig.suptitle(f"{VARIANTS[tag]}: prior (dashed), posterior draws (histogram), posterior mode (orange)", x=0.01, ha="left", fontsize=10)
    return save(fig, f"dsge_prior_posterior_{tag}.png")


def plot_irfs(tag: str) -> str:
    irf = pd.read_csv(DSGE / tag / "irf_posterior.csv")
    shocks = [s for s in IRF_SHOCKS if s in set(irf.shock)]
    variables = [v for v in IRF_VARS if v in set(irf.variable)]
    apply_style()
    fig, axes = plt.subplots(len(shocks), len(variables), figsize=(2.1 * len(variables), 1.9 * len(shocks)), sharex=True)
    axes = np.atleast_2d(axes)
    for i, shock in enumerate(shocks):
        for j, var in enumerate(variables):
            ax = axes[i, j]
            sub = irf[(irf.shock == shock) & (irf.variable == var)]
            if not sub.empty:
                ax.fill_between(sub.horizon, 100 * sub.hpd_low, 100 * sub.hpd_high, color=SERIES[0], alpha=0.2, lw=0)
                ax.plot(sub.horizon, 100 * sub["mean"], color=SERIES[0])
            ax.axhline(0, color=TEXT_2, lw=0.8)
            ax.tick_params(labelsize=7)
            if i == 0:
                ax.set_title(IRF_VARS[var], loc="left", fontsize=8)
            if j == 0:
                ax.set_ylabel(IRF_SHOCKS[shock], fontsize=8)
    fig.suptitle(f"{VARIANTS[tag]}: posterior mean IRFs to one-s.d. shocks, 90% HPD (percent, quarterly rates; horizon in quarters)",
                 x=0.01, ha="left", fontsize=10)
    return save(fig, f"dsge_irf_{tag}.png")


def plot_historical(tag: str, hd: pd.DataFrame) -> str:
    annual = hd.assign(year=hd.quarter.map(lambda q: q.year)).groupby(["year", "group"]).value.mean().unstack()
    groups = [g for g in SHOCK_GROUPS if g in annual.columns] + (["initial_values"] if "initial_values" in annual else [])
    apply_style()
    fig, ax = plt.subplots(figsize=(10, 4))
    bottom_pos = np.zeros(len(annual)); bottom_neg = np.zeros(len(annual))
    colors = SERIES + [BAND_FILL]
    for k, group in enumerate(groups):
        values = 400 * annual[group].to_numpy()  # annualised percentage points of quarterly inflation deviation
        base = np.where(values >= 0, bottom_pos, bottom_neg)
        ax.bar(annual.index, values, bottom=base, color=colors[k % len(colors)], label=group, width=0.8,
               edgecolor="white", linewidth=0.6)
        bottom_pos += np.where(values >= 0, values, 0); bottom_neg += np.where(values < 0, values, 0)
    ax.plot(annual.index, 400 * annual["smoothed"], color="#191919", marker="o", ms=3, lw=1.2, label="CPI inflation (deviation from mean)")
    ax.axhline(0, color=TEXT_2, lw=0.8)
    ax.set_ylabel("pp, annualised")
    ax.legend(ncol=4, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.08))
    ax.set_title(f"{VARIANTS[tag]}: historical decomposition of CPI inflation (annual averages, posterior mean)", loc="left")
    return save(fig, f"dsge_historical_{tag}.png")


def main() -> int:
    summary = {}
    for tag in VARIANTS:
        if not (DSGE / tag / "posterior_params.csv").exists():
            raise FileNotFoundError(f"{tag}: posterior export missing; run `make dsge` first")
        conv, chains, params = convergence(tag)
        pt, mt, vd, hd = pass_through(tag), monetary_transmission(tag), variance_shares(tag), historical(tag)
        pt.to_csv(DSGE / tag / "pass_through.csv", index=False)
        mt.to_csv(DSGE / tag / "monetary_transmission.csv", index=False)
        vd.to_csv(DSGE / tag / "inflation_variance_shares.csv", index=False)
        hd.to_csv(DSGE / tag / "historical_decomposition_pi.csv", index=False)
        mh = pd.read_csv(DSGE / tag / "mh_info.csv").iloc[0].to_dict()
        summary[tag] = {"label": VARIANTS[tag], "convergence": conv, "mh": mh}
        if tag in ("basal_taylor", "gm", "basal_mccallum"):
            plot_prior_posterior(tag, chains, params)
            plot_irfs(tag)
            plot_historical(tag, hd)
        print(f"{tag}: convergence {'PASSED' if conv['passed'] else 'FAILED'} (max PSRF {conv['max_psrf']:.3f} "
              f"[{conv['worst_parameter']}], MPSRF {conv['mpsrf']:.3f}); acceptance {mh['acceptance_chain1']:.2f}/{mh['acceptance_chain2']:.2f}")
    (DSGE / "dsge_summary.json").write_text(json.dumps(summary, indent=2, default=float), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
