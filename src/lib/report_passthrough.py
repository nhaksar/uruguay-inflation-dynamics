"""Pass-through robustness across SVAR specifications and LP-IV instruments, and the SVAR-versus-LP prose."""

from __future__ import annotations

import pandas as pd

from .report_tables import LP, SVAR, fmt, load_json, lp_row

SVAR_VARIANTS = (("baseline", "SVAR sign, baseline (AIC lags)"), ("bic_lags", "SVAR sign, BIC lags"),
                 ("post2007", "SVAR sign, from Sep-2007"), ("tbill_rate", "SVAR sign, T-bill rate (from Dec-2008)"),
                 ("dummies_2008q4", "SVAR sign, 2008Q4 dummies"))
LOG_LEVELS = "log_levels"  # explosive, so shown for comparison only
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
    for tag, label in (*SVAR_VARIANTS, (LOG_LEVELS, "SVAR sign, log levels with a trend (explosive)")):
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
    """Report the largest root of each SVAR and what the log-level SVAR gives instead."""
    meta = load_json(SVAR / "svar_meta.json")
    roots = [meta[tag]["largest_root"] for tag, _ in SVAR_VARIANTS]
    level, ratio = meta[LOG_LEVELS], svar_pass_through(LOG_LEVELS)
    medians = ", ".join(f"{ratio.at[m, 'median']:.2f}" for m in MONTHS)
    explosive = sum(root > 1 for root in roots)
    return [
        f"**Levels versus changes.** {explosive or 'None'} of the {len(roots)} SVARs in monthly changes "
        f"{'are' if explosive > 1 else 'is'} explosive (largest root {min(roots):.3f} to {max(roots):.3f}; "
        "`output/svar/svar_meta.json`).",
        f"The same sign-restricted SVAR in log levels with a trend has a largest root of {level['largest_root']:.3f}, and "
        f"{level['explosive_share']:.0%} of its bootstrap refits have a root above 1.",
        f"It gives pass-through of {medians} at 6, 12 and 24 months, mostly because its depreciation is only "
        f"{ratio.at[24, 'fx_median']:.2f}% at 24 months; its long-horizon responses are extrapolations, so we do not rely on it.",
        "Estimating in changes rules out a return to trend by construction and includes no long-run relation between "
        "prices and the exchange rate.",
    ]


def shock_ratio_sentence() -> str:
    """Say whether the log-level SVAR's ratio still depends on the shock at 24 months, from the ratios of all four shocks."""
    ratios = pd.read_csv(SVAR / LOG_LEVELS / "pass_through.csv").pivot_table(
        index="horizon", columns=["identification", "shock"], values="median")
    early, late = ratios.loc[6], ratios.loc[24]
    spread = (f"the CPI-to-exchange-rate ratio runs from {early.min():.2f} to {early.max():.2f} across the four identified "
              f"shocks at 6 months and from {late.min():.2f} to {late.max():.2f} at 24")
    if late.max() - late.min() < 0.5 * (early.max() - early.min()):
        return (f"In the log-level SVAR {spread}: long-horizon responses share the same largest root, so its 24-month "
                "ratio says little about any particular shock.")
    return f"In the log-level SVAR {spread}, so the ratio still depends on the shock at 24 months."


def svar_lp_paragraph(f: dict) -> list[str]:
    svar = f["svar_ptdf"]
    lp = {m: lp_row("cpi", "pt_rp_iv", m) for m in MONTHS}
    lp_fx = lp_row("fx", "rp_shock_iv", 24)
    medians = [svar_pass_through(tag).at[24, "median"] for tag, _ in SVAR_VARIANTS]
    return [
        f"**Pass-through: SVAR versus local projections.** At 24 months the SVAR gives {svar.at[24, 'median']:.2f} and LP-IV "
        f"{lp[24].coef:.2f}.",
        overlap_sentence({m: band_gap(svar, lp[m], m) for m in MONTHS}),
        f"After a shock that depreciates the peso by 1% on impact, the depreciation at 24 months is "
        f"{svar.at[24, 'fx_median']:.2f}% in the SVAR and {lp_fx.coef:.2f}% in the local projections.",
        "The comparison is not a formal test: both use the same data, and the LP-IV bands ignore that the instrument is "
        "itself estimated (a median across rotations of fitted SVAR shocks).",
        f"Across the SVARs in monthly changes the 24-month median ranges from {min(medians):.2f} to {max(medians):.2f}, and "
        f"the LP-IV Anderson-Rubin set, which stays valid when the instrument is weak, is "
        f"{ar_cell(lp_weak_iv().loc[('pt_rp_iv', 24)])}.",
        "",
        "Pass-through robustness (cumulative CPI change ÷ cumulative depreciation; SVAR: median [68% band]; LP-IV: "
        "estimate [±1 HAC s.e.]; AR = 68% Anderson-Rubin set; F = first-stage effective F):",
        "",
        pass_through_robustness_table().to_markdown(index=False),
        "",
        weak_iv_sentence({m: lp[m].first_stage_f for m in MONTHS}),
        "",
        *stability_lines(),
        shock_ratio_sentence(),
        "",
    ]
