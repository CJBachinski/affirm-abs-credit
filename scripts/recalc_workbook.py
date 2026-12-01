"""Have LibreOffice calculate the workbook's formulas and store the results in the file.

openpyxl writes formulas with no values. This script opens a copy in LibreOffice
(headless), which computes every formula, then copies only the computed values
back into the original file. The formulas, formatting and names are untouched.

    uv run python scripts/recalc_workbook.py            # recalculates workbook/*.xlsx in place
    uv run python scripts/recalc_workbook.py --check    # also fails if any formula is an error

Excel recalculates the file again when it opens it (the workbook is flagged for a
full calculation on load), so what Excel shows is Excel's own arithmetic.
"""
import html
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from absmodel.workbook import PATH  # noqa: E402

SOFFICE = ("soffice", "/Applications/LibreOffice.app/Contents/MacOS/soffice", "libreoffice")
CELL = re.compile(r'<c r="([A-Z]+[0-9]+)"([^>]*)><f>(.*?)</f><v />', re.S)
FIXED_TIME = (2026, 11, 17, 0, 0, 0)      # so the same inputs give the same file, byte for byte
MODIFIED = re.compile(rb"(<dcterms:modified[^>]*>)[^<]*(</dcterms:modified>)")


def find_soffice() -> str:
    for name in SOFFICE:
        found = shutil.which(name) or (name if Path(name).exists() else None)
        if found:
            return found
    raise SystemExit("LibreOffice (soffice) is needed to calculate the workbook and was not found.")


def computed_copy(path: Path, workdir: Path) -> Path:
    """Convert the workbook with LibreOffice, which calculates every formula on the way."""
    out = workdir / "out"
    cmd = [find_soffice(), f"-env:UserInstallation=file://{workdir / 'profile'}", "--headless", "--norestore",
           "--convert-to", "xlsx", "--outdir", str(out), str(path)]
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    result = out / path.name
    if not result.exists():
        raise SystemExit(f"LibreOffice did not produce a file.\n{done.stdout}\n{done.stderr}")
    return result


def recalculate(path: Path = PATH) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        source = tmp / "in" / path.name
        source.parent.mkdir()
        shutil.copy(path, source)
        values_wb = load_workbook(computed_copy(source, tmp), data_only=True)
        formula_wb = load_workbook(path)

        errors, total = [], 0
        new_xml = {}
        with zipfile.ZipFile(path) as zin:
            for index, name in enumerate(formula_wb.sheetnames, start=1):
                part = f"xl/worksheets/sheet{index}.xml"
                values = values_wb[name]

                def fill(match, values=values, name=name):
                    nonlocal total
                    ref, attrs, formula = match.groups()
                    value = values[ref].value
                    total += 1
                    if value is None or (isinstance(value, str) and value.startswith("#")):
                        errors.append(f"{name}!{ref}: {value}  ={html.unescape(formula)[:80]}")
                        return match.group(0)
                    attrs = re.sub(r'\s+t="[^"]*"', "", attrs)
                    if isinstance(value, bool):
                        return f'<c r="{ref}"{attrs} t="b"><f>{formula}</f><v>{int(value)}</v>'
                    if isinstance(value, str):
                        return f'<c r="{ref}"{attrs} t="str"><f>{formula}</f><v>{html.escape(value)}</v>'
                    return f'<c r="{ref}"{attrs}><f>{formula}</f><v>{value!r}</v>'

                new_xml[part] = CELL.sub(fill, zin.read(part).decode("utf-8"))

            rebuilt = tmp / "rebuilt.xlsx"
            with zipfile.ZipFile(rebuilt, "w", zipfile.ZIP_DEFLATED) as zout:
                for item in zin.infolist():
                    data = new_xml[item.filename].encode("utf-8") if item.filename in new_xml else zin.read(item)
                    if item.filename == "docProps/core.xml":      # openpyxl stamps the save time here
                        data = MODIFIED.sub(rb"\g<1>2026-11-17T00:00:00Z\g<2>", data)
                    info = zipfile.ZipInfo(item.filename, date_time=FIXED_TIME)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = item.external_attr
                    zout.writestr(info, data)
        shutil.copy(rebuilt, path)
    return {"formulas": total, "errors": errors}


def main() -> int:
    result = recalculate()
    print(f"{PATH.name}: {result['formulas']:,} formulas calculated, {len(result['errors'])} errors")
    for line in result["errors"][:20]:
        print("  ", line)
    return 1 if result["errors"] and "--check" in sys.argv else 0


if __name__ == "__main__":
    raise SystemExit(main())
