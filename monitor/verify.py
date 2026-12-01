"""Check what the agent proposed against the filing. Code decides what is accepted.

A figure is accepted only if all of these hold:

- it names a metric on the list, once, and one that applies to this form
- its quote appears in the filing, word for word (layout aside)
- the number it reports is printed inside that quote, and so is any prior-period number
- the unit it reports is supported by the quote ("billion", "million", "%")

Anything else is rejected with the reason, and a rejected figure is never compared
or reported as a finding. This check proves a number is in the filing where the
agent says it is. It cannot prove the agent picked the right row or column; the
report says so.
"""
import json
import re
from pathlib import Path

from .filing import Filing, normalize

SPEC = json.loads((Path(__file__).resolve().parent / "metrics.json").read_text())
UNITS = {"USD thousands": 1e3, "USD millions": 1e6, "USD billions": 1e9, "percent": 0.01}
UNIT_WORD = {"USD millions": ("million",), "USD billions": ("billion",), "percent": ("%", "percent")}
MIN_QUOTE = 20
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def metrics_for(form: str) -> list:
    """The metrics that apply to a form: quarterly flows are skipped in a 10-K."""
    return [m for m in SPEC["metrics"] if not (m["kind"] == "flow" and form != "10-Q")]


def numbers_in(text: str) -> list:
    return [float(tok.replace(",", "")) for tok in NUMBER.findall(text)]


def _printed(value, quote_numbers) -> bool:
    return any(abs(abs(float(value)) - n) <= 1e-9 * max(1.0, n) for n in quote_numbers)


def check(finding: dict, filing: Filing, allowed: dict, seen: set) -> str | None:
    """The reason a finding is rejected, or None if it stands."""
    metric = finding.get("metric")
    if metric not in {m["id"] for m in SPEC["metrics"]}:
        return "unknown_metric"
    if metric not in allowed:
        return "not_applicable_to_this_form"
    if metric in seen:
        return "duplicate_metric"
    unit = finding.get("unit")
    if unit not in UNITS:
        return "bad_unit"
    value, quote = finding.get("value"), finding.get("quote") or ""
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return "value_not_a_number"
    clean = normalize(quote)
    if len(clean) < MIN_QUOTE:
        return "quote_too_short"
    if not filing.contains(quote):
        return "quote_not_in_filing"
    printed = numbers_in(clean)
    if not _printed(value, printed):
        return "value_not_in_quote"
    prior = finding.get("prior_value")
    if prior is not None:
        if not isinstance(prior, (int, float)) or isinstance(prior, bool):
            return "prior_value_not_a_number"
        if not _printed(prior, printed):
            return "prior_value_not_in_quote"
    words = UNIT_WORD.get(unit)
    if words and not any(w in clean.lower() for w in words):
        return "unit_not_supported_by_quote"
    return None


def verify(proposal: dict, filing: Filing) -> dict:
    """Split a proposal into accepted and rejected figures."""
    allowed = {m["id"]: m for m in metrics_for(filing.meta["form"])}
    accepted, rejected, seen = [], [], set()
    for finding in proposal.get("findings", []):
        reason = check(finding, filing, allowed, seen)
        if reason:
            rejected.append({**finding, "reason": reason})
            continue
        seen.add(finding["metric"])
        scale = UNITS[finding["unit"]]
        row = {**finding, "amount": abs(float(finding["value"])) * scale}
        if finding.get("prior_value") is not None:
            row["prior_amount"] = abs(float(finding["prior_value"])) * scale
        accepted.append(row)
    declared = [n for n in proposal.get("not_found", []) if n.get("metric") in allowed and n["metric"] not in seen]
    answered = seen | {n["metric"] for n in declared}
    return {
        "filing": filing.name, "form": filing.meta["form"], "period_end": filing.meta["period_end"],
        "requested": len(allowed), "accepted": accepted, "rejected": rejected, "not_found": declared,
        "unanswered": [m for m in allowed if m not in answered],
    }
