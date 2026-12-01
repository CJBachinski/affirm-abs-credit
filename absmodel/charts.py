"""The three charts in the README, as SVG text built from the saved outputs.

No plotting library: the files are small, and the same outputs always produce the
same bytes, so the README check can tell when a chart is stale.
"""
import csv
import json
from xml.sax.saxutils import escape

from .inputs import ROOT, load_json

IMG = ROOT / "docs" / "img"
OUT = ROOT / "outputs"

# neutral ink and four categorical colours, checked for colour-blind separation (see docs/img/README.md)
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
SERIES = ("#2a78d6", "#eb6834", "#1baf7a", "#eda100")
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'


def _text(x, y, s, size=11, fill=INK2, anchor="start", weight="400"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}">{escape(str(s))}</text>')


def _frame(width, height, title, subtitle, body, desc):
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'font-family=\'{FONT}\' role="img">',
        f"<title>{escape(title)}</title>", f"<desc>{escape(desc)}</desc>",
        f'<rect width="{width}" height="{height}" fill="{SURFACE}"/>',
        _text(24, 30, title, 15, INK, weight="600"), _text(24, 49, subtitle, 12, INK2),
        *body, "</svg>", ""])


def _bar_right(x, y, w, h, fill, r=4):
    """A horizontal bar: square at the baseline (left), rounded at the data end (right)."""
    r = min(r, w, h / 2)
    return (f'<path d="M{x:.1f},{y:.1f} h{w - r:.1f} a{r},{r} 0 0 1 {r},{r} v{h - 2 * r:.1f} '
            f'a{r},{r} 0 0 1 -{r},{r} h-{w - r:.1f} z" fill="{fill}"/>')


def breakeven_chart(model: dict, deal: dict) -> str:
    rows = model["breakeven"]
    sp = model["sp_stress"]
    base = deal["credit"]["sp_base_gross_loss"]["value"]
    width, left, right, top, row_h = 760, 92, 150, 112, 46
    plot_w = width - left - right
    x_max = 0.50
    x = lambda v: left + plot_w * v / x_max
    height = top + row_h * len(rows) + 54
    body = []
    for tick in (0, 0.1, 0.2, 0.3, 0.4, 0.5):
        body.append(f'<line x1="{x(tick):.1f}" y1="{top - 8}" x2="{x(tick):.1f}" y2="{top + row_h * len(rows)}" '
                    f'stroke="{GRID}" stroke-width="1"/>')
        body.append(_text(x(tick), top + row_h * len(rows) + 18, f"{tick:.0%}", 11, MUTED, "middle"))
    body.append(_text(left + plot_w / 2, top + row_h * len(rows) + 40,
                      "Cumulative gross loss, % of the cutoff pool balance", 11, MUTED, "middle"))
    y_end = top + row_h * len(rows)
    body.append(f'<line x1="{x(base):.1f}" y1="{top - 8}" x2="{x(base):.1f}" y2="{y_end}" stroke="{INK2}" stroke-width="1"/>')
    body.append(_text(x(base) + 5, top - 12, f"S&P base case {base:.2%}", 11, INK2))
    for i, (row, stress) in enumerate(zip(rows, sp)):
        y = top + i * row_h + (row_h - 22) / 2
        body.append(_text(left - 12, y + 15, f"Class {row['class']}", 12, INK, "end", "600"))
        body.append(_bar_right(left, y, x(row["cgl"]) - left, 22, SERIES[0]))
        body.append(_text(x(row["cgl"]) + 8, y + 15, f"{row['cgl']:.1%}  ({row['multiple']:.1f}x base)", 12, INK))
        sx = x(stress["cumulative_default"])
        body.append(f'<line x1="{sx:.1f}" y1="{y - 5:.1f}" x2="{sx:.1f}" y2="{y + 27:.1f}" stroke="{SURFACE}" stroke-width="6"/>')
        body.append(f'<line x1="{sx:.1f}" y1="{y - 5:.1f}" x2="{sx:.1f}" y2="{y + 27:.1f}" stroke="{INK}" stroke-width="2"/>')
    body.append(f'<line x1="{left}" y1="{top - 8}" x2="{left}" y2="{y_end}" stroke="{AXIS}" stroke-width="1"/>')
    ky = 68
    body.append(f'<rect x="24" y="{ky - 9}" width="18" height="10" fill="{SERIES[0]}"/>')
    body.append(_text(48, ky, "Loss at which the class first loses a dollar", 11, INK2))
    body.append(f'<line x1="330" y1="{ky - 11}" x2="330" y2="{ky + 3}" stroke="{INK}" stroke-width="2"/>')
    body.append(_text(338, ky, "Default rate in S&P's stress for the class's rating", 11, INK2))
    desc = "; ".join(f"Class {r['class']} breaks at {r['cgl']:.1%} gross loss, {r['multiple']:.1f} times the base case, "
                     f"against an S&P stress of {s['cumulative_default']:.2%}" for r, s in zip(rows, sp))
    return _frame(width, height, "How much loss each class can absorb",
                  "Break-even from the cash-flow model; prepayment, recovery and timing at the base case",
                  body, desc)


