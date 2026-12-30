"""The report's TL;DR bullets. Every comparative word is decided from the numbers in facts()."""

from __future__ import annotations

from .report_passthrough import MONTHS, WEAK_F, lp_weak_iv, svar_pass_through, SVAR_VARIANTS
from .report_sections import basal_pt_bullet, monetary_bullet


def pass_through_bullet(f: dict) -> list[str]:
    svar, cpi = f["svar_ptdf"], f["svar_rp_cpi"]
    lp, ar = f["lp_ptdf"], lp_weak_iv()
    medians24 = [svar_pass_through(tag).at[24, "median"] for tag, _ in SVAR_VARIANTS]
    weak = [m for m in MONTHS if lp[m].first_stage_f < WEAK_F]
    cpi_text = ", ".join(f"{cpi[m][0]:.2f}% at {m} months (68% band {cpi[m][1]:.2f} to {cpi[m][2]:.2f})" for m in MONTHS)
    return [
        "- Exchange-rate pass-through to the CPI is partial and slow.",
        f"  After a risk-premium shock that weakens the peso by 1% on impact, the SVAR has the CPI higher by {cpi_text}.",
        f"  Local projections instrumented with the same shock give pass-through ratios of {lp[6].coef:.2f}, {lp[12].coef:.2f} "
        f"and {lp[24].coef:.2f}"
        + (f" (the instrument is weak at {' and '.join(str(m) for m in weak)} months; the weak-instrument-robust 68% set at "
           f"24 months is [{ar.loc[('pt_rp_iv', 24), 'low']:.2f}, {ar.loc[('pt_rp_iv', 24), 'high']:.2f}])." if weak else "."),
        f"  The SVAR's own ratio ({svar.at[6, 'median']:.2f}, {svar.at[12, 'median']:.2f}, {svar.at[24, 'median']:.2f}) rises "
        f"mostly because the depreciation fades to {svar.at[24, 'fx_median']:.2f} of its impact size by 24 months, and the "
        f"24-month ratio ranges from {min(medians24):.2f} to {max(medians24):.2f} across log-level specifications; "
        "the log-level SVARs are explosive, and in first differences the ratio stays below the local projections (section 4).",
    ]


def expectations_bullet(f: dict) -> str:
    windows = [f"{r['Expectations inside range']} of months under {r['Range']} ({r['Window']})"
               for _, r in f["exp_target"].iterrows()]
    listed = ", ".join(windows[:-1]) + " and " + windows[-1] if len(windows) > 1 else windows[0]
    return (f"- Analysts' expectations respond to the shocks: {f['exp_rp'].coef:+.2f} pp at 6 months after a 1% "
            f"risk-premium depreciation (s.e. {f['exp_rp'].se:.2f}) and {f['exp_mon'].coef:+.2f} pp at 12 months after a "
            f"1 pp call-rate rise (s.e. {f['exp_mon'].se:.2f}).\n"
            f"  They sat inside the BCU target range in {listed}; earlier switch dates could not be sourced (section 5).")


def gm_bullet(f: dict) -> str:
    return (f"- Galí-Monacelli is not used as evidence: its pass-through (about {f['gm_pt'][6]:.2f}) mostly reflects the "
            f"calibrated import share ({f['gm_alpha']:.2f}), and its estimated monetary shock lowers the policy rate "
            f"(section 4).")


def convergence_bullet(conv_ok: bool, failed: list[str], univariate_ok: bool = True) -> str:
    if conv_ok:
        return ("- All DSGE variants pass the Brooks-Gelman diagnostics (2 chains each; section 2.1 describes how the "
                "burn-in was chosen).")
    return (f"- **The multivariate Brooks-Gelman test fails for: {', '.join(failed)}** (section 2.1). "
            + ("Every parameter passes the univariate test, but the chains mix slowly, so treat those variants' bands as "
               "provisional." if univariate_ok else "Results from those variants should not be relied on."))


def tldr_lines(f: dict, conv_ok: bool, failed: list[str]) -> list[str]:
    return (["## TL;DR", ""] + pass_through_bullet(f)
            + [basal_pt_bullet(f), monetary_bullet(f["monetary"]), expectations_bullet(f), gm_bullet(f),
               convergence_bullet(conv_ok, failed, univariate_ok(f["dsge_summary"])), ""])


def univariate_ok(summary: dict) -> bool:
    return all(s["convergence"]["max_psrf"] < s["convergence"]["threshold"] for s in summary.values())
