"""Monte Carlo simulation of lifetime pool losses, and what each path does to each class.

One systematic factor Z (the economy) drives every bucket's lifetime default rate
through the Vasicek large-pool formula:

    p(Z) = N( (N^-1(PD) - sqrt(rho) * Z) / sqrt(1 - rho) )

PD is S&P's expected rate for the bucket, rho is the asset correlation, and a low Z
is a bad economy. Each simulated default rate is turned into a monthly default
rate for the bucket and run through the same waterfall as the base case.

With 561,797 loans the luck of individual borrowers averages out (see
`idiosyncratic_sd`), so only the common factor is simulated.
"""
import math
from statistics import NormalDist

import numpy as np

from .engine import run, run_collateral
from .inputs import Deal

_N = NormalDist()
Z_LIMIT = 7.0          # the factor grid runs from -7 to +7 standard deviations


def basel_other_retail_correlation(pd: float) -> float:
    """Asset correlation for 'other retail' exposures (Basel Framework CRE31.16)."""
    w = (1.0 - math.exp(-35.0 * pd)) / (1.0 - math.exp(-35.0))
    return 0.03 * w + 0.16 * (1.0 - w)


def conditional_default_rate(pd: float, rho: float, z: float) -> float:
    return _N.cdf((_N.inv_cdf(pd) - math.sqrt(rho) * z) / math.sqrt(1.0 - rho))


def vasicek_sd(pd: float, rho: float, n: int = 4001) -> float:
    """Standard deviation of the large-pool default rate, by numerical integration over Z."""
    zs = np.linspace(-8.0, 8.0, n)
    w = np.exp(-0.5 * zs ** 2)
    w /= w.sum()
    p = np.array([conditional_default_rate(pd, rho, z) for z in zs])
    return float(math.sqrt(max(0.0, (w * p ** 2).sum() - (w * p).sum() ** 2)))


def implied_correlation(mean: float, sd: float) -> float:
    """The correlation at which the Vasicek default rate has this mean and standard deviation."""
    lo, hi = 1e-6, 0.5
    for _ in range(60):
        mid = (lo + hi) / 2.0
        lo, hi = (mid, hi) if vasicek_sd(mean, mid) < sd else (lo, mid)
    return (lo + hi) / 2.0


def idiosyncratic_sd(pd: float, loans: int) -> float:
    """Standard deviation of a pool's default rate from borrower-level luck alone,
    for `loans` equal-sized independent loans."""
    return math.sqrt(pd * (1.0 - pd) / loans)


def hazard_grid(deal: Deal, rho: float, points: int = 2801, pd_scale: float = 1.0, **kw):
    """For a grid of factor values, each bucket's lifetime default rate and the flat
    monthly rate that produces it. Returns (z, rates [points, G], hazards [points, G]).
    pd_scale multiplies every bucket's expected default rate (a wrong base case)."""
    z = np.linspace(-Z_LIMIT, Z_LIMIT, points)
    targets = np.array(deal.segment_targets) * pd_scale
    rates = np.array([[conditional_default_rate(pd, rho, zi) for pd in targets] for zi in z])
    want = rates * np.array(deal.segment_balances)[None, :]
    lo, hi = np.zeros_like(want), np.ones_like(want)
    for _ in range(60):
        mid = (lo + hi) / 2.0
        got = run_collateral(deal, mid, **kw).seg_chargeoffs
        lo = np.where(got < want, mid, lo)
        hi = np.where(got < want, hi, mid)
    return z, rates, (lo + hi) / 2.0


