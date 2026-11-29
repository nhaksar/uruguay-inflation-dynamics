"""Stage 3: render data/README.md (series inventory) and the data overview figures.

Everything in the README is generated from config/series_catalog.yaml, config/regimes.yaml,
config/data_flags.yaml, data/raw/MANIFEST.csv, data/processed/*.csv and output/data/build_checks.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib.common import CONFIG, OUTPUT, PROCESSED, RAW, ROOT  # noqa: E402
from lib.plotting import apply_style, line_panel, plt, save  # noqa: E402

SAMPLE_START = "2005-01-01"


def load_panels() -> tuple[pd.DataFrame, pd.DataFrame]:
    monthly = pd.read_csv(PROCESSED / "monthly.csv", index_col="date", parse_dates=True)
    quarterly = pd.read_csv(PROCESSED / "quarterly.csv", index_col="quarter")
    quarterly.index = pd.PeriodIndex(quarterly.index, freq="Q")
    return monthly, quarterly


def yoy(series: pd.Series, lag: int = 12) -> pd.Series:
    return 100 * (series / series.shift(lag) - 1)


def figures(monthly: pd.DataFrame, quarterly: pd.DataFrame) -> list[str]:
    apply_style()
    m = monthly.loc[SAMPLE_START:]
    paths = []

    fig, ax = plt.subplots(figsize=(9, 3.6))
    line_panel(ax, pd.DataFrame({"Headline": yoy(monthly.cpi_headline), "Core (IPCX)": yoy(monthly.cpi_core_x),
                                 "Tradable": yoy(monthly.cpi_tradable), "Non-tradable": yoy(monthly.cpi_nontradable)}
                                ).loc[SAMPLE_START:], "CPI inflation, year on year (grey = money-aggregate regimes)", "%")
    paths.append(save(fig, "data_inflation.png"))

    fig, ax = plt.subplots(figsize=(9, 3.6))
    line_panel(ax, pd.DataFrame({"Headline inflation": yoy(monthly.cpi_headline),
                                 "Analysts, 12m ahead": monthly.exp_analysts_12m,
                                 "Firms, 12m ahead": monthly.exp_firms_12m}).loc[SAMPLE_START:],
               "Inflation and expectations (medians)", "%")
    paths.append(save(fig, "data_expectations.png"))

    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex=True)
    line_panel(axes[0, 0], pd.DataFrame({"UYU/USD": yoy(monthly.fx_uyu_usd)}).loc[SAMPLE_START:], "Depreciation vs USD, y/y", "%", zero=True)
    line_panel(axes[0, 1], pd.DataFrame({"REER": m.reer_global}), "Real effective exchange rate (up = depreciation)", "index")
    line_panel(axes[1, 0], m[["rate_call", "rate_tbill"]].rename(columns={"rate_call": "Call rate", "rate_tbill": "T-bill yield"}),
               "Domestic short rates", "% p.a.")
    line_panel(axes[1, 1], pd.DataFrame({"M1'": yoy(monthly.m1_prime_eom)}).loc[SAMPLE_START:], "M1' growth, y/y", "%", zero=True)
    paths.append(save(fig, "data_financial.png"))

    q = quarterly.loc["2005Q1":]
    fig, axes = plt.subplots(2, 2, figsize=(10, 6))
    gdp = pd.DataFrame({"GDP (s.a.)": yoy(quarterly.gdp_sa, 4)}).loc["2005Q1":]
    gdp.index = gdp.index.to_timestamp()
    line_panel(axes[0, 0], gdp, "Real GDP growth, y/y", "%", zero=True)
    line_panel(axes[0, 1], pd.DataFrame({"Manufacturing ex refinery": yoy(monthly.ip_manuf),
                                         "IMAE": yoy(monthly.imae)}).loc[SAMPLE_START:], "Monthly activity, y/y", "%", zero=True)
    line_panel(axes[1, 0], pd.DataFrame({"Unemployment": m.unemployment}), "Unemployment rate", "%")
    line_panel(axes[1, 1], pd.DataFrame({"Private wages": yoy(monthly.wages_private)}).loc[SAMPLE_START:],
               "Nominal private wages, y/y", "%")
    paths.append(save(fig, "data_real.png"))

    fig, axes = plt.subplots(2, 2, figsize=(10, 6))
    pg = pd.DataFrame({"Partner GDP": yoy(quarterly.partner_gdp, 4)}).loc["2005Q1":]
    pg.index = pg.index.to_timestamp()
    line_panel(axes[0, 0], pg, "Trade-partner real GDP, y/y", "%", regimes=False, zero=True)
    line_panel(axes[0, 1], pd.DataFrame({"Commodities (Co)": yoy(monthly.pco_star_usd), "Meat & dairy (CL)": yoy(monthly.pcl_star_usd),
                                         "Brent": yoy(monthly.brent_usd)}).loc[SAMPLE_START:],
               "Export and oil prices in USD, y/y", "%", regimes=False, zero=True)
    line_panel(axes[1, 0], m[["us_policy_rate", "br_policy_rate"]].rename(columns={"us_policy_rate": "Fed funds", "br_policy_rate": "Selic"}),
               "Foreign policy rates", "% p.a.", regimes=False)
    line_panel(axes[1, 1], pd.DataFrame({"Partner prices (USD)": yoy(monthly.partner_cpi_usd),
                                         "Import prices (USD)": yoy(monthly.import_prices_usd)}).loc[SAMPLE_START:],
               "Foreign prices in USD, y/y", "%", regimes=False, zero=True)
    paths.append(save(fig, "data_external.png"))
    return paths


def coverage(series: pd.Series) -> tuple[str, str, int]:
    valid = series.dropna()
    if valid.empty:
        return "-", "-", 0
    return str(valid.index.min())[:7], str(valid.index.max())[:7], int(valid.size)


def readme(monthly, quarterly, figure_paths) -> str:
    catalog = yaml.safe_load((CONFIG / "series_catalog.yaml").read_text(encoding="utf-8"))
    sources = {}
    for entries in yaml.safe_load((CONFIG / "sources.yaml").read_text(encoding="utf-8")).values():
        sources.update({entry["id"]: entry for entry in entries})
    manifest = pd.read_csv(RAW / "MANIFEST.csv").set_index("id")
    flags = yaml.safe_load((CONFIG / "data_flags.yaml").read_text(encoding="utf-8"))["flags"]
    regimes = yaml.safe_load((CONFIG / "regimes.yaml").read_text(encoding="utf-8"))["regimes"]
    checks = json.loads((OUTPUT / "data" / "build_checks.json").read_text(encoding="utf-8"))

    out = ["# Data", "",
           "Generated by `src/03_data_report.py`; do not edit by hand. Rebuild with `make data`.", "",
           "- `data/raw/`: downloads, byte-for-byte as served. `data/raw/MANIFEST.csv` has URL, UTC retrieval time and SHA-256 for each file.",
           "- `data/processed/monthly.csv`, `data/processed/quarterly.csv`: analysis panels (levels, no seasonal adjustment unless stated).",
           "- Estimation sample: 2005 onward; post-2007 (rate-instrument era) as robustness.", "",
           "## Regime history", "", "| Period | Regime | Instrument | Note |", "|---|---|---|---|"]
    for r in regimes:
        out.append(f"| {r['start']} to {r['end'] or 'present'} | {r['name']} | {r['policy_instrument']} | {r['note']} |")
    out += ["", "## Series that could not be obtained as specified", "", "| Series | Status | What was done |", "|---|---|---|"]
    out += [f"| {f['series']} | **{f['status']}** | {f['detail']} |" for f in flags]
    for section, frame in (("monthly", monthly), ("quarterly", quarterly)):
        out += ["", f"## {section.capitalize()} series", "",
                "| Column | Description | Units | Type | Coverage | Source (retrieved) | Breaks and notes |", "|---|---|---|---|---|---|---|"]
        for column, meta in catalog[section].items():
            start, end, n = coverage(frame[column])
            links = []
            for source_id in meta["sources"]:
                url = sources[source_id]["url"].replace(" ", "%20")
                retrieved = manifest.at[source_id, "retrieved_utc"][:10] if source_id in manifest.index else "?"
                links.append(f"[{source_id}]({url}) ({retrieved})")
            out.append(f"| `{column}` | {meta['label']} | {meta['units']} | {meta['kind']} | {start} to {end} (n={n}) | "
                       f"{'<br>'.join(links)} | {meta['breaks']} |")
    cpi = checks["cpi"]
    jumps = pd.DataFrame(checks["policy_splice_jumps"])
    out += ["", "## Construction checks (from `output/data/build_checks.json`)", "",
            f"- CPI rebuild: core vs INE IPC-CE VFCTA, max monthly gap {cpi['core_x_vs_ine_vfcta_max_pp']:.4f} pp; "
            f"all-items vs INE headline {cpi['all_items_vs_headline_max_pp']:.4f} pp; "
            f"tradable/non-tradable vs BCU IPOM (y/y) {cpi['tx_rebuilt_vs_bcu_yoy_max_abs_pp']:.3f} / {cpi['ntx_rebuilt_vs_bcu_yoy_max_abs_pp']:.3f} pp; "
            f"rules disagree with INE's base-2022 lists on {cpi['rules_vs_ine_mismatch_weight_pct']:.2f}% of the basket. "
            "Details: `output/data/cpi_validation.md`.",
            f"- Manufacturing index splice: base-2006 and base-2018 monthly growth correlate {checks['ip_overlap_monthly_growth_corr']:.3f} over {checks['ip_overlap_months']} overlapping months.",
            "- National accounts splice (base 2005 vs base 2016, y/y growth correlation on the 2016-2020 overlap): "
            + ", ".join(f"{k.replace('_overlap_yoy_corr', '')} {v:.2f}" for k, v in checks.items() if k.endswith("_overlap_yoy_corr"))
            + ". Investment differs sharply between bases; the splice uses base 2016 from 2016Q1.",
            "- Policy-rate splice level gaps (T-bill minus call rate) at regime dates:", "",
            jumps.to_markdown(index=False, floatfmt=".2f"), "",
            "## Overview figures", ""] + [f"![]({Path(p).relative_to('report') if p.startswith('report') else p})".replace("figures/", "../report/figures/") for p in figure_paths]
    return "\n".join(out) + "\n"


def main() -> int:
    monthly, quarterly = load_panels()
    paths = figures(monthly, quarterly)
    (ROOT / "data" / "README.md").write_text(readme(monthly, quarterly, paths), encoding="utf-8")
    print("wrote data/README.md and", len(paths), "figures")
    return 0


if __name__ == "__main__":
    sys.exit(main())
