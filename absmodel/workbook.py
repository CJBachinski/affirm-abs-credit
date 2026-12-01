"""Build the Excel workbook: the same model as absmodel/engine.py, written as formulas.

One tab per scenario. Months run across the columns (C is closing, D is month 1),
and the rows follow the payment priorities of Table 3 of the presale from top to
bottom. Every number on a scenario tab is a formula; the only typed values are on
Inputs (sourced figures and assumptions) and in the scenario table on Summary.

The builder writes formulas only. scripts/recalc_workbook.py has LibreOffice
compute them and stores the values in the file; tests/test_workbook.py compares
those values with the Python engine cell by cell.
"""
import json
from datetime import date, datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.workbook.defined_name import DefinedName

from .inputs import ROOT, load_deal, load_json

PATH = ROOT / "workbook" / "Affirm_2026-X2_waterfall.xlsx"
CLASSES = "ABCD"
T0 = 3                       # column C holds closing balances; month t is column 3 + t

# ---- styles
FONT = "Arial"
F_BASE = Font(name=FONT, size=10)
F_BOLD = Font(name=FONT, size=10, bold=True)
F_TITLE = Font(name=FONT, size=13, bold=True)
F_INPUT = Font(name=FONT, size=10, color="0000FF")          # typed inputs
F_LINK = Font(name=FONT, size=10, color="008000")           # links to another sheet
F_NOTE = Font(name=FONT, size=9, italic=True, color="595959")
F_HEAD = Font(name=FONT, size=10, bold=True, color="FFFFFF")
FILL_HEAD = PatternFill("solid", start_color="1F3864")
FILL_SUB = PatternFill("solid", start_color="D9E1F2")
FILL_KEY = PatternFill("solid", start_color="FFFF00")       # the cells meant to be changed
RULE = Border(top=Side(style="thin"))
USD = '#,##0.00;(#,##0.00);"-"'
PCT = '0.00%;(0.00%);"-"'
PCT4 = "0.0000%"
MULT = '0.00"x"'
INT = "0"
DATE = "mmm-yy"


def col(t: int) -> str:
    return get_column_letter(T0 + t)


def _name(wb, name, sheet, cell):
    wb.defined_names[name] = DefinedName(name, attr_text=f"'{sheet}'!{cell}")


def _put(ws, ref, value, font=F_BASE, fmt=None, fill=None, bold=False, align=None, wrap=False):
    c = ws[ref]
    c.value = value
    c.font = F_BOLD if bold and font is F_BASE else font
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    if align or wrap:
        c.alignment = Alignment(horizontal=align, vertical="top", wrap_text=wrap)
    return c


# ---------------------------------------------------------------- About

def build_about(wb, deal, sources):
    ws = wb.create_sheet("About")
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 118
    lines = [
        ("Affirm Asset Securitization Trust 2026-X2: cash-flow waterfall", F_TITLE),
        ("An independent student analysis by Chris Bachinski, built from public documents. It is not a credit "
         "rating, it is not investment advice, and it is not affiliated with Affirm or any rating agency.", F_NOTE),
        ("", F_BASE),
        ("What this workbook does", F_BOLD),
        ("It takes the loan pool and note structure described in S&P's presale, projects the pool's monthly "
         "cash flows, and pays them out in the order the presale lists (Table 3, priorities 1 to 19). "
         "Raising the default rate until a class first loses money gives that class's break-even.", F_BASE),
        ("", F_BASE),
        ("How to read it", F_BOLD),
        ("Inputs: every sourced figure and every assumption, each with where it came from.", F_BASE),
        ("Summary: the capital structure tied back to the presale, the scenario table, and the break-evens.", F_BASE),
        ("Base, BE_A to BE_D, SP_AAA to SP_BBB, Lag_BBB, Sandbox: the same model, one scenario per tab. "
         "Months run left to right; the rows follow the payment priorities from top to bottom.", F_BASE),
        ("To try your own stress, change the yellow cells in the Sandbox row of the Summary scenario table.", F_BASE),
        ("", F_BASE),
        ("Colours", F_BOLD),
        ("Blue text: a typed input. Black: a formula. Green: a link to another tab. Yellow fill: meant to be changed.",
         F_BASE),
        ("", F_BASE),
        ("Where the numbers come from", F_BOLD),
    ]
    for key in ("SP-PRESALE", "SP-FINAL", "FITCH-FINAL", "FITCH-ENTITY", "AFRM-10Q"):
        s = sources[key]
        lines.append((f"{key}: {s['publisher']}, \"{s['title']}\", {s['date']}. {s['url']}", F_BASE))
    lines += [
        ("", F_BASE),
        ("The monthly default rates on Inputs and the scenario multiples on Summary were solved by the Python model "
         "in the same repository (absmodel/). Everything else here is calculated by the spreadsheet, and the "
         "repository's tests compare the two to the cent.", F_BASE),
    ]
    for i, (text, font) in enumerate(lines, start=2):
        c = ws.cell(row=i, column=2, value=text)
        c.font = font
        c.alignment = Alignment(wrap_text=True, vertical="top")
    return ws


# ---------------------------------------------------------------- Inputs

