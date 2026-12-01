"""The workbook against the Python engine, cell by cell, to the cent.

These tests read the values LibreOffice calculated and stored in the committed
workbook (scripts/recalc_workbook.py). They do not need LibreOffice themselves.
"""
import json

import numpy as np
import pytest
from openpyxl import load_workbook

from absmodel import workbook
from absmodel.engine import CENT, run
from absmodel.inputs import ROOT, load_deal

DEAL = load_deal()
MODEL = json.loads((ROOT / "outputs" / "model.json").read_text())
SCENARIOS = MODEL["workbook_scenarios"]
HAZARDS = np.array(MODEL["calibration"]["monthly_default_rate"])
ROWS = workbook.scenario_layout()
T = DEAL.n_periods


@pytest.fixture(scope="module")
def values():
    return load_workbook(workbook.PATH, data_only=True)


@pytest.fixture(scope="module")
def formulas():
    return load_workbook(workbook.PATH)


def engine(sc):
    return run(DEAL, sc["k"] * HAZARDS[None, :], detail=True, cpr=sc["cpr"], recovery=sc["recovery"],
               dilution=sc["dilution"], lag=sc["lag"])


def row_values(ws, key):
    r = ROWS[key]
    return np.array([ws.cell(row=r, column=workbook.T0 + t).value for t in range(1, T + 1)], dtype=float)


def test_every_formula_has_a_value_and_none_is_an_error(values, formulas):
    count = 0
    for name in formulas.sheetnames:
        for row in formulas[name].iter_rows():
            for cell in row:
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    count += 1
                    v = values[name][cell.coordinate].value
                    assert v is not None, f"{name}!{cell.coordinate} has no calculated value"
                    assert not (isinstance(v, str) and v.startswith("#")), f"{name}!{cell.coordinate} = {v}"
    assert count > 60_000


def test_the_committed_workbook_is_what_the_builder_writes(formulas, tmp_path):
    fresh_path = tmp_path / "fresh.xlsx"
    workbook.build(fresh_path, MODEL)
    fresh = load_workbook(fresh_path)
    assert fresh.sheetnames == formulas.sheetnames
    def cells(ws):
        return {c.coordinate: c.value for row in ws.iter_rows() for c in row if c.value is not None}

    for name in fresh.sheetnames:
        assert cells(fresh[name]) == cells(formulas[name]), name


def test_scenario_tabs_are_formulas_only(formulas):
    """On a scenario tab the only typed numbers are the scenario number, the month
    numbers and dates, and two opening zeros. Everything else is a formula."""
    for sc in SCENARIOS:
        ws = formulas[sc["sheet"]]
        for row in ws.iter_rows(min_row=6):
            for cell in row:
                if isinstance(cell.value, (int, float)) and not isinstance(cell.value, bool):
                    assert cell.column == workbook.T0 and cell.value == 0, f"{sc['sheet']}!{cell.coordinate}"


