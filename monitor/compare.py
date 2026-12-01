"""Turn two verified extractions into changes and flags.

Balances are compared with the previous filing (quarter over quarter). Quarterly
flows are compared with the same quarter a year earlier, which the 10-Q prints
beside them. Ratios are computed here, in code, from accepted figures only.
"""
from .verify import SPEC


def _by_metric(verified: dict) -> dict:
    return {row["metric"]: row for row in verified["accepted"]}


def _ratio(spec: dict, rows: dict):
    need = set(spec["numerator"]) | set(spec["denominator"])
    if not need <= rows.keys():
        return None
    den = sum(rows[m]["amount"] for m in spec["denominator"])
    return sum(rows[m]["amount"] for m in spec["numerator"]) / den if den else None


def _flag(rule: dict, now: float, before: float, is_ratio: bool):
    """(change, flagged). Amounts flag on relative change; ratios on percentage points."""
    if "pp" in rule:
        change = now - before
        return change, abs(change) >= rule["pp"] - 1e-12
    change = (now - before) / before if before else None
    return change, change is not None and abs(change) >= rule["rel"] - 1e-12


def compare(current: dict, previous: dict | None) -> dict:
    now_rows = _by_metric(current)
    prev_rows = _by_metric(previous) if previous else {}
    rows = []
    for m in SPEC["metrics"]:
        row = {"id": m["id"], "label": m["label"], "group": m["group"], "kind": m["kind"],
               "is_ratio": False, "current": None, "previous": None, "change": None, "flagged": False,
               "basis": "quarter over quarter" if m["kind"] == "stock" else "year over year"}
        cur = now_rows.get(m["id"])
        if cur:
            row["is_ratio"] = cur["unit"] == "percent"
            row["current"] = cur["amount"]
            before = prev_rows.get(m["id"], {}).get("amount") if m["kind"] == "stock" else cur.get("prior_amount")
            if before is not None:
                row["previous"] = before
                rule = m["flag"] if ("pp" in m["flag"]) == row["is_ratio"] else (
                    {"pp": 0.005} if row["is_ratio"] else {"rel": 0.10})
                row["change"], row["flagged"] = _flag(rule, cur["amount"], before, row["is_ratio"])
                row["rule"] = rule
        rows.append(row)
    for d in SPEC["derived"]:
        now, before = _ratio(d, now_rows), _ratio(d, prev_rows)
        row = {"id": d["id"], "label": d["label"], "group": d["group"], "kind": "derived", "is_ratio": True,
               "current": now, "previous": before, "change": None, "flagged": False,
               "basis": "quarter over quarter", "rule": d["flag"]}
        if now is not None and before is not None:
            row["change"], row["flagged"] = _flag(d["flag"], now, before, True)
        rows.append(row)
    return {
        "current_period": current["period_end"], "previous_period": previous["period_end"] if previous else None,
        "rows": rows, "flags": [r["id"] for r in rows if r["flagged"]],
        "compared": sum(1 for r in rows if r["change"] is not None),
    }
