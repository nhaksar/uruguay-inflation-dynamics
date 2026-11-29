"""Rebuild CPI group indices (core, tradable, non-tradable, FVA, CL, F, H) and validate them."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .common import OUTPUT, require
from .cpi_aggregate import aggregate, chain, group_indices, group_weights, recover_base1997_weights
from .cpi_classify import apply_rules, classify_base2022_official, score_rules_on_base2022
from .cpi_items import parse_base1997, parse_base2010, parse_base2022
from .parsers_domestic import cpi_core_ine, cpi_headline

MAX_MONTHLY_GAP_PP = 0.05  # tolerance for re-aggregated vs published monthly inflation


def _monthly_inflation(index: pd.Series) -> pd.Series:
    return 100 * np.log(index).diff()


def _reaggregation_error(indices: pd.DataFrame, weights: pd.Series, leaves: list[str]) -> float:
    rebuilt = aggregate(indices, weights, leaves)
    return float((_monthly_inflation(rebuilt) - _monthly_inflation(indices["GENERAL"])).abs().max())


def _ipom_tradables() -> pd.DataFrame:
    from .common import read_sheet
    sheet = read_sheet("bcu/datos_graficos_IPOM_2026_III.xlsm", "G27.IPCX_TX_NTX")
    header = sheet.index[sheet.iloc[:, 0].astype(str) == "Fecha"][0]
    body = sheet.iloc[header + 1:, :4].dropna()
    body.columns = ["date", "tx_bcu", "ntx_bcu", "ipcx_bcu"]
    return body.set_index(pd.to_datetime(body["date"])).drop(columns="date").astype(float)


def build_cpi() -> tuple[pd.DataFrame, dict]:
    items97, idx97 = parse_base1997()
    items10, idx10 = parse_base2010()
    items22, idx22 = parse_base2022()

    weights97, weight_fit = recover_base1997_weights(items97, idx97)
    classes97 = apply_rules(items97, "base1997")
    classes10 = apply_rules(items10, "base2010")
    groups22 = classify_base2022_official(items22)
    confusion, mismatches = score_rules_on_base2022(items22)

    weights10 = items10.loc[classes10.index, "weight"]
    weights22 = items22.loc[groups22.index, "weight"]
    checks = {
        "base1997_reaggregation_max_pp": _reaggregation_error(idx97, weights97, list(weights97.index)),
        "base2010_reaggregation_max_pp": _reaggregation_error(idx10, weights10, list(weights10.index)),
        "base2022_reaggregation_max_pp": _reaggregation_error(idx22, weights22, list(weights22.index)),
        "base1997_weight_fit_max_abs_index_points": float(weight_fit["max_abs_error"].max()),
        "rules_vs_ine_mismatch_weight_pct": float(100 * mismatches["weight"].sum()),
    }
    for key in ("base1997_reaggregation_max_pp", "base2010_reaggregation_max_pp", "base2022_reaggregation_max_pp"):
        require(checks[key] < MAX_MONTHLY_GAP_PP, f"CPI rebuild: {key} = {checks[key]:.4f} pp exceeds tolerance")

    segments = [group_indices(idx97, weights97, classes97["group"]),
                group_indices(idx10, weights10, classes10["group"]),
                group_indices(idx22, weights22, groups22)]
    chained = chain(segments)

    headline = cpi_headline()
    gap_headline = (_monthly_inflation(chained["cpi_all_items"]) - _monthly_inflation(headline)).dropna()
    checks["all_items_vs_headline_max_pp"] = float(gap_headline.abs().max())
    require(checks["all_items_vs_headline_max_pp"] < MAX_MONTHLY_GAP_PP, "CPI rebuild: all-items index drifts from INE headline")

    official = cpi_core_ine()
    gap_core = (_monthly_inflation(chained["cpi_core_x"]) - _monthly_inflation(official["cpi_core_ine_vfcta"])).dropna()
    checks["core_x_vs_ine_vfcta_max_pp"] = float(gap_core.abs().max())
    require(checks["core_x_vs_ine_vfcta_max_pp"] < MAX_MONTHLY_GAP_PP, "CPI rebuild: core drifts from INE VFCTA")

    yoy = 100 * (chained / chained.shift(12) - 1)
    ipom = _ipom_tradables()
    comparison = pd.DataFrame({"tx_rebuilt": yoy["cpi_tradable"], "ntx_rebuilt": yoy["cpi_nontradable"],
                               "ipcx_rebuilt": yoy["cpi_core_x"]}).join(ipom, how="inner")
    for ours, theirs in (("tx_rebuilt", "tx_bcu"), ("ntx_rebuilt", "ntx_bcu"), ("ipcx_rebuilt", "ipcx_bcu")):
        checks[f"{ours}_vs_bcu_yoy_max_abs_pp"] = float((comparison[ours] - comparison[theirs]).abs().max())

    group_shares = pd.DataFrame({
        "base1997": group_weights(weights97, classes97["group"]),
        "base2010": group_weights(weights10, classes10["group"]),
        "base2022": group_weights(weights22, groups22),
    }) * 100

    _write_report(checks, group_shares, confusion, mismatches, comparison, weight_fit)
    classification = pd.concat([classes97.assign(base="1997", weight=weights97.reindex(classes97.index)),
                                classes10.assign(base="2010"),
                                pd.DataFrame({"name": items22.loc[groups22.index, "name"], "group": groups22,
                                              "source": "INE annex", "weight": weights22, "base": "2022"})])
    (OUTPUT / "data").mkdir(parents=True, exist_ok=True)
    classification.to_csv(OUTPUT / "data" / "cpi_item_classification.csv")
    return chained.drop(columns="cpi_all_items"), {"checks": checks, "group_shares": group_shares}


def _write_report(checks, shares, confusion, mismatches, comparison, weight_fit) -> None:
    lines = ["# CPI rebuild: validation", "",
             "Generated by `src/02_build_data.py`. All numbers are computed from the raw INE/BCU files.", "",
             "## Checks", "", "| Check | Value |", "|---|---|"]
    lines += [f"| {key} | {value:.4f} |" for key, value in checks.items()]
    lines += ["", "## Group weights (% of CPI basket)", "", shares.round(2).to_markdown(), "",
              "Basal et al. (2016) calibrate o_CX = 0.7171 (so FVA = 28.3%), o_CD = 0.6425, o_CL = 0.2031 (CPI basket 2010).", "",
              "## Rules vs INE's official base-2022 lists (weights, % of CPI)", "", confusion.to_markdown(), "",
              "Mismatched products:", "", mismatches[["name", "official", "group"]].to_markdown(), "",
              "## Rebuilt vs BCU IPOM (year-on-year %, BCU labels its TX/NTX as goods/services proxies)", "",
              comparison.round(2).to_markdown(), "",
              "## Base-1997 weight recovery: worst-fitting nodes (index points)", "",
              weight_fit.sort_values("max_abs_error", ascending=False).head(10).round(4).to_markdown(index=False)]
    (OUTPUT / "data").mkdir(parents=True, exist_ok=True)
    (OUTPUT / "data" / "cpi_validation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