@pytest.mark.parametrize("sc", SCENARIOS, ids=[s["sheet"] for s in SCENARIOS])
def test_scenario_tab_matches_python_to_the_cent(values, sc):
    ws = values[sc["sheet"]]
    coll, res = engine(sc)
    det, seg = res.detail, coll.seg
    month = slice(1, T + 1)

    expected = {
        "pool_beg": coll.pool_beg[month, 0], "pool_def": coll.new_delinquent[month, 0],
        "pool_co": coll.chargeoffs[month, 0], "pool_int": coll.interest[month, 0],
        "pool_prin": coll.principal[month, 0], "pool_rec": coll.recoveries[month, 0],
        "pool_end": coll.pool_end[month, 0], "coll": coll.collections[month, 0],
        "paid1": det["senior_fee"][month, 0], "paid2": det["servicing_fee"][month, 0],
        "res_draw": det["reserve_draw"][month, 0], "topup": det["reserve_topup"][month, 0],
        "target_oc": det["target_oc"][month, 0], "reg_paid": det["regular_principal"][month, 0],
        "notes_end": det["notes_end"][month, 0], "res_end": det["reserve_end"][month, 0],
        "residual": det["residual"][month, 0], "oc_end": det["oc_end"][month, 0],
    }
    for g in range(4):
        for key, name in (("beg", "paying_beg"), ("def", "new_delinquent"), ("int", "interest"),
                          ("sch", "scheduled"), ("pre", "prepaid"), ("end", "paying_end"),
                          ("co", "chargeoffs"), ("dq", "delinquent_end")):
            expected[f"seg{g + 1}_{key}"] = seg[name][month, 0, g]
    for j, cls in enumerate(DEAL.classes):
        expected[f"paid{3 + 3 * j}"] = det["interest_paid"][month, 0, j]
        expected[f"paid{4 + 3 * j}"] = det["final_principal"][month, 0, j]
        expected[f"paid{5 + 3 * j}"] = det["priority_principal"][month, 0, j]
        expected[f"prin_{cls}"] = det["principal_paid"][month, 0, j]
        expected[f"bal_{cls}"] = det["balance_end"][month, 0, j]
        expected[f"carry_{cls}"] = (det["interest_due"] - det["interest_paid"])[month, 0, j]

    worst = 0.0
    for key, want in expected.items():
        got = row_values(ws, key)
        gap = float(np.max(np.abs(got - want)))
        worst = max(worst, gap)
        assert gap < CENT, f"{sc['sheet']} {key}: off by {gap:.6f} in month {int(np.argmax(np.abs(got - want))) + 1}"

    # the results line at the top of the tab
    assert ws["E3"].value == pytest.approx(res.gross_loss[0] / DEAL.pool_balance, abs=1e-12)
    for cell, j in zip(("I3", "K3", "M3", "O3"), range(4)):
        assert ws[cell].value == pytest.approx(res.loss[0, j], abs=CENT)
    assert worst < CENT


def test_summary_ties_checks_and_breakevens(values):
    ws = values["Summary"]
    for r in range(6, 10):
        assert ws[f"P{r}"].value == "Yes"                     # capital structure ties to the presale
    top = 18
    for i, sc in enumerate(SCENARIOS):
        r = top + i
        assert ws[f"B{r}"].value == sc["sheet"]
        assert ws[f"Q{r}"].value == "OK"                      # cash, pool and note checks all zero
        _, res = engine(sc)
        for letter, j in zip("LMNO", range(4)):
            assert ws[f"{letter}{r}"].value == pytest.approx(res.loss[0, j], abs=CENT)
    by_sheet = {sc["sheet"]: top + i for i, sc in enumerate(SCENARIOS)}
    assert ws[f"J{by_sheet['Base']}"].value == pytest.approx(DEAL.base_gross_loss, abs=1e-9)
    for sheet in ("BE_A", "BE_B", "BE_C", "BE_D", "SP_AAA", "SP_AA", "SP_A", "SP_BBB"):
        assert ws[f"P{by_sheet[sheet]}"].value == "Yes", sheet
    assert ws[f"P{by_sheet['Lag_BBB']}"].value == "No"        # the version that did not reconcile
    assert ws[f"P{by_sheet['Sandbox']}"].value == "No"        # 0.01 above Class D's break-even
    for j, be in enumerate(MODEL["breakeven"]):
        r = by_sheet[f"BE_{DEAL.classes[j]}"]
        assert ws[f"J{r}"].value == pytest.approx(be["cgl"], abs=2e-5)     # tab is the break-even floored to 4 dp


def test_breakeven_tabs_sit_on_the_edge():
    """Each BE tab holds its class whole; 0.0001 more multiple and the class loses money."""
    for sc in SCENARIOS:
        if sc["sheet"].startswith("BE_"):
            j = DEAL.classes.index(sc["tests"])
            _, at = run(DEAL, sc["k"] * HAZARDS[None, :])
            _, above = run(DEAL, (sc["k"] + 1e-4) * HAZARDS[None, :])
            assert not at.impaired[0, j] and above.impaired[0, j]


def test_inputs_calibration_reproduces_each_bucket_target(values):
    """The lifetime charge-offs on the Base tab equal each bucket's target on Inputs."""
    base, inputs = values["Base"], values["Inputs"]
    for g in range(1, 5):
        charged_off = base.cell(row=ROWS[f"seg{g}_co"], column=2).value
        balance = inputs[f"D{12 + g}"].value
        assert charged_off / balance == pytest.approx(inputs[f"F{12 + g}"].value, abs=1e-9)
    assert inputs["F17"].value == pytest.approx(DEAL.base_gross_loss, abs=1e-12)
    assert round(inputs["C17"].value, 6) == 0.076565
