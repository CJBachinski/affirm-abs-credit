"""Assemble a monitor run: verify each proposal, compare the two filings, and write the report."""
import json

from .compare import compare
from .filing import FILINGS, ROOT, Filing, normalize
from .verify import NUMBER, verify

RUNS = ROOT / "outputs" / "monitor"


def money(x: float) -> str:
    if abs(x) >= 1e9:
        return f"${x / 1e9:,.2f} billion"
    return f"${x / 1e6:,.1f} million"


def show(row: dict, key: str) -> str:
    v = row[key]
    if v is None:
        return "n/a"
    return f"{100 * v:.2f}%" if row["is_ratio"] else money(v)


def show_change(row: dict) -> str:
    c = row["change"]
    if c is None:
        return "n/a"
    is_pp = row["is_ratio"]
    return f"{100 * c:+.2f} pts" if is_pp else f"{100 * c:+.1f}%"


def cross_check(previous: dict, current_filing: Filing) -> dict:
    """A check the quote test cannot make: is each prior-quarter balance from the previous
    filing also printed, digit for digit, in the current filing (which shows the prior
    quarter as a comparative)? Only figures of five or more digits are tried, so that a
    match cannot be a coincidence."""
    tried, found = [], []
    for row in previous["accepted"]:
        token = next((t for t in NUMBER.findall(normalize(row["quote"]))
                      if abs(float(t.replace(",", "")) - abs(row["value"])) < 1e-9), None)
        if token and sum(ch.isdigit() for ch in token) >= 5:
            tried.append(row["metric"])
            if token in current_filing.normalized:
                found.append(row["metric"])
    return {"tried": tried, "found": found, "missing": [m for m in tried if m not in found]}


def second_copy(saved: dict, filing: Filing) -> dict | None:
    """If data/filings holds another copy of the same filing (same accession number, fetched a
    different way), run the same proposal through the quote check against that copy too."""
    index = json.loads((FILINGS / "index.json").read_text())
    other = next((n for n, meta in index.items()
                  if n != filing.name and meta["accession"] == filing.meta["accession"]), None)
    if other is None or saved["proposal"] is None:
        return None
    v = verify(saved["proposal"], Filing.load(other))
    return {"filing": other, "accepted": len(v["accepted"]), "of": len(saved["proposal"]["findings"]),
            "rejected": [{"metric": r.get("metric"), "reason": r["reason"]} for r in v["rejected"]]}


def build(name: str) -> dict:
    """Rebuild a run's report from its saved proposals. No model call."""
    folder = RUNS / name
    out = {"name": name, "filings": {}}
    verified = {}
    for role in ("current", "previous"):
        path = folder / f"proposal_{role}.json"
        if not path.exists():
            continue
        saved = json.loads(path.read_text())
        filing = Filing.load(saved["filing"])
        v = verify(saved["proposal"] or {}, filing) if saved["proposal"] is not None else None
        verified[role] = v
        out["filings"][role] = {
            "filing": saved["filing"], "form": filing.meta["form"], "period_end": filing.meta["period_end"],
            "accession": filing.meta["accession"], "url": filing.meta["url"],
            "model": saved["model"], "models_seen": saved["models_seen"], "turns": saved["turns"],
            "stopped": saved["stopped"], "usage": saved["usage"], "cost_usd": saved["cost_usd"],
            "requested": v["requested"] if v else None,
            "proposed": len(saved["proposal"]["findings"]) if saved["proposal"] else 0,
            "accepted": len(v["accepted"]) if v else 0,
            "rejected": [{"metric": r.get("metric"), "reason": r["reason"]} for r in v["rejected"]] if v else [],
            "not_found": v["not_found"] if v else [],
            "unanswered": v["unanswered"] if v else [],
            "verified": v,
            "second_copy": second_copy(saved, filing),
        }
    if verified.get("current"):
        out["comparison"] = compare(verified["current"], verified.get("previous"))
    if verified.get("current") and verified.get("previous"):
        out["cross_check"] = cross_check(verified["previous"], Filing.load(out["filings"]["current"]["filing"]))
    f = out["filings"]
    out["totals"] = {
        "requested": sum(x["requested"] or 0 for x in f.values()),
        "proposed": sum(x["proposed"] for x in f.values()),
        "accepted": sum(x["accepted"] for x in f.values()),
        "rejected": sum(len(x["rejected"]) for x in f.values()),
        "not_found": sum(len(x["not_found"]) for x in f.values()),
        "unanswered": sum(len(x["unanswered"]) for x in f.values()),
        "turns": sum(x["turns"] for x in f.values()),
        "second_copy_accepted": sum(x["second_copy"]["accepted"] for x in f.values() if x["second_copy"]),
        "second_copy_checked": sum(x["second_copy"]["of"] for x in f.values() if x["second_copy"]),
        "cost_usd": sum(x["cost_usd"] for x in f.values()),
    }
    return out


def markdown(report: dict) -> str:
    comp = report["comparison"]
    cur, prev = report["filings"]["current"], report["filings"].get("previous")
    lines = [f"# Filing monitor: {cur['form']} for the period ended {cur['period_end']}", "",
             f"Read by `{cur['model']}` through read-only tools; every figure below passed the quote check in "
             f"`monitor/verify.py`. Balances are compared with the {prev['form']} for {prev['period_end']}; "
             f"quarterly flows with the same quarter a year earlier." if prev else "", "",
             "| Figure | Current | Before | Change | Basis | Flag |", "|---|---:|---:|---:|---|---|"]
    for row in comp["rows"]:
        if row["current"] is None:
            continue
        lines.append(f"| {row['label']} | {show(row, 'current')} | {show(row, 'previous')} | {show_change(row)} "
                     f"| {row['basis'] if row['change'] is not None else ''} | {'FLAG' if row['flagged'] else ''} |")
    lines += ["", "## Quotes", ""]
    for role in ("current", "previous"):
        if role not in report["filings"]:
            continue
        info = report["filings"][role]
        lines += [f"### {info['form']}, period ended {info['period_end']} ([source]({info['url']}))", ""]
        for row in info["verified"]["accepted"]:
            quote = " ".join(row["quote"].split())
            lines.append(f"- **{row['metric']}** = {row['value']:,} {row['unit']}: \"{quote[:400]}\"")
        for row in info["rejected"]:
            lines.append(f"- REJECTED **{row['metric']}**: {row['reason']}")
        for row in info["not_found"]:
            lines.append(f"- not found **{row['metric']}**: {row['reason']}")
        lines.append("")
    return "\n".join(lines)


def write(name: str) -> dict:
    report = build(name)
    folder = RUNS / name
    (folder / "report.json").write_text(json.dumps(report, indent=1) + "\n")
    (folder / "report.md").write_text(markdown(report) + "\n")
    return report
