"""Derived series: splices, trade weights, partner aggregates and the policy-rate splice."""

from __future__ import annotations

import numpy as np
import pandas as pd
import yaml

from .common import CONFIG, require


def load_regimes() -> list[dict]:
    return yaml.safe_load((CONFIG / "regimes.yaml").read_text(encoding="utf-8"))["regimes"]


def link_by_growth(old: pd.Series, new: pd.Series, link_period) -> pd.Series:
    """Use `old` up to link_period, then `new` rescaled so the two coincide at link_period."""
    require(link_period in old.index and link_period in new.index, f"link_by_growth: {link_period} missing")
    scaled = new * (old.loc[link_period] / new.loc[link_period])
    combined = pd.concat([old.loc[old.index < link_period], scaled.loc[scaled.index >= link_period]])
    require(combined.index.is_unique, "link_by_growth: duplicated periods")
    return combined


def export_shares(exports_by_country: pd.DataFrame, partners: dict[str, str]) -> pd.DataFrame:
    """Annual export shares of each partner (among the listed partners), applied with a one-year lag."""
    columns = {code: exports_by_country[label] for code, label in partners.items()}
    annual = pd.DataFrame(columns).groupby(lambda d: d.year).sum(min_count=12)
    complete = annual.dropna()
    shares = complete.div(complete.sum(axis=1), axis=0)
    shares.index = shares.index + 1  # previous-year weights, as in Basal et al. (2016)
    return shares


def weighted_growth_index(levels: pd.DataFrame, shares_by_year: pd.DataFrame, period_year) -> pd.Series:
    """Index from share-weighted log growth; partners with missing growth are dropped and weights renormalised."""
    growth = np.log(levels).diff()
    out = {}
    for period, row in growth.iterrows():
        year = period_year(period)
        if year not in shares_by_year.index:
            continue
        weights = shares_by_year.loc[year, row.index]
        available = row.notna() & weights.notna()
        if not available.any():
            continue
        w = weights[available] / weights[available].sum()
        out[period] = float((row[available] * w).sum())
    log_index = pd.Series(out).sort_index().cumsum()
    return 100 * np.exp(log_index - log_index.iloc[0])


def usd_prices(cpi: pd.DataFrame, fx_per_usd: pd.DataFrame) -> pd.DataFrame:
    """Local CPI converted to USD (CPI / local-currency-per-USD); the US CPI is already in USD."""
    out = {}
    for code in cpi.columns:
        out[code] = cpi[code] if code == "US" else cpi[code] / fx_per_usd[code]
    return pd.DataFrame(out)


def geometric_mix(prices: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    total = sum(weights.values())
    log_mix = sum(np.log(prices[name]) * w / total for name, w in weights.items())
    return np.exp(log_mix)


def policy_rate_splice(call: pd.Series, tbill: pd.Series) -> tuple[pd.Series, pd.DataFrame]:
    """Call rate in rate-target regimes, T-bill yield in money-aggregate regimes; reports level jumps."""
    pieces, jumps = [], []
    for regime in load_regimes():
        if regime.get("policy_instrument") not in ("rate", "aggregates"):
            continue
        start = pd.Timestamp(regime["start"])
        end = pd.Timestamp(regime["end"]) if regime.get("end") else call.index.max()
        source = call if regime["policy_instrument"] == "rate" else tbill
        pieces.append(source.loc[start:end])
        if start in call.index and start in tbill.index:
            jumps.append(dict(date=start.strftime("%Y-%m"), regime=regime["name"],
                              call=call.loc[start], tbill=tbill.loc[start],
                              gap_tbill_minus_call=tbill.loc[start] - call.loc[start]))
    spliced = pd.concat(pieces)
    require(spliced.index.is_unique, "policy splice: regimes overlap")
    return spliced.rename("rate_policy"), pd.DataFrame(jumps)


def to_quarterly(monthly: pd.DataFrame, how: str = "mean") -> pd.DataFrame:
    """Quarterly average (or end) of monthly data; quarters with fewer than 3 months are dropped."""
    grouped = monthly.groupby(monthly.index.to_period("Q"))
    counts = grouped.count()
    values = grouped.mean() if how == "mean" else grouped.last()
    return values.where(counts == 3)
