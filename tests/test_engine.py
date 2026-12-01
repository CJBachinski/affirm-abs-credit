"""The cash-flow engine: a deal small enough to check by hand, then the invariants on the real one."""
from dataclasses import replace

import numpy as np
import pytest

from absmodel import analysis as an
from absmodel.engine import CENT, run, run_collateral
from absmodel.inputs import Segment, load_deal

DEAL = load_deal()
HAZARDS = an.calibrate(DEAL)


def mini_deal():
    """$1,000,000 of three-payment loans at 12%, two classes. Small enough for a calculator."""
    return replace(
        DEAL, pool_balance=1_000_000.0, classes=("A", "B"), note_balances=(800_000.0, 150_000.0),
        coupons=(0.06, 0.12), wa_rate=0.12, segments=(Segment(3, 1.0, 0.05, 3),),
        oc_target_pct=0.05, oc_floor=10_000.0, reserve_initial=5_000.0, senior_fee_monthly=100.0,
        servicing_fee_rate=0.012, backup_fee_monthly=0.0, base_cpr=0.0, base_recovery=0.12,
        recovery_months=48, chargeoff_lag=0, n_periods=3)


def test_mini_deal_first_month_by_hand():
    d = mini_deal()
    coll, res = run(d, [[0.0]], detail=True)
    payment = 1_000_000 * 0.01 / (1 - 1.01 ** -3)          # level payment, 340,022.11
    interest = 1_000_000 * 0.01                             # 10,000.00
    principal = payment - interest                          # 330,022.11
    pool_end = 1_000_000 - principal                        # 669,977.89
    assert coll.interest[1, 0] == pytest.approx(interest, abs=CENT)
    assert coll.principal[1, 0] == pytest.approx(principal, abs=CENT)
    assert coll.pool_end[1, 0] == pytest.approx(pool_end, abs=CENT)

    fees = 100 + 1_000_000 * 0.012 / 12                     # 1,100.00
    int_a, int_b = 800_000 * 0.06 / 12, 150_000 * 0.12 / 12  # 4,000.00 and 1,500.00
    cash = payment - fees - int_a - int_b                   # 333,422.11
    target_oc = max(0.05 * pool_end, 10_000)                # 33,498.89
    regular = 950_000 - (pool_end - target_oc)              # 313,521.01, all to Class A
    det = res.detail
    assert det["interest_paid"][1, 0, 0] == pytest.approx(int_a, abs=CENT)
    assert det["interest_paid"][1, 0, 1] == pytest.approx(int_b, abs=CENT)
    assert det["target_oc"][1, 0] == pytest.approx(target_oc, abs=CENT)
    assert det["principal_paid"][1, 0, 0] == pytest.approx(regular, abs=CENT)
    assert det["principal_paid"][1, 0, 1] == 0.0
    assert det["residual"][1, 0] == pytest.approx(cash - regular, abs=CENT)
    assert det["reserve_end"][1, 0] == pytest.approx(5_000.0, abs=CENT)


def test_mini_deal_repays_with_no_defaults():
    d = mini_deal()
    coll, res = run(d, [[0.0]], detail=True)
    assert coll.pool_end[3, 0] == pytest.approx(0.0, abs=CENT)
    assert coll.principal.sum() == pytest.approx(1_000_000.0, abs=CENT)
    assert not res.impaired.any()
    assert res.detail["reserve_end"][3, 0] == pytest.approx(0.0, abs=CENT)     # released with the last payment


def test_mini_deal_default_and_recovery_by_hand():
    d = mini_deal()
    coll, _ = run(d, [[0.10]], detail=True)
    default_1 = 100_000.0                                   # 10% of 1,000,000
    paying = 900_000.0
    sched = paying * 0.01 / (1.01 ** 3 - 1)                 # 297,019.90
    assert coll.chargeoffs[1, 0] == pytest.approx(default_1, abs=CENT)
    assert coll.interest[1, 0] == pytest.approx(paying * 0.01, abs=CENT)
    assert coll.pool_end[1, 0] == pytest.approx(paying - sched, abs=CENT)
    assert coll.recoveries[1, 0] == 0.0
    assert coll.recoveries[2, 0] == pytest.approx(0.12 * default_1 / 48, abs=CENT)   # 250.00 a month


def test_mini_deal_reserve_pays_parity_shortfall():
    """Wipe out a third of the pool at once: the pool falls below Class A, and the
    first-priority principal payment draws the reserve."""
    d = mini_deal()
    _, res = run(d, [[0.35]], detail=True)
    det = res.detail
    assert det["priority_principal"][1, 0, 0] > 0
    assert det["reserve_draw"].sum() > 0
    assert det["principal_paid"][:, 0, 1].sum() <= 150_000.0


