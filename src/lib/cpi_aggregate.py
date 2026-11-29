"""Aggregate classified CPI items into group indices and chain the three INE bases.

Base 1997 publishes no weights. Its aggregates are fixed-weight (Laspeyres) averages of their
children, so each node's child weights are recovered by non-negative least squares on the
published index levels, top-down from the general index. The recovered weights are validated
by re-aggregating all leaves and comparing with INE's published general index.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import nnls

from .common import require
from .cpi_items import GENERAL

GROUP_DEFINITIONS = {
    "cpi_fva": ["FVA"],
    "cpi_cl": ["CL"],
    "cpi_f": ["F"],
    "cpi_h": ["H"],
    "cpi_tradable": ["CL", "F"],
    "cpi_nontradable": ["H"],
    "cpi_core_x": ["CL", "F", "H"],  # IPCX: CPI excluding fruit, vegetables and administered prices
    "cpi_all_items": ["FVA", "CL", "F", "H"],
}


def recover_base1997_weights(items: pd.DataFrame, indices: pd.DataFrame) -> tuple[pd.Series, pd.DataFrame]:
    """Return leaf weights in the general index and a fit report per parent node."""
    children = items.groupby("parent").groups
    leaf_weight, report = {}, []

    def descend(node: str, node_weight: float) -> None:
        kids = list(children.get(node, []))
        if not kids:
            leaf_weight[node] = node_weight
            return
        data = indices[[node] + kids].dropna()
        require(len(data) > len(kids), f"base 1997: too few months to recover weights under {node}")
        shares, _ = nnls(data[kids].to_numpy(), data[node].to_numpy())
        fitted = data[kids].to_numpy() @ shares
        report.append(dict(node=node, name=items.at[node, "name"] if node in items.index else node,
                           n_children=len(kids), share_sum=shares.sum(),
                           max_abs_error=float(np.max(np.abs(fitted - data[node]))),
                           rmse=float(np.sqrt(np.mean((fitted - data[node]) ** 2)))))
        total = shares.sum()
        require(total > 0, f"base 1997: zero weights recovered under {node}")
        for kid, share in zip(kids, shares / total):
            descend(kid, node_weight * share)

    descend(GENERAL, 1.0)
    weights = pd.Series(leaf_weight, name="weight")
    require(abs(weights.sum() - 1) < 1e-9, "base 1997: recovered weights do not sum to one")
    return weights, pd.DataFrame(report)


def aggregate(indices: pd.DataFrame, weights: pd.Series, members: list[str]) -> pd.Series:
    """Fixed-weight average of member indices (all expressed relative to the same base period)."""
    members = [m for m in members if weights.get(m, 0) > 0]
    require(members, "aggregate: no members with positive weight")
    sub = indices[members]
    require(not sub.isna().any().any(), f"aggregate: missing index values for {sub.columns[sub.isna().any()].tolist()[:5]}")
    w = weights[members]
    return (sub * w).sum(axis=1) / w.sum()


def group_indices(indices: pd.DataFrame, weights: pd.Series, groups: pd.Series) -> pd.DataFrame:
    result = {}
    for name, labels in GROUP_DEFINITIONS.items():
        members = groups.index[groups.isin(labels)].tolist()
        result[name] = aggregate(indices, weights, members)
    return pd.DataFrame(result)


def group_weights(weights: pd.Series, groups: pd.Series) -> pd.Series:
    return pd.Series({name: weights[groups.index[groups.isin(labels)]].sum()
                      for name, labels in GROUP_DEFINITIONS.items()})


def chain(segments: list[pd.DataFrame]) -> pd.DataFrame:
    """Chain-link index segments at their overlap month (last month of each earlier segment)."""
    chained = segments[0].copy()
    for segment in segments[1:]:
        link_month = segment.index[0]
        require(link_month in chained.index, f"chain: no overlap at {link_month:%Y-%m}")
        factor = chained.loc[link_month] / segment.loc[link_month]
        later = segment.loc[segment.index > link_month] * factor
        chained = pd.concat([chained, later])
    require(chained.index.is_monotonic_increasing and chained.index.is_unique, "chain: bad index")
    return chained
