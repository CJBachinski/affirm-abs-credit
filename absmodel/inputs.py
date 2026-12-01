"""Load the deal from data/deal.json (sourced figures) and data/assumptions.json (assumptions).

Nothing numeric about the deal is typed anywhere else in the code.
"""
import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


@dataclass(frozen=True)
class Segment:
    """One term bucket of the pool (Table 4 of the presale)."""
    original_term: int
    share: float           # of the cutoff pool balance
    cedr: float            # S&P's cumulative expected default rate, as published
    remaining_term: int    # original term less seasoning


@dataclass(frozen=True)
class Deal:
    name: str
    pool_balance: float
    classes: tuple          # ("A", "B", "C", "D")
    note_balances: tuple
    coupons: tuple
    wa_rate: float
    segments: tuple
    oc_target_pct: float
    oc_floor: float
    reserve_initial: float
    senior_fee_monthly: float
    servicing_fee_rate: float
    backup_fee_monthly: float
    base_gross_loss: float      # S&P base case, share of cutoff pool balance
    base_recovery: float
    recovery_months: int
    chargeoff_lag: int          # months from default to charge-off in the base case
    sens_chargeoff_lag: int     # the 120-days-past-due sensitivity, in months
    base_cpr: float
    base_dilution: float
    n_periods: int

    @property
    def total_notes(self) -> float:
        return float(sum(self.note_balances))

    @property
    def segment_balances(self) -> tuple:
        return tuple(self.pool_balance * s.share for s in self.segments)

    @property
    def segment_targets(self) -> tuple:
        """Lifetime charge-off rate each bucket is calibrated to: the published
        rates, scaled by one factor so the pool total equals the stated base case."""
        weighted = sum(s.share * s.cedr for s in self.segments)
        scale = self.base_gross_loss / weighted
        return tuple(s.cedr * scale for s in self.segments)


def load_json(name: str) -> dict:
    return json.loads((DATA / name).read_text())


def load_deal() -> Deal:
    d = load_json("deal.json")
    a = load_json("assumptions.json")
    seasoning = a["seasoning_months"]["value"]
    segments = tuple(
        Segment(r["original_term"], r["share"], r["cedr"], r["original_term"] - seasoning)
        for r in d["pool"]["segments"]["rows"])
    classes = d["notes"]["classes"]
    total_notes = sum(c["balance"] for c in classes)
    st = d["structure"]
    cr = d["credit"]
    return Deal(
        name=d["deal"]["name"],
        pool_balance=float(d["pool"]["balance"]["value"]),
        classes=tuple(c["name"] for c in classes),
        note_balances=tuple(float(c["balance"]) for c in classes),
        coupons=tuple(c["coupon"] for c in classes),
        wa_rate=a["single_contract_rate"]["value"],
        segments=segments,
        oc_target_pct=st["oc_target_pct_of_pool"]["value"],
        oc_floor=float(st["oc_floor"]["value"]),
        reserve_initial=st["reserve_pct_of_initial_notes"]["value"] * total_notes,
        senior_fee_monthly=st["senior_fee_cap_annual"]["value"] / 12.0,
        servicing_fee_rate=st["servicing_fee_rate"]["value"],
        backup_fee_monthly=float(st["backup_servicing_fee_monthly"]["value"]),
        base_gross_loss=cr["sp_base_gross_loss"]["value"],
        base_recovery=cr["sp_base_recovery_rate"]["value"],
        recovery_months=cr["sp_recovery_months"]["value"],
        chargeoff_lag=a["chargeoff_lag_months"]["value"],
        sens_chargeoff_lag=cr["chargeoff_days_past_due"]["value"] // 30,
        base_cpr=a["prepayment_cpr"]["value"],
        base_dilution=a["base_dilution"]["value"],
        n_periods=a["n_periods"]["value"],
    )
