"""Small open-economy VAR with foreign-block exogeneity, Cholesky and sign-restriction identification."""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class VarFit:
    coefs: np.ndarray        # (n, n*p) lag coefficients, [A1 A2 ... Ap]
    deterministic: np.ndarray  # (n, d) constant/trend coefficients
    sigma: np.ndarray        # (n, n) residual covariance
    residuals: np.ndarray    # (T, n)
    lags: int
    n_foreign: int
    names: list[str]
    index: pd.Index
    exog: np.ndarray | None = None  # extra deterministic columns (e.g. impulse dummies), one row per data row


def lag_matrix(data: np.ndarray, lags: int) -> np.ndarray:
    return np.hstack([data[lags - j - 1: len(data) - j - 1] for j in range(lags)])


def deterministic_terms(length: int, trend: bool) -> np.ndarray:
    columns = [np.ones(length)]
    if trend:
        columns.append(np.arange(length, dtype=float) / 100)
    return np.column_stack(columns)


def fit_block_var(frame: pd.DataFrame, lags: int, n_foreign: int, trend: bool = True,
                  exog: np.ndarray | None = None) -> VarFit:
    """OLS equation by equation; foreign equations exclude domestic lags (block exogeneity).

    `exog` adds deterministic columns (one row per row of `frame`) to every equation."""
    data = frame.to_numpy(dtype=float)
    n = data.shape[1]
    y = data[lags:]
    x_lags = lag_matrix(data, lags)
    det = estimation_deterministics(len(data), lags, trend, exog)
    coefs = np.zeros((n, n * lags))
    det_coefs = np.zeros((n, det.shape[1]))
    residuals = np.zeros_like(y)
    foreign_cols = [j * n + k for j in range(lags) for k in range(n_foreign)]
    for eq in range(n):
        cols = foreign_cols if eq < n_foreign else list(range(n * lags))
        regressors = np.hstack([x_lags[:, cols], det])
        beta, *_ = np.linalg.lstsq(regressors, y[:, eq], rcond=None)
        coefs[eq, cols] = beta[: len(cols)]
        det_coefs[eq] = beta[len(cols):]
        residuals[:, eq] = y[:, eq] - regressors @ beta
    dof = len(y) - (n * lags + det.shape[1])
    sigma = residuals.T @ residuals / dof
    return VarFit(coefs, det_coefs, sigma, residuals, lags, n_foreign, list(frame.columns), frame.index[lags:], exog)


def estimation_deterministics(n_rows: int, lags: int, trend: bool, exog: np.ndarray | None) -> np.ndarray:
    """Constant, optional trend and optional extra columns for the rows after the first `lags`."""
    det = deterministic_terms(n_rows - lags, trend)
    if exog is None:
        return det
    if len(exog) != n_rows:
        raise ValueError(f"exog has {len(exog)} rows but the data have {n_rows}")
    return np.column_stack([det, exog[lags:]])


def information_criteria(frame: pd.DataFrame, max_lags: int, n_foreign: int, trend: bool = True) -> pd.DataFrame:
    """AIC/BIC/HQ on a common estimation sample (first max_lags observations dropped for every p)."""
    rows = []
    trimmed = frame.iloc[max_lags - 1:]
    for p in range(1, max_lags + 1):
        sub = frame.iloc[max_lags - p:]
        fit = fit_block_var(sub, p, n_foreign, trend)
        t_obs, n = fit.residuals.shape
        k = np.count_nonzero(fit.coefs) + fit.deterministic.size
        logdet = np.linalg.slogdet(fit.residuals.T @ fit.residuals / t_obs)[1]
        rows.append(dict(lags=p, aic=logdet + 2 * k / t_obs, bic=logdet + np.log(t_obs) * k / t_obs,
                         hq=logdet + 2 * np.log(np.log(t_obs)) * k / t_obs))
    del trimmed
    return pd.DataFrame(rows).set_index("lags")


