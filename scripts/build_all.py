"""Rebuild everything from the inputs in data/: one command.

    uv run python scripts/build_all.py              # model, simulation, workbook, monitor report, documents
    uv run python scripts/build_all.py --no-mc      # reuse the saved simulation (about three minutes faster)

No model is called. The monitor's saved run is re-checked against the filings, not re-run.
LibreOffice (soffice) is needed for the workbook step.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEPS = [
    ("Model and simulation", ["scripts/run_model.py"]),
    ("Workbook", ["scripts/build_workbook.py"]),
    ("Monitor report from the saved run", ["scripts/run_monitor.py", "--recheck", "2026-09-30"]),
    ("Documents and charts", ["scripts/build_docs.py"]),
]


def main() -> int:
    for title, command in STEPS:
        if "--no-mc" in sys.argv and command == ["scripts/run_model.py"]:
            command = command + ["--no-mc"]
        print(f"== {title}", flush=True)
        done = subprocess.run([sys.executable, *command], cwd=ROOT)
        if done.returncode:
            print(f"Stopped: {title} failed.")
            return done.returncode
    print("Everything rebuilt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
