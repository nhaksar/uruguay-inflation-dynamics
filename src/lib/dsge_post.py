"""Posterior analysis helpers: Dynare prior densities, Brooks-Gelman diagnostics, shock groups."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import special, stats

PSRF_THRESHOLD = 1.1  # Gelman et al. (2014) rule of thumb; applied to every parameter and to the MPSRF

SHOCK_LABELS = {
    "e_R": "Monetary policy", "e_zeta": "Risk premium", "e_ys": "Foreign demand", "e_pCos": "Commodity prices (Co)",
    "e_pCLs": "Meat & dairy prices (CL)", "e_pFs": "Import prices (p^F*)", "e_pis": "Foreign inflation",
    "e_Rs": "Foreign interest rate", "e_muH": "Cost-push: home goods", "e_muF": "Cost-push: imports",
    "e_muCL": "Cost-push: meat & dairy", "e_v": "Preferences", "e_u": "Investment", "e_z": "Transitory TFP",
    "e_a": "Trend TFP", "e_nu": "Money demand", "e_ls": "Labour supply", "e_g": "Government spending",
    "e_pFVA": "FVA relative price", "e_yCo": "Commodity output", "e_yCL": "Meat & dairy output",
    "e_d": "Demand (IS)", "e_cp": "Cost-push (domestic)",
}
SHOCK_GROUPS = {  # analytical categories of Basal et al. (2016, Annex B.2)
    "Domestic demand": ["e_v", "e_u", "e_g", "e_d"],
    "Supply": ["e_z", "e_a", "e_ls", "e_yCo", "e_yCL"],
    "Mark-ups (cost-push)": ["e_muH", "e_muF", "e_muCL", "e_cp"],
    "Financial (risk premium)": ["e_zeta"],
    "Monetary policy": ["e_R", "e_nu"],
    "International": ["e_Rs", "e_pis", "e_ys", "e_pFs", "e_pCLs", "e_pCos"],
    "FVA prices": ["e_pFVA"],
}


def group_of(shock: str) -> str:
    return next((g for g, members in SHOCK_GROUPS.items() if shock in members), "Other")


def prior_pdf(row: pd.Series, grid: np.ndarray) -> np.ndarray:
    """Density of a Dynare prior (bayestopt_ hyperparameters p3, p4, p6, p7)."""
    shape, p3, p4, p6, p7 = int(row.prior_shape), row.p3, row.p4, row.p6, row.p7
    if shape == 1:  # beta on [p3, p4]
        return stats.beta.pdf((grid - p3) / (p4 - p3), p6, p7) / (p4 - p3)
    if shape == 2:  # gamma, shape p6, scale p7, shifted by p3
        return stats.gamma.pdf(grid - p3, p6, scale=p7)
    if shape == 3:
        return stats.norm.pdf(grid, p6, p7)
    if shape == 4:  # inverse gamma type 1: s = p6, nu = p7
        x = grid - p3
        with np.errstate(divide="ignore", invalid="ignore"):
            log_pdf = (np.log(2) - special.gammaln(p7 / 2) + (p7 / 2) * np.log(p6 / 2)
                       - (p7 + 1) * np.log(x) - p6 / (2 * x ** 2))
        return np.where(x > 0, np.exp(log_pdf), 0.0)
    if shape == 5:
        return stats.uniform.pdf(grid, p3, p4 - p3)
    raise ValueError(f"prior shape {shape} not handled")


def drop_burn_in(draws: np.ndarray, mh_drop: float) -> np.ndarray:
    """Discard the leading mh_drop share of a chain's draws, as Dynare's posterior analysis does."""
    if not 0 <= mh_drop < 1:
        raise ValueError(f"mh_drop must be in [0, 1), got {mh_drop}")
    return draws[int(round(len(draws) * mh_drop)):]


def effective_sample_size(draws: np.ndarray) -> float:
    """ESS of one chain of one parameter, using Geyer's initial positive sequence of autocorrelations."""
    centred = draws - draws.mean()
    n = len(centred)
    spectrum = np.abs(np.fft.rfft(centred, 2 * n)) ** 2
    acf = np.fft.irfft(spectrum)[:n] / (centred.var() * n)
    tau, lag = 1.0, 1
    while lag + 1 < n and acf[lag] + acf[lag + 1] > 0:
        tau += 2 * (acf[lag] + acf[lag + 1])
        lag += 2
    return n / tau


def min_ess(chains: list[np.ndarray]) -> float:
    """Smallest ESS over parameters, summed across chains (in the units of the draws given, e.g. thinned)."""
    return min(sum(effective_sample_size(c[:, j]) for c in chains) for j in range(chains[0].shape[1]))


def stage_shift(chains: list[np.ndarray], stage_draws: list[int]) -> np.ndarray:
    """Per parameter, the largest change across chains in the mean from the second-to-last to the last
    sampling stage, in units of the pooled s.d. of those two stages. Chains hold every stage, evenly thinned."""
    if len(stage_draws) < 2:
        raise ValueError("stage_shift needs at least two sampling stages")
    total = sum(stage_draws)
    shifts = []
    for chain in chains:
        rows = len(chain)
        start = int(round(rows * (total - stage_draws[-1] - stage_draws[-2]) / total))
        split = int(round(rows * (total - stage_draws[-1]) / total))
        previous, last = chain[start:split], chain[split:]
        pooled_sd = chain[start:].std(axis=0, ddof=1)
        shifts.append(np.abs(last.mean(axis=0) - previous.mean(axis=0)) / pooled_sd)
    return np.max(shifts, axis=0)


def psrf(chains: list[np.ndarray]) -> np.ndarray:
    """Gelman-Rubin potential scale reduction factor per column (chains: list of n x k arrays)."""
    m, n = len(chains), min(len(c) for c in chains)
    stacked = np.stack([c[:n] for c in chains])          # m x n x k
    chain_means = stacked.mean(axis=1)
    w = stacked.var(axis=1, ddof=1).mean(axis=0)
    b = n * chain_means.var(axis=0, ddof=1)
    var_plus = (n - 1) / n * w + b / n
    return np.sqrt(var_plus / w)


def mpsrf(chains: list[np.ndarray]) -> float:
    """Brooks and Gelman (1998) multivariate PSRF."""
    m, n = len(chains), min(len(c) for c in chains)
    stacked = np.stack([c[:n] for c in chains])
    w = np.mean([np.cov(c, rowvar=False) for c in stacked], axis=0)
    b_over_n = np.cov(stacked.mean(axis=1), rowvar=False)
    eig = np.max(np.real(np.linalg.eigvals(np.linalg.solve(w, b_over_n))))
    return float(np.sqrt((n - 1) / n + (m + 1) / m * eig))


def interval_psrf(chains: list[np.ndarray], checkpoints: int = 10) -> pd.DataFrame:
    """PSRF of each parameter on growing windows of the kept draws (Brooks-Gelman iterative view)."""
    n = min(len(c) for c in chains)
    rows = []
    for frac in np.linspace(1 / checkpoints, 1, checkpoints):
        upto = max(int(frac * n), 20)
        rows.append({"draws_per_chain": upto, "max_psrf": float(np.max(psrf([c[:upto] for c in chains]))),
                     "mpsrf": mpsrf([c[:upto] for c in chains])})
    return pd.DataFrame(rows)