def companion_irf(coefs: np.ndarray, impact: np.ndarray, horizon: int) -> np.ndarray:
    """IRFs (horizon+1, n_vars, n_shocks) for impact matrix `impact` (n x n_shocks)."""
    n = coefs.shape[0]
    lags = coefs.shape[1] // n
    a = [coefs[:, j * n:(j + 1) * n] for j in range(lags)]
    out = np.zeros((horizon + 1, n, impact.shape[1]))
    out[0] = impact
    for h in range(1, horizon + 1):
        out[h] = sum(a[j] @ out[h - j - 1] for j in range(min(lags, h)))
    return out


def largest_root(coefs: np.ndarray) -> float:
    """Modulus of the largest root of the companion matrix; above 1 the VAR is explosive."""
    n, width = coefs.shape
    companion = np.zeros((width, width))
    companion[:n] = coefs
    companion[n:, :width - n] = np.eye(width - n)
    return float(np.abs(np.linalg.eigvals(companion)).max())


def cumulate(irf: np.ndarray, variables: list[int]) -> np.ndarray:
    """Running sum over horizons of the listed variables' responses (changes -> levels)."""
    out = irf.copy()
    out[:, variables] = np.cumsum(out[:, variables], axis=0)
    return out


def cholesky_impact(sigma: np.ndarray) -> np.ndarray:
    return np.linalg.cholesky(sigma)


def random_domestic_rotation(chol: np.ndarray, n_foreign: int, rng: np.random.Generator) -> np.ndarray:
    """Rotate only the domestic columns of the Cholesky factor (keeps foreign block exogenous on impact)."""
    n = chol.shape[0]
    m = n - n_foreign
    q, r = np.linalg.qr(rng.standard_normal((m, m)))
    q = q @ np.diag(np.sign(np.diag(r)))
    impact = chol.copy()
    impact[:, n_foreign:] = chol[:, n_foreign:] @ q
    return impact


def match_signs(irf: np.ndarray, restrictions: dict[str, dict[str, int]], names: list[str], n_foreign: int,
                horizons: int) -> list[tuple[int, int]] | None:
    """Assign each restricted shock to a distinct domestic column (possibly sign-flipped) meeting its signs.

    Returns [(column, flip), ...] in the order of `restrictions`, or None if no assignment exists.
    Searches every column permutation (in lexicographic order) because a greedy match can hand an
    early shock the only column that a later shock fits."""
    domestic = range(n_foreign, irf.shape[2])

    def flip_that_fits(signs: dict[str, int], col: int) -> int | None:
        return next((flip for flip in (1, -1)
                     if all(np.all(flip * irf[:horizons + 1, names.index(var), col] * sign >= 0)
                            for var, sign in signs.items())), None)

    fits = [{col: flip_that_fits(signs, col) for col in domestic} for signs in restrictions.values()]
    for columns in itertools.permutations(domestic, len(fits)):
        flips = [shock_fits[col] for shock_fits, col in zip(fits, columns)]
        if all(flip is not None for flip in flips):
            return list(zip(columns, flips))
    return None


def fevd(irf: np.ndarray) -> np.ndarray:
    """Forecast-error variance shares (horizon+1, n_vars, n_shocks) from orthogonal-shock IRFs."""
    cumulative = np.cumsum(irf ** 2, axis=0)
    total = cumulative.sum(axis=2, keepdims=True)
    return cumulative / total


def bootstrap_samples(fit: VarFit, frame: pd.DataFrame, draws: int, rng: np.random.Generator, trend: bool = True):
    """Residual bootstrap (with initial conditions held at the data) yielding re-estimated VarFits."""
    data = frame.to_numpy(dtype=float)
    n, p = data.shape[1], fit.lags
    det = estimation_deterministics(len(data), p, trend, fit.exog)
    for _ in range(draws):
        picks = rng.integers(0, len(fit.residuals), len(fit.residuals))
        shocks = fit.residuals[picks]
        sim = data.copy()
        for t in range(p, len(data)):
            lagged = np.concatenate([sim[t - j - 1] for j in range(p)])
            sim[t] = fit.coefs @ lagged + fit.deterministic @ det[t - p] + shocks[t - p]
        yield fit_block_var(pd.DataFrame(sim, index=frame.index, columns=frame.columns), p, fit.n_foreign, trend, fit.exog)