def closed_form(deal: Deal, rho: float, pd_scale: float = 1.0, grid=None, **kw) -> list:
    """The impairment probabilities without simulation. A class is impaired when the
    factor falls below some value z*; the probability of that is N(z*). z* is located
    on the factor grid, so the answer is good to about 1% of itself."""
    z_grid, _, haz_grid = grid or hazard_grid(deal, rho, pd_scale=pd_scale, **kw)
    _, res = run(deal, haz_grid, **kw)
    cgl = res.gross_loss / deal.pool_balance
    out = []
    for j in range(len(deal.classes)):
        bad = res.impaired[:, j]
        if not bad.any():
            out.append({"z_break": None, "probability": 0.0, "cgl_break": None})
            continue
        i = int(np.nonzero(bad)[0].max())               # the mildest grid point that still breaks the class
        if not bad[:i + 1].all():
            raise ValueError("impairment is not monotone in the factor")
        z_star = float((z_grid[i] + z_grid[min(i + 1, len(z_grid) - 1)]) / 2.0)
        out.append({"z_break": z_star, "probability": _N.cdf(z_star), "cgl_break": float(cgl[i])})
    return out


def wilson(k: int, n: int, zc: float = 1.959964):
    """95% Wilson interval for a proportion."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1.0 + zc ** 2 / n
    mid = (p + zc ** 2 / (2 * n)) / den
    half = zc * math.sqrt(p * (1 - p) / n + zc ** 2 / (4 * n ** 2)) / den
    return (max(0.0, mid - half), min(1.0, mid + half))


def simulate(deal: Deal, rho: float, paths: int, seed: int, chunk: int = 100_000, **kw) -> dict:
    """Draw `paths` values of the factor and run each through the waterfall."""
    grid = hazard_grid(deal, rho, **kw)
    z_grid, rate_grid, haz_grid = grid
    rng = np.random.default_rng(seed)
    c = len(deal.classes)
    impaired = np.zeros(c, dtype=np.int64)
    class_loss = np.zeros(c)
    cgl_all = np.empty(paths)
    worst_clean = np.zeros(c)             # highest pool loss with the class still whole
    best_hit = np.full(c, np.inf)         # lowest pool loss with the class impaired
    done = 0
    while done < paths:
        n = min(chunk, paths - done)
        z = np.clip(rng.standard_normal(n), -Z_LIMIT, Z_LIMIT)
        hazards = np.column_stack([np.interp(z, z_grid, haz_grid[:, g]) for g in range(haz_grid.shape[1])])
        _, res = run(deal, hazards, **kw)
        cgl = res.gross_loss / deal.pool_balance
        cgl_all[done:done + n] = cgl
        hit = res.impaired
        impaired += hit.sum(axis=0)
        class_loss += res.loss.sum(axis=0)
        for j in range(c):
            if (~hit[:, j]).any():
                worst_clean[j] = max(worst_clean[j], cgl[~hit[:, j]].max())
            if hit[:, j].any():
                best_hit[j] = min(best_hit[j], cgl[hit[:, j]].min())
        done += n

    analytic = closed_form(deal, rho, grid=grid, **kw)

    pct = lambda q: float(np.percentile(cgl_all, q))
    hist_edges = np.linspace(0.0, 0.30, 61)
    hist, _ = np.histogram(np.clip(cgl_all, 0.0, 0.2999), bins=hist_edges)
    orig = np.array(deal.note_balances)
    return {
        "rho": rho, "paths": paths, "seed": seed,
        "cgl_mean": float(cgl_all.mean()), "cgl_sd": float(cgl_all.std()),
        "cgl_p50": pct(50), "cgl_p90": pct(90), "cgl_p99": pct(99), "cgl_p999": pct(99.9),
        "cgl_max": float(cgl_all.max()),
        "classes": [{
            "class": name,
            "impaired_paths": int(impaired[j]),
            "probability": float(impaired[j] / paths),
            "ci95": list(wilson(int(impaired[j]), paths)),
            "expected_loss_share": float(class_loss[j] / paths / orig[j]),
            "highest_cgl_unimpaired": float(worst_clean[j]),
            "lowest_cgl_impaired": None if not np.isfinite(best_hit[j]) else float(best_hit[j]),
            "analytic_probability": analytic[j]["probability"],
            "analytic_cgl_break": analytic[j]["cgl_break"],
        } for j, name in enumerate(deal.classes)],
        "histogram": {"edges": [float(x) for x in hist_edges], "counts": [int(x) for x in hist]},
    }
