"""Build README.md, WALKTHROUGH.md, the credit memo (Markdown and PDF) and the charts.

Every {{placeholder}} in docs/templates/*.md is filled from the saved outputs or
from the sourced inputs in data/. This script holds no data of its own, and
tests/test_docs.py fails if a template contains a typed number.

    uv run python scripts/build_docs.py            # write the files
    uv run python scripts/build_docs.py --check    # fail if any file is out of date
"""
import hashlib
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from absmodel import charts, workbook  # noqa: E402
from absmodel.inputs import load_deal, load_json  # noqa: E402
from monitor.verify import SPEC  # noqa: E402

TEMPLATES = ROOT / "docs" / "templates"
OUTPUTS = {"README.md": ROOT / "README.md", "WALKTHROUGH.md": ROOT / "WALKTHROUGH.md",
           "MEMO.md": ROOT / "docs" / "MEMO.md"}
MEMO_PDF = ROOT / "docs" / "Affirm_2026-X2_credit_memo.pdf"
MEMO_META = ROOT / "docs" / "memo_pdf.json"
MONITOR_RUN = "2026-09-30"
CLASSES = "ABCD"
WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


# ---------------------------------------------------------------- formatting

def usd(x):
    return f"${x:,.0f}"


def usd_m(x, places=1):
    return f"${x / 1e6:,.{places}f} million"


def pct(x, places=2):
    return f"{100 * x:.{places}f}%"


def times(x, places=1):
    return f"{x:.{places}f}"


def at_least(x, places=1):
    """A multiple rounded down, for sentences that state a lower bound."""
    k = 10 ** places
    return f"{math.floor(x * k + 1e-9) / k:.{places}f}"