def build_inputs(wb, deal, dj, aj, sources, hazards):
    ws = wb.create_sheet("Inputs")
    ws.sheet_view.showGridLines = False
    for letter, width in zip("ABCDEFG", (44, 18, 14, 14, 18, 18, 70)):
        ws.column_dimensions[letter].width = width
    _put(ws, "A1", f"{deal.name}: inputs", F_TITLE)
    _put(ws, "A2", "Blue cells are typed. Each says where it came from. Dollar amounts are in dollars.", F_NOTE)

    def src(key, where):
        s = sources[key]
        return f"{s['publisher']}, {s['date']}: {where}"

    def header(row, text):
        for letter in "ABCDEFG":
            ws[f"{letter}{row}"].fill = FILL_HEAD
        _put(ws, f"A{row}", text, F_HEAD, fill=FILL_HEAD)
        _put(ws, f"G{row}", "Source or reasoning", F_HEAD, fill=FILL_HEAD)

    def item(row, label, value, fmt, source, name=None, font=F_INPUT):
        _put(ws, f"A{row}", label)
        _put(ws, f"B{row}", value, font, fmt)
        _put(ws, f"G{row}", source, F_NOTE, wrap=True)
        if name:
            _name(wb, name, "Inputs", f"$B${row}")

    pool, st, cr = dj["pool"], dj["structure"], dj["credit"]
    header(4, "Pool (sourced)")
    item(5, "Pool balance at the cutoff date", pool["balance"]["value"], USD,
         src("SP-PRESALE", pool["balance"]["where"]), "PoolBalance")
    item(6, "Loan interest rate (weighted average)", pool["wa_contract_rate"]["value"], PCT,
         src("SP-PRESALE", pool["wa_contract_rate"]["where"]) + ". Applied to every loan: " +
         aj["single_contract_rate"]["why"], "LoanRateAnnual")
    item(7, "Loan interest rate, monthly", "=LoanRateAnnual/12", PCT4, "Formula.", "LoanRateMonthly", F_BASE)
    item(8, "S&P base-case cumulative gross loss", cr["sp_base_gross_loss"]["value"], PCT,
         src("SP-PRESALE", cr["sp_base_gross_loss"]["where"]), "BaseGrossLoss")
    item(9, "Seasoning applied to every bucket (months)", aj["seasoning_months"]["value"], INT,
         "Assumption. " + aj["seasoning_months"]["why"], "Seasoning")

    header(11, "Pool by original term (sourced: S&P presale, Table 4)")
    heads = ["Original term (months)", "Share of pool", "S&P expected default rate", "Balance at cutoff",
             "Payments left", "Target lifetime default rate"]
    for letter, text in zip("ABCDEF", heads):
        _put(ws, f"{letter}12", text, bold=True, wrap=True)
    _put(ws, "G12", "Monthly default rate, solved by the Python model so that lifetime defaults equal the target",
         bold=True, wrap=True)
    ws.row_dimensions[12].height = 40
    for g, seg in enumerate(deal.segments, start=1):
        r = 12 + g
        _put(ws, f"A{r}", seg.original_term, F_INPUT, INT, align="left")
        _put(ws, f"B{r}", seg.share, F_INPUT, PCT)
        _put(ws, f"C{r}", seg.cedr, F_INPUT, PCT)
        _put(ws, f"D{r}", f"=PoolBalance*B{r}", fmt=USD)
        _put(ws, f"E{r}", f"=A{r}-Seasoning", fmt=INT)
        _put(ws, f"F{r}", f"=C{r}*BaseGrossLoss/SUMPRODUCT($B$13:$B$16,$C$13:$C$16)", fmt=PCT4)
        _put(ws, f"G{r}", float(hazards[g - 1]), F_INPUT, "0.000000000%", align="left")
        _name(wb, f"Bkt{g}_Bal", "Inputs", f"$D${r}")
        _name(wb, f"Bkt{g}_Rem", "Inputs", f"$E${r}")
        _name(wb, f"Bkt{g}_Mdr", "Inputs", f"$G${r}")
    _put(ws, "A17", "Total / weighted average", bold=True)
    _put(ws, "B17", "=SUM(B13:B16)", fmt=PCT, bold=True)
    _put(ws, "C17", "=SUMPRODUCT(B13:B16,C13:C16)", fmt=PCT, bold=True)
    _put(ws, "D17", "=SUM(D13:D16)", fmt=USD, bold=True)
    _put(ws, "E17", "=SUMPRODUCT(B13:B16,E13:E16)", fmt="0.0", bold=True)
    _put(ws, "F17", "=SUMPRODUCT(B13:B16,F13:F16)", fmt=PCT, bold=True)
    _put(ws, "G17", "The published bucket rates weight to 7.66%; the presale states 'approximately 7.70%'. "
                    "Column F scales each bucket by the same factor to reach 7.70%.", F_NOTE, wrap=True)
    ws.row_dimensions[17].height = 28

    header(19, "Notes (amounts: S&P presale; coupons: Fitch entity page)")
    for letter, text in zip("ABC", ["Class", "Balance", "Coupon"]):
        _put(ws, f"{letter}20", text, bold=True)
    for j, c in enumerate(dj["notes"]["classes"]):
        r = 21 + j
        _put(ws, f"A{r}", f"Class {c['name']}")
        _put(ws, f"B{r}", c["balance"], F_INPUT, USD)
        _put(ws, f"C{r}", c["coupon"], F_INPUT, PCT)
        _name(wb, f"Bal{c['name']}", "Inputs", f"$B${r}")
        _name(wb, f"Cpn{c['name']}", "Inputs", f"$C${r}")
    _put(ws, "G21", src("SP-PRESALE", dj["notes"]["where_amounts"]), F_NOTE, wrap=True)
    _put(ws, "G22", src("FITCH-ENTITY", dj["notes"]["where_coupons"]), F_NOTE, wrap=True)
    _put(ws, "A25", "Total notes", bold=True)
    _put(ws, "B25", "=SUM(B21:B24)", fmt=USD, bold=True)
    _name(wb, "TotalNotes", "Inputs", "$B$25")

    header(27, "Structure (sourced: S&P presale)")
    item(28, "Target overcollateralization, % of current pool", st["oc_target_pct_of_pool"]["value"], PCT,
         src("SP-PRESALE", st["oc_target_pct_of_pool"]["where"]), "OcTargetPct")
    item(29, "Overcollateralization floor", st["oc_floor"]["value"], USD,
         src("SP-PRESALE", st["oc_floor"]["where"]), "OcFloor")
    item(30, "Reserve account, % of initial notes", st["reserve_pct_of_initial_notes"]["value"], PCT,
         src("SP-PRESALE", st["reserve_pct_of_initial_notes"]["where"]), "ReservePct")
    item(31, "Reserve account target", "=ReservePct*TotalNotes", USD, "Formula.", "ReserveTarget", F_BASE)
    item(32, "Senior transaction fees, annual cap", st["senior_fee_cap_annual"]["value"], USD,
         src("SP-PRESALE", st["senior_fee_cap_annual"]["where"]) + ". Assumed paid in full: " +
         aj["senior_fees_at_cap"]["why"], "SeniorFeeAnnual")
    item(33, "Senior transaction fees, monthly", "=SeniorFeeAnnual/12", USD, "Formula.", "SeniorFeeMonthly", F_BASE)
    item(34, "Servicing fee, annual rate on the pool balance", st["servicing_fee_rate"]["value"], PCT,
         src("SP-PRESALE", st["servicing_fee_rate"]["where"]), "ServicingRate")
    item(35, "Backup servicing fee, monthly", st["backup_servicing_fee_monthly"]["value"], USD,
         src("SP-PRESALE", st["backup_servicing_fee_monthly"]["where"]), "BackupFeeMonthly")

    header(37, "Assumptions (not in the public documents)")
    item(38, "Number of monthly payments", aj["n_periods"]["value"], INT,
         aj["first_payment_date"]["assumption"] + " " + aj["first_payment_date"]["why"], "FinalPeriod")
    item(39, "Months over which recoveries are collected", cr["sp_recovery_months"]["value"], INT,
         src("SP-PRESALE", cr["sp_recovery_months"]["where"]) + ". " + aj["recovery_timing"]["assumption"],
         "RecoveryMonths")
    _put(ws, "A40", "Prepayment, recovery rate, dilution and the charge-off lag are set per scenario, "
                    "in the scenario table on Summary.", F_NOTE)
    for r in list(range(5, 10)) + list(range(28, 36)) + [38, 39]:
        ws.row_dimensions[r].height = 30
    return ws


