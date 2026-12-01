"""Cash flows: the loan pool by term bucket, then the payment waterfall.

Everything here works on S scenarios at once (arrays of length S), so the same
code runs the base case, a break-even search and a million Monte Carlo paths.
Period 0 is closing; periods 1..T are the monthly payment dates.

The workbook (absmodel/workbook.py) repeats these calculations as Excel formulas,
one row per month. tests/test_workbook.py holds the two to the cent.
"""
from dataclasses import dataclass, field

import numpy as np

from .inputs import Deal

CENT = 0.005   # half a cent: a balance below this is treated as repaid, a shortfall above it as a loss


def _as_s(x, s):
    """A scalar or a length-S vector, as a float array of length S."""
    return np.broadcast_to(np.asarray(x, dtype=float), (s,)).copy()


@dataclass
class Collateral:
    """Monthly pool cash flows. Arrays are [T+1, S]; the by-bucket ones are [T+1, S, G]."""
    interest: np.ndarray
    principal: np.ndarray          # scheduled plus prepaid
    recoveries: np.ndarray
    chargeoffs: np.ndarray
    new_delinquent: np.ndarray
    pool_beg: np.ndarray           # paying plus delinquent, start of month
    pool_end: np.ndarray           # paying plus delinquent, end of month
    delinquent_end: np.ndarray
    dilution_loss: np.ndarray      # [S], removed from the pool at closing
    seg_chargeoffs: np.ndarray     # [S, G], lifetime charge-offs by bucket
    seg: dict = field(default_factory=dict)   # by-bucket monthly detail, when asked for

    @property
    def collections(self) -> np.ndarray:
        return self.interest + self.principal + self.recoveries


def run_collateral(deal: Deal, hazards, cpr=None, recovery=None, dilution=None,
                   shape=None, lag=None, detail=False) -> Collateral:
    """Amortize the pool.

    hazards   [S, G] share of each bucket's paying loans that stops paying each month
    cpr       annual voluntary prepayment rate
    recovery  share of each charge-off collected, straight-line over deal.recovery_months
    dilution  share of the pool removed at closing with no cash (uncovered merchant returns)
    shape     [T] multiplier on the hazard by month (1.0 = flat)
    lag       months between the first missed payment and the charge-off

    A loan that stops paying in month t pays nothing from then on, stays in the pool
    balance through month t+lag-1, and is charged off in month t+lag.
    """
    hazards = np.atleast_2d(np.asarray(hazards, dtype=float))
    s, g = hazards.shape
    t_max = deal.n_periods
    lag = deal.chargeoff_lag if lag is None else lag
    cpr = _as_s(deal.base_cpr if cpr is None else cpr, s)
    recovery = _as_s(deal.base_recovery if recovery is None else recovery, s)
    dilution = _as_s(deal.base_dilution if dilution is None else dilution, s)
    shape = np.ones(t_max) if shape is None else np.asarray(shape, dtype=float)

    rm = deal.wa_rate / 12.0
    smm = 1.0 - (1.0 - cpr) ** (1.0 / 12.0)
    rem0 = np.array([seg.remaining_term for seg in deal.segments])
    bal0 = np.array(deal.segment_balances)

    paying = bal0[None, :] * (1.0 - dilution[:, None])       # [S, G]
    delinquent = np.zeros((s, g))

    z = lambda *dims: np.zeros((t_max + 1,) + dims)
    newdq = z(s, g)
    co = z(s, g)
    interest, principal, recoveries = z(s), z(s), z(s)
    pool_beg, pool_end, dq_end = z(s), z(s), z(s)
    pool_end[0] = paying.sum(axis=1)
    seg = {k: z(s, g) for k in ("paying_beg", "interest", "scheduled", "prepaid",
                                "paying_end", "delinquent_end")} if detail else {}

    for t in range(1, t_max + 1):
        n_rem = rem0 - t + 1                                  # payments left, by bucket
        mdr = np.minimum(1.0, hazards * shape[t - 1])
        pool_beg[t] = paying.sum(axis=1) + delinquent.sum(axis=1)

        stop = paying * mdr                                   # stops paying this month
        perf = paying - stop
        intr = perf * rm
        # level-payment principal share: rm / ((1 + rm)^n - 1); the last payment is the balance
        with np.errstate(divide="ignore", invalid="ignore"):
            amort = np.where(n_rem > 1, rm / ((1.0 + rm) ** np.maximum(n_rem, 2) - 1.0),
                             np.where(n_rem == 1, 1.0, 0.0))
        sched = perf * amort[None, :]
        prepaid = (perf - sched) * smm[:, None]
        paying_end = perf - sched - prepaid

        newdq[t] = stop
        if t - lag >= 1:
            co[t] = newdq[t - lag]
        delinquent = delinquent + stop - co[t]

        lo = max(1, t - deal.recovery_months)
        recoveries[t] = recovery / deal.recovery_months * co[lo:t].sum(axis=(0, 2)) if t > 1 else 0.0
        interest[t] = intr.sum(axis=1)
        principal[t] = (sched + prepaid).sum(axis=1)
        dq_end[t] = delinquent.sum(axis=1)
        pool_end[t] = paying_end.sum(axis=1) + dq_end[t]
        if detail:
            seg["paying_beg"][t], seg["interest"][t] = paying, intr
            seg["scheduled"][t], seg["prepaid"][t] = sched, prepaid
            seg["paying_end"][t], seg["delinquent_end"][t] = paying_end, delinquent
        paying = paying_end

    if detail:
        seg["new_delinquent"], seg["chargeoffs"] = newdq, co
    return Collateral(interest=interest, principal=principal, recoveries=recoveries,
                      chargeoffs=co.sum(axis=2), new_delinquent=newdq.sum(axis=2),
                      pool_beg=pool_beg, pool_end=pool_end, delinquent_end=dq_end,
                      dilution_loss=bal0.sum() * dilution, seg_chargeoffs=co.sum(axis=0), seg=seg)


