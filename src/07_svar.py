"""Stage 7: small open-economy SVAR (monthly) with foreign-block exogeneity.

Prices, activity and the exchange rate enter in monthly log changes and interest rates in levels; responses are
cumulated back to levels, and the sign restrictions apply to those levels. The `log_levels` variant estimates the
same model in log levels around a linear trend. svar_meta.json records the largest root of every variant.

Identification: (i) Cholesky with foreign block first, (ii) Galí–Monacelli sign restrictions on the
domestic block (Rubio-Ramírez, Waggoner and Zha 2010 rotations of the domestic Cholesky columns).
Bands: residual bootstrap. Outputs in output/svar/ and report/figures/svar_*.png.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from statsmodels.tsa.seasonal import STL

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import var_tools as vt  # noqa: E402
from lib.common import CONFIG, OUTPUT, PROCESSED, require  # noqa: E402
from lib.plotting import SERIES, apply_style, plt, save  # noqa: E402

OUT = OUTPUT / "svar"
RATES = ("us_rate", "rate")  # enter in levels in every variant
QUANTILES = {"p05": 0.05, "p16": 0.16, "median": 0.5, "p84": 0.84, "p95": 0.95}


def seasonal_adjust_monthly(log_level: pd.Series) -> pd.Series:
    clean = log_level.dropna()
    fit = STL(clean.to_numpy(), period=12, robust=True).fit()
    return pd.Series(clean.to_numpy() - fit.seasonal, index=clean.index)


def build_dataset(cfg: dict, start: str, rate_column: str = "rate_call", levels: bool = False) -> pd.DataFrame:
    m = pd.read_csv(PROCESSED / "monthly.csv", index_col="date", parse_dates=True)
    frame = pd.DataFrame({
        "foreign_activity": 100 * np.log(m["partner_activity"]),
        "us_rate": m["us_policy_rate"],
        "commodity_prices": 100 * np.log(m["export_prices_usd"]),
        "activity": 100 * seasonal_adjust_monthly(np.log(m["ip_manuf"])),
        "cpi": 100 * seasonal_adjust_monthly(np.log(m["cpi_headline"])),
        "rate": m[rate_column],
        "fx": 100 * np.log(m["fx_uyu_usd"]),
    })
    if not levels:
        changes = [c for c in frame if c not in RATES]
        frame[changes] = frame[changes].diff()
    frame = frame.loc[start:cfg["sample"]["end"]]
    if not levels and frame.iloc[0].isna().any():  # export prices start in January 2005, so their first change is February
        frame = frame.iloc[1:]
    require(not frame.isna().any().any(), f"SVAR data has gaps:\n{frame.isna().sum()}")
    return frame[cfg["foreign"] + cfg["domestic"]]


def level_irf(fit: vt.VarFit, impact: np.ndarray, horizon: int, levels: bool) -> np.ndarray:
    """Responses of the (log) levels: responses of monthly changes are cumulated, interest rates already are levels."""
    irf = vt.companion_irf(fit.coefs, impact, horizon)
    return irf if levels else vt.cumulate(irf, [i for i, name in enumerate(fit.names) if name not in RATES])


def identify_sign(fit: vt.VarFit, cfg: dict, rng: np.random.Generator, levels: bool) -> np.ndarray | None:
    """Return a full impact matrix with domestic columns ordered as cfg['sign_restrictions'], or None."""
    chol = vt.cholesky_impact(fit.sigma)
    nf = fit.n_foreign
    for _ in range(cfg["rotations_per_draw"]):
        impact = vt.random_domestic_rotation(chol, nf, rng)
        short = level_irf(fit, impact, cfg["sign_horizons"], levels)
        assignment = vt.match_signs(short, cfg["sign_restrictions"], fit.names, nf, cfg["sign_horizons"])
        if assignment is not None:
            return np.column_stack([impact[:, :nf]] + [impact[:, col] * flip for col, flip in assignment])
    return None


def summarise(draws: np.ndarray, shocks: list[str], names: list[str]) -> pd.DataFrame:
    """draws: (D, H+1, n_vars, n_shocks) -> long table of quantiles."""
    rows = []
    for s, shock in enumerate(shocks):
        for v, var in enumerate(names):
            values = draws[:, :, v, s]
            q = {k: np.nanquantile(values, p, axis=0) for k, p in QUANTILES.items()}
            for h in range(values.shape[1]):
                rows.append(dict(shock=shock, variable=var, horizon=h, **{k: q[k][h] for k in q}))
    return pd.DataFrame(rows)


def normalise(irf: np.ndarray, names: list[str], shock_cols: dict[str, int], scale: dict[str, tuple[str, float]]) -> np.ndarray:
    """Rescale each named shock so that `variable` moves by `size` on impact."""
    out = irf.copy()
    for shock, col in shock_cols.items():
        var, size = scale[shock]
        out[:, :, col] *= size / irf[0, names.index(var), col]
    return out


def impulse_dummies(index: pd.DatetimeIndex, months: list[str]) -> np.ndarray:
    """One column per month, 1 in that month and 0 elsewhere."""
    missing = [m for m in months if pd.Timestamp(m) not in index]
    require(not missing, f"dummy months outside the SVAR sample: {missing}")
    return np.column_stack([(index == pd.Timestamp(m)).astype(float) for m in months])


def run(frame: pd.DataFrame, cfg: dict, lags: int, tag: str, exog: np.ndarray | None = None,
        levels: bool = False) -> dict:
    rng = np.random.default_rng(cfg["seed"])
    nf, names, horizon = len(cfg["foreign"]), list(frame.columns), cfg["horizon"]
    trend = levels  # a trend in levels is a constant in changes
    fit = vt.fit_block_var(frame, lags, nf, trend, exog)
    dom_shocks = list(cfg["sign_restrictions"])
    n = len(names)
    scale = {"monetary": ("rate", 1.0), "risk_premium": ("fx", 1.0), "exchange_rate": ("fx", 1.0)}

    chol_cols = {"monetary": names.index("rate"), "exchange_rate": names.index("fx")}
    sign_cols = {s: nf + i for i, s in enumerate(dom_shocks)}
    chol_draws, sign_draws, chol_fevd, sign_fevd, accepted, explosive = [], [], [], [], 0, 0
    for boot in vt.bootstrap_samples(fit, frame, cfg["bootstrap_draws"], rng, trend):
        explosive += vt.largest_root(boot.coefs) > 1
        irf_c = level_irf(boot, vt.cholesky_impact(boot.sigma), horizon, levels)
        chol_fevd.append(vt.fevd(irf_c))
        chol_draws.append(normalise(irf_c, names, chol_cols, scale))
        impact = identify_sign(boot, cfg, rng, levels)
        if impact is None:
            continue
        accepted += 1
        irf_s = level_irf(boot, impact, horizon, levels)
        sign_fevd.append(vt.fevd(irf_s))
        sign_draws.append(normalise(irf_s, names, {k: v for k, v in sign_cols.items() if k in scale}, scale))
    require(accepted >= cfg["min_accepted_draws"],
            f"{tag}: only {accepted} of {cfg['bootstrap_draws']} bootstrap draws found an admissible rotation")

    chol_draws, sign_draws = np.array(chol_draws), np.array(sign_draws)
    chol_names = [f"foreign_{x}" for x in cfg["foreign"]] + [f"chol_{x}" for x in cfg["domestic"]]
    sign_names = [f"foreign_{x}" for x in cfg["foreign"]] + dom_shocks
    irf_chol = summarise(chol_draws, chol_names, names)
    irf_sign = summarise(sign_draws, sign_names, names)

    pt_rows = []
    for ident, draws, cols in (("sign", sign_draws, {"risk_premium": sign_cols["risk_premium"], "monetary": sign_cols["monetary"]}),
                               ("cholesky", chol_draws, {"exchange_rate": chol_cols["exchange_rate"], "monetary": chol_cols["monetary"]})):
        for shock, col in cols.items():
            for h in cfg["pass_through_horizons"]:
                cpi, fx = draws[:, h, names.index("cpi"), col], draws[:, h, names.index("fx"), col]
                ratio = cpi / fx
                # A ratio is pass-through only while the peso is still weaker than before the shock.
                pt_rows.append(dict(identification=ident, shock=shock, horizon=h,
                                    **{k: float(np.nanquantile(ratio, p)) for k, p in QUANTILES.items()},
                                    fx_median=float(np.median(fx)), cpi_median=float(np.median(cpi)),
                                    depreciated_share=float(np.mean(fx > 0))))
    fevd_rows = []
    for ident, shares, shock_names in (("cholesky", np.array(chol_fevd), chol_names), ("sign", np.array(sign_fevd), sign_names)):
        for h in cfg["pass_through_horizons"]:
            for s, shock in enumerate(shock_names):
                vals = shares[:, h, names.index("cpi"), s]
                fevd_rows.append(dict(identification=ident, horizon=h, shock=shock,
                                      **{k: float(np.nanquantile(vals, p)) for k, p in QUANTILES.items()}))

    # structural shock series on the original sample (sign: median across admissible rotations)
    chol_impact = vt.cholesky_impact(fit.sigma)
    shocks = {"chol_" + k: (np.linalg.solve(chol_impact, fit.residuals.T).T[:, col] *
                            np.sign(chol_impact[names.index(scale[k][0]), col]))
              for k, col in chol_cols.items()}
    rot_shocks = []
    for _ in range(200):
        impact = identify_sign(fit, cfg, rng, levels)
        if impact is not None:
            rot_shocks.append(np.linalg.solve(impact, fit.residuals.T).T)
    require(len(rot_shocks) >= 50, f"{tag}: too few admissible rotations on the original sample")
    median_shocks = np.median(np.array(rot_shocks), axis=0)
    for shock, col in sign_cols.items():
        shocks["sign_" + shock] = median_shocks[:, col]
    shock_frame = pd.DataFrame(shocks, index=fit.index)
    shock_frame.index.name = "date"

    return dict(irf_chol=irf_chol, irf_sign=irf_sign, pass_through=pd.DataFrame(pt_rows), fevd=pd.DataFrame(fevd_rows),
                shocks=shock_frame, accepted=accepted, lags=lags, n_obs=len(fit.residuals),
                largest_root=vt.largest_root(fit.coefs), explosive_share=float(explosive / cfg["bootstrap_draws"]),
                sample=[str(frame.index[0].date()), str(frame.index[-1].date())])


def plot_irfs(table: pd.DataFrame, shocks: list[str], cfg: dict, title: str, name: str) -> str:
    apply_style()
    variables = cfg["domestic"]
    fig, axes = plt.subplots(len(shocks), len(variables), figsize=(11, 2.3 * len(shocks)), sharex=True)
    for i, shock in enumerate(shocks):
        for j, var in enumerate(variables):
            ax = axes[i, j]
            sub = table[(table.shock == shock) & (table.variable == var)]
            ax.fill_between(sub.horizon, sub.p05, sub.p95, color=SERIES[0], alpha=0.12, lw=0)
            ax.fill_between(sub.horizon, sub.p16, sub.p84, color=SERIES[0], alpha=0.25, lw=0)
            ax.plot(sub.horizon, sub["median"], color=SERIES[0])
            ax.axhline(0, color="#666666", lw=0.8)
            if i == 0:
                ax.set_title(cfg["labels"][var], loc="left")
            if j == 0:
                ax.set_ylabel(shock.replace("_", " "))
    fig.suptitle(title, x=0.01, ha="left", fontsize=10)
    return save(fig, name)


def main() -> int:
    cfg = yaml.safe_load((CONFIG / "svar.yaml").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    frame = build_dataset(cfg, cfg["sample"]["start"])
    criteria = vt.information_criteria(frame, cfg["max_lags"], len(cfg["foreign"]), trend=False)
    choice = {c: int(criteria[c].idxmin()) for c in ("aic", "bic", "hq")}
    criteria.to_csv(OUT / "lag_selection.csv")
    lags = choice[cfg["lag_criterion"]]

    results = {"baseline": run(frame, cfg, lags, "baseline")}
    if choice["bic"] != lags:
        results["bic_lags"] = run(frame, cfg, choice["bic"], "bic_lags")
    results["post2007"] = run(build_dataset(cfg, cfg["robustness_start"]), cfg, lags, "post2007")
    # October 2008 is a 3-6 s.d. outlier in several identified shocks; dummies take 2008Q4 out of identification
    results["dummies_2008q4"] = run(frame, cfg, lags, "dummies_2008q4",
                                    impulse_dummies(frame.index, cfg["outlier_dummy_months"]))
    # IMF publishes no T-bill yield for Nov-2008, so this variant starts in Dec-2008 (no interpolation)
    results["tbill_rate"] = run(build_dataset(cfg, cfg["tbill_start"], "rate_tbill"), cfg, lags, "tbill_rate")

    results["log_levels"] = run(build_dataset(cfg, cfg["sample"]["start"], levels=True), cfg, cfg["log_level_lags"],
                                "log_levels", levels=True)

    meta = {"lag_choice": choice, "lags_used": lags}
    for tag, res in results.items():
        folder = OUT / tag
        folder.mkdir(exist_ok=True)
        for key in ("irf_chol", "irf_sign", "pass_through", "fevd"):
            res[key].to_csv(folder / f"{key}.csv", index=False)
        res["shocks"].to_csv(folder / "structural_shocks.csv")
        meta[tag] = {k: res[k] for k in ("accepted", "lags", "n_obs", "sample", "largest_root", "explosive_share")}
    (OUT / "svar_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    base = results["baseline"]
    plot_irfs(base["irf_sign"], list(cfg["sign_restrictions"]), cfg,
              "SVAR, sign restrictions: domestic responses (68% and 90% bootstrap bands; monetary = +1 pp, risk premium = +1% depreciation)",
              "svar_irf_sign.png")
    plot_irfs(base["irf_chol"], ["chol_rate", "chol_fx"], cfg,
              "SVAR, Cholesky: rate (+1 pp) and exchange-rate (+1%) shocks", "svar_irf_cholesky.png")
    print(json.dumps(meta, indent=2))
    print(base["pass_through"].round(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
