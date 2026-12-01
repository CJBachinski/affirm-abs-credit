"""Write the workbook's formulas, then have LibreOffice calculate them.

    uv run python scripts/build_workbook.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from absmodel import workbook  # noqa: E402
from recalc_workbook import recalculate  # noqa: E402


def main() -> int:
    workbook.build()
    result = recalculate()
    print(f"{workbook.PATH.name}: {result['formulas']:,} formulas calculated, {len(result['errors'])} errors")
    for line in result["errors"][:20]:
        print("  ", line)
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