@dataclass
class Result:
    """What the notes received. Per-class arrays are [S, C]."""
    principal_loss: np.ndarray     # unpaid principal at the legal final
    interest_loss: np.ndarray      # unpaid interest at the legal final
    interest_late: np.ndarray      # True if interest was ever paid late
    payoff_month: np.ndarray       # month the class reached zero (0 = never)
    wal_years: np.ndarray          # weighted-average life of principal actually paid
    interest_paid: np.ndarray
    residual: np.ndarray           # [S] total released to the certificate holders
    reserve_drawn: np.ndarray      # [S] total drawn from the reserve account
    gross_loss: np.ndarray         # [S] lifetime charge-offs
    recoveries_by_final: np.ndarray  # [S]
    dilution_loss: np.ndarray      # [S]
    detail: dict = field(default_factory=dict)

    @property
    def loss(self) -> np.ndarray:
        return self.principal_loss + self.interest_loss

    @property
    def impaired(self) -> np.ndarray:
        return self.loss > CENT


def run_waterfall(deal: Deal, coll: Collateral, detail=False, reserve_covers_fourth=True) -> Result:
    """Apply each month's collections in the order of Table 3 of the presale.

    Priorities 1 to 14 may be paid from the reserve account when collections run
    out; 15 onward are paid from collections only.
    """
    t_max, s = deal.n_periods, coll.pool_end.shape[1]
    c = len(deal.classes)
    orig = np.array(deal.note_balances)
    cpn = np.array(deal.coupons) / 12.0
    bal = np.tile(orig, (s, 1))
    carry = np.zeros((s, c))                  # note interest due but not yet paid
    reserve = np.full(s, deal.reserve_initial)

    late = np.zeros((s, c), dtype=bool)
    payoff = np.zeros((s, c), dtype=int)
    wal_num = np.zeros((s, c))
    int_paid_total = np.zeros((s, c))
    residual_total, drawn_total = np.zeros(s), np.zeros(s)

    d = {}
    if detail:
        z = lambda *dims: np.zeros((t_max + 1,) + dims)
        d = {k: z(s) for k in ("senior_fee", "servicing_fee", "reserve_draw", "reserve_topup",
                               "reserve_end", "regular_principal", "residual", "target_oc",
                               "oc_end", "notes_end")}
        d.update({k: z(s, c) for k in ("interest_due", "interest_paid", "final_principal",
                                       "priority_principal", "principal_paid", "balance_end")})
        d["balance_end"][0] = bal
        d["reserve_end"][0] = reserve
        d["notes_end"][0] = bal.sum(axis=1)
        d["oc_end"][0] = coll.pool_end[0] - bal.sum(axis=1)

    for t in range(1, t_max + 1):
        cash = coll.collections[t].copy()
        res = reserve.copy()
        pool_end = coll.pool_end[t]
        active = bal.sum(axis=1) > CENT
        prin_paid = np.zeros((s, c))
        prio = np.zeros((s, c))
        final = np.zeros((s, c))

        def pay(due, from_reserve=True):
            nonlocal cash, res
            p = np.minimum(due, cash)
            cash = cash - p
            if from_reserve:
                r = np.minimum(due - p, res)
                res = res - r
                p = p + r
            return p

        def to_notes(amount, last):
            """Pay principal in order of seniority, down to class index `last`."""
            for j in range(last + 1):
                x = np.minimum(amount, bal[:, j])
                bal[:, j] -= x
                prin_paid[:, j] += x
                amount = amount - x

        senior_fee = pay(np.where(active, deal.senior_fee_monthly, 0.0))                      # 1
        servicing = pay(np.where(active, coll.pool_beg[t] * deal.servicing_fee_rate / 12.0
                                 + deal.backup_fee_monthly, 0.0))                            # 2
        int_due = np.zeros((s, c))
        int_paid = np.zeros((s, c))
        for j in range(c):
            int_due[:, j] = bal[:, j] * cpn[j] + carry[:, j]
            int_paid[:, j] = pay(int_due[:, j])                                               # 3, 6, 9, 12
            carry[:, j] = int_due[:, j] - int_paid[:, j]
            late[:, j] |= carry[:, j] > CENT
            if t == t_max:                                                                    # 4, 7, 10, 13
                x = pay(bal[:, j].copy())
                bal[:, j] -= x
                prin_paid[:, j] += x
                final[:, j] = x
            # 5, 8, 11, 14: bring classes A..j back to parity with the pool
            due = np.maximum(0.0, bal[:, :j + 1].sum(axis=1) - pool_end)
            paid = pay(due, from_reserve=reserve_covers_fourth or j < c - 1)
            prio[:, j] = paid
            to_notes(paid, j)

        notes_now = bal.sum(axis=1)                                                           # 15
        topup = np.minimum(np.maximum(np.where(notes_now > CENT, deal.reserve_initial, 0.0) - res, 0.0), cash)
        cash = cash - topup
        res = res + topup

        target_oc = np.maximum(deal.oc_target_pct * pool_end, deal.oc_floor)                  # 16
        reg_due = np.maximum(0.0, notes_now - np.maximum(0.0, pool_end - target_oc))
        regular = np.minimum(reg_due, cash)
        cash = cash - regular
        to_notes(regular.copy(), c - 1)

        notes_end = bal.sum(axis=1)
        release = np.where(notes_end <= CENT, res, 0.0)       # the reserve goes back once the notes are gone
        res = res - release
        residual = cash + release                                                             # 17 to 19

        draw = np.maximum(0.0, reserve - (res - topup + release))
        payoff = np.where((payoff == 0) & (bal <= CENT) & (prin_paid > 0), t, payoff)
        wal_num += prin_paid * t
        int_paid_total += int_paid
        residual_total += residual
        drawn_total += draw
        reserve = res

        if detail:
            d["senior_fee"][t], d["servicing_fee"][t] = senior_fee, servicing
            d["interest_due"][t], d["interest_paid"][t] = int_due, int_paid
            d["priority_principal"][t], d["principal_paid"][t] = prio, prin_paid
            d["final_principal"][t] = final
            d["reserve_draw"][t], d["reserve_topup"][t], d["reserve_end"][t] = draw, topup, res
            d["regular_principal"][t], d["residual"][t] = regular, residual
            d["target_oc"][t], d["balance_end"][t] = target_oc, bal
            d["notes_end"][t], d["oc_end"][t] = notes_end, pool_end - notes_end

    paid = orig[None, :] - bal
    with np.errstate(divide="ignore", invalid="ignore"):
        wal = np.where(paid > 0, wal_num / np.maximum(paid, 1e-12) / 12.0, 0.0)
    return Result(principal_loss=bal, interest_loss=carry, interest_late=late, payoff_month=payoff,
                  wal_years=wal, interest_paid=int_paid_total, residual=residual_total,
                  reserve_drawn=drawn_total, gross_loss=coll.chargeoffs.sum(axis=0),
                  recoveries_by_final=coll.recoveries.sum(axis=0), dilution_loss=coll.dilution_loss,
                  detail=d)


def run(deal: Deal, hazards, detail=False, reserve_covers_fourth=True, **collateral_kwargs):
    """Pool cash flows and the waterfall in one call. Returns (Collateral, Result)."""
    coll = run_collateral(deal, hazards, detail=detail, **collateral_kwargs)
    return coll, run_waterfall(deal, coll, detail=detail, reserve_covers_fourth=reserve_covers_fourth)
