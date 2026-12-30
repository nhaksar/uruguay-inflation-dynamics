"""Pass-through robustness across SVAR specifications and LP-IV instruments, and the SVAR-versus-LP prose."""

from __future__ import annotations

import pandas as pd

from .report_tables import LP, SVAR, fmt, lp_row

SVAR_VARIANTS = (("baseline", "SVAR sign, baseline (AIC lags)"), ("bic_lags", "SVAR sign, BIC lags"),
                 ("post2007", "SVAR sign, from Sep-2007"), ("tbill_rate", "SVAR sign, T-bill rate (from Dec-2008)"),
                 ("dummies_2008q4", "SVAR sign, 2008Q4 dummies"))
LP_VARIANTS = (("pt_rp_iv", "LP-IV, risk-premium instrument"),
               ("pt_rp_iv_ex2008q4", "LP-IV, risk-premium instrument, 2008Q4 dropped"),
               ("pt_chol_iv", "LP-IV, Cholesky exchange-rate instrument"))
MONTHS = (6, 12, 24)
WEAK_F = 10.0
NEAR_MISS = 0.02  # bands this close are reported as barely apart


def svar_pass_through(tag: str) -> pd.DataFrame:
    pt = pd.read_csv(SVAR / tag / "pass_through.csv")
    return pt[(pt.identification == "sign") & (pt.shock == "risk_premium")].set_index("horizon")


def lp_weak_iv() -> pd.DataFrame:
    return pd.read_csv(LP / "lp_weak_iv.csv").set_index(["spec", "horizon"])


def ar_cell(row: pd.Series) -> str:
    if row["empty"]:
        return "empty"
    bounds = f"[{row['low']:.2f}, {row['high']:.2f}]"
    return bounds if row["bounded"] else bounds + " (unbounded)"


def pass_through_robustness_table() -> pd.DataFrame:
    """SVAR medians [68% band] across specifications; LP-IV with HAC band, AR set and first-stage F."""
    rows = []
    for tag, label in SVAR_VARIANTS:
        sub = svar_pass_through(tag)
        rows.append({"Specification": label,
                     **{f"{m} months": fmt(sub.at[m, "median"], sub.at[m, "p16"], sub.at[m, "p84"]) for m in MONTHS}})
    ar = lp_weak_iv()
    for spec, label in LP_VARIANTS:
        cells = {}
        for m in MONTHS:
            r = lp_row("cpi", spec, m)
            cells[f"{m} months"] = (f"{fmt(r.coef, r.coef - r.se, r.coef + r.se)}; AR {ar_cell(ar.loc[(spec, m)])}; "
                                    f"F {r.first_stage_f:.1f}")
        rows.append({"Specification": label, **cells})
    return pd.DataFrame(rows)


def band_gap(svar: pd.DataFrame, lp: pd.Series, months: int) -> float:
    """Distance between the SVAR 68% band and the LP-IV ±1 s.e. band; negative when they overlap."""
    return max(svar.at[months, "p16"] - (lp.coef + lp.se), (lp.coef - lp.se) - svar.at[months, "p84"])


def overlap_sentence(gaps: dict[int, float]) -> str:
    apart = [m for m in MONTHS if gaps[m] > 0]
    if not apart:
        return "The 68% bands overlap at every horizon."
    closest = min(apart, key=gaps.get)
    sentence = f"The 68% bands do not overlap at {', '.join(str(m) for m in apart)} months"
    if gaps[closest] < NEAR_MISS:
        return sentence + f", although at {closest} months they miss each other by only {gaps[closest]:.3f}."
    return sentence + "."


def weak_iv_sentence(first_stage: dict[int, float]) -> str:
    weak = [m for m in MONTHS if first_stage[m] < WEAK_F]
    values = ", ".join(f"{first_stage[m]:.1f} at {m} months" for m in MONTHS)
    if not weak:
        return f"The LP-IV first stage is strong at every horizon (effective F {values})."
    return (f"The LP-IV first stage weakens with the horizon (effective F {values}; below {WEAK_F:.0f} counts as weak), "
            f"so at {' and '.join(str(m) for m in weak)} months the Anderson-Rubin set is the interval to rely on.")


