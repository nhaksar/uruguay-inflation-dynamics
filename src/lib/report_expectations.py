"""Analysts' inflation expectations: forecast bias with HAC standard errors and the gap to the BCU target range."""

from __future__ import annotations

import numpy as np
import pandas as pd
import yaml

from .common import CONFIG
from .lp_tools import newey_west

FORECAST_HORIZON = 12  # months: overlapping 12-month forecasts share 11 months of outturns


def forecast_bias(expected: pd.Series, outturn_yoy: pd.Series, start: str = "2005", end: str = "2025") -> dict:
    """Mean of expectation minus the outturn 12 months later, with a Newey-West s.e. (11 lags for the overlap)."""
    errors = (expected - outturn_yoy.shift(-FORECAST_HORIZON)).loc[start:end].dropna()
    demeaned = (errors - errors.mean()).to_numpy()[:, None]
    long_run_variance = newey_west(demeaned, FORECAST_HORIZON - 1)[0, 0]
    return {"mean": float(errors.mean()), "se": float(np.sqrt(long_run_variance / len(errors))), "n": len(errors),
            "start": errors.index[0], "end": errors.index[-1]}


def target_ranges() -> list[dict]:
    return yaml.safe_load((CONFIG / "target_ranges.yaml").read_text(encoding="utf-8"))["ranges"]


def range_window(entry: dict, last_month: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    start = pd.Timestamp(str(entry["start"]))
    end = pd.Timestamp(str(entry["end"])) if entry["end"] else last_month
    return start, end


def target_comparison(expected: pd.Series, inflation_yoy: pd.Series) -> pd.DataFrame:
    """Per sourced target window: how often expectations and inflation sat inside the range, and the mean gaps."""
    expected = expected.dropna()
    rows = []
    for entry in target_ranges():
        start, end = range_window(entry, expected.index[-1])
        exp = expected.loc[start:end]
        infl = inflation_yoy.loc[start:end].dropna()
        midpoint = (entry["low"] + entry["high"]) / 2
        rows.append({"Window": f"{start:%Y-%m} to {end:%Y-%m}", "Range": f"{entry['low']:g}-{entry['high']:g}%",
                     "Months": len(exp),
                     "Expectations inside range": f"{exp.between(entry['low'], entry['high']).mean():.0%}",
                     "Expectations minus midpoint, pp": round(exp.mean() - midpoint, 2),
                     "Inflation inside range": f"{infl.between(entry['low'], entry['high']).mean():.0%}"})
    return pd.DataFrame(rows)


def target_summary(table: pd.DataFrame) -> str:
    gaps = table["Expectations minus midpoint, pp"]
    inside = table["Expectations inside range"].str.rstrip("%").astype(float)
    side = ("above the range midpoint in every window" if (gaps > 0).all() else
            "below the range midpoint in every window" if (gaps < 0).all() else "on both sides of the range midpoint")
    latest = table.iloc[-1]
    return (f"Expectations sat {side} (by {gaps.abs().min():.1f} to {gaps.abs().max():.1f} pp on average), and were inside "
            f"the range most often under the latest one ({latest['Range']}, {latest['Expectations inside range']} of months)."
            if inside.iloc[-1] == inside.max() else
            f"Expectations sat {side} (by {gaps.abs().min():.1f} to {gaps.abs().max():.1f} pp on average).")


def expectations_section(f: dict) -> list[str]:
    bias, table = f["exp_bias"], f["exp_target"]
    direction = "above" if bias["mean"] > 0 else "below"
    t_stat = bias["mean"] / bias["se"]
    covered = int(table["Months"].sum())
    return [
        "## 5. The role of expectations",
        "",
        f"Analysts' expectations move with the shocks that move inflation: {f['exp_rp'].coef:+.2f} pp at 6 months after a 1% "
        f"risk-premium depreciation (s.e. {f['exp_rp'].se:.2f}) and {f['exp_mon'].coef:+.2f} pp at 12 months after a 1 pp "
        f"call-rate rise (s.e. {f['exp_mon'].se:.2f}); local projections, table data in `output/lp/lp_responses.csv`.",
        f"From {bias['start']:%Y-%m} to {bias['end']:%Y-%m}, expectations were {abs(bias['mean']):.1f} pp {direction} the "
        f"inflation outturn 12 months later on average (Newey-West s.e. {bias['se']:.2f}, t = {t_stat:.1f}; the forecasts "
        f"overlap, so the {bias['n']} monthly errors are far from independent).",
        ("That is not distinguishable from zero, so there is no evidence of systematic bias in either direction."
         if abs(t_stat) < 1.96 else f"That bias is statistically significant: analysts systematically {'over' if bias['mean'] > 0 else 'under'}predicted inflation."),
        "",
        "Credibility is usually judged against the target range instead (Cuitiño, Medina and Zacheo 2021; Carballo 2024).",
        f"The sourced range history in `config/target_ranges.yaml` covers {covered} months; the switch dates in 2005-2011 "
        "and 2013 to mid-2014 could not be pinned down from the sources we reached, so those months are left out:",
        "",
        table.to_markdown(index=False),
        "",
        target_summary(table),
        "",
        "The Basal et al. DSGE has rational expectations and no expectations observable, so it cannot speak to this channel; "
        "adding the survey as an observable is the natural extension.",
        "",
    ]
