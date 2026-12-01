"""Calibration, the base case, break-evens, the S&P stress replication and sensitivities."""
import numpy as np

from .engine import CENT, run, run_collateral
from .inputs import Deal

K_MAX = 80.0     # the largest hazard multiple searched; monthly rates are capped at 100%


def calibrate(deal: Deal, targets=None, **kw) -> np.ndarray:
    """The flat monthly stop-paying rate for each bucket that makes its lifetime
    charge-offs equal its target share of the cutoff balance. Bisection, bucket by bucket."""
    targets = np.array(deal.segment_targets if targets is None else targets)
    want = targets * np.array(deal.segment_balances)
    lo, hi = np.zeros(len(want)), np.full(len(want), 0.5)
    for _ in range(80):
        mid = (lo + hi) / 2.0
        got = run_collateral(deal, mid[None, :], **kw).seg_chargeoffs[0]
        lo = np.where(got < want, mid, lo)
        hi = np.where(got < want, hi, mid)
    return (lo + hi) / 2.0


def at_multiples(deal: Deal, base_hazards, ks, **kw):
    """Run the deal at each hazard multiple in ks. Returns (Collateral, Result)."""
    ks = np.atleast_1d(np.asarray(ks, dtype=float))
    return run(deal, ks[:, None] * np.asarray(base_hazards)[None, :], **kw)


def cgl(deal: Deal, result) -> np.ndarray:
    """Lifetime charge-offs as a share of the cutoff pool balance."""
    return result.gross_loss / deal.pool_balance


def multiple_for_cgl(deal: Deal, base_hazards, target: float, **kw) -> float:
    """The hazard multiple at which lifetime charge-offs equal `target` of the pool."""
    lo, hi = 0.0, K_MAX
    for _ in range(80):
        mid = (lo + hi) / 2.0
        got = run_collateral(deal, mid * np.asarray(base_hazards)[None, :],
                             **{k: v for k, v in kw.items() if k != "reserve_covers_fourth"}
                             ).chargeoffs.sum() / deal.pool_balance
        lo, hi = (mid, hi) if got < target else (lo, mid)
    return (lo + hi) / 2.0


def _last_clean(flags: np.ndarray) -> int:
    """Index of the last False before the first True; flags must be monotone."""
    if flags.any():
        first = int(np.argmax(flags))
        if not flags[first:].all():
            raise ValueError("impairment is not monotone in the stress multiple")
        return first - 1
    return len(flags) - 1


def breakeven(deal: Deal, base_hazards, timely_interest=False, **kw) -> list:
    """For each class, the largest hazard multiple at which it is repaid in full.

    timely_interest=True also counts a class as failed the first time its interest
    is paid late, which is the stricter test the rating agencies describe.
    """
    out = []
    for j, name in enumerate(deal.classes):
        lo, hi = 0.0, K_MAX
        for _ in range(7):
            ks = np.linspace(lo, hi, 201)
            _, res = at_multiples(deal, base_hazards, ks, **kw)
            bad = res.impaired[:, j] | (res.interest_late[:, j] if timely_interest else False)
            i = _last_clean(bad)
            if i < 0:
                raise ValueError(f"class {name} is impaired with no defaults at all")
            if i == len(ks) - 1:
                raise ValueError(f"class {name} survives the largest multiple searched")
            lo, hi = ks[i], ks[i + 1]
        _, at = at_multiples(deal, base_hazards, [lo, hi], **kw)
        out.append({"class": name, "k": float(lo), "k_first_loss": float(hi),
                    "cgl": float(cgl(deal, at)[0]),
                    "multiple": float(cgl(deal, at)[0] / deal.base_gross_loss),
                    "net_loss": float((at.gross_loss[0] - at.recoveries_by_final[0]) / deal.pool_balance)})
    return out


def summarize(deal: Deal, coll, res, i=0) -> dict:
    """One scenario's headline numbers as plain floats."""
    return {
        "cgl": float(res.gross_loss[i] / deal.pool_balance),
        "gross_loss": float(res.gross_loss[i]),
        "recoveries_by_final": float(res.recoveries_by_final[i]),
        "net_loss": float((res.gross_loss[i] - res.recoveries_by_final[i]) / deal.pool_balance),
        "dilution_loss": float(res.dilution_loss[i]),
        "interest_collected": float(coll.interest[:, i].sum()),
        "principal_collected": float(coll.principal[:, i].sum()),
        "residual": float(res.residual[i]),
        "reserve_drawn": float(res.reserve_drawn[i]),
        "classes": [{
            "class": name,
            "principal_loss": float(res.principal_loss[i, j]),
            "interest_loss": float(res.interest_loss[i, j]),
            "impaired": bool(res.impaired[i, j]),
            "interest_late": bool(res.interest_late[i, j]),
            "payoff_month": int(res.payoff_month[i, j]),
            "wal_years": float(res.wal_years[i, j]),
            "interest_paid": float(res.interest_paid[i, j]),
        } for j, name in enumerate(deal.classes)],
    }


def timing_shape(deal: Deal, early: float, mid: float, late: float) -> np.ndarray:
    """A three-step hazard curve: months 1-6, 7-12, and after."""
    shape = np.full(deal.n_periods, late)
    shape[:6], shape[6:12] = early, mid
    return shape
