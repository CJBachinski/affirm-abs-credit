"""Run the filing monitor.

    # paid: reads both filings with the model (needs ANTHROPIC_API_KEY in the environment)
    doppler run -p bv -c dev --only-secrets ANTHROPIC_API_KEY -- \
        uv run python scripts/run_monitor.py --name 2026-09-30 \
        --current afrm-10q-2026-09-30.md --previous afrm-10k-2026-06-30.md

    # free: re-check a saved run's quotes against the filings and rebuild its report
    uv run python scripts/run_monitor.py --recheck 2026-09-30

    # fetch the two latest 10-Q / 10-K filings from EDGAR (needs SEC_USER_AGENT)
    uv run python scripts/run_monitor.py --fetch
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from monitor import agent, edgar, report  # noqa: E402
from monitor.filing import Filing  # noqa: E402

AFFIRM_CIK = 1820953


def run_filing(client, name: str, role: str, filing_name: str, model: str) -> None:
    filing = Filing.load(filing_name)
    result = agent.extract(client, filing, model=model)
    folder = report.RUNS / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"proposal_{role}.json").write_text(json.dumps({
        "filing": filing_name, "model": model, "models_seen": sorted(result.models), "turns": result.turns,
        "stopped": result.stopped, "usage": result.usage, "cost_usd": round(result.cost(model), 4),
        "proposal": result.proposal}, indent=1) + "\n")
    (folder / f"trace_{role}.json").write_text(json.dumps(result.trace, indent=1) + "\n")
    print(f"{role}: {filing_name}: {result.stopped} after {result.turns} turns, ${result.cost(model):.2f}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name")
    ap.add_argument("--current")
    ap.add_argument("--previous")
    ap.add_argument("--model", default=agent.MODEL)
    ap.add_argument("--recheck")
    ap.add_argument("--fetch", action="store_true")
    args = ap.parse_args()

    if args.fetch:
        rows = edgar.latest(AFFIRM_CIK)
        for row in rows:
            print(edgar.download(row, "Affirm Holdings, Inc.", date.today().isoformat()), row["form"], row["period_end"])
        return 0
    if args.recheck:
        result = report.write(args.recheck)
    else:
        if not (args.name and args.current):
            ap.error("--name and --current are required for a run")
        import anthropic
        client = anthropic.Anthropic()
        run_filing(client, args.name, "current", args.current, args.model)
        if args.previous:
            run_filing(client, args.name, "previous", args.previous, args.model)
        result = report.write(args.name)
    t = result["totals"]
    print(f"{t['accepted']} of {t['requested']} figures accepted, {t['rejected']} rejected, "
          f"{t['not_found']} reported not found, {t['unanswered']} unanswered; "
          f"{len(result['comparison']['flags'])} flags; ${t['cost_usd']:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
