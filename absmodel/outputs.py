"""Build every saved model output from the deal inputs.

    build_model()       -> the dict saved as outputs/model.json
    build_cashflows()   -> rows saved as outputs/base_cashflows.csv
    build_montecarlo()  -> the dict saved as outputs/montecarlo.json

The README, memo, walkthrough and workbook read these files; nothing downstream
recomputes a number.
"""
import csv
import json
from datetime import date
from pathlib import Path

import numpy as np

from . import analysis as an
from . import montecarlo as mc
from .engine import run, run_collateral, run_waterfall
from .inputs import ROOT, Deal, load_deal, load_json

OUT = ROOT / "outputs"


def payment_date(t: int) -> str:
    """Payment date of period t: the 15th, starting December 2026."""
    first = date.fromisoformat(load_json("assumptions.json")["first_payment_date"]["value"])
    m = first.month - 1 + (t - 1)
    return date(first.year + m // 12, m % 12 + 1, first.day).isoformat()


def reconciliation(deal: Deal) -> dict:
    """Recompute what the presale states from the model's own inputs."""
    d = load_json("deal.json")
    stated = d["presale_stated"]
    pool, notes = deal.pool_balance, np.array(deal.note_balances)
    junior = np.array([notes[j + 1:].sum() for j in range(len(notes))])
    oc = pool - notes.sum()
    segs = deal.segments
    wa_orig = sum(s.share * s.original_term for s in segs)
    wa_rem = sum(s.share * s.remaining_term for s in segs)
    weighted_cedr = sum(s.share * s.cedr for s in segs)

    # the pool factor implied by scheduled amortization alone, for comparison with the stated one
    rm = deal.wa_rate / 12.0
    orig_per_dollar = sum(
        s.share * (1 - (1 + rm) ** -s.original_term) / (1 - (1 + rm) ** -s.remaining_term) for s in segs)
    pool_factor_stated = d["pool"]["balance"]["value"] / d["pool"]["original_balance"]["value"]

    return {
        "pool_balance": pool,
        "pool_balance_table1": d["pool"]["balance_table1"]["value"],
        "total_notes": float(notes.sum()),
        "oc_amount": float(oc),
        "oc_pct": float(oc / pool), "oc_pct_stated": stated["oc_initial"]["value"],
        "subordination": [float(x / pool) for x in junior], "subordination_stated": stated["subordination"]["value"],
        "hard_ce": [float((x + oc) / pool) for x in junior], "hard_ce_stated": stated["hard_ce"]["value"],
        "hard_ce_with_reserve": [float((x + oc + deal.reserve_initial) / pool) for x in junior],
        "hard_ce_fitch_stated": d["credit"]["fitch_hard_ce"]["value"],
        "class_share": [float(x / notes.sum()) for x in notes], "class_share_stated": stated["class_share_of_notes"]["value"],
        "reserve_amount": deal.reserve_initial,
        "reserve_pct_of_pool": float(deal.reserve_initial / pool), "reserve_pct_stated": stated["reserve_pct_of_pool"]["value"],
        "oc_floor": deal.oc_floor, "oc_floor_pct_of_pool": float(deal.oc_floor / pool),
        "oc_floor_pct_stated": stated["oc_floor_pct"]["value"],
        "oc_floor_pct_of_notes": float(deal.oc_floor / notes.sum()),
        "wa_original_term": wa_orig, "wa_original_term_stated": d["pool"]["wa_original_term"]["value"],
        "wa_remaining_term": wa_rem, "wa_remaining_term_stated": d["pool"]["wa_remaining_term"]["value"],
        "weighted_cedr": weighted_cedr, "base_gross_loss_stated": deal.base_gross_loss,
        "cedr_scale": deal.base_gross_loss / weighted_cedr,
        "pool_factor_stated": pool_factor_stated, "pool_factor_scheduled_only": 1.0 / orig_per_dollar,
        "average_loan_balance": pool / d["pool"]["loan_count"]["value"],
        "sp_stress_multiples": [r["cumulative_default"] / deal.base_gross_loss
                                for r in d["credit"]["sp_stress_scenarios"]["rows"]],
        "wa_note_coupon": float((notes * np.array(deal.coupons)).sum() / notes.sum()),
    }


def excess_spread_at_closing(deal: Deal) -> dict:
    """Annual rate, as a share of the pool balance, before any losses."""
    pool = deal.pool_balance
    note_cost = sum(b * c for b, c in zip(deal.note_balances, deal.coupons)) / pool
    fees = deal.servicing_fee_rate + (deal.senior_fee_monthly + deal.backup_fee_monthly) * 12 / pool
    return {"asset_yield": deal.wa_rate, "note_cost": note_cost, "fees": fees,
            "excess_spread": deal.wa_rate - note_cost - fees}


def _breakeven_block(deal, hazards, **kw):
    rows = an.breakeven(deal, hazards, **kw)
    strict = an.breakeven(deal, hazards, timely_interest=True, **kw)
    for r, s in zip(rows, strict):
        r["cgl_timely_interest"] = s["cgl"]
        r["multiple_timely_interest"] = s["multiple"]
    return rows


def build_model(deal: Deal | None = None) -> dict:
    deal = deal or load_deal()
    d = load_json("deal.json")
    a = load_json("assumptions.json")
    pool = deal.pool_balance
    hazards = an.calibrate(deal)

    # ---- base case
    coll, res = run(deal, hazards[None, :], detail=True)
    base = an.summarize(deal, coll, res)
    det = res.detail
    fees = float(det["senior_fee"].sum() + det["servicing_fee"].sum())
    note_interest = float(det["interest_paid"].sum())
    base.update({
        "fees_paid": fees, "note_interest_paid": note_interest,
        "excess_spread_dollars": base["interest_collected"] + base["recoveries_by_final"] - fees - note_interest,
        "pool_factor_month_12": float(coll.pool_end[12, 0] / pool),
        "class_a_factor_month_11": float(det["balance_end"][11, 0, 0] / deal.note_balances[0]),
        "residual_first_month": float(det["residual"][1, 0]),
        "oc_month_12_pct_of_pool": float(det["oc_end"][12, 0] / coll.pool_end[12, 0]),
        "seg_cgl": [float(x / b) for x, b in zip(coll.seg_chargeoffs[0], deal.segment_balances)],
        "cleanup_call_month": int(np.argmax(coll.pool_end[1:, 0] < d["structure"]["cleanup_call_pct"]["value"] * pool) + 1),
        "last_loan_month": int(max(s.remaining_term for s in deal.segments)),
    })
    base["excess_spread_pct_of_pool"] = base["excess_spread_dollars"] / pool

    # ---- break-evens, everything else at the base case
    breakeven = _breakeven_block(deal, hazards)

    # ---- the curve from no defaults to total loss, for the chart and the workbook checks
    ks = np.round(np.arange(0.0, 10.0001, 0.05), 2)
    _, grid = an.at_multiples(deal, hazards, ks)
    curve = {"k": [float(x) for x in ks], "cgl": [float(x) for x in grid.gross_loss / pool],
             "class_loss_share": [[float(x) for x in grid.loss[:, j] / deal.note_balances[j]]
                                  for j in range(len(deal.classes))]}

    # ---- S&P's own stress scenarios, run through this model
    sp = []
    for j, row in enumerate(d["credit"]["sp_stress_scenarios"]["rows"]):
        kw = dict(cpr=row["prepayment"], recovery=row["recovery"], dilution=row["dilution"])
        k = an.multiple_for_cgl(deal, hazards, row["cumulative_default"], **kw)
        c2, r2 = run(deal, k * hazards[None, :], **kw)
        be = an.breakeven(deal, hazards, **kw)[j]
        sp.append({
            "class": row["class"], "scenario": row["scenario"],
            "cumulative_default": row["cumulative_default"], "recovery": row["recovery"],
            "dilution": row["dilution"], "prepayment": row["prepayment"],
            "multiple_of_base": row["cumulative_default"] / deal.base_gross_loss,
            "k": float(k), "model_cgl": float(r2.gross_loss[0] / pool),
            "class_loss": float(r2.loss[0, j]), "repaid_in_full": bool(not r2.impaired[0, j]),
            "interest_late": bool(r2.interest_late[0, j]),
            "payoff_month": int(r2.payoff_month[0, j]),
            "class_a_payoff_month": int(r2.payoff_month[0, 0]),
            "breakeven_cgl_same_assumptions": be["cgl"],
            "cushion": be["cgl"] / row["cumulative_default"],
        })

    # ---- sensitivities: recalibrate to the same 7.70%, then find the break-evens again
    sens_cfg = a["sensitivity_timing_shapes"]
    front = an.timing_shape(deal, sens_cfg["front_loaded"]["months_1_6"], sens_cfg["front_loaded"]["months_7_12"],
                            sens_cfg["front_loaded"]["after"])
    back = an.timing_shape(deal, sens_cfg["back_loaded"]["months_1_6"], sens_cfg["back_loaded"]["months_7_12"],
                           sens_cfg["back_loaded"]["after"])
    cases = [
        ("base", "Base case", {}),
        *[(f"cpr_{round(100 * x)}", f"Prepayment {x:.0%} a year", {"cpr": x}) for x in a["prepayment_cpr"]["sensitivities"]],
        ("recovery_0", "No recoveries", {"recovery": 0.0}),
        ("dilution", f"Returns of {d['credit']['sp_base_dilution']['value']:.1%} of the pool, not covered by Affirm",
         {"dilution": d["credit"]["sp_base_dilution"]["value"]}),
        ("front_loaded", "Front-loaded defaults", {"shape": front}),
        ("back_loaded", "Back-loaded defaults", {"shape": back}),
        ("chargeoff_lag", "120-day charge-off lag from a fully current pool", {"lag": deal.sens_chargeoff_lag}),
    ]
    calib_keys = ("cpr", "shape", "lag")
    sens = []
    for key, label, kw in cases:
        hz = an.calibrate(deal, **{k: v for k, v in kw.items() if k in calib_keys})
        rows = an.breakeven(deal, hz, **kw)
        c3, r3 = run(deal, hz[None, :], **kw)
        sens.append({"key": key, "label": label,
                     "cgl": [r["cgl"] for r in rows], "multiple": [r["multiple"] for r in rows],
                     "base_all_repaid": bool(not r3.impaired.any()),
                     "base_residual": float(r3.residual[0])})

    # ---- the 120-day lag version against S&P's BBB stress (the reconciliation failure, kept as a record)
    bbb = d["credit"]["sp_stress_scenarios"]["rows"][3]
    lag = deal.sens_chargeoff_lag
    kw = dict(cpr=bbb["prepayment"], recovery=bbb["recovery"], dilution=bbb["dilution"], lag=lag)
    hz_lag = an.calibrate(deal, lag=lag)
    k_lag = an.multiple_for_cgl(deal, hz_lag, bbb["cumulative_default"], **kw)
    c4, r4 = run(deal, k_lag * hz_lag[None, :], detail=True, **kw)
    k0 = sp[3]["k"]
    kw0 = {k: v for k, v in kw.items() if k != "lag"}
    c5, r5 = run(deal, k0 * hazards[None, :], detail=True, **kw0)
    # same lagged cash, but the tests see the loss as soon as the loan stops paying
    c4b = run_collateral(deal, k_lag * hz_lag[None, :], **kw)
    c4b.pool_end = c4b.pool_end - c4b.delinquent_end
    r4b = run_waterfall(deal, c4b)
    lag_record = {
        "lag_months": lag,
        "class_d_loss_bbb_stress": float(r4.loss[0, 3]),
        "class_a_payoff_month_bbb_stress": int(r4.payoff_month[0, 0]),
        "residual_released_months_1_to_4": float(r4.detail["residual"][1:lag + 1, 0].sum()),
        "residual_released_months_1_to_4_base_treatment": float(r5.detail["residual"][1:lag + 1, 0].sum()),
        "class_d_loss_if_recognised_at_once": float(r4b.loss[0, 3]),
    }

    lag_record["k"] = float(k_lag)

    # ---- the scenarios the workbook carries, one tab each
    floor4 = lambda x: float(np.floor(x * 1e4) / 1e4)
    ratings = [c["sp_rating"].split()[0] for c in d["notes"]["classes"]]
    scen = [{"sheet": "Base", "label": "Base case: S&P's expected gross loss, 7.70% of the pool", "tests": None,
             "k": 1.0, "cpr": deal.base_cpr, "recovery": deal.base_recovery, "dilution": deal.base_dilution,
             "lag": deal.chargeoff_lag}]
    for row in breakeven:
        scen.append({"sheet": f"BE_{row['class']}", "tests": row["class"],
                     "label": f"Class {row['class']} break-even: the highest default multiple, to four decimals, "
                              f"at which Class {row['class']} is repaid in full",
                     "k": floor4(row["k"]), "cpr": deal.base_cpr, "recovery": deal.base_recovery,
                     "dilution": deal.base_dilution, "lag": deal.chargeoff_lag})
    for row, rating in zip(sp, ratings):
        scen.append({"sheet": f"SP_{row['scenario']}", "tests": row["class"],
                     "label": f"S&P's '{row['scenario']}' stress, the one applied to Class {row['class']}: "
                              f"{row['cumulative_default']:.2%} defaults, {row['recovery']:.1%} recovery, "
                              f"{row['dilution']:.1%} dilution",
                     "k": row["k"], "cpr": row["prepayment"], "recovery": row["recovery"],
                     "dilution": row["dilution"], "lag": deal.chargeoff_lag})
    scen.append({"sheet": "Lag_BBB", "tests": "D",
                 "label": "S&P's 'BBB' stress with a 120-day charge-off lag from a fully current pool "
                          "(the version that did not reconcile)",
                 "k": float(k_lag), "cpr": bbb["prepayment"], "recovery": bbb["recovery"],
                 "dilution": bbb["dilution"], "lag": lag})
    scen.append({"sheet": "Sandbox", "tests": "D",
                 "label": "Yours to change. Starts 0.01 above the Class D break-even multiple, where Class D "
                          "first loses money",
                 "k": floor4(breakeven[3]["k"]) + 0.01, "cpr": deal.base_cpr, "recovery": deal.base_recovery,
                 "dilution": deal.base_dilution, "lag": deal.chargeoff_lag})
    for i, sc in enumerate(scen, start=1):
        sc["n"] = i

    # ---- the other reading of what the reserve may pay
    alt = an.breakeven(deal, hazards, reserve_covers_fourth=False)
    reserve_check = {"cgl_reserve_excludes_fourth_priority": [r["cgl"] for r in alt],
                     "max_difference": float(max(abs(x["cgl"] - y["cgl"]) for x, y in zip(alt, breakeven)))}

    return {
        "deal": deal.name,
        "reconciliation": reconciliation(deal),
        "excess_spread_at_closing": excess_spread_at_closing(deal),
        "calibration": {
            "segment_targets": list(deal.segment_targets),
            "monthly_default_rate": [float(x) for x in hazards],
            "annual_default_rate": [float(1 - (1 - x) ** 12) for x in hazards],
        },
        "base": base,
        "breakeven": breakeven,
        "sp_stress": sp,
        "sensitivities": sens,
        "chargeoff_lag_record": lag_record,
        "reserve_reading_check": reserve_check,
        "workbook_scenarios": scen,
        "stress_curve": curve,
    }


def build_cashflows(deal: Deal | None = None, k: float = 1.0) -> list:
    """Month-by-month base-case cash flows, one dict per payment date."""
    deal = deal or load_deal()
    hazards = an.calibrate(deal)
    coll, res = run(deal, k * hazards[None, :], detail=True)
    det = res.detail
    rows = []
    for t in range(1, deal.n_periods + 1):
        row = {"period": t, "payment_date": payment_date(t),
               "pool_beg": coll.pool_beg[t, 0], "defaults": coll.chargeoffs[t, 0],
               "interest_collected": coll.interest[t, 0], "principal_collected": coll.principal[t, 0],
               "recoveries": coll.recoveries[t, 0], "pool_end": coll.pool_end[t, 0],
               "senior_fee": det["senior_fee"][t, 0], "servicing_fee": det["servicing_fee"][t, 0]}
        for j, name in enumerate(deal.classes):
            row[f"interest_{name}"] = det["interest_paid"][t, 0, j]
        for j, name in enumerate(deal.classes):
            row[f"principal_{name}"] = det["principal_paid"][t, 0, j]
        for j, name in enumerate(deal.classes):
            row[f"balance_{name}"] = det["balance_end"][t, 0, j]
        row.update({"reserve_draw": det["reserve_draw"][t, 0], "reserve_end": det["reserve_end"][t, 0],
                    "target_oc": det["target_oc"][t, 0], "oc_end": det["oc_end"][t, 0],
                    "residual": det["residual"][t, 0]})
        rows.append({k_: (round(float(v), 2) if not isinstance(v, (int, str)) else v) for k_, v in row.items()})
    return rows


def fred_stats(series: str) -> dict:
    path = ROOT / "data" / "fred" / f"{series}.csv"
    with path.open() as f:
        obs = [(r["observation_date"], float(r[series])) for r in csv.DictReader(f) if r[series] not in ("", ".")]
    vals = np.array([v for _, v in obs]) / 100.0
    lo, hi = int(vals.argmin()), int(vals.argmax())
    return {"series": series, "observations": len(obs), "first": obs[0][0], "last": obs[-1][0],
            "mean": float(vals.mean()), "sd": float(vals.std(ddof=1)),
            "min": float(vals[lo]), "min_date": obs[lo][0], "max": float(vals[hi]), "max_date": obs[hi][0],
            "latest": float(vals[-1])}


def build_montecarlo(deal: Deal | None = None, paths: int | None = None) -> dict:
    deal = deal or load_deal()
    cfg = load_json("assumptions.json")["monte_carlo"]
    paths = paths or cfg["paths"]
    loans = load_json("deal.json")["pool"]["loan_count"]["value"]
    pd = deal.base_gross_loss
    rho_basel = mc.basel_other_retail_correlation(pd)
    fred = fred_stats("CORCACBS")
    rho_fred = mc.implied_correlation(fred["mean"], fred["sd"])
    runs = [("basel", "Basel 'other retail' formula", rho_basel),
            ("fred", "Fitted to bank consumer-loan charge-offs, 1985 to 2026", rho_fred),
            ("double", "Twice the Basel figure", 2 * rho_basel),
            ("mortgage", "Basel residential-mortgage correlation", 0.15)]
    out = {"paths": paths, "seed": cfg["seed"], "pd": pd,
           "rho_basel": rho_basel, "rho_fred": rho_fred, "fred": fred,
           "fred_other_consumer": fred_stats("COROCLACBS"),
           "idiosyncratic_sd": mc.idiosyncratic_sd(pd, loans), "loans": loans,
           "systematic_sd_basel": mc.vasicek_sd(pd, rho_basel),
           "runs": []}
    for key, label, rho in runs:
        r = mc.simulate(deal, rho, paths, cfg["seed"])
        r.update({"key": key, "label": label})
        out["runs"].append(r)

    # what if the base case itself is too low? Closed form, no simulation.
    out["base_case_error"] = [
        {"pd_scale": scale, "pd": pd * scale, "rho_key": key, "rho": rho,
         "probability": [c["probability"] for c in mc.closed_form(deal, rho, pd_scale=scale)]}
        for scale in cfg["base_case_error_scales"] for key, _, rho in runs if key in ("basel", "double", "mortgage")]
    return out


def write_json(name: str, obj) -> Path:
    OUT.mkdir(exist_ok=True)
    path = OUT / name
    path.write_text(json.dumps(obj, indent=1) + "\n")
    return path


def write_cashflows(rows: list) -> Path:
    OUT.mkdir(exist_ok=True)
    path = OUT / "base_cashflows.csv"
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return path