# ---------------------------------------------------------------- a scenario tab

def scenario_layout() -> dict:
    """Row number of every line on a scenario tab, by key."""
    keys = []
    add = keys.append
    add("H:LOAN POOL BY ORIGINAL TERM")
    for g in range(1, 5):
        add(f"S:bucket{g}")
        for k in ("nrem", "beg", "def", "int", "sch", "pre", "end", "co", "dq"):
            add(f"seg{g}_{k}")
    add("H:POOL")
    for k in ("pool_beg", "pool_def", "pool_co", "pool_int", "pool_prin", "pool_rec", "pool_end", "coll", "cum_co"):
        add(k)
    add("H:AVAILABLE FUNDS")
    for k in ("res_beg", "notes_beg", "avail"):
        add(k)
    add("H:AMOUNTS DUE, IN ORDER OF PRIORITY")
    for i in range(1, 15):
        add(f"due{i}")
    add("H:AMOUNTS PAID (FROM COLLECTIONS, THEN THE RESERVE)")
    for i in range(1, 15):
        add(f"paid{i}")
    add("paid_1_14")
    add("H:PRIORITIES 15 TO 19")
    for k in ("res_draw", "cash_left", "notes_mid", "topup", "target_oc", "reg_due", "reg_paid", "notes_end",
              "res_rel", "res_end", "residual"):
        add(k)
    add("H:NOTES")
    add("prin_total")
    for c in CLASSES:
        for k in ("prin", "bal", "carry"):
            add(f"{k}_{c}")
    add("oc_end")
    add("oc_pct")
    add("H:CHECKS (EACH SHOULD BE ZERO)")
    for k in ("chk_cash", "chk_pool", "chk_notes"):
        add(k)
    rows, r = {}, 7
    for key in keys:
        rows[key] = r
        r += 1
    return rows


LABELS = {
    "nrem": "Payments left", "beg": "Paying balance, start", "def": "Defaults (loans that stop paying)",
    "int": "Interest collected", "sch": "Scheduled principal", "pre": "Prepayments",
    "end": "Paying balance, end", "co": "Charge-offs", "dq": "Delinquent, not yet charged off",
    "pool_beg": "Pool balance, start", "pool_def": "Defaults", "pool_co": "Charge-offs",
    "pool_int": "Interest collected", "pool_prin": "Principal collected", "pool_rec": "Recoveries",
    "pool_end": "Pool balance, end", "coll": "Total collections",
    "cum_co": "Cumulative charge-offs, % of cutoff pool",
    "res_beg": "Reserve account, start", "notes_beg": "Notes outstanding, start",
    "avail": "Collections plus reserve",
    "res_draw": "Reserve drawn", "cash_left": "Collections left after priority 14",
    "notes_mid": "Notes outstanding after priority payments", "topup": "15  Reserve account top-up",
    "target_oc": "Target overcollateralization", "reg_due": "16  Regular principal due",
    "reg_paid": "16  Regular principal paid", "notes_end": "Notes outstanding, end",
    "res_rel": "Reserve released once the notes are repaid", "res_end": "Reserve account, end",
    "residual": "17-19  To the certificate holders", "prin_total": "Principal paid to the notes",
    "oc_end": "Overcollateralization, end", "oc_pct": "Overcollateralization, % of pool",
    "paid_1_14": "Total paid under priorities 1 to 14",
    "chk_cash": "Cash in less cash out", "chk_pool": "Pool roll-forward", "chk_notes": "Notes less the four classes",
}
PRIORITY = {
    1: "1  Senior transaction fees", 2: "2  Servicing and backup servicing fees",
    3: "3  Class A interest", 4: "4  Class A balance (final payment date only)",
    5: "5  First-priority principal (Class A up to the pool)",
    6: "6  Class B interest", 7: "7  Class B balance (final payment date only)",
    8: "8  Second-priority principal (A and B up to the pool)",
    9: "9  Class C interest", 10: "10  Class C balance (final payment date only)",
    11: "11  Third-priority principal (A to C up to the pool)",
    12: "12  Class D interest", 13: "13  Class D balance (final payment date only)",
    14: "14  Fourth-priority principal (A to D up to the pool)",
}
PRINCIPAL_STEPS = (4, 5, 7, 8, 10, 11, 13, 14)
STOCKS = {"beg", "end", "dq", "nrem", "pool_beg", "pool_end", "cum_co", "res_beg", "notes_beg", "avail",
          "notes_mid", "target_oc", "notes_end", "res_end", "oc_end", "oc_pct", "cash_left", "reg_due",
          "bal", "carry"}


