"""Stage 10: tables, vector figures and in-text numbers for the LaTeX paper (report/paper/paper.tex).

Everything is read from output/, config/ and data/processed/. The paper prints in-text numbers with
\\V{key}; keys are defined in generated/values.tex, and an undefined key stops the LaTeX build.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.common import CONFIG, PROCESSED, ROOT  # noqa: E402
from lib.derived import load_regimes  # noqa: E402
from lib.dsge_post import SHOCK_GROUPS  # noqa: E402
from lib.plotting import plt  # noqa: E402
from lib.report_expectations import forecast_bias, target_comparison, target_ranges  # noqa: E402
from lib.report_facts import svar_irf  # noqa: E402
from lib.report_passthrough import (  # noqa: E402
    LOG_LEVELS, LP_VARIANTS, SVAR_VARIANTS, band_gap, lp_weak_iv, svar_pass_through)  # noqa: E402
from lib.report_robustness import ESTIMATED, QUARTER_OF, premium_counterfactuals  # noqa: E402
from lib.report_tables import DSGE, LP, SVAR, dsge_pass_through, load_json, lp_row  # noqa: E402

PAPER = ROOT / "report" / "paper"
GENERATED = PAPER / "generated"
MONTHS = (6, 12, 24)
BLUE, ORANGE, INK, MUTED, GRID, SHADE = "#1f5fa8", "#d1602a", "#1a1a1a", "#595959", "#e3e3e3", "#efefef"
TEXT_WIDTH = 6.5
# Last months of the data vintage behind the estimates; a newer panel must not shift the descriptive numbers.
CPI_VINTAGE_END, SURVEY_VINTAGE_END = "2026-10", "2026-11"


# ---------------- formatting ----------------
def number(value: float, digits: int = 2, signed: bool = False) -> str:
    text = f"{abs(value):.{digits}f}"
    if float(text) == 0:
        return text
    return ("$-$" if value < 0 else "$+$" if signed else "") + text


def band(low: float, high: float, digits: int = 2) -> str:
    return f"[{number(low, digits)}, {number(high, digits)}]"


def write_table(name: str, column_spec: str, header: list[str], rows: list[str]) -> None:
    lines = [rf"\begin{{tabular}}{{{column_spec}}}", r"\toprule", *header, r"\midrule", *rows, r"\bottomrule", r"\end{tabular}"]
    (GENERATED / f"{name}.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")


def row(*cells: str) -> str:
    return " & ".join(cells) + r" \\"


def estimate_rows(label: str, cells: list[tuple[str, str]]) -> list[str]:
    """Point estimates on one line, their bands on the next."""
    return [row(label, *(c[0] for c in cells)), row("", *(rf"{{\footnotesize {c[1]}}}" if c[1] else "" for c in cells)) + r"[2pt]"]


def quantile_cell(r: pd.Series) -> tuple[str, str]:
    return number(r["median"]), band(r["p16"], r["p84"])


def lp_cell(r: pd.Series) -> tuple[str, str]:
    return number(r.coef), band(r.coef - r.se, r.coef + r.se)


# ---------------- tables ----------------
def dsge_ratio_cell(r: pd.Series) -> tuple[str, str]:
    if r["depreciated_share"] < 0.5:
        return "n.m.", ""
    return quantile_cell(r)


def table_pass_through() -> None:
    svar = pd.read_csv(SVAR / "baseline" / "pass_through.csv")

    def svar_cells(identification: str, shock: str) -> list[tuple[str, str]]:
        sub = svar[(svar.identification == identification) & (svar.shock == shock)].set_index("horizon")
        return [quantile_cell(sub.loc[m]) for m in MONTHS]

    rows = [r"\multicolumn{4}{l}{\emph{Structural VAR}} \\"]
    rows += estimate_rows(r"\quad Sign restrictions, risk-premium shock", svar_cells("sign", "risk_premium"))
    rows += estimate_rows(r"\quad Recursive, exchange-rate shock", svar_cells("cholesky", "exchange_rate"))
    rows += [r"\multicolumn{4}{l}{\emph{Local projections}} \\"]
    rows += estimate_rows(r"\quad LP-IV, SVAR risk-premium shock", [lp_cell(lp_row("cpi", "pt_rp_iv", m)) for m in MONTHS])
    rows += estimate_rows(r"\quad Observed exchange-rate change", [lp_cell(lp_row("cpi", "pt_fx_obs_iv", m)) for m in MONTHS])
    rows += [r"\multicolumn{4}{l}{\emph{DSGE}} \\"]
    for tag, label in (("basal_taylor", "Basal et al., Taylor rule"), ("basal_mccallum", "Basal et al., McCallum rule"),
                       ("gm", r"Gal\'i--Monacelli (calibrated import share)")):
        path = dsge_pass_through(tag)
        rows += estimate_rows(rf"\quad {label}", [dsge_ratio_cell(path.loc[m]) for m in MONTHS])
    write_table("tab_pass_through", "lccc", [row("", "6 months", "12 months", "24 months")], rows)


def table_decomposition() -> None:
    """Numerator and denominator of the pass-through ratio, both per 1% depreciation on impact."""
    rows = []
    for variable, label in (("cpi", "CPI response (\\%)"), ("fx", "Exchange-rate response (\\%)")):
        rows.append(rf"\multicolumn{{4}}{{l}}{{\emph{{{label}}}}} \\")
        rows += estimate_rows(r"\quad SVAR", [quantile_cell(svar_irf("baseline", "sign", "risk_premium", variable, m)) for m in MONTHS])
        rows += estimate_rows(r"\quad LP-IV", [lp_cell(lp_row(variable, "rp_shock_iv", m)) for m in MONTHS])
    rows.append(r"\multicolumn{4}{l}{\emph{Ratio (pass-through)}} \\")
    rows += estimate_rows(r"\quad SVAR", [quantile_cell(svar_pass_through("baseline").loc[m]) for m in MONTHS])
    rows += estimate_rows(r"\quad LP-IV", [lp_cell(lp_row("cpi", "pt_rp_iv", m)) for m in MONTHS])
    write_table("tab_decomposition", "lccc", [row("", "6 months", "12 months", "24 months")], rows)


def table_robustness() -> None:
    names = {"baseline": "Baseline (monthly changes, 3 lags)", "bic_lags": "BIC, 1 lag", "post2007": "From September 2007",
             "tbill_rate": "T-bill rate, from December 2008", "dummies_2008q4": "2008Q4 impulse dummies"}
    lp_names = {"pt_rp_iv": "Risk-premium instrument", "pt_rp_iv_ex2008q4": "Risk-premium instrument, 2008Q4 dropped",
                "pt_chol_iv": "Recursive exchange-rate instrument"}
    rows = [r"\multicolumn{4}{l}{\emph{SVAR, sign restrictions: median and 68\% band}} \\"]
    for tag, _ in SVAR_VARIANTS:
        path = svar_pass_through(tag)
        rows += estimate_rows(rf"\quad {names[tag]}", [quantile_cell(path.loc[m]) for m in MONTHS])
    levels = svar_pass_through(LOG_LEVELS)
    rows += estimate_rows(r"\quad Log levels with a trend, 3 lags (explosive)", [quantile_cell(levels.loc[m]) for m in MONTHS])
    rows.append(r"\multicolumn{4}{l}{\emph{LP-IV: estimate, 68\% Anderson--Rubin set, and first-stage $F$}} \\")
    weak = lp_weak_iv()
    for spec, _ in LP_VARIANTS:
        cells = []
        for m in MONTHS:
            estimate, robust = lp_row("cpi", spec, m), weak.loc[(spec, m)]
            if not robust["bounded"] or robust["empty"]:
                raise ValueError(f"{spec} at {m} months: Anderson-Rubin set is unbounded or empty; the table cannot show it")
            cells.append((number(estimate.coef), f"{band(robust['low'], robust['high'])}, $F={estimate.first_stage_f:.1f}$"))
        rows += estimate_rows(rf"\quad {lp_names[spec]}", cells)
    write_table("tab_robustness", "lccc", [row("", "6 months", "12 months", "24 months")], rows)


def monetary_estimates() -> list[dict]:
    """CPI responses at 12 and 24 months to a rate 1 pp higher on impact, with 68% bands."""
    out = []
    mt = pd.read_csv(DSGE / "basal_taylor" / "monetary_transmission.csv")
    if mt.normalisation.iloc[0] != "rate +1 pp on impact":
        raise ValueError("the Basal Taylor monetary responses are no longer normalised to +1 pp")

    def dsge(months: int) -> tuple[float, float, float]:
        r = mt[(mt.response == "cpi_level_pct") & (mt.months == months)].iloc[0]
        return r["median"], r.p16, r.p84

    def svar(tag: str, identification: str, shock: str):
        return lambda m: tuple(svar_irf(tag, identification, shock, "cpi", m)[["median", "p16", "p84"]])

    def projection(spec: str):
        def at(months: int) -> tuple[float, float, float]:
            r = lp_row("cpi", spec, months)
            return r.coef, r.coef - r.se, r.coef + r.se
        return at

    for key, group, label, at in (
            ("dsge", "restricted", "DSGE, Basal et al. (Taylor)", dsge),
            ("svar_tbill", "restricted", "SVAR sign, T-bill rate", svar("tbill_rate", "sign", "monetary")),
            ("svar_dummies", "restricted", "SVAR sign, 2008Q4 dummies", svar("dummies_2008q4", "sign", "monetary")),
            ("svar", "restricted", "SVAR sign, call rate", svar("baseline", "sign", "monetary")),
            ("lp_drop", "restricted", "LP-IV sign shock, 2008Q4 dropped", projection("monetary_sign_iv_ex2008q4")),
            ("lp", "restricted", "LP-IV sign shock", projection("monetary_sign_iv")),
            ("chol", "free", "SVAR recursive, call rate", svar("baseline", "chol", "chol_rate")),
            ("lp_chol", "free", "LP-IV recursive shock", projection("monetary_chol_iv"))):
        out.append({"key": key, "group": group, "label": label, 12: at(12), 24: at(24)})
    return out


def table_variance() -> None:
    def dsge_shares(tag: str) -> list[str]:
        vd = pd.read_csv(DSGE / tag / "inflation_variance_shares.csv")
        at = vd[vd.horizon_q == 4].set_index("shock")["mean"]
        groups = (["e_zeta"], ["e_R", "e_nu"], SHOCK_GROUPS["International"], SHOCK_GROUPS["Mark-ups (cost-push)"])
        shares = [100 * sum(at.get(s, 0) for s in g) / at.sum() for g in groups]
        return [f"{s:.0f}" for s in shares] + [f"{100 - sum(shares):.0f}"]

    fevd = pd.read_csv(SVAR / "baseline" / "fevd.csv")

    def svar_shares(identification: str, fx: str, monetary: str, rest: list[str]) -> list[str]:
        sub = fevd[(fevd.identification == identification) & (fevd.horizon == 12)].set_index("shock")["median"]
        foreign = sub[[s for s in sub.index if s.startswith("foreign_")]].sum()
        return [f"{100 * v:.0f}" for v in (sub[fx], sub[monetary], foreign)] + ["n.a.", f"{100 * sub[rest].sum():.0f}"]

    rows = [row("DSGE, Basal et al. (Taylor)", *dsge_shares("basal_taylor")),
            row(r"DSGE, Gal\'i--Monacelli", *dsge_shares("gm")),
            row("SVAR, sign restrictions", *svar_shares("sign", "risk_premium", "monetary", ["demand", "supply"])),
            row("SVAR, recursive", *svar_shares("cholesky", "chol_fx", "chol_rate", ["chol_activity", "chol_cpi"]))]
    write_table("tab_variance", "lccccc",
                [row("", "Risk premium/FX", "Monetary", "Foreign", "Mark-ups", "Other domestic")], rows)


def table_states() -> None:
    states = pd.read_csv(LP / "lp_state_dependence.csv")
    states = states[states.outcome == "cpi"].set_index(["state", "horizon"])
    rows = []
    for state, title, first, second in (
            ("high_vs_low_inflation", "Lagged inflation", "above median", "below median"),
            ("post_vs_pre_2020", "Policy regime", "from Sep.\\ 2020", "before Sep.\\ 2020"),
            ("depreciation_vs_appreciation", "Direction of change", "depreciation", "appreciation"),
            ("depreciation_vs_appreciation_ex_2008_09", "Direction, excl.\\ Jul.\\ 2008--Dec.\\ 2009", "depreciation", "appreciation")):
        rows.append(rf"\multicolumn{{4}}{{l}}{{\emph{{{title}}}}} \\")
        for label, c, s in ((first, "coef_a", "se_a"), (second, "coef_b", "se_b")):
            cells = []
            for m in MONTHS:
                r = states.loc[(state, m)]
                cells.append(f"{number(r[c])} ({r[s]:.2f})")
            rows.append(row(rf"\quad {label}", *cells))
        rows.append(row(r"\quad $p$-value, equality", *(f"{states.loc[(state, m)].equality_p:.2f}" for m in MONTHS)) + "[3pt]")
    write_table("tab_states", "lccc", [row("", "6 months", "12 months", "24 months")], rows)


def table_target(target: pd.DataFrame) -> None:
    rows = [row(r["Window"].replace(" to ", " to "), r["Range"].replace("-", "--").replace("%", r"\%"), str(r["Months"]),
                r["Expectations inside range"].replace("%", r"\%"), number(r["Expectations minus midpoint, pp"], 2, True),
                r["Inflation inside range"].replace("%", r"\%")) for _, r in target.iterrows()]
    write_table("tab_target", "lccccc",
                [row("", "Target", "", "Expectations", "Expectations minus", "Inflation"),
                 row("Window", "range", "Months", "in range", "midpoint (pp)", "in range")], rows)


SYMBOLS = {
    "vs": (r"\varsigma", "Habit persistence"), "psi1": (r"\psi_1", "Debt elasticity of premium"),
    "etaCX": (r"\eta_{CX}", "Subst.: core vs.\\ FVA"), "etaCD": (r"\eta_{CD}", "Subst.: domestic vs.\\ imported"),
    "etaCL": (r"\eta_{CL}", "Subst.: home goods vs.\\ meat/dairy"), "etaI": (r"\eta_I", "Subst.: investment goods"),
    "etaS": (r"\eta^*", "Export demand elasticity"), "gama": (r"\gamma", "Investment adjustment cost"),
    "thetaW": (r"\theta_W", "Calvo: wages"), "vthW": (r"\vartheta_W", "Indexation: wages"),
    "thetaH": (r"\theta_H", "Calvo: home goods"), "vthH": (r"\vartheta_H", "Indexation: home goods"),
    "thetaHs": (r"\theta_{H^*}", "Calvo: exported home goods"), "vthHs": (r"\vartheta_{H^*}", "Indexation: exported home goods"),
    "thetaF": (r"\theta_F", "Calvo: imported goods"), "vthF": (r"\vartheta_F", "Indexation: imported goods"),
    "thetaCL": (r"\theta_{CL}", "Calvo: meat and dairy"), "vthCL": (r"\vartheta_{CL}", "Indexation: meat and dairy"),
    "rhoR": (r"\rho_R", "Interest-rate smoothing"), "alphaPi": (r"\alpha_\pi", "Rule: inflation"),
    "alphaY": (r"\alpha_y", "Rule: output growth"), "alphaPiS": (r"\alpha_{\pi^S}", "Rule: depreciation"),
    "rho_u": (r"\rho_u", "AR(1): investment"), "rho_z": (r"\rho_z", "AR(1): transitory TFP"),
    "rho_a": (r"\rho_a", "AR(1): trend TFP"), "rho_zeta": (r"\rho_\zeta", "AR(1): risk premium"),
    "rho_nu": (r"\rho_\nu", "AR(1): money demand"), "rho_ls": (r"\rho_{ls}", "AR(1): labour supply"),
}


def table_parameters() -> None:
    paper = yaml.safe_load((CONFIG / "basal2016_estimates.yaml").read_text(encoding="utf-8"))["taylor"]
    ours = pd.read_csv(DSGE / "basal_taylor" / "posterior_params.csv").set_index("name")
    families = {1: "Beta", 3: "Normal", 4: "Inv.\\ gamma"}
    rows = []
    for name, mode in paper.items():
        symbol, description = SYMBOLS[name]
        r = ours.loc[name]
        spread = r"$\infty$" if np.isinf(r.prior_sd) else f"{r.prior_sd:.2f}"
        digits = 3 if name == "psi1" else 2
        rows.append(row(f"${symbol}$", description, r"\texttt{" + name.replace("_", r"\_") + "}",
                        families[int(r.prior_shape)], f"{r.prior_mean:.3g}", spread, f"{mode:.2f}",
                        number(r["mode"], digits), number(r.post_mean, digits), band(r.hpd_low, r.hpd_high, digits)))
    write_table("tab_parameters", "lllllllccc",
                [r" & & & \multicolumn{3}{c}{Prior} & Basal et al. & \multicolumn{3}{c}{This paper} \\",
                 r"\cmidrule(lr){4-6}\cmidrule(lr){7-7}\cmidrule(lr){8-10}",
                 row("", "Description", "Code", "Family", "Mean", "S.d.", "Mode", "Mode", "Mean", r"90\% HPD")], rows)


def table_convergence(summary: dict) -> None:
    labels = {"basal_taylor": "Taylor (baseline)", "basal_mccallum": "McCallum", "basal_taylor_splice": "Taylor, spliced rate",
              "gm": r"Gal\'i--Monacelli"}
    rows = []
    for tag, label in labels.items():
        c, mh = summary[tag]["convergence"], summary[tag]["mh"]
        kept = int(mh["draws_per_chain"]) * (1 - c["mh_drop"])
        shift = f"{c['max_stage_shift_sd']:.2f}" if "max_stage_shift_sd" in c else "n.a."
        last = f"{c['last_stage']['mpsrf']:.3f}" if "last_stage" in c else "n.a."
        rows.append(row(label, rf"$2\times{kept / 1000:.0f}$k", f"{mh['acceptance_chain1']:.2f}/{mh['acceptance_chain2']:.2f}",
                        f"{c['max_psrf']:.3f}", f"{c['mpsrf']:.3f}", last, f"{c['min_ess']:.0f}", shift,
                        "pass" if c["passed"] else r"\textbf{fail}", f"{mh['log_mdd_laplace']:.1f}", f"{mh['log_mdd_mhm']:.1f}"))
    write_table("tab_convergence", "lcccccccccc",
                [r" & Kept & Accept. & Max & & MPSRF, & Min & Stage & & \multicolumn{2}{c}{Log MDD} \\",
                 r"\cmidrule(lr){10-11}",
                 row("Variant", "draws", "rate", "PSRF", "MPSRF", "stage 3", "ESS", "shift", r"$<1.1$", "Laplace", "MHM")], rows)


def table_counterfactuals() -> None:
    labels = {ESTIMATED: "Posterior mean", "psi1 = 0.01 (paper mode)": r"$\psi_1 = 0.01$ (Basal et al.\ mode)",
              "alphaPiS = 0 (no rate response to depreciation)": r"$\alpha_{\pi^S} = 0$",
              "thetaF = 0.73 (paper mode)": r"$\theta_F = 0.73$ (Basal et al.\ mode)",
              "psi1 = 0.01 and alphaPiS = 0": r"$\psi_1 = 0.01$ and $\alpha_{\pi^S} = 0$"}
    rows = []
    for scenario, sub in premium_counterfactuals("basal_taylor").groupby("scenario", sort=False):
        path = sub.set_index("horizon")
        rows.append(row(labels[scenario], *(number(path.at[q, "cum_piS"]) for q in QUARTER_OF.values()),
                        *(number(path.at[q, "cum_pi"]) for w, q in QUARTER_OF.items() if w != "impact")))
    write_table("tab_counterfactuals", "lccccccc",
                [r" & \multicolumn{4}{c}{Exchange rate (\%)} & \multicolumn{3}{c}{CPI (\%)} \\",
                 r"\cmidrule(lr){2-5}\cmidrule(lr){6-8}", row("Scenario", "Impact", "6m", "12m", "24m", "6m", "12m", "24m")], rows)


def table_measurement_error() -> None:
    me = pd.read_csv(DSGE / "basal_taylor" / "me_sensitivity.csv").sort_values("me_scale")
    rows = [row(rf"{10 * r.me_scale:g}\%", f"{r.log_mdd_laplace:.1f}", f"{r.psi1:.3f}", f"{r.thetaF:.2f}", f"{r.alphaPi:.2f}",
                f"{r.alphaPiS:.2f}", number(r.monetary_cpi_12m_per_pp), number(r.rp_fx_impact_pct), number(r.rp_fx_12m_pct))
            for r in me.itertuples()]
    write_table("tab_measurement_error", "lcccccccc",
                [r"Share of & Log MDD & & & & & CPI, 12m, & \multicolumn{2}{c}{FX, premium shock} \\",
                 r"\cmidrule(lr){8-9}",
                 row("variance", "(Laplace)", r"$\psi_1$", r"$\theta_F$", r"$\alpha_\pi$", r"$\alpha_{\pi^S}$", "per 1 pp", "impact", "12m")], rows)


def table_signs() -> dict:
    cfg = yaml.safe_load((CONFIG / "svar.yaml").read_text(encoding="utf-8"))
    irf = pd.read_csv(DSGE / "gm" / "irf_posterior.csv")
    impact = irf[irf.horizon == 0].set_index(["shock", "variable"])["mean"]
    shocks = {"monetary": ("e_R", "Monetary tightening"), "risk_premium": ("e_zeta", "Risk premium"),
              "demand": ("e_d", "Demand"), "supply": ("e_a", "Supply")}
    variables = {"rate": "R_obs", "cpi": "pi_obs", "fx": "piS_obs", "activity": "dy_obs"}
    rows, disagree, total = [], 0, 0
    for shock, signs in cfg["sign_restrictions"].items():
        code, label = shocks[shock]
        cells = []
        for variable, observable in variables.items():
            if variable not in signs:
                cells.append("")
                continue
            value = 100 * impact[(code, observable)]
            agrees = value * signs[variable] > 0
            total, disagree = total + 1, disagree + (not agrees)
            cells.append(f"${'+' if signs[variable] > 0 else '-'}$ ({number(value)}{'' if agrees else r'$^{\dagger}$'})")
        rows.append(row(label, *cells))
    write_table("tab_signs", "lcccc", [row("Shock", "Call rate", "CPI", "UYU/USD", "Activity")], rows)
    return {"disagree": disagree, "total": total}


def table_regimes() -> None:
    names = {"2005-01": "Transition to inflation targeting; target range announced", "2007-09": "Inflation targeting, overnight call rate (TPM)",
             "2013-07": r"Inflation targeting, $M1'$ growth reference", "2020-09": "Inflation targeting, TPM re-adopted"}
    rows = []
    for regime in load_regimes():
        start = str(regime["start"])[:7]
        if start not in names:
            continue
        end = str(regime["end"])[:7] if regime.get("end") else "present"
        rows.append(row(f"{start} to {end}", names[start], {"rate": "Interest rate", "aggregates": "Monetary aggregates"}[regime["policy_instrument"]]))
    if len(rows) != len(names):
        raise ValueError("config/regimes.yaml no longer matches the regime names used in the paper")
    write_table("tab_regimes", "lll", [row("Period", "Regime", "Instrument")], rows)


# ---------------- figures ----------------
def paper_style() -> None:
    plt.rcParams.update({
        "font.family": "serif", "font.serif": ["STIXGeneral"], "mathtext.fontset": "stix", "font.size": 9,
        "axes.titlesize": 9, "axes.labelsize": 8.5, "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
        "axes.edgecolor": MUTED, "axes.linewidth": 0.6, "axes.labelcolor": INK, "axes.titlecolor": INK,
        "xtick.color": MUTED, "ytick.color": MUTED, "xtick.labelcolor": INK, "ytick.labelcolor": INK,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.5, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.5, "legend.frameon": False,
        "figure.constrained_layout.use": True, "pdf.fonttype": 42, "axes.unicode_minus": True,
    })


def save(fig, name: str) -> None:
    # A fixed creation date keeps rebuilt PDFs byte-identical when nothing changed.
    fig.savefig(GENERATED / f"{name}.pdf", metadata={"CreationDate": None})
    plt.close(fig)


def draw_band(ax, x, middle, low, high, colour, label=None, style="-") -> None:
    ax.fill_between(x, low, high, color=colour, alpha=0.18, lw=0)
    ax.plot(x, middle, color=colour, ls=style, label=label)


def month_axis(ax, last: int) -> None:
    ax.axhline(0, color=MUTED, lw=0.7)
    ax.set_xticks(range(0, last + 1, 6))
    ax.set_xlim(0, last)


def figure_inflation(inflation: pd.Series, monthly: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(TEXT_WIDTH, 4.7), sharex=True)
    start, end = pd.Timestamp("2005-01-01"), pd.Timestamp("2027-01-01")
    for ax in axes:
        for regime in load_regimes():
            if regime.get("policy_instrument") == "aggregates":
                ax.axvspan(max(pd.Timestamp(regime["start"]), start), pd.Timestamp(regime["end"]), color=SHADE, lw=0, zorder=0)
        ax.set_ylabel("Percent per year")
    yoy = lambda s: (100 * (s / s.shift(12) - 1)).loc["2005":CPI_VINTAGE_END]  # noqa: E731
    axes[0].plot(yoy(monthly.cpi_tradable), color=BLUE, label="Tradable")
    axes[0].plot(yoy(monthly.cpi_nontradable), color=ORANGE, ls="--", label="Non-tradable")
    axes[0].set_title("(a) Tradable and non-tradable inflation (excl. fruit, vegetables, and administered prices)", loc="left")
    axes[0].set_ylim(-2.5, 18)
    axes[0].legend(loc="upper left", ncol=2)
    axes[1].plot(inflation.loc["2005":], color=INK, label="Headline inflation")
    axes[1].plot(monthly.exp_analysts_12m.dropna().loc["2005":SURVEY_VINTAGE_END], color=BLUE, ls="--", label="Analysts' 12-month-ahead expectation")
    for position, entry in enumerate(target_ranges()):
        left = pd.Timestamp(str(entry["start"]))
        right = pd.Timestamp(str(entry["end"])) if entry["end"] else pd.Timestamp(SURVEY_VINTAGE_END)
        axes[1].fill_between([left, right], entry["low"], entry["high"], color=ORANGE, alpha=0.25, lw=0,
                             label="Target range (where sourced)" if position == 0 else None)
    axes[1].set_title("(b) Headline inflation, expectations, and the target range", loc="left")
    axes[1].set_ylim(0, 14)
    axes[1].legend(loc="upper left", ncol=3)
    axes[1].set_xlim(start, end)
    save(fig, "fig_inflation")


def svar_path(tag: str, identification: str, shock: str, variable: str) -> pd.DataFrame:
    irf = pd.read_csv(SVAR / tag / f"irf_{identification}.csv")
    return irf[(irf.shock == shock) & (irf.variable == variable)].set_index("horizon")


def lp_path(outcome: str, spec: str) -> pd.DataFrame:
    d = pd.read_csv(LP / "lp_responses.csv")
    return d[(d.outcome == outcome) & (d.spec == spec)].set_index("horizon")


def figure_pass_through() -> None:
    fig, axes = plt.subplots(1, 3, figsize=(TEXT_WIDTH, 2.6))
    for ax, variable, title in ((axes[0], "cpi", "(a) CPI response (%)"), (axes[1], "fx", "(b) Exchange-rate response (%)")):
        s, p = svar_path("baseline", "sign", "risk_premium", variable).loc[:24], lp_path(variable, "rp_shock_iv")
        draw_band(ax, s.index, s["median"], s.p16, s.p84, BLUE, "SVAR")
        draw_band(ax, p.index, p.coef, p.coef - p.se, p.coef + p.se, ORANGE, "LP-IV", "--")
        month_axis(ax, 24)
        ax.set_title(title, loc="left")
    axes[0].set_ylim(top=0.36)
    axes[0].legend(loc="upper left")
    s = svar_pass_through("baseline")
    p = pd.DataFrame({m: lp_row("cpi", "pt_rp_iv", m) for m in MONTHS}).T
    middle = s["median"].to_numpy()
    axes[2].errorbar(np.array(MONTHS) - 0.5, middle, yerr=[middle - s.p16, s.p84 - middle], fmt="o", ms=5, color=BLUE, lw=1.3)
    axes[2].errorbar(np.array(MONTHS) + 0.5, p.coef.astype(float), yerr=p.se.astype(float), fmt="s", ms=5, color=ORANGE, lw=1.3)
    month_axis(axes[2], 24)
    axes[2].set_xlim(0, 26)
    axes[2].set_title("(c) Ratio: (a) over (b)", loc="left")
    for ax in axes:
        ax.set_xlabel("Months after the shock")
    save(fig, "fig_pass_through")


def figure_monetary(estimates: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(TEXT_WIDTH, 2.9))
    positions = []
    y = 0.0
    previous = None
    for entry in estimates:
        y += 1.0 if entry["group"] == previous or previous is None else 1.7
        previous = entry["group"]
        positions.append(y)
        middle, low, high = entry[12]
        restricted = entry["group"] == "restricted"
        ax.plot([low, high], [y, y], color=BLUE if restricted else ORANGE, lw=1.8)
        ax.plot(middle, y, "o" if restricted else "s", color=BLUE if restricted else ORANGE, ms=5.5)
        ax.text(0.21, y, f"{middle:.2f}".replace("-", "−"), va="center", ha="right", fontsize=8, color=INK)
    ax.axvline(0, color=MUTED, lw=0.7)
    ax.set_yticks(positions, [e["label"] for e in estimates])
    ax.tick_params(axis="y", length=0)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.set_xlim(-0.95, 0.22)
    ax.set_xticks(np.arange(-9, 1) / 10)
    ax.set_xlabel("CPI after 12 months (%) per 1 pp higher policy rate on impact")
    save(fig, "fig_monetary")


def figure_rate_paths() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(TEXT_WIDTH, 2.4))
    s = svar_path("baseline", "sign", "monetary", "rate").loc[:24]
    draw_band(axes[0], s.index, s["median"], s.p16, s.p84, BLUE)
    month_axis(axes[0], 24)
    axes[0].set_title("(a) SVAR, sign restrictions: call rate (pp)", loc="left")
    axes[0].set_xlabel("Months after the shock")
    irf = pd.read_csv(DSGE / "basal_taylor" / "irf_posterior.csv")
    d = irf[(irf.shock == "e_R") & (irf.variable == "R_obs") & (irf.horizon <= 8)]
    axes[1].plot(3 * d.horizon, d["mean"] / d["mean"].iloc[0], color=BLUE, marker="o", ms=3.5)
    month_axis(axes[1], 24)
    axes[1].set_title("(b) DSGE, Taylor rule: policy rate (impact = 1)", loc="left")
    axes[1].set_xlabel("Months after the shock (quarterly model)")
    save(fig, "fig_rate_paths")


def figure_states() -> None:
    states = pd.read_csv(LP / "lp_state_dependence.csv")
    fig, axes = plt.subplots(1, 3, figsize=(TEXT_WIDTH, 2.6), sharey=True)
    for ax, (state, title, first, second) in zip(axes, (
            ("high_vs_low_inflation", "(a) Lagged inflation", "Above median", "Below median"),
            ("post_vs_pre_2020", "(b) Policy regime", "From Sep. 2020", "Before Sep. 2020"),
            ("depreciation_vs_appreciation", "(c) Direction of change", "Depreciation", "Appreciation"))):
        sub = states[(states.outcome == "cpi") & (states.state == state)].set_index("horizon")
        draw_band(ax, sub.index, sub.coef_a, sub.coef_a - sub.se_a, sub.coef_a + sub.se_a, BLUE, first)
        draw_band(ax, sub.index, sub.coef_b, sub.coef_b - sub.se_b, sub.coef_b + sub.se_b, ORANGE, second, "--")
        month_axis(ax, 24)
        ax.set_title(title, loc="left")
        ax.set_xlabel("Months")
        ax.legend(loc="upper left")
    axes[0].set_ylabel("CPI response (%)")
    axes[0].set_ylim(-0.42, 0.95)
    save(fig, "fig_states")


def figure_expectations() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(TEXT_WIDTH, 2.4))
    for ax, spec, title in ((axes[0], "rp_shock_iv", "(a) 1% risk-premium depreciation"),
                            (axes[1], "monetary_sign_iv", "(b) 1 pp higher call rate")):
        p = lp_path("exp12", spec)
        draw_band(ax, p.index, p.coef, p.coef - p.se, p.coef + p.se, BLUE)
        month_axis(ax, 24)
        ax.set_title(title, loc="left")
        ax.set_xlabel("Months after the shock")
    axes[0].set_ylabel("Expected inflation (pp)")
    save(fig, "fig_expectations")


def figure_svar_grid() -> None:
    shocks = {"monetary": "Monetary\n(+1 pp)", "risk_premium": "Risk premium\n(+1% FX)", "demand": "Demand\n(1 s.d.)", "supply": "Supply\n(1 s.d.)"}
    variables = {"activity": "Manufacturing (%)", "cpi": "CPI (%)", "rate": "Call rate (pp)", "fx": "UYU per USD (%)"}
    fig, axes = plt.subplots(4, 4, figsize=(TEXT_WIDTH, 6.6), sharex=True)
    for i, (shock, shock_label) in enumerate(shocks.items()):
        for j, (variable, variable_label) in enumerate(variables.items()):
            ax = axes[i, j]
            s = svar_path("baseline", "sign", shock, variable)
            ax.fill_between(s.index, s.p05, s.p95, color=BLUE, alpha=0.10, lw=0)
            draw_band(ax, s.index, s["median"], s.p16, s.p84, BLUE)
            ax.axhline(0, color=MUTED, lw=0.7)
            ax.set_xticks([0, 12, 24, 36])
            ax.tick_params(labelsize=7)
            if i == 0:
                ax.set_title(variable_label, loc="left")
            if j == 0:
                ax.set_ylabel(shock_label)
            if i == 3:
                ax.set_xlabel("Months")
    save(fig, "fig_svar_grid")


def figure_dsge_grid() -> None:
    shocks = {"e_R": "Monetary policy", "e_zeta": "Risk premium", "e_muF": "Import mark-up"}
    variables = {"pi_obs": "CPI inflation", "piF_obs": "Imported-goods infl.", "dy_obs": "GDP growth", "R_obs": "Policy rate", "piS_obs": "Depreciation"}
    irf = pd.read_csv(DSGE / "basal_taylor" / "irf_posterior.csv")
    fig, axes = plt.subplots(3, 5, figsize=(TEXT_WIDTH, 4.6), sharex=True)
    for i, (shock, shock_label) in enumerate(shocks.items()):
        for j, (variable, variable_label) in enumerate(variables.items()):
            ax = axes[i, j]
            s = irf[(irf.shock == shock) & (irf.variable == variable)]
            draw_band(ax, s.horizon, 100 * s["mean"], 100 * s.hpd_low, 100 * s.hpd_high, BLUE)
            ax.axhline(0, color=MUTED, lw=0.7)
            ax.set_xticks([0, 4, 8])
            ax.tick_params(labelsize=7)
            if i == 0:
                ax.set_title(variable_label, loc="left", fontsize=8)
            if j == 0:
                ax.set_ylabel(shock_label)
            if i == 2:
                ax.set_xlabel("Quarters")
    save(fig, "fig_dsge_grid")


def crop_prior_posterior() -> None:
    """Reuse the stage-6 figure (the MCMC draws are not committed) without its built-in title."""
    image = plt.imread(ROOT / "report" / "figures" / "dsge_prior_posterior_basal_taylor.png")
    plt.imsave(GENERATED / "fig_prior_posterior.png", image[45:])


# ---------------- in-text numbers ----------------
def collect_values(inflation: pd.Series, monthly: pd.DataFrame, target: pd.DataFrame, summary: dict,
                   signs: dict, estimates: list[dict]) -> dict[str, str]:
    v: dict[str, str] = {}
    expectations = monthly.exp_analysts_12m.loc[:SURVEY_VINTAGE_END]
    bias = forecast_bias(expectations, inflation)
    v |= {"infl-mean": number(inflation.loc["2005":].mean(), 1), "infl-last": number(inflation.iloc[-1], 1),
          "exp-last": number(expectations.dropna().iloc[-1], 1), "bias": number(abs(bias["mean"]), 1), "bias-se": number(bias["se"]),
          "bias-n": str(bias["n"]), "bias-t": number(bias["mean"] / bias["se"], 1)}
    if bias["mean"] >= 0:
        raise ValueError("the paper says expectations were below outturns")
    v |= {f"target-in-{i}": r["Expectations inside range"].rstrip("%") for i, r in target.iterrows()}
    gaps = target["Expectations minus midpoint, pp"]
    v |= {"target-gap-min": number(gaps.min(), 1), "target-gap-max": number(gaps.max(), 1), "target-months": str(int(target.Months.sum()))}

    baseline, weak = svar_pass_through("baseline"), lp_weak_iv()
    medians_24 = [svar_pass_through(tag).at[24, "median"] for tag, _ in SVAR_VARIANTS]
    v |= {"pt-svar-24-min": number(min(medians_24)), "pt-svar-24-max": number(max(medians_24))}
    for m in MONTHS:
        ratio = lp_row("cpi", "pt_rp_iv", m)
        robust = weak.loc[("pt_rp_iv", m)]
        v |= {f"pt-svar-{m}": number(baseline.at[m, "median"]), f"pt-lp-{m}": number(ratio.coef),
              f"pt-lp-ar-{m}": band(robust["low"], robust["high"]), f"pt-lp-f-{m}": number(ratio.first_stage_f, 1)}
        for variable in ("cpi", "fx"):
            s, p = svar_irf("baseline", "sign", "risk_premium", variable, m), lp_row(variable, "rp_shock_iv", m)
            if max(s.p16 - (p.coef + p.se), (p.coef - p.se) - s.p84) > 0:
                raise ValueError(f"the paper says the SVAR and LP-IV bands for {variable} overlap at {m} months")
            v |= {f"{variable}-svar-{m}": number(s["median"]), f"{variable}-svar-band-{m}": band(s.p16, s.p84),
                  f"{variable}-lp-{m}": number(p.coef), f"{variable}-lp-band-{m}": band(p.coef - p.se, p.coef + p.se)}
        if band_gap(baseline, ratio, m) > 0:
            raise ValueError(f"the paper says the SVAR and LP-IV pass-through bands overlap at {m} months")
    v["pt-chol-f-12"] = number(lp_row("cpi", "pt_chol_iv", 12).first_stage_f, 1)
    recursive = pd.read_csv(SVAR / "baseline" / "pass_through.csv").set_index(["identification", "shock", "horizon"])
    main_24 = [baseline.at[24, "median"], recursive.at[("cholesky", "exchange_rate", 24), "median"],
               lp_row("cpi", "pt_rp_iv", 24).coef, lp_row("cpi", "pt_fx_obs_iv", 24).coef]
    if max(main_24) > 0.12:
        raise ValueError("the paper says pass-through at two years is about a tenth or less")
    v |= {"pt-min-24": number(min(main_24)), "pt-max-24": number(max(main_24))}
    for tag in ("basal_taylor", "basal_mccallum"):
        path = dsge_pass_through(tag)
        short = tag.removeprefix("basal_")
        v |= {f"dsge-{short}-pt-6": number(path.at[6, "median"]), f"dsge-{short}-pt-band-6": band(path.at[6, "p16"], path.at[6, "p84"]),
              f"dsge-{short}-fx-impact": number(100 * path.at[3, "fx_median"], 1), f"dsge-{short}-cpi-12": number(100 * path.at[12, "cpi_median"]),
              f"dsge-{short}-weaker-12": f"{100 * path.at[12, 'depreciated_share']:.0f}", f"dsge-{short}-weaker-24": f"{100 * path.at[24, 'depreciated_share']:.0f}"}
    v |= {f"gm-pt-{m}": number(dsge_pass_through("gm").at[m, "median"]) for m in MONTHS}
    v |= {"gm-disagree": str(signs["disagree"]), "gm-total": str(signs["total"])}

    for entry in estimates:
        middle, low, high = entry[12]
        digits = 3 if entry["key"] == "chol" else 2
        if middle >= 0:
            raise ValueError(f"{entry['key']}: the paper says prices fall after a tightening")
        v |= {f"mon-{entry['key']}": number(middle), f"mon-{entry['key']}-abs": number(abs(middle)), f"mon-{entry['key']}-band": band(low, high, digits), f"mon-{entry['key']}-24": number(entry[24][0])}
    restricted = {e["key"]: e[12][0] for e in estimates if e["group"] == "restricted"}
    if max(restricted, key=restricted.get) != "svar" or min(restricted, key=restricted.get) != "svar_tbill":
        raise ValueError("the paper says the call-rate SVAR gives the weakest and the T-bill SVAR the strongest price response")
    v |= {"mon-weakest": number(max(restricted.values())), "mon-strongest": number(min(restricted.values()))}
    activity = svar_irf("baseline", "chol", "chol_rate", "activity", 6)
    if not activity.p16 < 0 < activity.p84:
        raise ValueError("the paper says the recursive SVAR shows no clear effect on activity")
    v |= {"chol-activity-6": number(activity["median"]), "chol-activity-band-6": band(activity.p16, activity.p84)}
    v |= {f"rate-svar-{m}": number(svar_irf("baseline", "sign", "monetary", "rate", m)["median"]) for m in (1, 6)}
    irf = pd.read_csv(DSGE / "basal_taylor" / "irf_posterior.csv")
    rate = irf[(irf.shock == "e_R") & (irf.variable == "R_obs")].set_index("horizon")["mean"]
    v |= {"rate-dsge-1": number(rate[1] / rate[0]), "rate-dsge-4": number(rate[4] / rate[0])}
    call = monthly.rate_call.loc["2013-07":"2020-08"]
    v |= {"call-min": number(call.min(), 1), "call-max": number(call.max(), 1)}

    for key, spec, months in (("exp-rp", "rp_shock_iv", 6), ("exp-mon", "monetary_sign_iv", 12)):
        r = lp_row("exp12", spec, months)
        v |= {key: number(r.coef), f"{key}-abs": number(abs(r.coef)), f"{key}-se": number(r.se)}

    posterior = pd.read_csv(DSGE / "basal_taylor" / "posterior_params.csv").set_index("name")
    v |= {"psi1-taylor": number(posterior.at["psi1", "post_mean"], 3), "thetaF": number(posterior.at["thetaF", "post_mean"]),
          "thetaHs-mean": number(posterior.at["thetaHs", "post_mean"])}
    for tag in ("basal_mccallum", "basal_taylor_splice"):
        v[f"psi1-{tag.removeprefix('basal_')}"] = number(pd.read_csv(DSGE / tag / "posterior_params.csv").set_index("name").at["psi1", "post_mean"], 3)
    taylor, mccallum = summary["basal_taylor"], summary["basal_mccallum"]
    last_stage = [s["convergence"]["last_stage"]["mpsrf"] for tag, s in summary.items() if tag.startswith("basal")]
    if min(last_stage) < taylor["convergence"]["threshold"]:
        raise ValueError("the paper says every Basal variant fails the MPSRF on the last stage alone")
    failing = [s for tag, s in summary.items() if tag.startswith("basal") and not s["convergence"]["passed"]]
    acceptance = [s["mh"][f"acceptance_chain{c}"] for s in failing for c in (1, 2)]
    v |= {"mpsrf3-min": number(min(last_stage), 3), "mpsrf3-max": number(max(last_stage), 3),
          "accept-min": number(min(acceptance)), "accept-max": number(max(acceptance))}
    v |= {"mpsrf-taylor": number(taylor["convergence"]["mpsrf"], 3), "mpsrf-splice": number(summary["basal_taylor_splice"]["convergence"]["mpsrf"], 3),
          "ess-taylor": f"{taylor['convergence']['min_ess']:.0f}",
          "mdd-laplace": number(taylor["mh"]["log_mdd_laplace"] - mccallum["mh"]["log_mdd_laplace"], 1),
          "mdd-mhm": number(taylor["mh"]["log_mdd_mhm"] - mccallum["mh"]["log_mdd_mhm"], 1)}
    paths = {s: sub.set_index("horizon") for s, sub in premium_counterfactuals("basal_taylor").groupby("scenario", sort=False)}
    unwound = 1 - paths[ESTIMATED].at[QUARTER_OF["12 months"], "cum_piS"] / paths[ESTIMATED].at[0, "cum_piS"]
    v["dsge-unwound-12"] = f"{100 * unwound:.0f}"
    me = pd.read_csv(DSGE / "basal_taylor" / "me_sensitivity.csv").monetary_cpi_12m_per_pp
    v |= {"me-min": number(me.max()), "me-max": number(me.min())}

    states = pd.read_csv(LP / "lp_state_dependence.csv")
    states = states[(states.outcome == "cpi") & states.horizon.isin(MONTHS)]
    smallest = states.equality_p.min()
    if smallest <= 0.05 / len(states):
        raise ValueError("the paper says no state-dependence test survives a Bonferroni correction")
    v |= {"state-tests": str(len(states)), "state-p-min": number(smallest), "state-bonferroni": number(0.05 / len(states), 4)}
    meta = load_json(SVAR / "svar_meta.json")["baseline"]
    checks = load_json(ROOT / "output" / "data" / "build_checks.json")
    v |= {"core-gap": number(checks["cpi"]["core_x_vs_ine_vfcta_max_pp"], 4), "gfcf-corr": number(checks["gfcf_overlap_yoy_corr"])}
    v |= {"svar-accepted": str(meta["accepted"]), "svar-n": str(meta["n_obs"]), "lp-n-6": str(int(lp_row("cpi", "pt_rp_iv", 6).n_obs)),
          "lp-n-24": str(int(lp_row("cpi", "pt_rp_iv", 24).n_obs))}

    # log-level SVAR: the paper says it is explosive and that its ratios converge across shocks by 24 months
    levels = svar_pass_through(LOG_LEVELS)
    by_shock = pd.read_csv(SVAR / LOG_LEVELS / "pass_through.csv").set_index(["horizon", "identification", "shock"])["median"]
    late, early = by_shock.loc[24], by_shock.loc[6]
    if late.max() - late.min() > 0.5 * (early.max() - early.min()):
        raise ValueError("the paper says the log-level SVAR ratios converge across shocks by 24 months")
    metas = load_json(SVAR / "svar_meta.json")
    roots = [metas[tag]["largest_root"] for tag, _ in SVAR_VARIANTS]
    if max(roots) >= 1 or metas[LOG_LEVELS]["largest_root"] <= 1 or metas[LOG_LEVELS]["lags"] != meta["lags"]:
        raise ValueError("the paper says only the log-level SVAR is explosive, with the same lag length as the baseline")
    v |= {f"lvl-pt-{m}": number(levels.at[m, "median"]) for m in MONTHS}
    v |= {"lvl-cpi-24": number(levels.at[24, "cpi_median"]), "lvl-fx-24": number(levels.at[24, "fx_median"]),
          "lvl-root": number(metas[LOG_LEVELS]["largest_root"], 3),
          "lvl-explosive": f"{100 * metas[LOG_LEVELS]['explosive_share']:.0f}",
          "root-base": number(meta["largest_root"], 3), "explosive-base": number(100 * meta["explosive_share"], 1),
          "root-min": number(min(roots), 3), "root-max": number(max(roots), 3),
          "ratio6-min": number(early.min()), "ratio6-max": number(early.max()),
          "ratio24-min": number(late.min()), "ratio24-max": number(late.max())}

    fevd = pd.read_csv(SVAR / "baseline" / "fevd.csv")
    shares = fevd[(fevd.identification == "sign") & (fevd.horizon == 12)].set_index("shock")["median"]
    v |= {"vd-svar-rp": f"{100 * shares['risk_premium']:.0f}", "vd-svar-supply": f"{100 * shares['supply']:.0f}"}
    vd = pd.read_csv(DSGE / "basal_taylor" / "inflation_variance_shares.csv")
    groups = vd[vd.horizon_q == 4].groupby("group")["mean"].sum()
    groups = 100 * groups / groups.sum()
    v |= {"vd-dsge-rp": f"{groups['Financial (risk premium)']:.0f}", "vd-dsge-markup": f"{groups['Mark-ups (cost-push)']:.0f}",
          "vd-dsge-monetary": f"{groups['Monetary policy']:.0f}", "vd-dsge-fva": f"{groups['FVA prices']:.0f}"}
    return v


def main() -> int:
    GENERATED.mkdir(parents=True, exist_ok=True)
    monthly = pd.read_csv(PROCESSED / "monthly.csv", index_col="date", parse_dates=True)
    cpi = monthly.cpi_headline.loc[:CPI_VINTAGE_END]
    inflation = (100 * (cpi / cpi.shift(12) - 1)).dropna()
    target = target_comparison(monthly.exp_analysts_12m.loc[:SURVEY_VINTAGE_END], inflation)
    summary, estimates = load_json(DSGE / "dsge_summary.json"), monetary_estimates()

    table_pass_through(); table_decomposition(); table_robustness(); table_variance(); table_states()
    table_target(target); table_parameters(); table_convergence(summary); table_counterfactuals()
    table_measurement_error(); table_regimes()
    signs = table_signs()

    paper_style()
    figure_inflation(inflation, monthly); figure_pass_through(); figure_monetary(estimates); figure_rate_paths()
    figure_states(); figure_expectations(); figure_svar_grid(); figure_dsge_grid(); crop_prior_posterior()

    values = collect_values(inflation, monthly, target, summary, signs, estimates)
    lines = [rf"\expandafter\def\csname value@{key}\endcsname{{{text}}}" for key, text in sorted(values.items())]
    (GENERATED / "values.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(values)} values, tables and figures to {GENERATED.relative_to(ROOT)}")
    for key, text in sorted(values.items()):
        print(f"  {key}: {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