def distribution_chart(mc: dict, model: dict) -> str:
    run = mc["runs"][0]
    edges, counts = run["histogram"]["edges"], run["histogram"]["counts"]
    total = run["paths"]
    be = {r["class"]: r["cgl"] for r in model["breakeven"]}
    d_prob = run["classes"][3]["probability"]
    width, height, left, right, top, bottom = 760, 380, 64, 28, 82, 60
    plot_w, plot_h = width - left - right, height - top - bottom
    x_max = edges[-1]
    y_max = max(counts) / total * 1.08
    x = lambda v: left + plot_w * v / x_max
    y = lambda v: top + plot_h * (1 - v / y_max)
    body = []
    step = 0.02 if y_max > 0.05 else 0.01
    t = 0.0
    while t <= y_max:
        body.append(f'<line x1="{left}" y1="{y(t):.1f}" x2="{width - right}" y2="{y(t):.1f}" stroke="{GRID}" stroke-width="1"/>')
        body.append(_text(left - 8, y(t) + 4, f"{t:.0%}", 11, MUTED, "end"))
        t += step
    for lo, hi, c in zip(edges[:-1], edges[1:], counts):
        if c:
            h = plot_h * (c / total) / y_max
            body.append(f'<rect x="{x(lo) + 1:.1f}" y="{top + plot_h - h:.1f}" width="{x(hi) - x(lo) - 2:.1f}" '
                        f'height="{h:.1f}" fill="{SERIES[0]}"/>')
    body.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" stroke="{AXIS}" stroke-width="1"/>')
    for tick in (0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30):
        body.append(_text(x(tick), top + plot_h + 18, f"{tick:.0%}", 11, MUTED, "middle"))
    body.append(_text(left + plot_w / 2, height - 14, "Simulated cumulative gross loss, % of the cutoff pool balance",
                      11, MUTED, "middle"))
    body.append(_text(left, top - 12, "Share of simulated paths", 11, MUTED))
    mean_x = x(run["cgl_mean"])
    body.append(f'<line x1="{mean_x:.1f}" y1="{top}" x2="{mean_x:.1f}" y2="{top + plot_h}" stroke="{INK2}" stroke-width="1"/>')
    body.append(_text(mean_x + 6, top + 12, f"Mean {run['cgl_mean']:.2%}", 11, INK2))
    dx = x(be["D"])
    body.append(f'<line x1="{dx:.1f}" y1="{top}" x2="{dx:.1f}" y2="{top + plot_h}" stroke="{INK}" stroke-width="2"/>')
    body.append(_text(dx - 6, top + 12, f"Class D breaks at {be['D']:.1%}", 11, INK, "end"))
    body.append(_text(dx - 6, top + 27, f"{run['classes'][3]['impaired_paths']:,} of {total:,} paths beyond ({d_prob:.3%})",
                      11, INK2, "end"))
    desc = (f"Histogram of {total:,} simulated lifetime gross loss rates, mean {run['cgl_mean']:.2%}, "
            f"99th percentile {run['cgl_p99']:.1%}. Class D breaks at {be['D']:.1%}; "
            f"{run['classes'][3]['impaired_paths']:,} paths lie beyond it.")
    return _frame(width, height, "Simulated pool losses against the Class D break-even",
                  f"{total:,} paths, one-factor model, asset correlation {run['rho']:.1%}. Classes C, B and A break at "
                  f"{be['C']:.1%}, {be['B']:.1%} and {be['A']:.1%}, off the right edge",
                  body, desc)


