"""The base case against what the presale states, and S&P's stress scenarios through this model."""
import json

import pytest

from absmodel import analysis as an
from absmodel import outputs
from absmodel.engine import run
from absmodel.inputs import ROOT, load_deal, load_json

DEAL = load_deal()
STATED = load_json("deal.json")
RECON = outputs.reconciliation(DEAL)
HAZARDS = an.calibrate(DEAL)


def rounds_to(value, stated, places):
    return round(value, places) == pytest.approx(stated, abs=10 ** -(places + 2))


def test_capital_structure_matches_the_presale_to_its_published_precision():
    assert RECON["total_notes"] == 493_760_000
    for got, want in zip(RECON["subordination"], RECON["subordination_stated"]):
        assert rounds_to(got, want, 4)
    for got, want in zip(RECON["hard_ce"], RECON["hard_ce_stated"]):
        assert rounds_to(got, want, 4)
    for got, want in zip(RECON["class_share"], RECON["class_share_stated"]):
        assert rounds_to(got, want, 3)
    assert rounds_to(RECON["oc_pct"], RECON["oc_pct_stated"], 4)
    assert rounds_to(RECON["reserve_pct_of_pool"], RECON["reserve_pct_stated"], 4)
    assert rounds_to(RECON["oc_floor_pct_of_pool"], RECON["oc_floor_pct_stated"], 4)


def test_fitch_credit_enhancement_is_the_same_structure_plus_the_reserve():
    for got, want in zip(RECON["hard_ce_with_reserve"], RECON["hard_ce_fitch_stated"]):
        assert rounds_to(got, want, 4)


def test_term_buckets_reproduce_the_stated_average_terms():
    assert round(RECON["wa_original_term"], 1) == RECON["wa_original_term_stated"]
    assert round(RECON["wa_remaining_term"]) == RECON["wa_remaining_term_stated"]


def test_bucket_default_rates_fall_just_short_of_the_stated_base_case():
    assert RECON["weighted_cedr"] == pytest.approx(0.076565, abs=1e-6)
    assert 1.0 < RECON["cedr_scale"] < 1.01


def test_every_class_is_repaid_under_its_own_sp_stress():
    """The presale: each class receives timely interest and full principal under its stress."""
    for j, row in enumerate(STATED["credit"]["sp_stress_scenarios"]["rows"]):
        kw = dict(cpr=row["prepayment"], recovery=row["recovery"], dilution=row["dilution"])
        k = an.multiple_for_cgl(DEAL, HAZARDS, row["cumulative_default"], **kw)
        _, res = run(DEAL, k * HAZARDS[None, :], **kw)
        assert res.gross_loss[0] / DEAL.pool_balance == pytest.approx(row["cumulative_default"], abs=1e-8)
        assert not res.impaired[0, j], f"class {row['class']} lost money under S&P's {row['scenario']} stress"
        assert not res.interest_late[0, j]


def test_class_a_is_repaid_within_a_year_under_the_bbb_stress():
    """The presale: under the BBB stress 'the class A notes are paid in full in less than 12 months'."""
    row = STATED["credit"]["sp_stress_scenarios"]["rows"][3]
    kw = dict(cpr=row["prepayment"], recovery=row["recovery"], dilution=row["dilution"])
    k = an.multiple_for_cgl(DEAL, HAZARDS, row["cumulative_default"], **kw)
    _, res = run(DEAL, k * HAZARDS[None, :], **kw)
    assert 0 < res.payoff_month[0, 0] < STATED["presale_stated"]["class_a_paid_within_months_bbb_stress"]["value"]


def test_the_120_day_lag_version_does_not_reconcile():
    """Regression test for the first build: with charge-offs delayed four months from a
    fully current pool, Class D loses money under S&P's BBB stress. That is why the lag
    is a sensitivity and not the base case."""
    row = STATED["credit"]["sp_stress_scenarios"]["rows"][3]
    lag = DEAL.sens_chargeoff_lag
    kw = dict(cpr=row["prepayment"], recovery=row["recovery"], dilution=row["dilution"], lag=lag)
    hz = an.calibrate(DEAL, lag=lag)
    k = an.multiple_for_cgl(DEAL, hz, row["cumulative_default"], **kw)
    _, res = run(DEAL, k * hz[None, :], **kw)
    assert res.impaired[0, 3]
    assert not res.impaired[0, :3].any()


def test_saved_model_outputs_are_current():
    """outputs/model.json is what the code produces today (to a cent, or 1e-9 on rates)."""
    saved = json.loads((ROOT / "outputs" / "model.json").read_text())
    fresh = json.loads(json.dumps(outputs.build_model(DEAL)))

    def same(a, b, path=""):
        if isinstance(a, dict):
            assert a.keys() == b.keys(), path
            for k in a:
                same(a[k], b[k], f"{path}/{k}")
        elif isinstance(a, list):
            assert len(a) == len(b), path
            for i, (x, y) in enumerate(zip(a, b)):
                same(x, y, f"{path}[{i}]")
        elif isinstance(a, float) or isinstance(b, float):
            assert a == pytest.approx(b, rel=1e-9, abs=0.005), path
        else:
            assert a == b, path

    same(saved, fresh)


def test_saved_cashflows_are_current():
    import csv
    with (ROOT / "outputs" / "base_cashflows.csv").open() as f:
        saved = list(csv.DictReader(f))
    fresh = outputs.build_cashflows(DEAL)
    assert len(saved) == len(fresh) == DEAL.n_periods
    for s, r in zip(saved, fresh):
        for key, value in r.items():
            if isinstance(value, float):
                assert float(s[key]) == pytest.approx(value, abs=0.011), (r["period"], key)
            else:
                assert str(s[key]) == str(value)