def build_scenario(wb, deal, aj, sc, n_scen) -> dict:
    ws = wb.create_sheet(sc["sheet"])
    ws.sheet_view.showGridLines = False
    R = scenario_layout()
    t_max = deal.n_periods
    last = col(t_max)
    ws.column_dimensions["A"].width = 50
    ws.column_dimensions["B"].width = 18
    for t in range(0, t_max + 1):
        ws.column_dimensions[col(t)].width = 16.5

    _put(ws, "A1", f"{deal.name}: {sc['sheet']}", F_TITLE)
    _put(ws, "D1", sc["label"], F_NOTE)
    _put(ws, "A2", "Scenario number (row of the scenario table on Summary)", bold=True)
    _put(ws, "B2", sc["n"], F_INPUT, INT)
    pairs2 = [("D", "E", "Default multiple", "=INDEX(ScenMultiple,$B$2)", '0.0000"x"'),
              ("F", "G", "Prepayment (annual)", "=INDEX(ScenCpr,$B$2)", PCT),
              ("H", "I", "Recovery rate", "=INDEX(ScenRecovery,$B$2)", PCT),
              ("J", "K", "Dilution at closing", "=INDEX(ScenDilution,$B$2)", PCT),
              ("L", "M", "Charge-off lag (months)", "=INDEX(ScenLag,$B$2)", INT)]
    for lab, val, text, formula, fmt in pairs2:
        _put(ws, f"{lab}2", text, bold=True, align="right")
        _put(ws, f"{val}2", formula, F_LINK, fmt)
    _put(ws, "N2", "Prepayment (monthly)", bold=True, align="right")
    _put(ws, "O2", "=1-(1-$G$2)^(1/12)", fmt=PCT4)
    K, SMM, REC, DIL, LAG = "$E$2", "$O$2", "$I$2", "$K$2", "$M$2"

    _put(ws, "A3", "Results", bold=True)
    co_row, bal = R["pool_co"], {c: R[f"bal_{c}"] for c in CLASSES}
    _put(ws, "D3", "Gross loss, % of pool", bold=True, align="right")
    _put(ws, "E3", f"=B{co_row}/PoolBalance", fmt=PCT)
    _put(ws, "F3", "Multiple of S&P base", bold=True, align="right")
    _put(ws, "G3", "=E3/BaseGrossLoss", fmt=MULT)
    for (lab, val), c in zip((("H", "I"), ("J", "K"), ("L", "M"), ("N", "O")), CLASSES):
        _put(ws, f"{lab}3", f"Class {c} unpaid at final", bold=True, align="right")
        _put(ws, f"{val}3", f"={last}{bal[c]}+{last}{R[f'carry_{c}']}", fmt=USD)

    _put(ws, "A4", "Payment number", bold=True)
    _put(ws, "B4", "Total", bold=True, align="right")
    _put(ws, "A5", "Payment date", bold=True)
    first = date.fromisoformat(aj["first_payment_date"]["value"])
    _put(ws, "C4", 0, F_BOLD, INT)
    _put(ws, "C5", "Closing", F_BOLD, align="right")
    for t in range(1, t_max + 1):
        _put(ws, f"{col(t)}4", t, F_BOLD, INT)
        m = first.month - 1 + (t - 1)
        _put(ws, f"{col(t)}5", date(first.year + m // 12, m % 12 + 1, first.day), F_BOLD, DATE, align="right")
    for r in (4, 5):
        for cidx in range(1, T0 + t_max + 1):
            ws.cell(row=r, column=cidx).fill = FILL_SUB

    # section and sub-section headers
    for key, r in R.items():
        if key.startswith("H:"):
            for cidx in range(1, T0 + t_max + 1):
                ws.cell(row=r, column=cidx).fill = FILL_HEAD
            _put(ws, f"A{r}", key[2:], F_HEAD, fill=FILL_HEAD)
        elif key.startswith("S:"):
            g = int(key[-1])
            _put(ws, f"A{r}", f"{deal.segments[g - 1].original_term}-month loans", bold=True)

    def line(key, label, fn, closing=None, fmt=USD, total=True, bold=False):
        r = R[key]
        _put(ws, f"A{r}", label, bold=bold)
        if closing is not None:
            _put(ws, f"C{r}", closing, fmt=fmt, bold=bold)
        for t in range(1, t_max + 1):
            _put(ws, f"{col(t)}{r}", fn(col(t), col(t - 1), r), fmt=fmt, bold=bold)
        short = key.split("_")[-1] if key.startswith("seg") else key
        stock = short in STOCKS or key.split("_")[0] in ("bal", "carry")
        if total and not stock:
            _put(ws, f"B{r}", f"=SUM(D{r}:{last}{r})", fmt=fmt, bold=bold)

    # ---- loan pool, by bucket
    for g in range(1, 5):
        s = {k: R[f"seg{g}_{k}"] for k in ("nrem", "beg", "def", "int", "sch", "pre", "end", "co", "dq")}
        line(f"seg{g}_nrem", LABELS["nrem"], lambda c, p, r, g=g: f"=Bkt{g}_Rem-{c}$4+1", fmt=INT)
        line(f"seg{g}_beg", LABELS["beg"], lambda c, p, r, s=s: f"={p}{s['end']}")
        line(f"seg{g}_def", LABELS["def"], lambda c, p, r, s=s, g=g: f"={c}{s['beg']}*MIN(1,{K}*Bkt{g}_Mdr)")
        line(f"seg{g}_int", LABELS["int"], lambda c, p, r, s=s: f"=({c}{s['beg']}-{c}{s['def']})*LoanRateMonthly")
        line(f"seg{g}_sch", LABELS["sch"], lambda c, p, r, s=s:
             f"=({c}{s['beg']}-{c}{s['def']})*IF({c}{s['nrem']}>1,"
             f"LoanRateMonthly/((1+LoanRateMonthly)^{c}{s['nrem']}-1),IF({c}{s['nrem']}=1,1,0))")
        line(f"seg{g}_pre", LABELS["pre"],
             lambda c, p, r, s=s: f"=({c}{s['beg']}-{c}{s['def']}-{c}{s['sch']})*{SMM}")
        line(f"seg{g}_end", LABELS["end"],
             lambda c, p, r, s=s: f"={c}{s['beg']}-{c}{s['def']}-{c}{s['sch']}-{c}{s['pre']}",
             closing=f"=Bkt{g}_Bal*(1-{DIL})")
        line(f"seg{g}_co", LABELS["co"],
             lambda c, p, r, s=s: f"=SUMIFS($D{s['def']}:${last}{s['def']},$D$4:${last}$4,{c}$4-{LAG})")
        line(f"seg{g}_dq", LABELS["dq"], lambda c, p, r, s=s: f"={p}{r}+{c}{s['def']}-{c}{s['co']}", closing=0)

    # ---- pool totals
    def across(kind):
        return lambda c, p, r: "=" + "+".join(f"{c}{R[f'seg{g}_{kind}']}" for g in range(1, 5))

    line("pool_beg", LABELS["pool_beg"], lambda c, p, r: f"={p}{R['pool_end']}")
    line("pool_def", LABELS["pool_def"], across("def"))
    line("pool_co", LABELS["pool_co"], across("co"))
    line("pool_int", LABELS["pool_int"], across("int"))
    line("pool_prin", LABELS["pool_prin"], lambda c, p, r: "=" + "+".join(
        f"{c}{R[f'seg{g}_sch']}+{c}{R[f'seg{g}_pre']}" for g in range(1, 5)))
    line("pool_rec", LABELS["pool_rec"], lambda c, p, r:
         f"={REC}/RecoveryMonths*SUMIFS($D{R['pool_co']}:${last}{R['pool_co']},$D$4:${last}$4,"
         f"\">=\"&({c}$4-RecoveryMonths),$D$4:${last}$4,\"<=\"&({c}$4-1))")
    line("pool_end", LABELS["pool_end"], lambda c, p, r: "=" + "+".join(
        f"{c}{R[f'seg{g}_end']}+{c}{R[f'seg{g}_dq']}" for g in range(1, 5)),
        closing="=" + "+".join(f"C{R[f'seg{g}_end']}" for g in range(1, 5)), bold=True)
    line("coll", LABELS["coll"], lambda c, p, r: f"={c}{R['pool_int']}+{c}{R['pool_prin']}+{c}{R['pool_rec']}",
         bold=True)
    line("cum_co", LABELS["cum_co"], lambda c, p, r: f"=SUM($D{R['pool_co']}:{c}{R['pool_co']})/PoolBalance",
         fmt=PCT)

    # ---- available funds
    line("res_beg", LABELS["res_beg"], lambda c, p, r: f"={p}{R['res_end']}")
    line("notes_beg", LABELS["notes_beg"], lambda c, p, r: f"={p}{R['notes_end']}")
    line("avail", LABELS["avail"], lambda c, p, r: f"={c}{R['coll']}+{c}{R['res_beg']}", bold=True)

    # ---- amounts due
    def paid_so_far(c, steps):
        return "(" + "+".join(f"{c}{R[f'paid{i}']}" for i in steps) + ")" if steps else "0"

    def due(i):
        if i == 1:
            return lambda c, p, r: f"=IF({c}{R['notes_beg']}>0.005,SeniorFeeMonthly,0)"
        if i == 2:
            return lambda c, p, r: (f"=IF({c}{R['notes_beg']}>0.005,"
                                    f"{c}{R['pool_beg']}*ServicingRate/12+BackupFeeMonthly,0)")
        j = (i - 3) // 3                    # class index 0..3
        kind = (i - 3) % 3                  # 0 interest, 1 final balance, 2 priority principal
        cls = CLASSES[j]
        if kind == 0:
            return lambda c, p, r: f"={p}{R[f'bal_{cls}']}*Cpn{cls}/12+{p}{R[f'carry_{cls}']}"
        if kind == 1:
            return lambda c, p, r: f"=IF({c}$4=FinalPeriod,{p}{R[f'bal_{cls}']},0)"
        earlier = [s for s in PRINCIPAL_STEPS if s < i]
        return lambda c, p, r: ("=MAX(0," + "+".join(f"{p}{R[f'bal_{x}']}" for x in CLASSES[:j + 1])
                                + f"-{paid_so_far(c, earlier)}-{c}{R['pool_end']})")

    for i in range(1, 15):
        line(f"due{i}", PRIORITY[i], due(i), total=False)
    for i in range(1, 15):
        if i == 1:
            fn = lambda c, p, r: f"=MIN({c}{R['due1']},{c}{R['avail']})"
        else:
            fn = lambda c, p, r, i=i: (f"=MIN({c}{R[f'due{i}']},{c}{R['avail']}"
                                       f"-SUM({c}{R['paid1']}:{c}{R[f'paid{i - 1}']}))")
        line(f"paid{i}", PRIORITY[i], fn)
    line("paid_1_14", LABELS["paid_1_14"], lambda c, p, r: f"=SUM({c}{R['paid1']}:{c}{R['paid14']})", bold=True)

    # ---- priorities 15 to 19
    line("res_draw", LABELS["res_draw"], lambda c, p, r: f"=MAX(0,{c}{R['paid_1_14']}-{c}{R['coll']})")
    line("cash_left", LABELS["cash_left"], lambda c, p, r: f"=MAX(0,{c}{R['coll']}-{c}{R['paid_1_14']})")
    line("notes_mid", LABELS["notes_mid"],
         lambda c, p, r: f"={c}{R['notes_beg']}-{paid_so_far(c, PRINCIPAL_STEPS)}")
    line("topup", LABELS["topup"], lambda c, p, r:
         f"=MIN(MAX(IF({c}{R['notes_mid']}>0.005,ReserveTarget,0)-({c}{R['res_beg']}-{c}{R['res_draw']}),0),"
         f"{c}{R['cash_left']})")
    line("target_oc", LABELS["target_oc"], lambda c, p, r: f"=MAX(OcTargetPct*{c}{R['pool_end']},OcFloor)")
    line("reg_due", LABELS["reg_due"], lambda c, p, r:
         f"=MAX(0,{c}{R['notes_mid']}-MAX(0,{c}{R['pool_end']}-{c}{R['target_oc']}))")
    line("reg_paid", LABELS["reg_paid"],
         lambda c, p, r: f"=MIN({c}{R['reg_due']},{c}{R['cash_left']}-{c}{R['topup']})")
    line("notes_end", LABELS["notes_end"], lambda c, p, r: f"={c}{R['notes_mid']}-{c}{R['reg_paid']}",
         closing="=TotalNotes", bold=True)
    line("res_rel", LABELS["res_rel"], lambda c, p, r:
         f"=IF({c}{R['notes_end']}<=0.005,{c}{R['res_beg']}-{c}{R['res_draw']}+{c}{R['topup']},0)")
    line("res_end", LABELS["res_end"], lambda c, p, r:
         f"={c}{R['res_beg']}-{c}{R['res_draw']}+{c}{R['topup']}-{c}{R['res_rel']}", closing="=ReserveTarget")
    line("residual", LABELS["residual"], lambda c, p, r:
         f"={c}{R['cash_left']}-{c}{R['topup']}-{c}{R['reg_paid']}+{c}{R['res_rel']}", bold=True)

    # ---- notes
    line("prin_total", LABELS["prin_total"],
         lambda c, p, r: f"={paid_so_far(c, PRINCIPAL_STEPS)}+{c}{R['reg_paid']}", bold=True)
    for j, cls in enumerate(CLASSES):
        senior = "".join(f"-{{c}}{R[f'prin_{x}']}" for x in CLASSES[:j])
        line(f"prin_{cls}", f"Class {cls} principal paid", lambda c, p, r, cls=cls, senior=senior:
             f"=MIN({p}{R[f'bal_{cls}']},{c}{R['prin_total']}{senior.format(c=c)})")
        line(f"bal_{cls}", f"Class {cls} balance, end",
             lambda c, p, r, cls=cls: f"={p}{r}-{c}{R[f'prin_{cls}']}", closing=f"=Bal{cls}", bold=True)
        i_int = 3 + 3 * j
        line(f"carry_{cls}", f"Class {cls} interest due but unpaid",
             lambda c, p, r, i_int=i_int: f"={c}{R[f'due{i_int}']}-{c}{R[f'paid{i_int}']}", closing=0)
    line("oc_end", LABELS["oc_end"], lambda c, p, r: f"={c}{R['pool_end']}-{c}{R['notes_end']}",
         closing=f"=C{R['pool_end']}-C{R['notes_end']}")
    line("oc_pct", LABELS["oc_pct"],
         lambda c, p, r: f"=IF({c}{R['pool_end']}>0.005,{c}{R['oc_end']}/{c}{R['pool_end']},0)",
         closing=f"=C{R['oc_end']}/C{R['pool_end']}", fmt=PCT)

    # ---- checks
    line("chk_cash", LABELS["chk_cash"], lambda c, p, r:
         f"={c}{R['coll']}+{c}{R['res_beg']}-{c}{R['paid_1_14']}-{c}{R['reg_paid']}"
         f"-{c}{R['residual']}-{c}{R['res_end']}", total=False)
    line("chk_pool", LABELS["chk_pool"], lambda c, p, r:
         f"={c}{R['pool_beg']}-{c}{R['pool_prin']}-{c}{R['pool_co']}-{c}{R['pool_end']}", total=False)
    line("chk_notes", LABELS["chk_notes"], lambda c, p, r:
         f"={c}{R['notes_end']}-(" + "+".join(f"{c}{R[f'bal_{x}']}" for x in CLASSES) + ")", total=False)
    for key in ("chk_cash", "chk_pool", "chk_notes"):
        _put(ws, f"B{R[key]}", f"=SUMPRODUCT(ABS(D{R[key]}:{last}{R[key]}))", fmt=USD)

    ws.freeze_panes = "D6"
    return R


# ---------------------------------------------------------------- Summary

def build_summary(wb, deal, dj, model, R):
    ws = wb.create_sheet("Summary")
    ws.sheet_view.showGridLines = False
    widths = (6, 12, 58, 9, 13, 11, 10, 10, 9, 12, 11, 17, 17, 17, 17, 12, 9)
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    _put(ws, "A1", f"{deal.name}: summary", F_TITLE)
    _put(ws, "A2", "Independent student analysis. Not a credit rating. Dollar amounts in dollars.", F_NOTE)
    stated = dj["presale_stated"]
    scen = model["workbook_scenarios"]

    def header(row, cells):
        for letter, text in cells:
            _put(ws, f"{letter}{row}", text, F_HEAD, fill=FILL_HEAD, wrap=True, align="center")
        ws.row_dimensions[row].height = 42

    # ---- 1. capital structure against the presale
    _put(ws, "A4", "1. Capital structure, recomputed and compared with the presale", bold=True)
    header(5, [("A", ""), ("B", "Class"), ("C", "S&P / Fitch / DBRS rating"), ("D", ""), ("E", "Balance"),
               ("F", "Coupon"), ("G", "Share of notes"), ("H", "Presale"), ("I", ""), ("J", "Subordi- nation"),
               ("K", "Presale"), ("L", "Hard credit enhancement"), ("M", "Presale"),
               ("N", "With reserve (Fitch's measure)"), ("O", "Fitch states"), ("P", "Ties?")])
    for j, c in enumerate(dj["notes"]["classes"]):
        r = 6 + j
        junior = "+".join(f"Bal{x}" for x in CLASSES[j + 1:]) or "0"
        _put(ws, f"B{r}", f"Class {c['name']}")
        _put(ws, f"C{r}", f"{c['sp_rating']} / {c['fitch_rating']} / {c['dbrs_rating']}")
        _put(ws, f"E{r}", f"=Bal{c['name']}", F_LINK, USD)
        _put(ws, f"F{r}", f"=Cpn{c['name']}", F_LINK, PCT)
        _put(ws, f"G{r}", f"=E{r}/TotalNotes", fmt="0.0%")
        _put(ws, f"H{r}", stated["class_share_of_notes"]["value"][j], F_INPUT, "0.0%")
        _put(ws, f"J{r}", f"=({junior})/PoolBalance", fmt=PCT)
        _put(ws, f"K{r}", stated["subordination"]["value"][j], F_INPUT, PCT)
        _put(ws, f"L{r}", f"=({junior}+PoolBalance-TotalNotes)/PoolBalance", fmt=PCT)
        _put(ws, f"M{r}", stated["hard_ce"]["value"][j], F_INPUT, PCT)
        _put(ws, f"N{r}", f"=({junior}+PoolBalance-TotalNotes+ReserveTarget)/PoolBalance", fmt=PCT)
        _put(ws, f"O{r}", dj["credit"]["fitch_hard_ce"]["value"][j], F_INPUT, PCT)
        _put(ws, f"P{r}", f'=IF(AND(ROUND(G{r},3)=H{r},ROUND(J{r},4)=K{r},ROUND(L{r},4)=M{r},'
                          f'ROUND(N{r},4)=O{r}),"Yes","No")', align="center")
    _put(ws, "B10", "Total notes", bold=True)
    _put(ws, "E10", "=TotalNotes", F_LINK, USD, bold=False)
    _put(ws, "B11", "Pool balance")
    _put(ws, "E11", "=PoolBalance", F_LINK, USD)
    _put(ws, "B12", "Overcollateralization")
    _put(ws, "E12", "=E11-E10", fmt=USD)
    _put(ws, "F12", "=E12/E11", fmt=PCT)
    _put(ws, "G12", "of the pool; the presale states 6.00%", F_NOTE)
    _put(ws, "B13", "Reserve account")
    _put(ws, "E13", "=ReserveTarget", F_LINK, USD)
    _put(ws, "F13", "=E13/E11", fmt=PCT)
    _put(ws, "G13", "of the pool; the presale states 0.24%", F_NOTE)
    _put(ws, "A14", "Presale columns: S&P presale, 'Credit enhancement summary' table and 'Transaction Overview'. "
                    "Fitch column: Fitch's 17 Nov 2026 release, 'Credit Enhancement Mitigates Stressed Losses'.", F_NOTE)

    # ---- 2. scenario table
    top = 18
    _put(ws, f"A{top - 2}", "2. Scenarios. Each row drives the tab of the same name. Blue cells are inputs; "
                            "the yellow row is yours to change.", bold=True)
    header(top - 1, [("A", "No."), ("B", "Tab"), ("C", "Scenario"), ("D", "Class tested"),
                     ("E", "Default multiple"), ("F", "Prepay- ment"), ("G", "Recovery"), ("H", "Dilution"),
                     ("I", "Lag (months)"), ("J", "Gross loss, % of pool"), ("K", "Multiple of S&P base"),
                     ("L", "Class A unpaid"), ("M", "Class B unpaid"), ("N", "Class C unpaid"),
                     ("O", "Class D unpaid"), ("P", "Class tested repaid in full?"), ("Q", "Checks")])
    for i, sc in enumerate(scen):
        r = top + i
        sh = sc["sheet"]
        sandbox = sh == "Sandbox"
        _put(ws, f"A{r}", sc["n"], fmt=INT, align="center")
        c = _put(ws, f"B{r}", sh, F_LINK)
        c.hyperlink = f"#'{sh}'!A1"
        _put(ws, f"C{r}", sc["label"], wrap=True)
        _put(ws, f"D{r}", sc["tests"] or "all", align="center")
        for letter, key, fmt in (("E", "k", '0.0000"x"'), ("F", "cpr", "0.0%"), ("G", "recovery", "0.0%"),
                                 ("H", "dilution", "0.0%"), ("I", "lag", INT)):
            _put(ws, f"{letter}{r}", sc[key], F_INPUT, fmt, fill=FILL_KEY if sandbox else None)
        _put(ws, f"J{r}", f"='{sh}'!$E$3", F_LINK, PCT)
        _put(ws, f"K{r}", f"='{sh}'!$G$3", F_LINK, MULT)
        for letter, cell in zip("LMNO", ("$I$3", "$K$3", "$M$3", "$O$3")):
            _put(ws, f"{letter}{r}", f"='{sh}'!{cell}", F_LINK, USD)
        if sc["tests"]:
            unpaid = "LMNO"[CLASSES.index(sc["tests"])]
            _put(ws, f"P{r}", f'=IF({unpaid}{r}<0.005,"Yes","No")', align="center")
        else:
            _put(ws, f"P{r}", f'=IF(SUM(L{r}:O{r})<0.005,"Yes","No")', align="center")
        _put(ws, f"Q{r}", f"=IF('{sh}'!$B${R['chk_cash']}+'{sh}'!$B${R['chk_pool']}"
                          f"+'{sh}'!$B${R['chk_notes']}<0.01,\"OK\",\"CHECK\")", align="center")
        ws.row_dimensions[r].height = 30
    end = top + len(scen) - 1
    for name, letter in (("ScenMultiple", "E"), ("ScenCpr", "F"), ("ScenRecovery", "G"),
                         ("ScenDilution", "H"), ("ScenLag", "I")):
        _name(wb, name, "Summary", f"${letter}${top}:${letter}${end}")
    _put(ws, f"A{end + 1}", "Default multiple: applied to each term bucket's base monthly default rate (Inputs, "
                            "column G). Gross loss is the result; the multiple of S&P's base is gross loss divided "
                            "by 7.70%. The multiples in rows 2 to 10 were solved by the Python model.", F_NOTE)

    # ---- 3. break-evens
    b = end + 4
    _put(ws, f"A{b - 1}", "3. Break-evens: how much loss each class can take before it loses its first dollar "
                          "(prepayment, recovery and timing at the base case)", bold=True)
    header(b, [("A", ""), ("B", "Class"), ("C", "S&P rating and the stress S&P applies to that rating"),
               ("D", ""), ("E", "Break-even gross loss"), ("F", "Multiple of S&P base"), ("G", ""),
               ("H", ""), ("I", ""), ("J", "S&P stress default rate"), ("K", "S&P stress multiple"),
               ("L", "Repaid in full under S&P's stress?"), ("M", "Unpaid at this tab's multiple")])
    sp_rows = dj["credit"]["sp_stress_scenarios"]["rows"]
    for j, cls in enumerate(CLASSES):
        r = b + 1 + j
        be_row = top + 1 + j                 # BE_A..BE_D are scenarios 2 to 5
        sp_row = top + 5 + j                 # SP_AAA..SP_BBB are scenarios 6 to 9
        _put(ws, f"B{r}", f"Class {cls}")
        _put(ws, f"C{r}", f"{dj['notes']['classes'][j]['sp_rating']}; '{sp_rows[j]['scenario']}' stress")
        _put(ws, f"E{r}", f"=J{be_row}", fmt=PCT)
        _put(ws, f"F{r}", f"=K{be_row}", fmt=MULT)
        _put(ws, f"J{r}", sp_rows[j]["cumulative_default"], F_INPUT, PCT)
        _put(ws, f"K{r}", f"=J{r}/BaseGrossLoss", fmt=MULT)
        _put(ws, f"L{r}", f"=P{sp_row}", align="center")
        _put(ws, f"M{r}", f"={'LMNO'[j]}{be_row}", fmt=USD)
    _put(ws, f"A{b + 6}", "S&P stress default rates: S&P presale, Table 5. S&P's stresses also cut recoveries and add "
                          "dilution, so its multiples and these break-evens are not like for like; the SP_ tabs run "
                          "S&P's full assumptions.", F_NOTE)
    ws.freeze_panes = "A4"
    return ws


# ---------------------------------------------------------------- build

def build(path=PATH, model=None):
    """Write the workbook (formulas only, no cached values). Returns the scenario row map."""
    deal = load_deal()
    dj, aj, sources = load_json("deal.json"), load_json("assumptions.json"), load_json("sources.json")
    model = model or json.loads((ROOT / "outputs" / "model.json").read_text())
    hazards = model["calibration"]["monthly_default_rate"]

    wb = Workbook()
    wb.remove(wb.active)
    build_about(wb, deal, sources)
    build_inputs(wb, deal, dj, aj, sources, hazards)
    rows = scenario_layout()
    build_summary(wb, deal, dj, model, rows)
    for sc in model["workbook_scenarios"]:
        build_scenario(wb, deal, aj, sc, len(model["workbook_scenarios"]))
    wb.calculation.fullCalcOnLoad = True          # Excel recalculates everything when it opens the file
    wb.properties.creator = "Chris Bachinski"
    wb.properties.created = wb.properties.modified = datetime(2026, 11, 17)   # fixed, so builds are repeatable
    wb.properties.title = f"{deal.name}: cash-flow waterfall (independent student analysis)"
    path.parent.mkdir(exist_ok=True)
    wb.save(path)
    return rows
