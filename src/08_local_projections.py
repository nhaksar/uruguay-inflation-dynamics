"""Stage 8: Jordà local projections of headline and core CPI.

Regressors: (i) SVAR structural shocks (baseline SVAR, sign restrictions and Cholesky), used as
instruments in LP-IV so responses are per 1% depreciation or per 1 pp rate change; (ii) observed monthly
exchange-rate changes (OLS with controls). Newey-West HAC standard errors with h+1 lags.
State dependence: high/low inflation (y/y headline above/below sample median, at t-1), depreciation vs
appreciation (sign of the exchange-rate change), and pre/post Sep-2020 (return to the TPM).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.common import OUTPUT, PROCESSED  # noqa: E402
from lib.lp_tools import anderson_rubin_set, build_controls, projection  # noqa: E402
from lib.plotting import SERIES, apply_style, plt, save  # noqa: E402

HORIZON = 24
CONTROL_LAGS = 6
OUT = OUTPUT / "lp"
POST_TPM = pd.Timestamp("2020-09-01")
AR_HORIZONS = (6, 12, 24)
EXCLUDED_2008Q4 = pd.date_range("2008-10-01", "2008-12-01", freq="MS")


def sa_log(series: pd.Series) -> pd.Series:
    clean = np.log(series.dropna())
    return 100 * (clean - STL(clean.to_numpy(), period=12, robust=True).fit().seasonal)


def dataset() -> pd.DataFrame:
    m = pd.read_csv(PROCESSED / "monthly.csv", index_col="date", parse_dates=True)
    shocks = pd.read_csv(OUTPUT / "svar" / "baseline" / "structural_shocks.csv", index_col="date", parse_dates=True)
    frame = pd.DataFrame({
        "cpi": sa_log(m["cpi_headline"]), "core": sa_log(m["cpi_core_x"]),
        "fx": 100 * np.log(m["fx_uyu_usd"]), "ip": sa_log(m["ip_manuf"]), "rate": m["rate_call"],
        "foreign_activity": 100 * np.log(m["partner_activity"]), "commodity": 100 * np.log(m["export_prices_usd"]),
        "us_rate": m["us_policy_rate"], "exp12": m["exp_analysts_12m"],
    }).loc["2004-01-01":"2026-08-01"]
    for column in ("cpi", "core", "fx", "ip", "foreign_activity", "commodity"):
        frame[f"d_{column}"] = frame[column].diff()
    for column in ("rate", "us_rate"):
        frame[f"d_{column}"] = frame[column].diff()
    frame["inflation_yoy"] = frame["cpi"] - frame["cpi"].shift(12)
    frame = frame.join(shocks, how="left")
    # October 2008 is a 3-6 s.d. outlier in several identified shocks: robustness drops 2008Q4 as observations
    # (only the contemporaneous instrument is masked, so lagged controls keep their values)
    for shock in ("sign_risk_premium", "sign_monetary"):
        frame[f"{shock}_ex2008q4"] = frame[shock].mask(frame.index.isin(EXCLUDED_2008Q4))
    return frame


def controls_for(frame: pd.DataFrame, extra: list[str]) -> pd.DataFrame:
    base = ["d_cpi", "d_core", "d_fx", "d_ip", "d_rate", "d_foreign_activity", "d_commodity", "d_us_rate"]
    return build_controls(frame, base + extra, CONTROL_LAGS)


def run_specs(frame: pd.DataFrame) -> pd.DataFrame:
    sample = frame.loc["2005-01-01":]
    rows = []
    specs = {
        # name: (regressor column(s) in the data, instrument column(s) or None, extra lagged controls)
        "fx_obs": (["d_fx"], None, []),
        "rp_shock_iv": (["d_fx"], ["sign_risk_premium"], ["sign_risk_premium"]),
        "fx_chol_iv": (["d_fx"], ["chol_exchange_rate"], ["chol_exchange_rate"]),
        "monetary_sign_iv": (["d_rate"], ["sign_monetary"], ["sign_monetary"]),
        "monetary_chol_iv": (["d_rate"], ["chol_monetary"], ["chol_monetary"]),
        "monetary_sign_iv_ex2008q4": (["d_rate"], ["sign_monetary_ex2008q4"], ["sign_monetary"]),
    }
    for outcome in ("cpi", "core", "fx"):
        for spec, (regs, ivs, extra) in specs.items():
            controls = controls_for(sample, extra)
            for h in range(HORIZON + 1):
                res = projection(sample[outcome], h, sample[regs], sample[ivs] if ivs else None, controls)
                rows.append(dict(outcome=outcome, spec=spec, horizon=h, coef=res[regs[0]], se=res[f"{regs[0]}_se"],
                                 n_obs=res["n_obs"], first_stage_f=res["first_stage_f"]))
    # expectations channel: analysts' 12-month-ahead inflation expectations (level change, pp)
    for spec in ("rp_shock_iv", "monetary_sign_iv", "fx_obs"):
        regs, ivs, extra = specs[spec]
        controls = controls_for(sample, extra)
        for h in range(HORIZON + 1):
            res = projection(sample["exp12"], h, sample[regs], sample[ivs] if ivs else None, controls)
            rows.append(dict(outcome="exp12", spec=spec, horizon=h, coef=res[regs[0]], se=res[f"{regs[0]}_se"],
                             n_obs=res["n_obs"], first_stage_f=res["first_stage_f"]))
    # pass-through ratio: cumulative CPI change on cumulative FX change over the same horizon, instrumented
    pt_specs = {  # spec: (instrument, lagged instrument added to the controls)
        "pt_rp_iv": ("sign_risk_premium", "sign_risk_premium"),
        "pt_chol_iv": ("chol_exchange_rate", "chol_exchange_rate"),
        "pt_fx_obs_iv": ("d_fx", None),
        "pt_rp_iv_ex2008q4": ("sign_risk_premium_ex2008q4", "sign_risk_premium"),
    }
    for outcome in ("cpi", "core"):
        for spec, (instrument, lagged) in pt_specs.items():
            controls = controls_for(sample, [lagged] if lagged else [])
            for h in range(HORIZON + 1):
                cum_fx = (sample["fx"].shift(-h) - sample["fx"].shift(1)).rename("cum_fx")
                res = projection(sample[outcome], h, cum_fx.to_frame(), sample[[instrument]].rename(columns={instrument: "cum_fx"}),
                                 controls)
                rows.append(dict(outcome=outcome, spec=spec, horizon=h, coef=res["cum_fx"], se=res["cum_fx_se"],
                                 n_obs=res["n_obs"], first_stage_f=res["first_stage_f"]))
    return pd.DataFrame(rows)


def weak_iv_sets(frame: pd.DataFrame) -> pd.DataFrame:
    """Anderson-Rubin 68% sets for the LP-IV specs whose first stage weakens with the horizon."""
    sample = frame.loc["2005-01-01":]
    pass_through_grid = np.round(np.arange(-2, 3.0001, 0.005), 3)
    monetary_grid = np.round(np.arange(-3, 3.0001, 0.005), 3)
    specs = {  # spec: (regressor, instrument, lagged instrument control, grid of coefficients to test)
        "pt_rp_iv": ("cum_fx", "sign_risk_premium", "sign_risk_premium", pass_through_grid),
        "pt_rp_iv_ex2008q4": ("cum_fx", "sign_risk_premium_ex2008q4", "sign_risk_premium", pass_through_grid),
        "pt_chol_iv": ("cum_fx", "chol_exchange_rate", "chol_exchange_rate", pass_through_grid),
        "monetary_sign_iv": ("d_rate", "sign_monetary", "sign_monetary", monetary_grid),
    }
    rows = []
    for spec, (regressor, instrument, lagged, grid) in specs.items():
        controls = controls_for(sample, [lagged])
        for h in AR_HORIZONS:
            x = (sample["fx"].shift(-h) - sample["fx"].shift(1)) if regressor == "cum_fx" else sample[regressor]
            result = anderson_rubin_set(sample["cpi"], h, x.to_frame(), sample[[instrument]], controls, grid)
            rows.append(dict(outcome="cpi", spec=spec, horizon=h, grid_low=grid[0], grid_high=grid[-1], **result))
    return pd.DataFrame(rows)


def state_dependence(frame: pd.DataFrame) -> pd.DataFrame:
    sample = frame.loc["2005-01-01":]
    median_inflation = sample["inflation_yoy"].median()
    states = {
        "high_vs_low_inflation": (sample["inflation_yoy"].shift(1) > median_inflation).astype(float),
        "post_vs_pre_2020": pd.Series((sample.index >= POST_TPM).astype(float), index=sample.index),
    }
    rows = []
    controls = controls_for(sample, [])
    for outcome in ("cpi", "core"):
        for name, dummy in states.items():
            regressors = pd.DataFrame({"state_a": sample["d_fx"] * dummy, "state_b": sample["d_fx"] * (1 - dummy)})
            ctrl = pd.concat([controls, dummy.rename("state_dummy")], axis=1)
            for h in range(HORIZON + 1):
                res = projection(sample[outcome], h, regressors, None, ctrl)
                rows.append(dict(outcome=outcome, state=name, horizon=h, coef_a=res["state_a"], se_a=res["state_a_se"],
                                 coef_b=res["state_b"], se_b=res["state_b_se"], equality_p=res["equality_p"],
                                 n_obs=res["n_obs"]))
        # sign asymmetry, on the full sample and excluding the 2008-09 crisis (robustness check)
        crisis = pd.date_range("2008-07-01", "2009-12-01", freq="MS")
        for state, excluded in (("depreciation_vs_appreciation", pd.DatetimeIndex([])),
                                ("depreciation_vs_appreciation_ex_2008_09", crisis)):
            # leads and lags come from the full sample; excluded months only drop out as observations
            regressors = pd.DataFrame({"state_a": sample["d_fx"].clip(lower=0), "state_b": sample["d_fx"].clip(upper=0)})
            regressors.loc[regressors.index.isin(excluded)] = np.nan
            for h in range(HORIZON + 1):
                res = projection(sample[outcome], h, regressors, None, controls)
                rows.append(dict(outcome=outcome, state=state, horizon=h, coef_a=res["state_a"],
                                 se_a=res["state_a_se"], coef_b=res["state_b"], se_b=res["state_b_se"],
                                 equality_p=res["equality_p"], n_obs=res["n_obs"]))
    out = pd.DataFrame(rows)
    out.attrs["median_inflation_yoy"] = float(median_inflation)
    return out


def plot(results: pd.DataFrame, states: pd.DataFrame) -> list[str]:
    apply_style()
    paths = []
    fig, axes = plt.subplots(2, 2, figsize=(10, 6))
    panels = [("cpi", "rp_shock_iv", "Headline CPI per 1% depreciation\n(risk-premium shock as instrument)"),
              ("core", "rp_shock_iv", "Core CPI per 1% depreciation\n(risk-premium shock as instrument)"),
              ("cpi", "fx_obs", "Headline CPI per 1% observed depreciation (OLS)"),
              ("cpi", "monetary_sign_iv", "Headline CPI per +1 pp call rate\n(sign-identified monetary shock as instrument)")]
    for ax, (outcome, spec, title) in zip(axes.ravel(), panels):
        sub = results[(results.outcome == outcome) & (results.spec == spec)]
        ax.fill_between(sub.horizon, sub.coef - 1.645 * sub.se, sub.coef + 1.645 * sub.se, color=SERIES[0], alpha=0.12, lw=0)
        ax.fill_between(sub.horizon, sub.coef - sub.se, sub.coef + sub.se, color=SERIES[0], alpha=0.25, lw=0)
        ax.plot(sub.horizon, sub.coef, color=SERIES[0])
        ax.axhline(0, color="#666666", lw=0.8)
        ax.set_title(title, loc="left")
        ax.set_xlabel("months")
    paths.append(save(fig, "lp_responses.png"))

    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4), sharey=True)
    labels = {"high_vs_low_inflation": ("High inflation", "Low inflation"),
              "depreciation_vs_appreciation": ("Depreciation", "Appreciation"),
              "post_vs_pre_2020": ("Post Sep-2020", "Pre Sep-2020")}
    for ax, (state, (lab_a, lab_b)) in zip(axes, labels.items()):
        sub = states[(states.outcome == "cpi") & (states.state == state)]
        for slot, (col, se, lab) in enumerate((("coef_a", "se_a", lab_a), ("coef_b", "se_b", lab_b))):
            ax.fill_between(sub.horizon, sub[col] - sub[se], sub[col] + sub[se], color=SERIES[slot], alpha=0.18, lw=0)
            ax.plot(sub.horizon, sub[col], color=SERIES[slot], label=lab)
        ax.axhline(0, color="#666666", lw=0.8)
        ax.set_title(state.replace("_", " "), loc="left")
        ax.legend(loc="upper left")
        ax.set_xlabel("months")
    fig.suptitle("Headline CPI response to a 1% observed depreciation by state (68% HAC bands)", x=0.01, ha="left", fontsize=10)
    paths.append(save(fig, "lp_state_dependence.png"))
    return paths


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    frame = dataset()
    results = run_specs(frame)
    states = state_dependence(frame)
    results.to_csv(OUT / "lp_responses.csv", index=False)
    weak_iv_sets(frame).to_csv(OUT / "lp_weak_iv.csv", index=False)
    states.to_csv(OUT / "lp_state_dependence.csv", index=False)
    meta = {"horizon": HORIZON, "control_lags": CONTROL_LAGS, "hac_lags": "h+1",
            "median_inflation_yoy_threshold": states.attrs["median_inflation_yoy"],
            "post_tpm_date": str(POST_TPM.date())}
    (OUT / "lp_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    plot(results, states)
    view = results[results.horizon.isin([6, 12, 24])].pivot_table(index=["outcome", "spec"], columns="horizon", values="coef")
    print(view.round(3))
    print(states[states.horizon.isin([6, 12, 24]) & (states.outcome == "cpi")][["state", "horizon", "coef_a", "coef_b", "equality_p"]].round(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
