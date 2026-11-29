"""Stage 4: quarterly DSGE observables and data-based calibration for Basal et al. (2016) and Galí-Monacelli.

Follows the paper's data treatment (Section 3.2, Annex B): seasonal adjustment of real and price series
(STL here; X-12 unavailable), no adjustment of financial variables and private wages, growth rates or
log levels as in Annex B.1, then demeaning. Exogenous foreign processes and the FVA relative price get
AR(1) parameters estimated from the data, as the paper calibrates them (Annex C.3-C.4).

Writes dynare/common/observables.m (data, NaN for missing) and dynare/common/calibration_data.m.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.seasonal import STL

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.common import OUTPUT, PROCESSED, ROOT, require  # noqa: E402
from lib.derived import to_quarterly  # noqa: E402

SAMPLE = ("2005Q2", "2026Q2")
DYNARE_COMMON = ROOT / "dynare" / "common"
ME_VARIANCE_SHARE = 0.10  # measurement-error variance as share of each domestic observable's variance


def seasonally_adjust(log_level: pd.Series) -> pd.Series:
    clean = log_level.dropna()
    fit = STL(clean.to_numpy(), period=4, robust=True).fit()
    return pd.Series(clean.to_numpy() - fit.seasonal, index=clean.index)


def ar1(series: pd.Series) -> tuple[float, float]:
    x = series.dropna()
    y, lag = x.iloc[1:].to_numpy(), x.iloc[:-1].to_numpy()
    rho = float(np.dot(lag, y) / np.dot(lag, lag))
    return rho, float(np.std(y - rho * lag, ddof=1))


def detrend(log_level: pd.Series) -> pd.Series:
    x = log_level.dropna()
    t = np.arange(len(x))
    slope, intercept = np.polyfit(t, x.to_numpy(), 1)
    return x - (intercept + slope * t)


def export_shares_of_gdp() -> dict:
    """Meat/dairy (CL) and commodity (Co) goods exports as shares of nominal GDP in USD, 2016-2025."""
    from lib import parsers_domestic as dom
    from lib import parsers_external as ext
    gdp = dom.pick(dom.national_accounts_base2016("bcu/cn_base2016_gasto_corriente.xlsx"), r"^b 1b")
    fx = ext.bis_series("bis/ws_xru_fx_monthly_avg.csv", "REF_AREA")["UY"]
    gdp_usd = gdp / fx.groupby(fx.index.to_period("Q")).mean()
    values = ext.exports_by_ciiu()
    groups = {"sxCL": ext.select_column(values, r"^1511") + ext.select_column(values, r"^1520"),
              "sCo": ext.select_column(values, r"^0112.*cultivos") + ext.select_column(values, r"^1531")
                     + ext.select_column(values, r"^21 22")}
    shares = {}
    for name, series in groups.items():
        quarterly_musd = series.groupby(series.index.to_period("Q")).sum() / 1000
        shares[name] = float((quarterly_musd / gdp_usd).loc["2016Q1":"2025Q4"].mean())
    return shares


def build() -> tuple[pd.DataFrame, dict, dict]:
    monthly = pd.read_csv(PROCESSED / "monthly.csv", index_col="date", parse_dates=True)
    quarterly = pd.read_csv(PROCESSED / "quarterly.csv", index_col="quarter")
    quarterly.index = pd.PeriodIndex(quarterly.index, freq="Q")
    mq = to_quarterly(monthly)

    sa = {name: seasonally_adjust(np.log(quarterly[name])) for name in ("cons_private", "gfcf", "cons_gov", "exports")}
    for name in ("cpi_headline", "cpi_h", "cpi_f", "cpi_cl", "cpi_fva", "m1_prime_eom"):
        sa[name] = seasonally_adjust(np.log(mq[name]))

    obs = pd.DataFrame({
        "dy_obs": np.log(quarterly["gdp_sa"]).diff(),
        "dc_obs": sa["cons_private"].diff(), "di_obs": sa["gfcf"].diff(), "dg_obs": sa["cons_gov"].diff(),
        "dx_obs": sa["exports"].diff(),
        "pi_obs": sa["cpi_headline"].diff(), "piH_obs": sa["cpi_h"].diff(), "piF_obs": sa["cpi_f"].diff(),
        "piCL_obs": sa["cpi_cl"].diff(), "piFVA_obs": sa["cpi_fva"].diff(),
        "dw_obs": np.log(mq["wages_private"]).diff(),
        "R_obs": np.log1p(mq["rate_tbill"] / 100) / 4, "Rs_obs": np.log1p(mq["us_policy_rate"] / 100) / 4,
        "piS_obs": np.log(mq["fx_uyu_usd"]).diff(), "dm_obs": sa["m1_prime_eom"].diff(),
        "dys_obs": np.log(quarterly["partner_gdp"]).diff(), "pis_obs": np.log(mq["partner_cpi_usd"]).diff(),
        "pFs_obs": np.log(mq["import_prices_usd"] / mq["partner_cpi_usd"]),
        "pCLs_obs": np.log(mq["pcl_star_usd"] / mq["partner_cpi_usd"]),
        "pCos_obs": np.log(mq["pco_star_usd"] / mq["partner_cpi_usd"]),
        "R_splice_obs": np.log1p(mq["rate_policy"] / 100) / 4,
    }).loc[SAMPLE[0]:SAMPLE[1]]
    require(obs.index[0] == pd.Period(SAMPLE[0], "Q"), "DSGE data: sample start missing")
    means = obs.mean()
    demeaned = obs - means

    fva_rel = seasonally_adjust(np.log(mq["cpi_fva"] / mq["cpi_headline"])).loc[SAMPLE[0]:SAMPLE[1]]
    star_gdp = detrend(np.log(quarterly["partner_gdp"]).loc[SAMPLE[0]:SAMPLE[1]])
    gov = detrend(sa["cons_gov"].loc[SAMPLE[0]:SAMPLE[1]])
    processes = {
        "Rs": ar1(demeaned["Rs_obs"]), "pis": ar1(demeaned["pis_obs"]), "ys": ar1(star_gdp),
        "pFs": ar1(demeaned["pFs_obs"]), "pCLs": ar1(demeaned["pCLs_obs"]), "pCos": ar1(demeaned["pCos_obs"]),
        "g": ar1(gov), "pFVA": ar1(detrend(fva_rel)),
    }
    steady = {
        "abar": float(np.exp(means["dy_obs"])), "pibar": float(np.exp(means["pi_obs"])),
        "pisbar": float(np.exp(means["pis_obs"])), "Rbar_data": float(np.exp(means["R_obs"])),
        "Rsbar_data": float(np.exp(means["Rs_obs"])),
        **export_shares_of_gdp(),
    }
    domestic = ["dy_obs", "dc_obs", "di_obs", "dg_obs", "dx_obs", "pi_obs", "piH_obs", "piF_obs", "piCL_obs",
                "piFVA_obs", "dw_obs", "R_obs", "piS_obs", "dm_obs", "R_splice_obs"]
    me_sd = {name: float(np.sqrt(ME_VARIANCE_SHARE * demeaned[name].var())) for name in domestic}
    return demeaned, {"processes": processes, "steady": steady, "means": means.to_dict()}, me_sd


def write_matlab(demeaned: pd.DataFrame, calib: dict, me_sd: dict) -> None:
    DYNARE_COMMON.mkdir(parents=True, exist_ok=True)
    # one data file per policy-rate variant: R_obs = T-bill yield (baseline) or regime splice (robustness)
    variants = {"observables_tbill.m": demeaned.drop(columns="R_splice_obs"),
                "observables_splice.m": demeaned.drop(columns="R_obs").rename(columns={"R_splice_obs": "R_obs"})}
    for filename, frame in variants.items():
        lines = ["% Generated by src/04_dsge_data.py: demeaned quarterly observables, "
                 f"{frame.index[0]} to {frame.index[-1]} (NaN = missing)."]
        for column in frame.columns:
            values = "; ".join("NaN" if pd.isna(v) else f"{v:.10g}" for v in frame[column])
            lines.append(f"{column} = [{values}];")
        (DYNARE_COMMON / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")

    shares = json.loads((OUTPUT / "data" / "build_checks.json").read_text())["cpi_group_shares_pct"]["base2010"]
    o_cx = shares["cpi_core_x"] / 100
    o_cd = (shares["cpi_h"] + shares["cpi_cl"]) / shares["cpi_core_x"]
    o_cl = shares["cpi_cl"] / (shares["cpi_h"] + shares["cpi_cl"])
    (DYNARE_COMMON / "cpi_weights.inc").write_text(
        "// Generated by src/04_dsge_data.py from the rebuilt base-2010 CPI basket "
        "(paper: oCX 0.7171, oCD 0.6425, oCL 0.2031).\n"
        f"oCX = {o_cx:.4f}; oCD = {o_cd:.4f}; oCL = {o_cl:.4f};\n", encoding="utf-8")

    rho_ys, sd_ys = calib["processes"]["ys"]
    rho_pis, sd_pis = calib["processes"]["pis"]
    gm = ["// Generated by src/04_dsge_data.py for the Gali-Monacelli benchmark.",
          f"alphaO = {shares['cpi_f'] / 100:.4f};  // openness = imported-goods (F) share of the CPI basket",
          f"rho_ys = {rho_ys:.6f}; sd_ys = {sd_ys:.6f}; rho_pis = {rho_pis:.6f}; sd_pis = {sd_pis:.6f};"]
    gm += [f"me_{name} = {me_sd[name]:.8f};" for name in ("dy_obs", "pi_obs", "piH_obs", "R_obs", "piS_obs")]
    (DYNARE_COMMON / "gm_calibration.inc").write_text("\n".join(gm) + "\n", encoding="utf-8")

    params = ["// Generated by src/04_dsge_data.py: data-based calibration (Basal et al. Annex C.3-C.4 analogue)."]
    for name, (rho, sd) in calib["processes"].items():
        params += [f"rho_{name} = {rho:.6f};", f"sd_{name} = {sd:.6f};"]
    for name, value in calib["steady"].items():
        params.append(f"{name} = {value:.8f};")
    for name, value in me_sd.items():
        params.append(f"me_{name} = {value:.8f};")
    (DYNARE_COMMON / "calibration_data.inc").write_text("\n".join(params) + "\n", encoding="utf-8")


def main() -> int:
    demeaned, calib, me_sd = build()
    write_matlab(demeaned, calib, me_sd)
    (OUTPUT / "dsge").mkdir(parents=True, exist_ok=True)
    demeaned.to_csv(OUTPUT / "dsge" / "observables_demeaned.csv")
    summary = {"sample": [str(demeaned.index[0]), str(demeaned.index[-1])], "n_quarters": len(demeaned),
               "missing_by_observable": demeaned.isna().sum().to_dict(), **calib, "measurement_error_sd": me_sd}
    (OUTPUT / "dsge" / "data_calibration.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("sample", "n_quarters")}), calib["steady"])
    print({k: tuple(round(x, 3) for x in v) for k, v in calib["processes"].items()})
    print({k: v for k, v in summary["missing_by_observable"].items() if v})
    return 0


if __name__ == "__main__":
    sys.exit(main())
