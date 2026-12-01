"""The documents: generated, current, two pages where promised, and free of typed numbers."""
import json
import re
import sys

import pytest

from absmodel.inputs import ROOT, load_json

sys.path.insert(0, str(ROOT / "scripts"))
import build_docs  # noqa: E402

TEMPLATES = sorted((ROOT / "docs" / "templates").glob("*.md"))
GENERATED = [ROOT / "README.md", ROOT / "WALKTHROUGH.md", ROOT / "docs" / "MEMO.md"]

# Names that contain digits and are not figures.
NAMES = {"2026-X2", "2024-X1", "10-Q", "10-K", "144A"}
REFERENCES = re.compile(r"\b(?:[Ss]ections?|Tables?|Parts?|[Qq]uestions?|[Pp]riorit(?:y|ies)|Notes?) "
                        r"\d+(?:\.\d+)?(?:(?:,| and| to) \d+(?:\.\d+)?)*")


def typed_numbers(template: str) -> list:
    text = re.sub(r"```.*?```", "", template, flags=re.S)             # commands
    text = re.sub(r"`[^`]*`", "", text)                                # file names and code
    text = re.sub(r"\{\{.*?\}\}", "", text)                            # generated figures
    text = re.sub(r"\]\([^)]*\)", "]", text)                           # link targets
    found = []
    for line in text.splitlines():
        line = re.sub(r"^#+ \d+(?:\.\d+)*\.? ", "", line)              # heading numbers
        line = re.sub(r"^\d+\. ", "", line)                            # list numbers
        line = re.sub(r"^\| [\d, to]+ \|", "|", line)                  # the priority column of the waterfall table
        line = REFERENCES.sub("", line)
        for token in re.findall(r"[\w./%$,'-]*\d[\w./%$,'-]*", line):
            if token.strip(".,;:'") not in NAMES:
                found.append(token)
    return found


@pytest.mark.parametrize("path", TEMPLATES, ids=[p.name for p in TEMPLATES])
def test_templates_contain_no_typed_numbers(path):
    """Every figure in a document comes through a {{placeholder}}."""
    assert typed_numbers(path.read_text()) == []


def test_the_lint_itself_catches_a_typed_number():
    assert typed_numbers("Class D breaks at 22.4% of the pool.") == ["22.4%"]
    assert typed_numbers("See section 4.3 and Table 5 of the 10-Q for {{x}}.") == []


def test_documents_and_charts_match_the_saved_outputs(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["build_docs.py", "--check"])
    assert build_docs.main() == 0, capsys.readouterr().out


def test_memo_is_two_pages():
    meta = json.loads(build_docs.MEMO_META.read_text())
    assert meta["pages"] == 2
    pdf = build_docs.MEMO_PDF.read_bytes()
    assert len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf)) == 2


def test_no_rating_scale_or_trading_language():
    """It is an independent analysis: no buy or sell language, and no rating of its own."""
    banned = re.compile(r"\b(buy|sell|overweight|underweight|outperform|underperform|i rate|my rating)\b", re.I)
    for path in GENERATED:
        hits = banned.findall(path.read_text())
        assert hits == [], (path.name, hits)
        assert "not a credit rating" in path.read_text().lower()


def test_every_source_id_in_the_walkthrough_is_registered():
    sources = load_json("sources.json")
    ids = set(re.findall(r"`([A-Z][A-Z0-9]+(?:-[A-Z0-9]+)+)`", (ROOT / "WALKTHROUGH.md").read_text()))
    assert ids and ids <= set(sources), ids - set(sources)


def test_every_placeholder_is_filled():
    for path in GENERATED:
        assert "{{" not in path.read_text()