def stability_lines() -> list[str]:
    """Report the largest root of each log-level SVAR and what the first-difference SVAR gives instead."""
    roots = pd.read_csv(SVAR / "stability.csv").set_index("specification")
    changes = pd.read_csv(SVAR / "differenced_var.csv").set_index(["measure", "horizon"])
    explosive = int((roots.largest_root > 1).sum())
    ratio = changes.loc["ratio"]
    medians = ", ".join(f"{ratio.at[m, 'median']:.2f}" for m in MONTHS)
    return [
        f"**{explosive} of {len(roots)} log-level SVARs are explosive** (largest root {roots.largest_root.min():.3f} to "
        f"{roots.largest_root.max():.3f}; in the baseline {roots.at['baseline', 'explosive_share']:.0%} of bootstrap refits "
        "have a root above 1; `output/svar/stability.csv`), so their long-horizon responses are extrapolations.",
        "The same sign-restricted SVAR in first differences without a trend gives pass-through of "
        f"{medians} at 6, 12 and 24 months "
        f"(68% band at 24 months {ratio.at[24, 'p16']:.2f} to {ratio.at[24, 'p84']:.2f}), a CPI response of "
        f"{changes.at[('cpi', 24), 'median']:.2f}% and a depreciation of {changes.at[('fx', 24), 'median']:.2f}% at 24 months "
        "(`output/svar/differenced_var.csv`). Differencing rules out a return to trend by construction.",
    ]


def shock_ratio_sentence() -> str:
    """Say whether the SVAR ratio still depends on the shock at 24 months, from the baseline ratios of all four shocks."""
    ratios = pd.read_csv(SVAR / "baseline" / "pass_through.csv").pivot_table(
        index="horizon", columns=["identification", "shock"], values="median")
    early, late = ratios.loc[6], ratios.loc[24]
    spread = (f"the CPI-to-exchange-rate ratio runs from {early.min():.2f} to {early.max():.2f} across the four identified "
              f"shocks at 6 months and from {late.min():.2f} to {late.max():.2f} at 24")
    if late.max() - late.min() < 0.5 * (early.max() - early.min()):
        return (f"In the baseline SVAR {spread}: long-horizon responses share the same persistent roots, so the 24-month "
                "ratio says little about any particular shock.")
    return f"In the baseline SVAR {spread}, so the ratio still depends on the shock at 24 months."


def svar_lp_paragraph(f: dict) -> list[str]:
    svar = f["svar_ptdf"]
    lp = {m: lp_row("cpi", "pt_rp_iv", m) for m in MONTHS}
    medians = {tag: svar_pass_through(tag).at[24, "median"] for tag, _ in SVAR_VARIANTS}
    ar24 = lp_weak_iv().loc[("pt_rp_iv", 24)]
    survives = ar24["bounded"] and ar24["high"] < min(medians.values())
    return [
        f"**Pass-through: SVAR versus local projections.** At 24 months the SVAR gives {svar.at[24, 'median']:.2f} and LP-IV "
        f"{lp[24].coef:.2f}.",
        overlap_sentence({m: band_gap(svar, lp[m], m) for m in MONTHS}),
        "Bands that miss each other at 68% imply a difference of only about 1.4 standard errors, the LP-IV bands ignore "
        "that the instrument is itself estimated (a median across rotations of fitted SVAR shocks), and both estimates come "
        "from the same data, so this is not a formal test.",
        (f"The 24-month gap {'does' if survives else 'does not'} survive the robustness runs below: the SVAR median ranges "
         f"from {min(medians.values()):.2f} to {max(medians.values()):.2f} across specifications, and the LP-IV "
         f"Anderson-Rubin set, which stays valid when the instrument is weak, is {ar_cell(ar24)}."),
        "",
        "Pass-through robustness (cumulative CPI change ÷ cumulative depreciation; SVAR: median [68% band]; LP-IV: "
        "estimate [±1 HAC s.e.]; AR = 68% Anderson-Rubin set; F = first-stage effective F):",
        "",
        pass_through_robustness_table().to_markdown(index=False),
        "",
        weak_iv_sentence({m: lp[m].first_stage_f for m in MONTHS}),
        "Two differences between the methods matter.",
        f"The SVAR ratio divides by the model-implied exchange-rate path, which fades to {svar.at[24, 'fx_median']:.2f} of "
        "the impact move by 24 months, so the ratio rises faster than the price response does; the LP-IV ratio scales the "
        "CPI change by the exchange-rate change that the instrument predicts at each horizon.",
        f"The SVAR also extrapolates both paths with {f['svar_meta']['lag_choice']['aic']} lags of monthly dynamics in "
        "levels, whereas each LP horizon is estimated directly; long-horizon responses from a short-lag VAR in levels are "
        "fragile, as the wider BIC-lag and T-bill bands in the table show.",
        *stability_lines(),
        shock_ratio_sentence(),
        "",
    ]
