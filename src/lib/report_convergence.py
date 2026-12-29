"""DSGE MCMC diagnostics table and the prose that describes it, built from dsge_summary.json."""

from __future__ import annotations

import pandas as pd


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
                     "Max stage 2→3 shift, s.d. (parameter)":
                         f"{c['max_stage_shift_sd']:.2f} ({c['max_stage_shift_parameter']})" if last else "n/a",
                     "log MDD (Laplace / MHM)": f"{mh['log_mdd_laplace']:.1f} / {mh['log_mdd_mhm']:.1f}"})
    return pd.DataFrame(rows)


def kept_draws_sentence(summary: dict) -> str:
    """Say which Basal variants fail on the kept draws, and how far their last-stage acceptance fell."""
    basal = {s["label"]: s for tag, s in summary.items() if tag.startswith("basal")}
    failed = {k: s for k, s in basal.items() if not s["convergence"]["passed"]}
    if not failed:
        return "On the kept draws every Basal et al. variant passes both the univariate and the multivariate test."
    acceptance = [a for s in failed.values() for a in (s["mh"]["acceptance_chain1"], s["mh"]["acceptance_chain2"])]
    details = "; ".join(f"{k}: MPSRF {s['convergence']['mpsrf']:.3f}, min ESS {s['convergence']['min_ess']:.0f}"
                        for k, s in failed.items())
    return (f"**On the kept draws the multivariate test fails for {len(failed)} of {len(basal)} Basal et al. variants** "
            f"({details}).\n"
            f"Their last-stage acceptance rates ({min(acceptance):.2f} to {max(acceptance):.2f}) are below the 0.25 the "
            "stage-3 scales were tuned for on the first estimation's posterior, so those chains mix more slowly than planned; "
            "a longer stage 3 with retuned scales is the remedy and has not been run.")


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


def mdd_sentence(summary: dict, aggregates_share: float) -> str:
    """State which policy rule the marginal likelihood favours, with the caveats that apply to the comparison.

    `aggregates_share` is the share of the DSGE sample spent in monetary-aggregates regimes."""
    taylor, mccallum = summary["basal_taylor"], summary["basal_mccallum"]
    laplace = taylor["mh"]["log_mdd_laplace"] - mccallum["mh"]["log_mdd_laplace"]
    mhm = taylor["mh"]["log_mdd_mhm"] - mccallum["mh"]["log_mdd_mhm"]
    favoured = "Taylor" if laplace > 0 and mhm > 0 else "McCallum" if laplace < 0 and mhm < 0 else None
    if favoured is None:
        return (f"The two MDD estimates disagree on the rule (Taylor minus McCallum: {laplace:+.1f} Laplace, {mhm:+.1f} "
                "harmonic mean), so the data do not pick one.")
    lowest_ess = min(taylor["convergence"]["min_ess"], mccallum["convergence"]["min_ess"])
    return (f"The data favour the {favoured} rule: the log MDD differs by {abs(laplace):.1f} (Laplace) and {abs(mhm):.1f} "
            f"(modified harmonic mean), far beyond conventional thresholds, although {aggregates_share:.0%} of the sample "
            "falls in monetary-aggregates regimes.\n"
            f"The harmonic-mean estimate rests on chains with an ESS as low as {lowest_ess:.0f}, and both variants share the "
            "calibrated measurement errors, so we read this as a clear preference rather than a precise Bayes factor.")


def shift_sentence(summary: dict) -> str:
    """Name the variant with the least settled chains, from the diagnostics."""
    basal = {s["label"]: s["convergence"] for tag, s in summary.items() if tag.startswith("basal")}
    worst = max(basal, key=lambda k: basal[k]["max_stage_shift_sd"])
    lowest_ess = min(basal, key=lambda k: basal[k]["min_ess"])
    c = basal[worst]
    return (f"The least settled variant on these measures is {worst} (stage shift {c['max_stage_shift_sd']:.2f} s.d. in "
            f"`{c['max_stage_shift_parameter']}`); the lowest ESS is {basal[lowest_ess]['min_ess']:.0f} ({lowest_ess}). "
            f"At that ESS the Monte Carlo standard error of a posterior mean is about "
            f"{basal[lowest_ess]['min_ess'] ** -0.5:.2f} posterior standard deviations for the slowest-mixing parameter.")
