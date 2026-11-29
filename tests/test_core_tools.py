"""Behavioural tests for parsing, VAR, LP and convergence helpers (no network or raw files needed)."""

import numpy as np
import pandas as pd
import pytest

from lib.common import parse_month, parse_quarter_label
from lib.cpi_aggregate import aggregate, chain


@pytest.mark.parametrize("label, expected", [
    ("Set-26", "2026-09-01"), ("Enero 2011", "2011-01-01"), ("Marzo 2018 (1)", "2018-03-01"),
    ("Ene.2017", "2017-01-01"), (pd.Timestamp("2020-02-15"), "2020-02-01"),
])
def test_parse_month_should_return_month_start_for_spanish_labels(label, expected):
    assert parse_month(label) == pd.Timestamp(expected)


def test_parse_month_should_return_none_for_non_dates():
    assert parse_month("Prom. 1/2002") is None


def test_parse_quarter_label_should_read_bcu_typo_202I_as_2021():
    assert parse_quarter_label("III 202I*") == pd.Period("2021Q3", "Q")


def test_aggregate_should_equal_weighted_mean_of_members():
    idx = pd.DataFrame({"a": [100.0, 110.0], "b": [100.0, 90.0]})
    result = aggregate(idx, pd.Series({"a": 0.75, "b": 0.25}), ["a", "b"])
    assert result.tolist() == pytest.approx([100.0, 105.0])


def test_chain_should_preserve_growth_rates_across_bases():
    old = pd.DataFrame({"x": [100.0, 110.0]}, index=pd.to_datetime(["2010-11-01", "2010-12-01"]))
    new = pd.DataFrame({"x": [100.0, 105.0]}, index=pd.to_datetime(["2010-12-01", "2011-01-01"]))
    chained = chain([old, new])["x"]
    assert chained.loc["2011-01-01"] == pytest.approx(110.0 * 1.05)
