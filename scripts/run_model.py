"""Run the cash-flow model and the Monte Carlo and save their outputs.

    uv run python scripts/run_model.py              # model.json, base_cashflows.csv, montecarlo.json
    uv run python scripts/run_model.py --no-mc      # skip the simulation
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from absmodel import outputs  # noqa: E402


def main() -> int:
    t = time.time()
    model = outputs.build_model()
    outputs.write_json("model.json", model)
    outputs.write_cashflows(outputs.build_cashflows())
    print(f"model.json, base_cashflows.csv  ({time.time() - t:.1f}s)")
    if "--no-mc" not in sys.argv:
        t = time.time()
        outputs.write_json("montecarlo.json", outputs.build_montecarlo())
        print(f"montecarlo.json  ({time.time() - t:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
