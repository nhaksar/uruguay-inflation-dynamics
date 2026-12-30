"""Behavioural tests for parsing, VAR, LP and convergence helpers (no network or raw files needed)."""

import numpy as np
import pandas as pd
import pytest

from lib.common import parse_month, parse_quarter_label
from lib.cpi_aggregate import aggregate, chain
from lib.dsge_post import drop_burn_in, effective_sample_size, mpsrf, psrf, stage_shift
from lib.lp_tools import anderson_rubin_set, iv_hac, projection
from lib.var_tools import bootstrap_samples, companion_irf, cumulate, fevd, fit_block_var, largest_root, match_signs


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


def test_companion_irf_should_follow_ar1_decay():
    irf = companion_irf(np.array([[0.5]]), np.array([[1.0]]), 3)
    assert irf[:, 0, 0] == pytest.approx([1.0, 0.5, 0.25, 0.125])


def test_largest_root_should_match_a_known_var2():
    # y_t = 1.5 y_{t-1} - 0.56 y_{t-2} has roots 0.8 and 0.7
    assert largest_root(np.array([[1.5, -0.56]])) == pytest.approx(0.8)


def test_fevd_shares_should_sum_to_one():
    rng = np.random.default_rng(0)
    shares = fevd(rng.standard_normal((5, 3, 3)))
    assert shares.sum(axis=2) == pytest.approx(np.ones((5, 3)))


def test_block_var_should_exclude_domestic_lags_from_foreign_equations():
    rng = np.random.default_rng(1)
    frame = pd.DataFrame(rng.standard_normal((200, 3)).cumsum(axis=0), columns=["f", "d1", "d2"])
    fit = fit_block_var(frame, lags=2, n_foreign=1)
    domestic_cols = [j * 3 + k for j in range(2) for k in (1, 2)]
    assert np.all(fit.coefs[0, domestic_cols] == 0)


def test_block_var_should_fit_an_impulse_dummy_month_exactly():
    rng = np.random.default_rng(5)
    frame = pd.DataFrame(rng.standard_normal((120, 2)).cumsum(axis=0), columns=["f", "d"])
    frame.iloc[60, 1] += 25.0  # one-month outlier
    dummy = np.zeros((120, 1))
    dummy[60] = 1.0
    fit = fit_block_var(frame, lags=2, n_foreign=1, exog=dummy)
    assert fit.residuals[60 - 2] == pytest.approx(np.zeros(2), abs=1e-9)


def test_bootstrap_should_keep_impulse_dummies_in_every_refit():
    rng = np.random.default_rng(6)
    frame = pd.DataFrame(rng.standard_normal((120, 2)).cumsum(axis=0), columns=["f", "d"])
    dummy = np.zeros((120, 1))
    dummy[60] = 1.0
    fit = fit_block_var(frame, lags=2, n_foreign=1, exog=dummy)
    refit = next(bootstrap_samples(fit, frame, 1, rng))
    assert refit.residuals[60 - 2] == pytest.approx(np.zeros(2), abs=1e-9)


def test_match_signs_should_flip_columns_to_meet_restrictions():
    irf = np.zeros((2, 2, 2))
    irf[:, :, 1] = [[-1.0, -2.0], [-1.0, -2.0]]  # column 1: both variables negative
    assignment = match_signs(irf, {"shock": {"a": 1, "b": 1}}, ["a", "b"], n_foreign=1, horizons=1)
    assert assignment == [(1, -1)]


def test_match_signs_should_find_an_assignment_when_the_first_fitting_column_is_needed_later():
    # column 0 fits both shocks, column 1 fits only "first"; a greedy match gives column 0 to
    # "first" and then finds nothing for "second", although first=1, second=0 is admissible
    irf = np.zeros((1, 2, 2))
    irf[0, :, 0] = [1.0, 1.0]
    irf[0, :, 1] = [1.0, -1.0]
    restrictions = {"first": {"a": 1}, "second": {"a": 1, "b": 1}}
    assignment = match_signs(irf, restrictions, ["a", "b"], n_foreign=0, horizons=0)
    assert assignment == [(1, 1), (0, 1)]


def test_drop_burn_in_should_keep_only_stage_two_draws_of_a_two_stage_chain():
    chain = np.arange(250).reshape(250, 1)  # 100 stage-1 draws, then 150 stage-2 draws
    kept = drop_burn_in(chain, mh_drop=0.4)
    assert kept[0, 0] == 100 and len(kept) == 150


