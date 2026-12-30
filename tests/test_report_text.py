"""Behavioural tests for report prose that is decided from the numbers (no output files needed)."""

import pandas as pd
import pytest

from lib import report_passthrough, report_robustness
from lib.report_convergence import kept_draws_sentence
from lib.report_sections import basal_pt_bullet


def pass_through(shares: list[float], cpi_12m: float) -> pd.DataFrame:
    return pd.DataFrame({
        "months": [3, 6, 12, 24], "median": [0.02, 0.09, 0.54, -0.25], "p16": [0.01, 0.05, -0.39, -1.4],
        "p84": [0.03, 0.12, 1.12, 0.28], "fx_median": [0.024, 0.012, 0.001, -0.004],
        "cpi_median": [0.0006, 0.0011, cpi_12m, 0.0016], "depreciated_share": shares,
    }).set_index("months")


def test_basal_pt_bullet_should_report_last_horizon_where_nearly_every_draw_is_still_depreciated():
    bullet = basal_pt_bullet({"dsge_ptdf": pass_through([1.0, 0.996, 0.65, 0.10], 0.0017)})
    assert "0.09 at 6 months" in bullet
    assert "0.54" not in bullet
    assert "the CPI rises" in bullet


def test_basal_pt_bullet_should_say_cpi_falls_when_it_does():
    bullet = basal_pt_bullet({"dsge_ptdf": pass_through([1.0, 0.99, 0.06, 0.0], -0.0003)})
    assert "the CPI falls" in bullet


def variant(label: str, passed: bool, mpsrf: float) -> dict:
    return {"label": label, "convergence": {"passed": passed, "mpsrf": mpsrf, "min_ess": 100.0},
            "mh": {"acceptance_chain1": 0.16, "acceptance_chain2": 0.13}}


def test_kept_draws_sentence_should_name_only_the_failing_variants():
    summary = {"basal_taylor": variant("Taylor", False, 1.126), "basal_mccallum": variant("McCallum", True, 1.078),
               "gm": variant("GM", True, 1.058)}
    sentence = kept_draws_sentence(summary)
    assert "fails for 1 of 2" in sentence
    assert "Taylor: MPSRF 1.126" in sentence
    assert "McCallum" not in sentence


def test_kept_draws_sentence_should_report_a_pass_when_every_variant_passes():
    summary = {"basal_taylor": variant("Taylor", True, 1.05)}
    assert "passes" in kept_draws_sentence(summary)


def me_frame(fx_12m: list[float]) -> pd.DataFrame:
    return pd.DataFrame({"me_scale": [0.5, 1, 2], "log_mdd_laplace": [4169.5, 4255.1, 4283.2],
                         "psi1": 0.013, "thetaF": 0.85, "alphaPi": 1.7, "alphaPiS": 0.5,
                         "monetary_cpi_12m_per_pp": [-0.33, -0.34, -0.35], "rp_fx_impact_pct": [2.7, 2.5, 2.3],
                         "rp_fx_12m_pct": fx_12m})


@pytest.mark.parametrize("fx_12m, expected", [
    ([0.49, 0.41, 0.33], "weaker after 12 months at every scale"),
    ([-0.5, -0.4, -0.3], "stronger after 12 months at every scale"),
    ([0.2, -0.1, 0.3], "changes sign across scales"),
])
def test_me_sensitivity_lines_should_describe_the_12_month_peso_sign_correctly(tmp_path, monkeypatch, fx_12m, expected):
    (tmp_path / "basal_taylor").mkdir()
    me_frame(fx_12m).to_csv(tmp_path / "basal_taylor" / "me_sensitivity.csv", index=False)
    monkeypatch.setattr(report_robustness, "DSGE", tmp_path)
    assert expected in " ".join(report_robustness.me_sensitivity_lines())


@pytest.mark.parametrize("late, expected", [
    ([0.54, 0.56, 0.52, 0.50], "says little about any particular shock"),
    ([0.10, 0.40, 0.70, 0.90], "still depends on the shock"),
])
def test_shock_ratio_sentence_should_follow_the_spread_at_24_months(tmp_path, monkeypatch, late, expected):
    shocks = [("sign", "risk_premium"), ("sign", "monetary"), ("cholesky", "exchange_rate"), ("cholesky", "monetary")]
    rows = [dict(identification=i, shock=s, horizon=h, median=m)
            for h, medians in ((6, [0.17, 0.22, 0.09, 0.11]), (24, late)) for (i, s), m in zip(shocks, medians)]
    (tmp_path / "log_levels").mkdir()
    pd.DataFrame(rows).to_csv(tmp_path / "log_levels" / "pass_through.csv", index=False)
    monkeypatch.setattr(report_passthrough, "SVAR", tmp_path)
    assert expected in report_passthrough.shock_ratio_sentence()
