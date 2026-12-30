"""Stage 7b: stability of the log-level SVARs, and the same sign-restricted SVAR in first differences.

`stability.csv`: largest root of each log-level specification, and the share of bootstrap refits with a root above 1.
`differenced_var.csv`: responses to the risk-premium and monetary shocks when prices, activity, commodity prices and
the exchange rate enter in monthly log changes (interest rates stay in levels, no trend). Responses are cumulated
back to levels, and the sign restrictions apply to those levels, as in the baseline.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import var_tools as vt  # noqa: E402
from lib.common import CONFIG, OUTPUT, require  # noqa: E402

OUT = OUTPUT / "svar"
RATES = ("us_rate", "rate")
MONTHS = (6, 12, 24)
QUANTILES = {"p16": 0.16, "median": 0.5, "p84": 0.84}


def load_svar_stage():
    """src/07_svar.py has a name that `import` cannot take."""
    spec = importlib.util.spec_from_file_location("svar_stage", Path(__file__).with_name("07_svar.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def specifications(stage, cfg: dict, lags: dict) -> dict:
    """The log-level specifications of src/07_svar.py: tag -> (data, lags, impulse dummies)."""
    base = stage.build_dataset(cfg, cfg["sample"]["start"])
    chosen = lags[cfg["lag_criterion"]]
    specs = {"baseline": (base, chosen, None)}
    if lags["bic"] != chosen:
        specs["bic_lags"] = (base, lags["bic"], None)
    specs["post2007"] = (stage.build_dataset(cfg, cfg["robustness_start"]), chosen, None)
    specs["dummies_2008q4"] = (base, chosen, stage.impulse_dummies(base.index, cfg["outlier_dummy_months"]))
    specs["tbill_rate"] = (stage.build_dataset(cfg, cfg["tbill_start"], "rate_tbill"), chosen, None)
    return specs


def difference(frame: pd.DataFrame) -> pd.DataFrame:
    out = frame.copy()
    levels = [c for c in frame if c not in RATES]
    out[levels] = out[levels].diff()
    return out.iloc[1:]


def cumulate(irf: np.ndarray, names: list[str]) -> np.ndarray:
    """Turn responses of monthly changes into responses of levels; interest rates already are levels."""
    out = irf.copy()
    columns = [i for i, name in enumerate(names) if name not in RATES]
    out[:, columns] = np.cumsum(out[:, columns], axis=0)
    return out


def identify(fit: vt.VarFit, cfg: dict, rng: np.random.Generator) -> np.ndarray | None:
    """Like identify_sign in src/07_svar.py, with the restrictions on cumulated responses."""
    chol, nf = vt.cholesky_impact(fit.sigma), fit.n_foreign
    for _ in range(cfg["rotations_per_draw"]):
        impact = vt.random_domestic_rotation(chol, nf, rng)
        short = cumulate(vt.companion_irf(fit.coefs, impact, cfg["sign_horizons"]), fit.names)
        match = vt.match_signs(short, cfg["sign_restrictions"], fit.names, nf, cfg["sign_horizons"])
        if match is not None:
            return np.column_stack([impact[:, :nf]] + [impact[:, col] * flip for col, flip in match])
    return None


def stability(specs: dict, cfg: dict) -> pd.DataFrame:
    rows = []
    for tag, (frame, lags, exog) in specs.items():
        fit = vt.fit_block_var(frame, lags, len(cfg["foreign"]), cfg["trend"], exog)
        rng = np.random.default_rng(cfg["seed"])
        roots = [vt.largest_root(b.coefs) for b in vt.bootstrap_samples(fit, frame, cfg["bootstrap_draws"], rng, cfg["trend"])]
        rows.append(dict(specification=tag, lags=lags, largest_root=vt.largest_root(fit.coefs),
                         explosive_share=float(np.mean(np.array(roots) > 1)), draws=len(roots)))
    return pd.DataFrame(rows)


def differenced(frame: pd.DataFrame, lags: int, cfg: dict) -> tuple[pd.DataFrame, dict]:
    data, names, nf = difference(frame), list(frame.columns), len(cfg["foreign"])
    fit = vt.fit_block_var(data, lags, nf, trend=False)
    rng = np.random.default_rng(cfg["seed"])
    shocks = list(cfg["sign_restrictions"])
    cpi, rate, fx = (names.index(v) for v in ("cpi", "rate", "fx"))
    premium, monetary = nf + shocks.index("risk_premium"), nf + shocks.index("monetary")
    draws, explosive = [], 0
    for boot in vt.bootstrap_samples(fit, data, cfg["bootstrap_draws"], rng, trend=False):
        explosive += vt.largest_root(boot.coefs) > 1
        impact = identify(boot, cfg, rng)
        if impact is None:
            continue
        irf = cumulate(vt.companion_irf(boot.coefs, impact, max(MONTHS)), names)
        for h in MONTHS:
            draws.append(dict(horizon=h, cpi=irf[h, cpi, premium] / irf[0, fx, premium],
                              fx=irf[h, fx, premium] / irf[0, fx, premium],
                              ratio=irf[h, cpi, premium] / irf[h, fx, premium],
                              monetary_cpi=irf[h, cpi, monetary] / irf[0, rate, monetary]))
    draws = pd.DataFrame(draws)
    accepted = int((draws.horizon == MONTHS[0]).sum())
    require(accepted >= cfg["min_accepted_draws"], f"differenced VAR: only {accepted} admissible draws")
    rows = [dict(measure=m, horizon=h, **{k: float(sub[m].quantile(q)) for k, q in QUANTILES.items()})
            for h, sub in draws.groupby("horizon") for m in ("cpi", "fx", "ratio", "monetary_cpi")]
    meta = {"lags": lags, "largest_root": vt.largest_root(fit.coefs), "accepted": accepted,
            "explosive_share": explosive / cfg["bootstrap_draws"], "draws": cfg["bootstrap_draws"], "n_obs": len(fit.residuals)}
    return pd.DataFrame(rows), meta


def main() -> int:
    stage = load_svar_stage()
    cfg = yaml.safe_load((CONFIG / "svar.yaml").read_text(encoding="utf-8"))
    choice = json.loads((OUT / "svar_meta.json").read_text(encoding="utf-8"))["lag_choice"]
    specs = specifications(stage, cfg, choice)
    table = stability(specs, cfg)
    responses, meta = differenced(specs["baseline"][0], specs["baseline"][1], cfg)
    table.to_csv(OUT / "stability.csv", index=False)
    responses.to_csv(OUT / "differenced_var.csv", index=False)
    (OUT / "differenced_var_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(table.round(3).to_string(index=False), responses.round(3).to_string(index=False), meta, sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
