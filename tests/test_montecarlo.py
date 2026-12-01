"""The simulation: its building blocks, its agreement with the break-evens, and the saved run."""
import json
import math

import numpy as np
import pytest

from absmodel import analysis as an
from absmodel import montecarlo as mc
from absmodel import outputs
from absmodel.inputs import ROOT, load_deal

DEAL = load_deal()
SAVED = json.loads((ROOT / "outputs" / "montecarlo.json").read_text())


def test_basel_other_retail_correlation():
    assert mc.basel_other_retail_correlation(1e-9) == pytest.approx(0.16, abs=1e-6)     # best credits
    assert mc.basel_other_retail_correlation(0.5) == pytest.approx(0.03, abs=1e-6)      # worst credits
    # by hand at 7.70%: weight = 1 - exp(-35 * 0.077) = 0.93247; 0.03 * 0.93247 + 0.16 * 0.06753
    assert mc.basel_other_retail_correlation(0.077) == pytest.approx(0.03878, abs=1e-5)


def test_the_factor_model_averages_back_to_the_expected_default_rate():
    zs = np.linspace(-8, 8, 4001)
    w = np.exp(-0.5 * zs ** 2)
    w /= w.sum()
    mean = sum(wi * mc.conditional_default_rate(0.077, 0.0388, z) for wi, z in zip(w, zs))
    assert mean == pytest.approx(0.077, abs=1e-6)
    assert mc.conditional_default_rate(0.077, 0.0388, -3) > 0.077 > mc.conditional_default_rate(0.077, 0.0388, 3)


def test_implied_correlation_round_trip():
    sd = mc.vasicek_sd(0.0237, 0.05)
    assert mc.implied_correlation(0.0237, sd) == pytest.approx(0.05, abs=1e-5)


def test_borrower_level_luck_is_small_next_to_the_common_factor():
    assert SAVED["idiosyncratic_sd"] == pytest.approx(math.sqrt(0.077 * 0.923 / 561797), rel=1e-9)
    assert SAVED["systematic_sd_basel"] > 50 * SAVED["idiosyncratic_sd"]


@pytest.fixture(scope="module")
def small_run():
    """150,000 paths at a high correlation, so every class has impaired paths to count."""
    return mc.simulate(DEAL, 0.15, 150_000, seed=7)


def test_simulation_agrees_with_the_closed_form(small_run):
    assert small_run["cgl_mean"] == pytest.approx(DEAL.base_gross_loss, abs=0.0006)
    for c in small_run["classes"]:
        lo, hi = c["ci95"]
        assert lo * 0.9 <= c["analytic_probability"] <= hi * 1.1, c["class"]


def test_simulation_agrees_with_the_breakevens(small_run):
    """A path impairs a class exactly when pool losses pass that class's break-even."""
    hazards = an.calibrate(DEAL)
    for c, be in zip(small_run["classes"], an.breakeven(DEAL, hazards)):
        assert c["highest_cgl_unimpaired"] <= c["lowest_cgl_impaired"] + 0.0005
        assert c["highest_cgl_unimpaired"] <= be["cgl"] + 0.0010
        assert c["lowest_cgl_impaired"] >= be["cgl"] - 0.0010


def test_saved_run_has_the_expected_shape():
    assert SAVED["paths"] == 1_000_000
    assert [r["key"] for r in SAVED["runs"]] == ["basel", "fred", "double", "mortgage"]
    for r in SAVED["runs"]:
        assert r["cgl_mean"] == pytest.approx(DEAL.base_gross_loss, abs=0.0003)
        probs = [c["probability"] for c in r["classes"]]
        assert probs == sorted(probs)                      # A is safest, D is riskiest
        for c in r["classes"]:
            if c["impaired_paths"] >= 30:
                assert c["analytic_probability"] == pytest.approx(c["probability"], rel=0.25)
    assert SAVED["rho_basel"] == pytest.approx(mc.basel_other_retail_correlation(DEAL.base_gross_loss))
    fred = outputs.fred_stats("CORCACBS")
    assert SAVED["fred"]["mean"] == pytest.approx(fred["mean"])
    assert SAVED["rho_fred"] == pytest.approx(mc.implied_correlation(fred["mean"], fred["sd"]), abs=1e-9)


def test_saved_basel_run_reproduces():
    """Same seed, same paths, same counts. Takes about half a minute."""
    saved = SAVED["runs"][0]
    fresh = mc.simulate(DEAL, saved["rho"], saved["paths"], saved["seed"])
    for s, f in zip(saved["classes"], fresh["classes"]):
        assert abs(s["impaired_paths"] - f["impaired_paths"]) <= 2, s["class"]
    assert fresh["cgl_p99"] == pytest.approx(saved["cgl_p99"], abs=1e-6)


def test_a_worse_base_case_raises_every_probability():
    rows = [r for r in SAVED["base_case_error"] if r["rho_key"] == "basel"]
    assert [r["pd_scale"] for r in rows] == [1.0, 1.1, 1.25, 1.5]
    d_probs = [r["probability"][3] for r in rows]
    assert d_probs == sorted(d_probs) and d_probs[-1] > d_probs[0]