def paydown_chart(deal: dict) -> str:
    with (OUT / "base_cashflows.csv").open() as f:
        rows = list(csv.DictReader(f))
    names = [c["name"] for c in deal["notes"]["classes"]]
    months = 36
    bal0 = [c["balance"] for c in deal["notes"]["classes"]]
    series = [[bal0[j]] + [float(r[f"balance_{n}"]) for r in rows[:months]] for j, n in enumerate(names)]
    pool = [deal["pool"]["balance"]["value"]] + [float(r["pool_end"]) for r in rows[:months]]
    width, height, left, right, top, bottom = 760, 380, 64, 28, 82, 60
    plot_w, plot_h = width - left - right, height - top - bottom
    y_max = 550e6
    x = lambda t: left + plot_w * t / months
    y = lambda v: top + plot_h * (1 - v / y_max)
    body = []
    for tick in range(0, 501, 100):
        body.append(f'<line x1="{left}" y1="{y(tick * 1e6):.1f}" x2="{width - right}" y2="{y(tick * 1e6):.1f}" '
                    f'stroke="{GRID}" stroke-width="1"/>')
        body.append(_text(left - 8, y(tick * 1e6) + 4, f"{tick}", 11, MUTED, "end"))
    body.append(_text(left, top - 12, "Balance, $ millions", 11, MUTED))
    # stack from the most junior class at the bottom to Class A on top
    order = list(range(len(names)))[::-1]
    base = [0.0] * (months + 1)
    label_at = {name: 4 for name in names}          # every band is thick enough to label at month 4
    for j in order:
        upper = [b + v for b, v in zip(base, series[j])]
        pts = " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in enumerate(upper))
        back = " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in reversed(list(enumerate(base))))
        body.append(f'<polygon points="{pts} {back}" fill="{SERIES[j]}" fill-opacity="0.22"/>')
        last = max((t for t, v in enumerate(series[j]) if v > 1.0), default=0)
        line = " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in enumerate(upper[:min(last + 2, months + 1)]))
        body.append(f'<polyline points="{line}" fill="none" stroke="{SERIES[j]}" stroke-width="2" '
                    f'stroke-linejoin="round" stroke-linecap="round"/>')
        t = label_at[names[j]]
        mid = base[t] + series[j][t] / 2
        body.append(_text(x(t), y(mid) + 4, f"Class {names[j]}", 11, INK, "middle", "600"))
        base = upper
    pts = " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in enumerate(pool))
    body.append(f'<polyline points="{pts}" fill="none" stroke="{INK2}" stroke-width="1.5" stroke-dasharray="none"/>')
    body.append(_text(x(1) + 8, y(pool[1]) - 6, "Loan pool", 11, INK2))
    body.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" stroke="{AXIS}" stroke-width="1"/>')
    for t in range(0, months + 1, 6):
        body.append(_text(x(t), top + plot_h + 18, str(t), 11, MUTED, "middle"))
    body.append(_text(left + plot_w / 2, height - 14, "Months after closing", 11, MUTED, "middle"))
    lx = width - right - 250
    for k, j in enumerate(range(len(names))):
        body.append(f'<rect x="{lx + k * 62}" y="{top - 22}" width="12" height="10" fill="{SERIES[j]}"/>')
        body.append(_text(lx + k * 62 + 17, top - 13, f"Class {names[j]}", 11, INK2))
    payoff = {n: next((int(r["period"]) for r in rows if float(r[f"balance_{n}"]) < 0.005), None) for n in names}
    desc = "Base case. " + "; ".join(f"Class {n} is repaid in month {payoff[n]}" for n in names) + "."
    return _frame(width, height, "Base case: the notes are repaid in order as the pool pays down",
                  "Note balances stacked, Class A on top; the gap between the pool line and the notes is overcollateralization",
                  body, desc)


def build_all() -> dict:
    """File name -> SVG text for every chart."""
    model = json.loads((OUT / "model.json").read_text())
    mc = json.loads((OUT / "montecarlo.json").read_text())
    deal = load_json("deal.json")
    return {"breakeven.svg": breakeven_chart(model, deal),
            "loss_distribution.svg": distribution_chart(mc, model),
            "paydown.svg": paydown_chart(deal)}