def test_drop_burn_in_should_reject_shares_outside_unit_interval():
    with pytest.raises(ValueError):
        drop_burn_in(np.zeros((10, 1)), mh_drop=1.0)


def test_effective_sample_size_should_match_ar1_theory():
    rng = np.random.default_rng(3)
    rho, n = 0.9, 200_000
    x = np.zeros(n)
    shocks = rng.standard_normal(n)
    for t in range(1, n):
        x[t] = rho * x[t - 1] + shocks[t]
    expected = n * (1 - rho) / (1 + rho)
    assert effective_sample_size(x) == pytest.approx(expected, rel=0.1)


def test_stage_shift_should_detect_drift_shared_by_both_chains():
    rng = np.random.default_rng(4)
    stages = [100, 150, 150]
    chains = []
    for _ in range(2):
        chain = rng.standard_normal((400, 2))
        chain[250:, 0] += 1.0  # parameter 0 moves by one s.d. in the last stage, in both chains
        chains.append(chain)
    shifts = stage_shift(chains, stages)
    assert shifts[0] > 0.7 and shifts[1] < 0.4


def test_iv_should_reduce_to_ols_when_instruments_equal_regressors():
    rng = np.random.default_rng(2)
    x = np.column_stack([rng.standard_normal(300), np.ones(300)])
    y = x @ np.array([2.0, 1.0]) + rng.standard_normal(300)
    beta, _ = iv_hac(y, x, x, lags=2)
    assert beta == pytest.approx(np.linalg.lstsq(x, y, rcond=None)[0])


def _iv_inputs(instrument_strength: float, seed: int):
    rng = np.random.default_rng(seed)
    n = 400
    shock = rng.standard_normal(n)
    regressor = instrument_strength * shock + rng.standard_normal(n)
    outcome = pd.Series(np.cumsum(0.5 * regressor + rng.standard_normal(n)))
    controls = pd.DataFrame({"c": rng.standard_normal(n)})
    return outcome, pd.DataFrame({"x": regressor}), pd.DataFrame({"x": shock}), controls


def test_projection_should_report_a_large_first_stage_f_for_a_strong_instrument():
    outcome, regressor, instrument, controls = _iv_inputs(instrument_strength=1.0, seed=7)
    assert projection(outcome, 0, regressor, instrument, controls)["first_stage_f"] > 50


def test_projection_should_report_a_small_first_stage_f_for_an_irrelevant_instrument():
    outcome, regressor, instrument, controls = _iv_inputs(instrument_strength=0.0, seed=8)
    assert projection(outcome, 0, regressor, instrument, controls)["first_stage_f"] < 10


def test_projection_should_not_report_a_first_stage_for_ols():
    outcome, regressor, _, controls = _iv_inputs(instrument_strength=1.0, seed=9)
    assert np.isnan(projection(outcome, 0, regressor, None, controls)["first_stage_f"])


def test_anderson_rubin_set_should_cover_the_true_effect_with_a_strong_instrument():
    outcome, regressor, instrument, controls = _iv_inputs(instrument_strength=1.0, seed=10)
    result = anderson_rubin_set(outcome, 0, regressor, instrument, controls, np.linspace(-3, 3, 601))
    assert result["low"] < 0.5 < result["high"] and result["bounded"]


def test_anderson_rubin_set_should_be_unbounded_with_an_irrelevant_instrument():
    outcome, regressor, instrument, controls = _iv_inputs(instrument_strength=0.0, seed=11)
    result = anderson_rubin_set(outcome, 0, regressor, instrument, controls, np.linspace(-3, 3, 601))
    assert not result["bounded"]


def test_psrf_should_be_near_one_for_chains_from_same_distribution():
    rng = np.random.default_rng(3)
    chains = [rng.standard_normal((4000, 3)) for _ in range(2)]
    assert np.all(psrf(chains) < 1.01)
    assert mpsrf(chains) < 1.01


def test_psrf_should_flag_chains_stuck_in_different_regions():
    rng = np.random.default_rng(4)
    chains = [rng.standard_normal((4000, 1)), 3 + rng.standard_normal((4000, 1))]
    assert psrf(chains)[0] > 1.1


def test_cumulate_should_sum_only_the_listed_variables_over_horizons():
    changes = np.ones((3, 2, 1))
    levels = cumulate(changes, [0])
    assert levels[:, 0, 0].tolist() == [1, 2, 3]
    assert levels[:, 1, 0].tolist() == [1, 1, 1]
    assert changes[2, 0, 0] == 1
