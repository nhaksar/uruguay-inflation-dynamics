"""Jordà (2005) local projections: OLS and just-identified LP-IV with Newey-West HAC covariance."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def newey_west(scores: np.ndarray, lags: int) -> np.ndarray:
    """HAC long-run covariance of moment contributions `scores` (T x k), Bartlett kernel."""
    t_obs = scores.shape[0]
    s = scores.T @ scores
    for lag in range(1, lags + 1):
        weight = 1 - lag / (lags + 1)
        gamma = scores[lag:].T @ scores[:-lag]
        s += weight * (gamma + gamma.T)
    return s / t_obs


def iv_hac(y: np.ndarray, x: np.ndarray, z: np.ndarray, lags: int) -> tuple[np.ndarray, np.ndarray]:
    """Just-identified IV (z has the same columns as x; exogenous controls appear in both). OLS if z is x."""
    t_obs = len(y)
    zx = z.T @ x / t_obs
    beta = np.linalg.solve(zx, z.T @ y / t_obs)
    resid = y - x @ beta
    s = newey_west(z * resid[:, None], lags)
    zx_inv = np.linalg.inv(zx)
    cov = zx_inv @ s @ zx_inv.T / t_obs
    return beta, cov


def build_controls(frame: pd.DataFrame, columns: list[str], lags: int) -> pd.DataFrame:
    return pd.concat({f"{c}_l{j}": frame[c].shift(j) for c in columns for j in range(1, lags + 1)}, axis=1)


def projection(outcome_level: pd.Series, horizon: int, regressors: pd.DataFrame, instruments: pd.DataFrame | None,
               controls: pd.DataFrame, hac_extra: int = 1) -> dict:
    """Estimate y_{t+h} - y_{t-1} on regressors (+controls, constant). Returns coefficients and HAC s.e."""
    dependent = outcome_level.shift(-horizon) - outcome_level.shift(1)
    data = pd.concat([dependent.rename("dep"), regressors, controls], axis=1)
    if instruments is not None:
        data = pd.concat([data, instruments.add_prefix("iv_")], axis=1)
    data = data.dropna()
    exog = np.column_stack([np.ones(len(data)), data[controls.columns].to_numpy()])
    x = np.column_stack([data[regressors.columns].to_numpy(), exog])
    z = x if instruments is None else np.column_stack([data[["iv_" + c for c in instruments.columns]].to_numpy(), exog])
    beta, cov = iv_hac(data["dep"].to_numpy(), x, z, horizon + hac_extra)
    k = regressors.shape[1]
    out = {"n_obs": len(data)}
    for j, name in enumerate(regressors.columns):
        out[name] = beta[j]
        out[f"{name}_se"] = float(np.sqrt(cov[j, j]))
    if k == 2:  # Wald test of equal coefficients across two states
        diff = beta[0] - beta[1]
        var = cov[0, 0] + cov[1, 1] - 2 * cov[0, 1]
        out["equality_p"] = float(2 * (1 - stats.norm.cdf(abs(diff) / np.sqrt(var))))
    return out
