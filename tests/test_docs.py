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


def test_figures_in_the_assumption_text_come_from_the_data():
    """The reasons in assumptions.json are prose, but any number in them has to be one the
    data or the outputs produce, so the text cannot drift from the model."""
    from datetime import date

    deal, assume = load_json("deal.json"), load_json("assumptions.json")
    model = json.loads((ROOT / "outputs" / "model.json").read_text())
    mc = json.loads((ROOT / "outputs" / "montecarlo.json").read_text())
    pool, st, cr = deal["pool"], deal["structure"], deal["credit"]
    closing = date.fromisoformat(deal["deal"]["closing_date"]["value"])
    cutoff = date.fromisoformat(deal["deal"]["statistical_cutoff_date"]["value"])
    final = date.fromisoformat(deal["deal"]["legal_final_maturity"]["value"])
    first = date.fromisoformat(assume["first_payment_date"]["value"])
    seasoning = assume["seasoning_months"]["value"]
    terms = [r["original_term"] for r in pool["segments"]["rows"]]
    pct = lambda x, p=2: f"{100 * x:.{p}f}".rstrip("0").rstrip(".")
    shapes = assume["sensitivity_timing_shapes"]
    recon = model["reconciliation"]

    allowed = {str(n) for d in (closing, cutoff, final, first) for n in (d.day, d.year)}
    allowed |= {str(assume["n_periods"]["value"]), str((first - closing).days), str(30 - (first - closing).days)}
    allowed |= {str(seasoning)} | {str(t) for t in terms} | {str(t - seasoning) for t in terms}
    allowed |= {str(x) for x in pool["seasoning_range"]["value"]}
    allowed |= {pct(pool["wa_contract_rate"]["value"])} | {pct(x) for x in pool["contract_rate_range"]["value"]}
    allowed |= {pct(assume["prepayment_cpr"]["value"])} | {pct(x) for x in assume["prepayment_cpr"]["sensitivities"]}
    allowed |= {f"{100 * cr['sp_base_gross_loss']['value']:.2f}", f"{100 * recon['weighted_cedr']:.2f}",
                f"{100 * (cr['sp_base_gross_loss']['value'] - recon['weighted_cedr']):.2f}"}
    days = cr["chargeoff_days_past_due"]["value"]
    allowed |= {str(days), "30", "1", str(days // 30), str(days // 30 + 1)}   # 30 days a month; months t+1, t+4; first loss in month 5
    allowed |= {pct(cr["sp_base_recovery_rate"]["value"]), f"{100 * cr['sp_base_recovery_rate']['value']:.1f}",
                str(cr["sp_recovery_months"]["value"]), pct(cr["sp_base_dilution"]["value"])}
    allowed |= {f"{st['senior_fee_cap_annual']['value']:,}", f"{st['oc_floor']['value']:,}",
                f"{100 * st['oc_target_pct_of_pool']['value']:.1f}", pct(st["cleanup_call_pct"]["value"]), "14"}
    allowed |= {f"{pool['loan_count']['value']:,}", str(int(mc["fred"]["last"][:4]) - int(mc["fred"]["first"][:4]))}
    allowed |= {str(deal["presale_stated"]["class_a_paid_within_months_bbb_stress"]["value"])}
    allowed |= {f"{v:.1f}" for s in ("front_loaded", "back_loaded") for v in shapes[s].values()} | {"6", "7", "12"}

    for key, entry in assume.items():
        if not isinstance(entry, dict):
            continue
        for field in ("label", "assumption", "why"):
            for token in re.findall(r"\d[\d,]*(?:\.\d+)?", REFERENCES.sub("", entry.get(field, ""))):
                assert token.rstrip(",") in allowed, f"{key}.{field}: {token} is not a figure the data produces"