def test_chargeoff_lag_delays_the_loss_and_keeps_the_loan_in_the_pool():
    d = mini_deal()
    now = run_collateral(d, [[0.10]], lag=0)
    later = run_collateral(d, [[0.10]], lag=2)
    assert now.chargeoffs[1, 0] == pytest.approx(100_000.0)
    assert later.chargeoffs[1, 0] == 0.0 and later.chargeoffs[3, 0] == pytest.approx(100_000.0)
    assert later.pool_end[1, 0] == pytest.approx(now.pool_end[1, 0] + 100_000.0, abs=CENT)
    assert later.interest[1, 0] == pytest.approx(now.interest[1, 0], abs=CENT)      # delinquent loans pay nothing


@pytest.mark.parametrize("k", [0.0, 1.0, 2.5, 4.0, 6.0, 9.0])
def test_cash_and_balances_tie_out(k):
    coll, res = run(DEAL, k * HAZARDS[None, :], detail=True)
    det = res.detail
    cash_in = coll.collections.sum() + DEAL.reserve_initial
    cash_out = (det["senior_fee"].sum() + det["servicing_fee"].sum() + det["interest_paid"].sum()
                + det["principal_paid"].sum() + det["residual"].sum() + det["reserve_end"][-1, 0])
    assert cash_in == pytest.approx(cash_out, abs=CENT)
    assert DEAL.pool_balance == pytest.approx(
        coll.principal.sum() + coll.chargeoffs.sum() + coll.pool_end[-1, 0], abs=CENT)
    assert DEAL.total_notes == pytest.approx(det["principal_paid"].sum() + res.principal_loss.sum(), abs=CENT)
    assert (det["balance_end"] >= -CENT).all() and (det["reserve_end"] >= -CENT).all()
    assert (det["residual"] >= -CENT).all()


def test_no_defaults_no_prepayment_follows_the_loan_schedule():
    coll = run_collateral(DEAL, np.zeros((1, 4)), cpr=0.0, detail=True)
    rm = DEAL.wa_rate / 12
    for g, seg in enumerate(DEAL.segments):
        bal0 = DEAL.segment_balances[g]
        n = seg.remaining_term
        after_six = bal0 * (1 - (1 + rm) ** -(n - 6)) / (1 - (1 + rm) ** -n)      # closed form
        assert coll.seg["paying_end"][6, 0, g] == pytest.approx(after_six, abs=CENT)
        assert coll.seg["paying_end"][n, 0, g] == pytest.approx(0.0, abs=CENT)
    assert coll.principal.sum() == pytest.approx(DEAL.pool_balance, abs=CENT)


def test_principal_is_sequential():
    """No class receives principal in a month that leaves a senior class outstanding."""
    for k in (1.0, 3.0, 5.0, 7.0):
        _, res = run(DEAL, k * HAZARDS[None, :], detail=True)
        det = res.detail
        for t in range(1, DEAL.n_periods + 1):
            for j in range(1, len(DEAL.classes)):
                if det["principal_paid"][t, 0, j] > CENT:
                    assert det["balance_end"][t, 0, :j].sum() <= CENT


def test_many_scenarios_at_once_equal_one_at_a_time():
    ks = np.array([0.5, 1.0, 3.3, 6.1])
    _, together = run(DEAL, ks[:, None] * HAZARDS[None, :])
    for i, k in enumerate(ks):
        _, alone = run(DEAL, k * HAZARDS[None, :])
        assert together.loss[i] == pytest.approx(alone.loss[0], abs=CENT)
        assert together.residual[i] == pytest.approx(alone.residual[0], abs=CENT)


def test_losses_rise_with_stress_and_reach_junior_classes_first():
    ks = np.linspace(0, 12, 241)
    _, res = an.at_multiples(DEAL, HAZARDS, ks)
    assert (np.diff(res.loss, axis=0) >= -CENT).all()
    first_hit = [int(np.argmax(res.impaired[:, j])) for j in range(4)]
    assert first_hit[3] < first_hit[2] < first_hit[1] < first_hit[0]


def test_calibration_hits_each_bucket_and_the_pool():
    coll = run_collateral(DEAL, HAZARDS[None, :])
    for got, bal, target in zip(coll.seg_chargeoffs[0], DEAL.segment_balances, DEAL.segment_targets):
        assert got / bal == pytest.approx(target, abs=1e-9)
    assert coll.chargeoffs.sum() / DEAL.pool_balance == pytest.approx(DEAL.base_gross_loss, abs=1e-9)


def test_breakeven_is_the_edge():
    """At the break-even multiple the class is whole; one basis point of multiple higher it is not."""
    for j, row in enumerate(an.breakeven(DEAL, HAZARDS)):
        _, res = an.at_multiples(DEAL, HAZARDS, [row["k"], row["k"] + 1e-4])
        assert not res.impaired[0, j]
        assert res.impaired[1, j]
