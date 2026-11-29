"""Stage 2: build the monthly and quarterly analysis panels from data/raw/.

Outputs:
- data/processed/monthly.csv, data/processed/quarterly.csv
- output/data/build_checks.json (validation numbers, splice diagnostics, trade weights)
- output/data/cpi_validation.md, output/data/cpi_item_classification.csv (from the CPI rebuild)

Every column must be documented in config/series_catalog.yaml; the script fails otherwise.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import parsers_domestic as dom  # noqa: E402
from lib import parsers_external as ext  # noqa: E402
from lib.common import CONFIG, OUTPUT, PROCESSED, require  # noqa: E402
from lib.cpi_build import build_cpi  # noqa: E402
from lib.derived import (export_shares, geometric_mix, link_by_growth, policy_rate_splice,  # noqa: E402
                         to_quarterly, usd_prices, weighted_growth_index)

START_MONTH = "2000-01-01"
PARTNERS = {"BR": "Brasil", "AR": "Argentina", "US": "ESTADOS UNIDOS", "CN": "China (Continental)",
            "XM": "U.E. (UNION EUROPEA)"}


def ip_manufacturing() -> tuple[pd.Series, dict]:
    ip = dom.industrial_production()
    link = pd.Timestamp("2018-01-01")
    overlap = ip.dropna()
    corr = float(np.log(overlap).diff().corr().iloc[0, 1])
    return link_by_growth(ip["ip_b2006"].dropna(), ip["ip_b2018"].dropna(), link).rename("ip_manuf"), {
        "ip_overlap_months": int(len(overlap)), "ip_overlap_monthly_growth_corr": corr}


def trade_prices() -> tuple[pd.DataFrame, dict]:
    exp_p, imp_p = dom.export_prices(), dom.import_prices()
    values = ext.exports_by_ciiu()
    value_weights = {
        "soy": ext.select_column(values, r"^0112.*cultivos"), "rice": ext.select_column(values, r"^1531"),
        "pulp": ext.select_column(values, r"^21 22"), "meat": ext.select_column(values, r"^1511"),
        "dairy": ext.select_column(values, r"^1520"),
    }
    window = slice("2005-01-01", "2024-12-01")
    weights = {k: float(v.loc[window].mean()) for k, v in value_weights.items()}
    prices = pd.DataFrame({
        "soy": ext.select_column(exp_p, r"^0111 soja"), "rice": ext.select_column(exp_p, r"^1531"),
        "pulp": ext.select_column(exp_p, r"^2101"), "meat": ext.select_column(exp_p, r"^1511"),
        "dairy": ext.select_column(exp_p, r"^1520"),
    })
    total_exp = ext.select_column(exp_p, r"^total exportaciones")
    total_imp = ext.select_column(imp_p, r"^total importaciones")
    out = pd.DataFrame({
        "export_prices_usd": total_exp, "import_prices_usd": total_imp,
        "terms_of_trade": 100 * total_exp / total_imp,
        "pco_star_usd": geometric_mix(prices, {k: weights[k] for k in ("soy", "rice", "pulp")}),
        "pcl_star_usd": geometric_mix(prices, {k: weights[k] for k in ("meat", "dairy")}),
    })
    return out, {"commodity_value_weights_musd_avg_2005_2024": weights}


def partner_aggregates(fx: pd.DataFrame, cpi: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, dict]:
    shares = export_shares(ext.exports_by_country(), PARTNERS)
    prices_usd = usd_prices(cpi[list(PARTNERS)], fx)
    partner_cpi = weighted_growth_index(prices_usd, shares, lambda d: d.year).rename("partner_cpi_usd")
    regional = pd.DataFrame({"BR": ext.bcb_series("bcb/sgs24364_ibcbr_dessaz.json", "BR"), "AR": ext.indec_emae_sa()})
    activity = weighted_growth_index(regional, shares[["BR", "AR"]], lambda d: d.year).rename("partner_activity")

    gdp_levels = ext.oecd_gdp_levels().rename(columns={"USA": "US", "BRA": "BR", "ARG": "AR"})
    gdp_levels["XM"] = ext.ecb_euro_area_gdp()
    china_growth = ext.oecd_china_growth() / 100
    gdp_levels["CN"] = np.exp(np.log1p(china_growth).cumsum())  # level up to a constant; growth is what enters
    partner_gdp = weighted_growth_index(gdp_levels[list(PARTNERS)], shares, lambda q: q.year).rename("partner_gdp")
    return pd.concat([partner_cpi, activity], axis=1), partner_gdp, {"export_shares_prev_year": shares.round(4).to_dict()}


def national_accounts() -> tuple[pd.DataFrame, dict]:
    old = dom.national_accounts_base2005("bcu/cn_base2005_cuadro_110t_gasto_k.xls")
    new = dom.national_accounts_base2016("bcu/cn_base2016_gasto_k.xlsx")
    link = pd.Period("2016Q1", freq="Q")
    mapping = {"gdp": r"^b 1b", "cons_private": r"^p 3a ", "cons_gov": r"^p 3b ", "gfcf": r"^p 51 ",
               "exports": r"^p 6 ", "imports": r"^p 7 "}
    out, diag = {}, {}
    for name, pattern in mapping.items():
        # imports are published with a negative sign ("(-) Importaciones")
        a, b = dom.pick(old, pattern).dropna().abs(), dom.pick(new, pattern).dropna().abs()
        common = a.index.intersection(b.index)
        diag[f"{name}_overlap_yoy_corr"] = float(np.log(a[common]).diff(4).corr(np.log(b[common]).diff(4)))
        spliced = link_by_growth(a, b, link)
        out[name] = 100 * spliced / spliced.loc[pd.period_range("2016Q1", "2016Q4", freq="Q")].mean()
    sa_old = dom.pick(dom.national_accounts_base2005("bcu/cn_base2005_cuadro_133t_ivf_desest.xls"), r"^b 1b").dropna()
    sa_new = dom.pick(dom.national_accounts_base2016("bcu/cn_base2016_desestacionalizado.xlsx"), r"producto interno").dropna()
    sa = link_by_growth(sa_old, sa_new, link)
    out["gdp_sa"] = 100 * sa / sa.loc[pd.period_range("2016Q1", "2016Q4", freq="Q")].mean()
    return pd.DataFrame(out), diag


def build_monthly() -> tuple[pd.DataFrame, dict]:
    checks = {}
    cpi_groups, cpi_info = build_cpi()
    checks["cpi"] = cpi_info["checks"]
    checks["cpi_group_shares_pct"] = cpi_info["group_shares"].round(3).to_dict()

    fx = ext.bis_series("bis/ws_xru_fx_monthly_avg.csv", "REF_AREA")
    cpi_ext = ext.bis_series("bis/ws_long_cpi.csv", "REF_AREA")
    policy = ext.bis_series("bis/ws_cbpol.csv", "REF_AREA")
    rates = ext.imf_interest_rates("uruguay")
    rate_policy, jumps = policy_rate_splice(rates["MMRT"].dropna(), rates["GSTBILY"].dropna())
    checks["policy_splice_jumps"] = jumps.round(3).to_dict(orient="records")
    ip, ip_diag = ip_manufacturing()
    checks.update(ip_diag)
    trade, trade_diag = trade_prices()
    checks.update(trade_diag)
    partners, partner_gdp, partner_diag = partner_aggregates(fx, cpi_ext)
    checks.update(partner_diag)
    pink = ext.pink_sheet({"wb_beef_usd": "Beef **", "wb_soybeans_usd": "Soybeans",
                           "wb_wheat_usd": "Wheat, US HRW", "wb_rice_usd": "Rice, Thai 5%"})

    monthly = pd.concat([
        dom.cpi_headline(), cpi_groups, dom.cpi_core_ine(),
        dom.expectations_analysts()[["exp_analysts_12m", "exp_analysts_24m"]],
        dom.expectations_firms()[["exp_firms_12m", "exp_firms_24m"]],
        ip, dom.imae()[["imae", "imae_sa"]], dom.unemployment(), dom.wages_private(),
        fx["UY"].rename("fx_uyu_usd"), dom.real_effective_exchange_rate(),
        rates["MMRT"].rename("rate_call"), rates["GSTBILY"].rename("rate_tbill"), rate_policy,
        dom.m1_prime_end_of_month(), trade, ext.eia_brent(), pink,
        policy["US"].rename("us_policy_rate"), policy["BR"].rename("br_policy_rate"),
        cpi_ext.rename(columns={"US": "us_cpi", "BR": "br_cpi", "AR": "ar_cpi", "CN": "cn_cpi", "XM": "ea_cpi"}),
        fx[["BR", "AR", "CN", "XM"]].rename(columns={"BR": "fx_brl_usd", "AR": "fx_ars_usd", "CN": "fx_cny_usd",
                                                    "XM": "fx_eur_usd"}),
        ext.bcb_series("bcb/sgs24364_ibcbr_dessaz.json", "br_ibc_sa"), ext.indec_emae_sa(), partners,
    ], axis=1)
    monthly = monthly.loc[START_MONTH:].sort_index()
    monthly.index.name = "date"
    return monthly, checks, partner_gdp


def check_catalog(frame: pd.DataFrame, section: str) -> None:
    catalog = yaml.safe_load((CONFIG / "series_catalog.yaml").read_text(encoding="utf-8"))[section]
    undocumented = sorted(set(frame.columns) - set(catalog))
    missing = sorted(set(catalog) - set(frame.columns))
    require(not undocumented, f"{section}: columns missing from series_catalog.yaml: {undocumented}")
    require(not missing, f"{section}: catalog entries not produced: {missing}")


def main() -> int:
    monthly, checks, partner_gdp = build_monthly()
    check_catalog(monthly, "monthly")
    na, na_diag = national_accounts()
    checks.update(na_diag)
    quarterly = pd.concat([na, partner_gdp], axis=1)
    quarterly.index.name = "quarter"
    check_catalog(quarterly, "quarterly")

    PROCESSED.mkdir(parents=True, exist_ok=True)
    monthly.to_csv(PROCESSED / "monthly.csv", float_format="%.8g")
    quarterly.to_csv(PROCESSED / "quarterly.csv", float_format="%.8g")
    (OUTPUT / "data").mkdir(parents=True, exist_ok=True)
    (OUTPUT / "data" / "build_checks.json").write_text(json.dumps(checks, indent=2, default=str), encoding="utf-8")
    print(f"monthly: {monthly.shape}, {monthly.index.min():%Y-%m} to {monthly.index.max():%Y-%m}")
    print(f"quarterly: {quarterly.shape}, {quarterly.index.min()} to {quarterly.index.max()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