def long_date(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%B %Y')}"


def chance(count, paths, prob):
    if prob < 5e-6:                      # too few paths for a percentage to mean anything
        return f"{count:,} of {paths:,}"
    return f"{pct(prob, 3)} ({count:,} of {paths:,})"


def small_prob(p):
    if p <= 0:
        return "0"
    if p < 5e-7:
        return "under 1 in a million"
    return pct(p, 4 if p < 1e-4 else 3 if p < 1e-2 else 2)


def table(header, rows, left=1):
    """A Markdown table. The first `left` columns are left-aligned, the rest right-aligned."""
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" if i < left else "---:" for i in range(len(header))) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


# ---------------------------------------------------------------- values

class Docs:
    def __init__(self):
        self.model = json.loads((ROOT / "outputs" / "model.json").read_text())
        self.mc = json.loads((ROOT / "outputs" / "montecarlo.json").read_text())
        self.mon = json.loads((ROOT / "outputs" / "monitor" / MONITOR_RUN / "report.json").read_text())
        self.deal_json = load_json("deal.json")
        self.assume = load_json("assumptions.json")
        self.sources = load_json("sources.json")
        self.deal = load_deal()
        self.sens = {s["key"]: s for s in self.model["sensitivities"]}
        self.runs = {r["key"]: r for r in self.mc["runs"]}
        self.mon_rows = {r["id"]: r for r in self.mon["comparison"]["rows"]}

    # ---- tables
    def t_bottom_line(self):
        m, d = self.model, self.deal_json
        run = self.runs["basel"]
        rows = []
        for j, c in enumerate(d["notes"]["classes"]):
            be, sp, sim = m["breakeven"][j], m["sp_stress"][j], run["classes"][j]
            rows.append([c["name"], usd_m(c["balance"], 2), f"{c['sp_rating']} / {c['fitch_rating']} / {c['dbrs_rating']}",
                         pct(m["reconciliation"]["hard_ce"][j]), pct(be["cgl"], 1), times(be["multiple"]) + "x",
                         f"{pct(sp['cumulative_default'])} ({times(sp['multiple_of_base'], 2)}x)",
                         "Yes" if sp["repaid_in_full"] else "No",
                         chance(sim["impaired_paths"], run["paths"], sim["probability"])])
        return table(["Class", "Size", "S&P / Fitch / DBRS", "Hard credit enhancement", "Break-even gross loss",
                      "Multiple of S&P base", "S&P stress for the rating", "Repaid under that stress",
                      "Simulated chance of a loss"], rows, left=3)

    def t_recon(self):
        r = self.model["reconciliation"]
        four = lambda xs, p=2: " / ".join(pct(x, p) for x in xs)
        rows = [
            ["Subordination, Class A / B / C / D", four(r["subordination"]), four(r["subordination_stated"])],
            ["Hard credit enhancement, A / B / C / D", four(r["hard_ce"]), four(r["hard_ce_stated"])],
            ["Share of total notes, A / B / C / D", four(r["class_share"], 1), four(r["class_share_stated"], 1)],
            ["Overcollateralization, % of pool", pct(r["oc_pct"]), pct(r["oc_pct_stated"])],
            ["Reserve account, % of pool", pct(r["reserve_pct_of_pool"]), pct(r["reserve_pct_stated"])],
            ["Overcollateralization floor, % of pool", pct(r["oc_floor_pct_of_pool"]), pct(r["oc_floor_pct_stated"])],
            ["Weighted-average original term, months", f"{r['wa_original_term']:.1f}", f"{r['wa_original_term_stated']}"],
            ["Weighted-average remaining term, months", f"{r['wa_remaining_term']:.1f}", f"{r['wa_remaining_term_stated']}"],
            ["Fitch's credit enhancement (includes the reserve), A / B / C / D", four(r["hard_ce_with_reserve"]),
             four(r["hard_ce_fitch_stated"])],
        ]
        return table(["Item", "Recomputed from the inputs", "As published"], rows)

    def t_base(self):
        base = self.model["base"]
        rows = []
        for c, b in zip(self.deal_json["notes"]["classes"], base["classes"]):
            rows.append([c["name"], usd(c["balance"]), pct(c["coupon"]), b["payoff_month"],
                         f"{b['wal_years']:.2f}", usd(b["interest_paid"]), usd(b["principal_loss"] + b["interest_loss"])])
        return table(["Class", "Balance", "Coupon", "Repaid in month", "Average life, years", "Interest received",
                      "Unpaid at legal final"], rows)

    def t_breakeven(self):
        rows = [[f"Class {b['class']}", times(b["k"], 2) + "x", pct(b["cgl"], 1), times(b["multiple"], 2) + "x",
                 pct(b["net_loss"], 1)] for b in self.model["breakeven"]]
        return table(["", "Multiple applied to each bucket's default rate", "Break-even gross loss",
                      "Multiple of S&P base case", "Net of recoveries received"], rows)

    def t_sp_stress(self):
        rows = []
        for s in self.model["sp_stress"]:
            rows.append([f"Class {s['class']}", f"'{s['scenario']}'", pct(s["cumulative_default"]), pct(s["recovery"], 1),
                         pct(s["dilution"], 1), "Yes" if s["repaid_in_full"] else "No",
                         pct(s["breakeven_cgl_same_assumptions"], 1), times(s["cushion"], 2) + "x"])
        return table(["", "S&P scenario", "Defaults", "Recovery", "Dilution", "Repaid in full in my model",
                      "Break-even on S&P's assumptions", "Multiple of S&P's stress"], rows, left=2)

    def t_sensitivity(self):
        rows = [[s["label"]] + [times(x, 2) + "x" for x in s["multiple"]] for s in self.model["sensitivities"]]
        return table(["Case", "Class A", "Class B", "Class C", "Class D"], rows)

    def t_montecarlo(self):
        rows = []
        for r in self.mc["runs"]:
            c = r["classes"]
            rows.append([pct(r["rho"], 1), r["label"], pct(r["cgl_p99"], 1), pct(r["cgl_p999"], 1)]
                        + [chance(c[j]["impaired_paths"], r["paths"], c[j]["probability"]) for j in (3, 2, 1, 0)])
        return table(["Correlation", "Where it comes from", "Loss in the worst 1 in 100", "Worst 1 in 1,000",
                      "Class D impaired", "Class C", "Class B", "Class A"], rows, left=2)

    def t_base_error(self):
        by = {}
        for r in self.mc["base_case_error"]:
            by.setdefault(r["pd_scale"], {})[r["rho_key"]] = r
        rows = []
        for scale, group in by.items():
            label = "As published" if abs(scale - 1) < 1e-9 else f"{pct(scale - 1, 0)} higher"
            rows.append([label, pct(group["basel"]["pd"]), small_prob(group["basel"]["probability"][3]),
                         small_prob(group["double"]["probability"][3]), small_prob(group["basel"]["probability"][2]),
                         small_prob(group["double"]["probability"][2])])
        b, d = self.runs["basel"], self.runs["double"]
        return table(["True expected loss", "Lifetime defaults", f"Class D impaired, correlation {pct(b['rho'], 1)}",
                      f"Class D, correlation {pct(d['rho'], 1)}", f"Class C, correlation {pct(b['rho'], 1)}",
                      f"Class C, correlation {pct(d['rho'], 1)}"], rows)

    def t_monitor(self):
        from monitor.report import show, show_change
        keep = ["funding_capacity_total", "funding_principal_outstanding", "available_funding_capacity",
                "securitization_notes_outstanding", "funding_debt", "securitization_share_of_debt",
                "third_party_and_offbs_loans", "loans_hfi", "dq_30_plus_rate", "allowance_rate", "net_charge_offs",
                "provision", "loan_modification_rate"]
        rows = []
        for key in keep:
            r = self.mon_rows[key]
            rows.append([r["label"], show(r, "current"), show(r, "previous"), show_change(r),
                         r["basis"] if r["change"] is not None else "", "Yes" if r["flagged"] else ""])
        return table(["Figure", "Now", "Before", "Change", "Compared", "Flagged"], rows)

    def t_memo(self):
        m = self.model
        rows = []
        for j, c in enumerate(self.deal_json["notes"]["classes"]):
            be, sp = m["breakeven"][j], m["sp_stress"][j]
            rows.append([c["name"], f"{c['balance'] / 1e6:,.2f}", pct(c["coupon"]), c["sp_rating"],
                         pct(m["reconciliation"]["hard_ce"][j]), pct(be["cgl"], 1), times(be["multiple"]) + "x",
                         times(sp["cushion"], 2) + "x"])
        return table(["Class", "Size, $m", "Coupon", "S&P rating", "Hard credit enhancement", "Break-even gross loss",
                      "Multiple of base case", "On S&P's assumptions"], rows)

    def t_sources(self):
        rows = []
        for key, s in self.sources.items():
            if key.startswith("_"):
                continue
            rows.append([f"`{key}`", f"{s['publisher']}, [{s['title']}]({s['url']})", s["date"], s["access"]])
        return table(["ID", "Source", "Date", "Access"], rows, left=4)

    def t_inputs(self):
        d = self.deal_json
        rows = []

        def add(label, value, source, where):
            rows.append([label, value, f"`{source}`", where])

        p, st, cr = d["pool"], d["structure"], d["credit"]
        add("Closing date", long_date(d["deal"]["closing_date"]["value"]), "SP-PRESALE", d["deal"]["closing_date"]["where"])
        add("Legal final maturity", long_date(d["deal"]["legal_final_maturity"]["value"]), "SP-PRESALE",
            d["deal"]["legal_final_maturity"]["where"])
        add("Pool balance at cutoff", usd(p["balance"]["value"]), p["balance"]["source"], p["balance"]["where"])
        add("Original balance of the loans", usd(p["original_balance"]["value"]), p["original_balance"]["source"],
            p["original_balance"]["where"])
        add("Number of loans", f"{p['loan_count']['value']:,}", p["loan_count"]["source"], p["loan_count"]["where"])
        add("Weighted-average loan rate", pct(p["wa_contract_rate"]["value"]), p["wa_contract_rate"]["source"],
            p["wa_contract_rate"]["where"])
        add("Weighted-average original term", f"{p['wa_original_term']['value']} months", p["wa_original_term"]["source"],
            p["wa_original_term"]["where"])
        add("Weighted-average remaining term", f"{p['wa_remaining_term']['value']} months",
            p["wa_remaining_term"]["source"], p["wa_remaining_term"]["where"])
        add("Weighted-average seasoning", f"{p['wa_seasoning']['value']} months", p["wa_seasoning"]["source"],
            p["wa_seasoning"]["where"])
        for row in p["segments"]["rows"]:
            add(f"{row['original_term']}-month loans: share of pool, S&P expected default rate",
                f"{pct(row['share'], 1)}, {pct(row['cedr'], 1)}", p["segments"]["source"], p["segments"]["where"])
        for c in d["notes"]["classes"]:
            add(f"Class {c['name']} balance", usd(c["balance"]), d["notes"]["source_amounts"], d["notes"]["where_amounts"])
        for c in d["notes"]["classes"]:
            add(f"Class {c['name']} coupon", pct(c["coupon"]), d["notes"]["source_coupons"], d["notes"]["where_coupons"])
        add("Target overcollateralization", pct(st["oc_target_pct_of_pool"]["value"], 1) + " of current pool",
            st["oc_target_pct_of_pool"]["source"], st["oc_target_pct_of_pool"]["where"])
        add("Overcollateralization floor", usd(st["oc_floor"]["value"]), st["oc_floor"]["source"], st["oc_floor"]["where"])
        add("Reserve account", pct(st["reserve_pct_of_initial_notes"]["value"]) + " of initial notes",
            st["reserve_pct_of_initial_notes"]["source"], st["reserve_pct_of_initial_notes"]["where"])
        add("Senior fees, annual cap", usd(st["senior_fee_cap_annual"]["value"]), st["senior_fee_cap_annual"]["source"],
            st["senior_fee_cap_annual"]["where"])
        add("Servicing fee", pct(st["servicing_fee_rate"]["value"]) + " a year", st["servicing_fee_rate"]["source"],
            st["servicing_fee_rate"]["where"])
        add("Backup servicing fee", usd(st["backup_servicing_fee_monthly"]["value"]) + " a month",
            st["backup_servicing_fee_monthly"]["source"], st["backup_servicing_fee_monthly"]["where"])
        add("Order of payments", "Priorities 1 to 19", st["payment_priority"]["source"], st["payment_priority"]["where"])
        add("S&P base-case gross loss", pct(cr["sp_base_gross_loss"]["value"]), cr["sp_base_gross_loss"]["source"],
            cr["sp_base_gross_loss"]["where"])
        add("S&P base-case recovery", f"{pct(cr['sp_base_recovery_rate']['value'], 1)} over "
            f"{cr['sp_recovery_months']['value']} months", cr["sp_base_recovery_rate"]["source"],
            cr["sp_base_recovery_rate"]["where"])
        add("S&P base-case dilution", pct(cr["sp_base_dilution"]["value"], 1), cr["sp_base_dilution"]["source"],
            cr["sp_base_dilution"]["where"])
        for row in cr["sp_stress_scenarios"]["rows"]:
            add(f"S&P '{row['scenario']}' stress (Class {row['class']}): defaults, recovery, dilution, prepayment",
                f"{pct(row['cumulative_default'])}, {pct(row['recovery'], 1)}, {pct(row['dilution'], 1)}, "
                f"{pct(row['prepayment'], 1)}", cr["sp_stress_scenarios"]["source"], cr["sp_stress_scenarios"]["where"])
        add("Fitch base-case default rate", pct(cr["fitch_base_default"]["value"]), cr["fitch_base_default"]["source"],
            cr["fitch_base_default"]["where"])
        add("Fitch 'AAAsf' stress multiple", f"{cr['fitch_aaa_multiple']['value']}x", cr["fitch_aaa_multiple"]["source"],
            cr["fitch_aaa_multiple"]["where"])
        add("Affirm's charge-off point", f"{cr['chargeoff_days_past_due']['value']} days past due",
            cr["chargeoff_days_past_due"]["source"], cr["chargeoff_days_past_due"]["where"])
        ctx = d["context"]
        x1 = ctx["prior_deal_2024_x1"]
        add("2024-X1 trust: pool factor, net loss to date, DBRS initial expectation",
            f"{pct(x1['pool_factor'])}, {pct(x1['cumulative_net_loss'])}, {pct(x1['dbrs_initial_base_case'])}",
            x1["source"], x1["where"])
        fred = self.mc["fred"]
        add("Bank consumer-loan charge-off rate: mean, standard deviation",
            f"{pct(fred['mean'])}, {pct(fred['sd'])} ({fred['observations']} quarters, "
            f"{fred['first'][:4]} to {fred['last'][:4]})", "FRED-CORCACBS", "Computed from the series in data/fred/")
        add("Asset correlation for unsecured consumer loans", pct(self.mc["rho_basel"]) + " at the base-case default rate",
            "BIS-CRE31", "Paragraph 31.16; the formula is written out in BIS-IRB-NOTE, section 5.3")
        return table(["Input", "Value", "Source", "Where in the source"], rows, left=4)

    def l_assumptions(self):
        out = []
        for key, a in self.assume.items():
            if key.startswith("_") or "label" not in a:
                continue
            out.append(f"**{a['label']}.** {a['assumption']}\n\n*Why:* {a['why']}")
        return "\n\n".join(out)

    def t_trace(self):
        m = self.model
        top = 18
        by_sheet = {s["sheet"]: top + i for i, s in enumerate(m["workbook_scenarios"])}
        rows = [
            ["Base-case gross loss", pct(m["base"]["cgl"]), "`model.json`: `base.cgl`", f"`Summary!J{by_sheet['Base']}`"],
            ["Class D break-even gross loss", pct(m["breakeven"][3]["cgl"], 1), "`model.json`: `breakeven[3].cgl`",
             f"`Summary!J{by_sheet['BE_D']}`"],
            ["Class A repaid, base case", f"month {m['base']['classes'][0]['payoff_month']}",
             "`model.json`: `base.classes[0].payoff_month`", f"`Base`, row {workbook.scenario_layout()['bal_A']}"],
            ["Class D loss, 'BBB' stress with the charge-off lag", usd(m["chargeoff_lag_record"]["class_d_loss_bbb_stress"]),
             "`model.json`: `chargeoff_lag_record.class_d_loss_bbb_stress`", f"`Summary!O{by_sheet['Lag_BBB']}`"],
            ["Simulated chance Class D is impaired", pct(self.runs["basel"]["classes"][3]["probability"], 3),
             "`montecarlo.json`: `runs[0].classes[3].probability`", "Python only"],
            ["Loans past due, % of loans held for investment", pct(self.mon_rows["dq_30_plus_rate"]["current"]),
             f"`monitor/{MONITOR_RUN}/report.json`: `comparison.rows`", "Python only"],
        ]
        return table(["Figure", "Value", "Saved output", "Workbook"], rows, left=4)

    # ---- every placeholder
    def values(self) -> dict:
        m, mc, d, deal = self.model, self.mc, self.deal_json, self.deal
        r, base, lag = m["reconciliation"], m["base"], m["chargeoff_lag_record"]
        xs = m["excess_spread_at_closing"]
        v = {}
        v["deal.name"] = deal.name
        v["deal.closing"] = long_date(d["deal"]["closing_date"]["value"])
        v["deal.final"] = long_date(d["deal"]["legal_final_maturity"]["value"])
        v["deal.as_of"] = long_date(d["deal"]["analysis_date"]["value"])
        v["deal.call_pct"] = pct(d["structure"]["cleanup_call_pct"]["value"], 0)
        v["src.presale_date"] = long_date(self.sources["SP-PRESALE"]["date"])
        v["src.fitch_date"] = long_date(self.sources["FITCH-FINAL"]["date"])

        p = d["pool"]
        v["pool.balance"] = usd(p["balance"]["value"])
        v["pool.balance_m"] = usd_m(p["balance"]["value"])
        v["pool.loans"] = f"{p['loan_count']['value']:,}"
        v["pool.avg"] = usd(r["average_loan_balance"])
        v["pool.max"] = usd(p["max_loan_balance"]["value"])
        v["pool.rate"] = pct(p["wa_contract_rate"]["value"])
        v["pool.fico"] = str(p["wa_fico"]["value"])
        v["pool.terms"] = ", ".join(str(s["original_term"]) for s in p["segments"]["rows"][:-1]) + \
            f" and {p['segments']['rows'][-1]['original_term']}"
        v["pool.orig_term"] = str(p["wa_original_term"]["value"])
        v["pool.rem"] = str(p["wa_remaining_term"]["value"])
        v["pool.seasoning"] = str(p["wa_seasoning"]["value"])
        v["pool.amazon"] = pct(p["largest_merchant_share"]["value"], 1)
        v["notes.total"] = usd(r["total_notes"])
        v["notes.total_m"] = usd_m(r["total_notes"])
        v["notes.coupons"] = ", ".join(pct(c["coupon"]) for c in d["notes"]["classes"][:-1]) + \
            f" and {pct(d['notes']['classes'][-1]['coupon'])}"
        v["oc.amount"] = usd_m(r["oc_amount"])
        v["oc.pct"] = pct(r["oc_pct"])
        v["oc.target"] = pct(d["structure"]["oc_target_pct_of_pool"]["value"], 1)
        v["oc.floor"] = usd(d["structure"]["oc_floor"]["value"])
        v["reserve.amount"] = usd(r["reserve_amount"])
        v["fee.senior"] = usd(d["structure"]["senior_fee_cap_annual"]["value"])
        v["fee.servicing"] = pct(d["structure"]["servicing_fee_rate"]["value"])
        v["fee.backup"] = usd(d["structure"]["backup_servicing_fee_monthly"]["value"])
        v["xs.annual"] = pct(xs["excess_spread"], 1)
        v["xs.note_cost"] = pct(xs["note_cost"])
        v["xs.fees"] = pct(xs["fees"])

        v["base.loss"] = pct(deal.base_gross_loss)
        v["base.recovery"] = pct(deal.base_recovery, 1)
        v["base.recovery_months"] = str(deal.recovery_months)
        v["base.cpr"] = pct(deal.base_cpr, 0)
        v["fitch.base"] = pct(d["credit"]["fitch_base_default"]["value"])
        v["fitch.aaa_mult"] = f"{d['credit']['fitch_aaa_multiple']['value']}"
        v["base.interest"] = usd_m(base["interest_collected"])
        v["base.fees"] = usd_m(base["fees_paid"])
        v["base.note_interest"] = usd_m(base["note_interest_paid"])
        v["base.excess"] = usd_m(base["excess_spread_dollars"])
        v["base.excess_pct"] = pct(base["excess_spread_pct_of_pool"], 1)
        v["base.excess_x"] = times(base["excess_spread_dollars"] / base["gross_loss"])
        v["base.gross_loss"] = usd_m(base["gross_loss"])
        v["base.residual"] = usd_m(base["residual"])
        v["base.call_month"] = str(base["cleanup_call_month"])
        for j, c in enumerate(CLASSES):
            be, sp = m["breakeven"][j], m["sp_stress"][j]
            v[f"base.{c}.payoff"] = str(base["classes"][j]["payoff_month"])
            v[f"be.{c}.cgl"] = pct(be["cgl"], 1)
            v[f"be.{c}.mult"] = times(be["multiple"])
            v[f"sp.{c}.cdr"] = pct(sp["cumulative_default"])
            v[f"sp.{c}.mult"] = times(sp["multiple_of_base"], 2)
            v[f"sp.{c}.rec"] = pct(sp["recovery"], 1)
            v[f"sp.{c}.dil"] = pct(sp["dilution"], 1)
            v[f"sp.{c}.be"] = pct(sp["breakeven_cgl_same_assumptions"], 1)
            v[f"sp.{c}.cushion"] = times(sp["cushion"], 2)
            v[f"sp.{c}.a_payoff"] = str(sp["class_a_payoff_month"])
        v["be.D.cgl2"] = pct(m["breakeven"][3]["cgl"])
        cushions = [s["cushion"] for s in m["sp_stress"]]
        v["sp.cushion_range"] = f"{times(min(cushions), 2)} to {times(max(cushions), 2)}"
        v["sp.a_months"] = str(d["presale_stated"]["class_a_paid_within_months_bbb_stress"]["value"])
        mod = d["credit"]["sp_stress_loan_modification"]
        v["sp.mod_pct"] = pct(mod["share_of_pool"], 1)
        v["sp.mod_months"] = WORDS[mod["months"]]
        for key, s in self.sens.items():
            for j, c in enumerate(CLASSES):
                v[f"sens.{key}.{c}"] = times(s["multiple"][j])
                v[f"sens.{key}.{c}_cgl"] = pct(s["cgl"][j], 1)
            v[f"sens.{key}.D_drop"] = f"{self.sens['base']['multiple'][3] - s['multiple'][3]:.2f}"
        v["be.C.min_mult"] = at_least(min(s["multiple"][2] for s in self.sens.values()))
        scales = [x["pd_scale"] for x in mc["base_case_error"]]
        big = max(scales)
        v["be.D.mult_stressed_base"] = times(m["breakeven"][3]["multiple"] / big)

        v["lag.days"] = str(d["credit"]["chargeoff_days_past_due"]["value"])
        v["lag.months_word"] = WORDS[lag["lag_months"]]
        v["lag.d_loss"] = usd_m(lag["class_d_loss_bbb_stress"])
        v["lag.released"] = usd_m(lag["residual_released_months_1_to_4"])

        v["recon.pool_gap"] = usd(abs(r["pool_balance"] - r["pool_balance_table1"]))
        v["recon.weighted_cedr"] = pct(r["weighted_cedr"])
        v["recon.cedr_scale"] = pct(r["cedr_scale"] - 1, 1)
        v["recon.factor_stated"] = pct(r["pool_factor_stated"], 1)
        v["recon.factor_sched"] = pct(r["pool_factor_scheduled_only"], 1)
        v["recon.reserve_gap"] = pct(math.ceil(m["reserve_reading_check"]["max_difference"] * 1e4) / 1e4)
        v["calib.targets"] = ", ".join(pct(x) for x in m["calibration"]["segment_targets"][:-1]) + \
            f" and {pct(m['calibration']['segment_targets'][-1])}"
        v["calib.annual"] = ", ".join(pct(x, 1) for x in m["calibration"]["annual_default_rate"][:-1]) + \
            f" and {pct(m['calibration']['annual_default_rate'][-1], 1)}"

        b = self.runs["basel"]
        dcls = b["classes"][3]
        v["mc.paths"] = f"{mc['paths']:,}"
        v["mc.rho_basel"] = pct(mc["rho_basel"], 1)
        v["mc.rho_fred"] = pct(mc["rho_fred"], 1)
        v["mc.rho_double"] = pct(self.runs["double"]["rho"], 1)
        v["mc.rho_mortgage"] = pct(self.runs["mortgage"]["rho"], 0)
        v["mc.idio_sd"] = pct(mc["idiosyncratic_sd"])
        v["mc.sys_sd"] = pct(mc["systematic_sd_basel"], 1)
        v["mc.mean"] = pct(b["cgl_mean"])
        v["mc.d_prob"] = pct(dcls["probability"], 3)
        v["mc.d_count"] = f"{dcls['impaired_paths']:,}"
        v["mc.d_analytic"] = pct(dcls["analytic_probability"], 3)
        v["mc.d_highest_clean"] = pct(dcls["highest_cgl_unimpaired"])
        v["mc.d_lowest_hit"] = pct(dcls["lowest_cgl_impaired"])
        v["mc.double.d_prob"] = pct(self.runs["double"]["classes"][3]["probability"])
        v["mc.mortgage.d_prob"] = pct(self.runs["mortgage"]["classes"][3]["probability"], 1)
        steps = [s - 1 for s in scales if s > 1]
        uniq = sorted(set(steps))
        v["mc.fitch_steps"] = ", ".join(pct(s, 0) for s in uniq[:-1]) + f" and {pct(uniq[-1], 0)}"
        v["mc.error_big"] = pct(big - 1, 0)
        v["mc.error_big_d"] = small_prob(next(x for x in mc["base_case_error"]
                                              if x["pd_scale"] == big and x["rho_key"] == "basel")["probability"][3])
        fred = mc["fred"]
        v["mc.fred_years"] = str(int(fred["last"][:4]) - int(fred["first"][:4]))

        mon, t = self.mon, self.mon["totals"]
        cur, prev = mon["filings"]["current"], mon["filings"]["previous"]
        v["mon.name"] = MONITOR_RUN
        v["mon.form"] = cur["form"]
        v["mon.model"] = "Claude Opus 5.5" if cur["model"] == "claude-opus-5-5" else cur["model"]
        v["mon.current_period"] = long_date(cur["period_end"])
        v["mon.previous_period"] = long_date(prev["period_end"])
        v["mon.metric_count"] = str(len(SPEC["metrics"]))
        for key in ("requested", "proposed", "accepted", "rejected", "turns"):
            v[f"mon.{key}"] = str(t[key])
        v["mon.cost"] = f"${t['cost_usd']:.2f}"
        v["mon.sec_found"] = str(t["second_copy_accepted"])
        v["mon.sec_checked"] = str(t["second_copy_checked"])
        v["mon.cross_found"] = str(len(mon["cross_check"]["found"]))
        v["mon.cross_tried"] = str(len(mon["cross_check"]["tried"]))
        v["mon.flags"] = str(len(mon["comparison"]["flags"]))
        v["mon.compared"] = str(mon["comparison"]["compared"])
        rows = self.mon_rows
        v["mon.dq_days"] = re.search(r"\d+", rows["dq_30_plus_rate"]["label"]).group(0)
        v["mon.dq_now"], v["mon.dq_prev"] = pct(rows["dq_30_plus_rate"]["current"]), pct(rows["dq_30_plus_rate"]["previous"])
        v["mon.allow_now"], v["mon.allow_prev"] = pct(rows["allowance_rate"]["current"]), pct(rows["allowance_rate"]["previous"])
        v["mon.sec_now"] = f"${rows['securitization_notes_outstanding']['current'] / 1e9:.2f} billion"
        v["mon.sec_share_now"] = pct(rows["securitization_share_of_debt"]["current"], 0)
        v["mon.sec_share_prev"] = pct(rows["securitization_share_of_debt"]["previous"], 0)
        v["mon.loan_growth"] = pct(rows["loans_hfi"]["change"], 1)
        v["mon.amount_rule"] = pct(next(x for x in SPEC["metrics"] if x["id"] == "loans_hfi")["flag"]["rel"], 0)

        ctx = d["context"]
        v["ctx.x1_factor"] = pct(ctx["prior_deal_2024_x1"]["pool_factor"])
        v["ctx.x1_cnl"] = pct(ctx["prior_deal_2024_x1"]["cumulative_net_loss"])
        v["ctx.x1_base"] = pct(ctx["prior_deal_2024_x1"]["dbrs_initial_base_case"])
        v["ctx.backup"] = ctx["backup_servicer"]["value"]
        v["ctx.vintage_up"] = str(ctx["fitch_vintage_trend"]["vintage_with_higher_defaults"])
        v["ctx.vintage_next"] = str(ctx["fitch_vintage_trend"]["vintage_showing_similar_trend"])

        v["wb.scenarios"] = str(len(m["workbook_scenarios"]))
        v["wb.formulas"] = f"{self.formula_count():,}"

        svgs = charts.build_all()
        for key, name in (("breakeven", "breakeven.svg"), ("paydown", "paydown.svg"),
                          ("distribution", "loss_distribution.svg")):
            v[f"chart.{key}_alt"] = re.search(r"<desc>(.*?)</desc>", svgs[name], re.S).group(1).replace("&amp;", "&")

        for name in ("bottom_line", "recon", "base", "breakeven", "sp_stress", "sensitivity", "montecarlo",
                     "base_error", "monitor", "memo", "sources", "inputs", "trace"):
            v[f"table.{name}"] = getattr(self, f"t_{name}")()
        v["list.assumptions"] = self.l_assumptions()
        return v

    def formula_count(self) -> int:
        from openpyxl import load_workbook
        wb = load_workbook(workbook.PATH, read_only=True)
        return sum(1 for ws in wb.worksheets for row in ws.iter_rows(values_only=True)
                   for c in row if isinstance(c, str) and c.startswith("="))


def render(text: str, values: dict) -> str:
    def fill(match):
        key = match.group(1)
        if key not in values:
            raise KeyError(f"template uses {{{{{key}}}}}, which build_docs.py does not provide")
        return str(values[key])
    return re.sub(r"\{\{\s*([\w.]+)\s*\}\}", fill, text)


# ---------------------------------------------------------------- the memo as a PDF

def memo_pdf(markdown: str, path: Path) -> int:
    """Typeset the memo. Returns the page count."""
    from reportlab import rl_config
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    rl_config.invariant = 1                      # no timestamps: the same text gives the same file
    body = ParagraphStyle("body", fontName="Times-Roman", fontSize=10.7, leading=13.5, spaceAfter=5.5)
    small = ParagraphStyle("small", parent=body, fontSize=9.2, leading=11.2, textColor=colors.HexColor("#444444"))
    h2 = ParagraphStyle("h2", parent=body, fontName="Times-Bold", fontSize=11.8, leading=14.5, spaceBefore=7, spaceAfter=3)
    title = ParagraphStyle("title", parent=body, fontName="Times-Bold", fontSize=15, leading=18, alignment=TA_CENTER,
                           spaceAfter=7)
    cell = ParagraphStyle("cell", parent=body, fontSize=9.6, leading=11.6, spaceAfter=0)
    cell_b = ParagraphStyle("cell_b", parent=cell, fontName="Times-Bold")

    def inline(s):
        s = s.replace("&", "&amp;").replace("<br>", "")
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        return re.sub(r"(?<!\*)\*(?!\*)(.+?)\*", r"<i>\1</i>", s)

    story, lines, i = [], markdown.splitlines(), 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            i += 1
        elif line.startswith("# "):
            story.append(Paragraph(inline(line[2:]).upper(), title))
            i += 1
        elif line.startswith("## "):
            story.append(Paragraph(inline(line[3:]), h2))
            i += 1
        elif line.startswith("**To:**"):
            rows = []
            while i < len(lines) and lines[i].startswith("**"):
                label, rest = lines[i].replace("<br>", "").split(":**", 1)
                rows.append([Paragraph(f"<b>{label.strip('*')}:</b>", body), Paragraph(inline(rest.strip()), body)])
                i += 1
            head = Table(rows, colWidths=[0.65 * inch, 5.95 * inch])
            head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                                      ("TOPPADDING", (0, 0), (-1, -1), 0), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                      ("LINEBELOW", (0, -1), (-1, -1), 0.75, colors.black)]))
            story += [head, Spacer(1, 5)]
        elif line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            header, rows = block[0], block[2:]
            data = [[Paragraph(inline(c), cell_b) for c in header]] + [[Paragraph(inline(c), cell) for c in r] for r in rows]
            width = 6.6 * inch
            t = Table(data, colWidths=[width / len(header)] * len(header))
            t.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.75, colors.black),
                                   ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
                                   ("LINEBELOW", (0, -1), (-1, -1), 0.75, colors.black),
                                   ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
            story += [Spacer(1, 2), t, Spacer(1, 5)]
        elif re.match(r"^(\d+\.|-) ", line):
            marker, rest = line.split(" ", 1)
            bullet = ParagraphStyle("li", parent=body, leftIndent=14, firstLineIndent=-14, spaceAfter=3)
            story.append(Paragraph(("•" if marker == "-" else marker) + "&nbsp;&nbsp;" + inline(rest), bullet))
            i += 1
        elif line.startswith("*") and line.endswith("*") and not line.startswith("**"):
            story.append(Paragraph(inline(line), small))
            i += 1
        else:
            story.append(Paragraph(inline(line), body))
            i += 1

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Times-Italic", 8)
        canvas.setFillColor(colors.HexColor("#444444"))
        canvas.drawString(0.95 * inch, 0.5 * inch, "Independent student analysis. Not a credit rating and not investment advice.")
        canvas.drawRightString(letter[0] - 0.95 * inch, 0.5 * inch, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(str(path), pagesize=letter, leftMargin=0.95 * inch, rightMargin=0.95 * inch,
                            topMargin=0.8 * inch, bottomMargin=0.85 * inch, invariant=1,
                            title="Affirm Asset Securitization Trust 2026-X2: credit memo", author="Chris Bachinski")
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return doc.page


# ---------------------------------------------------------------- main

def main() -> int:
    check = "--check" in sys.argv
    docs = Docs()
    values = docs.values()
    stale = []
    rendered = {}
    for name, target in OUTPUTS.items():
        text = render((TEMPLATES / name).read_text(), values)
        rendered[name] = text
        if check:
            if not target.exists() or target.read_text() != text:
                stale.append(str(target.relative_to(ROOT)))
        else:
            target.write_text(text)
    for name, svg in charts.build_all().items():
        target = charts.IMG / name
        if check:
            if not target.exists() or target.read_text() != svg:
                stale.append(str(target.relative_to(ROOT)))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(svg)

    digest = hashlib.sha256(rendered["MEMO.md"].encode()).hexdigest()
    if check:
        meta = json.loads(MEMO_META.read_text()) if MEMO_META.exists() else {}
        if meta.get("memo_sha256") != digest or not MEMO_PDF.exists():
            stale.append(str(MEMO_PDF.relative_to(ROOT)))
        elif meta.get("pages") != 2:
            stale.append(f"{MEMO_PDF.relative_to(ROOT)} is {meta.get('pages')} pages, not 2")
    else:
        pages = memo_pdf(rendered["MEMO.md"], MEMO_PDF)
        MEMO_META.write_text(json.dumps({"memo_sha256": digest, "pages": pages}, indent=1) + "\n")
        if pages != 2:
            print(f"The memo is {pages} pages; it has to be 2.")
            return 1

    if check:
        if stale:
            print("Out of date (run scripts/build_docs.py):")
            for s in stale:
                print("  ", s)
            return 1
        print("README, walkthrough, memo and charts match the saved outputs.")
    else:
        print("Wrote", ", ".join(str(p.relative_to(ROOT)) for p in OUTPUTS.values()), "the memo PDF and the charts.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
