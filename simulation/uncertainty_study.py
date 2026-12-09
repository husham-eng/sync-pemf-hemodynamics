#!/usr/bin/env python3
"""
uncertainty_study.py -- numerical verification and virtual-population uncertainty
analysis for limb_sim.py (added for the IEEE Access manuscript revision).

1. Verification: re-runs the reference PAD cases with a 100x tighter solver
   tolerance, half the maximum step and twice the warm-up, and reports the
   relative change of every outcome (solver / periodicity error).
2. Virtual population: N healthy and N PAD limbs with physiological parameters
   drawn uniformly from the ranges below (fixed seed). For every limb the model
   is run without dilation, with tonic 10 % dilation, and with a cardiac-locked
   10 % dilation pulse at 10 start phases. "Synchronised" = best phase,
   "unsynchronised" = mean over phases (random timing), as in run_study.py.
   Results are reported as mean +/- SD and paired differences.

Usage:  python uncertainty_study.py [--n 40] [--jobs 4]
Outputs: results/uq_verification.csv, results/uq_population.csv,
         results/uq_summary.txt, results/fig7_population.png
"""
import argparse
import csv
import os
from multiprocessing import Pool

import numpy as np

import limb_sim as L

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
PHASES = np.round(np.arange(0.0, 1.0, 0.1), 3)
DMAX = 0.10
RANGES = dict(hr=(55, 95), p_sys=(110, 150), p_dia=(65, 90), pwv=(6.0, 12.0),
              tau_bed=(0.20, 0.45), r_scale=(0.85, 1.15), stenosis=(0.60, 0.85))
KEYS = ("Q_calf_mlmin", "R_calf_PRU", "P_ankle_sys_mmHg", "ABI_proxy", "WSS_POP_mean_Pa")


def _build(p, case):
    L.PWV = p["pwv"]
    L.TAU_BED = p["tau_bed"]
    base = [list(s) for s in L._SEG0]
    for s in base:
        s[2] *= p["r_scale"]
    L.SEGMENTS[:] = [tuple(s) for s in base]
    return L.LimbModel(hr=p["hr"], p_sys=p["p_sys"], p_dia=p["p_dia"],
                       stenosis=p["stenosis"] if case == "pad" else 0.0)


def run_limb(args):
    k, case, p = args
    m = _build(p, case)
    res = {"limb": k, "case": case, **p}
    base = m.metrics(m.simulate(L.DilationProtocol("none")))
    res.update({f"base_{q}": base[q] for q in KEYS})
    ton = m.metrics(m.simulate(L.DilationProtocol("tonic", dmax=DMAX)))
    sync = [m.metrics(m.simulate(L.DilationProtocol("sync", dmax=DMAX, phase=ph))) for ph in PHASES]
    for q in KEYS:
        res[f"tonic_{q}"] = 100 * (ton[q] / base[q] - 1)
        ch = np.array([100 * (s[q] / base[q] - 1) for s in sync])
        res[f"random_{q}"] = float(ch.mean())
    qf = np.array([100 * (s["Q_calf_mlmin"] / base["Q_calf_mlmin"] - 1) for s in sync])
    ib = int(np.argmax(qf))
    res["best_phase"] = float(PHASES[ib])
    for q in KEYS:
        res[f"sync_{q}"] = 100 * (sync[ib][q] / base[q] - 1)
    return res


def verification():
    rows = []
    orig = L.solve_ivp

    def tight(fun, span, y0, **kw):
        kw["rtol"], kw["atol"], kw["max_step"] = 1e-8, 1e-12, kw["max_step"] / 2
        return orig(fun, span, y0, **kw)

    cases = [("pad", "none", 0.0), ("pad", "tonic", 0.25), ("pad", "sync", 0.25), ("healthy", "sync", 0.25)]
    for case, mode, ph in cases:
        kw = dict(mode=mode, dmax=DMAX if mode != "none" else 0.0, phase=ph)
        m = L.LimbModel(stenosis=0.75 if case == "pad" else 0.0)
        ref = m.metrics(m.simulate(L.DilationProtocol(**kw)))
        L.solve_ivp = tight
        try:
            fine = m.metrics(m.simulate(L.DilationProtocol(**kw), n_warm=20))
        finally:
            L.solve_ivp = orig
        for q in KEYS:
            rows.append(dict(case=case, mode=mode, metric=q, default=ref[q], refined=fine[q],
                             rel_diff_pct=100 * abs(fine[q] / ref[q] - 1)))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    ver = verification()
    with open(os.path.join(OUT, "uq_verification.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(ver[0])); w.writeheader(); w.writerows(ver)

    rng = np.random.default_rng(a.seed)
    jobs = []
    for case in ("healthy", "pad"):
        for k in range(a.n):
            p = {n: float(rng.uniform(*r)) for n, r in RANGES.items()}
            jobs.append((k, case, p))
    with Pool(a.jobs) as pool:
        rows = pool.map(run_limb, jobs, chunksize=1)
    with open(os.path.join(OUT, "uq_population.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    lines = [f"Verification: max relative change with refined solver = "
             f"{max(r['rel_diff_pct'] for r in ver):.3f} %", ""]
    from scipy import stats
    for case in ("healthy", "pad"):
        R = [r for r in rows if r["case"] == case]
        lines.append(f"== {case}: n = {len(R)} virtual limbs, dilation {100*DMAX:.0f} % ==")
        lines.append(f"  baseline calf flow {np.mean([r['base_Q_calf_mlmin'] for r in R]):.1f} +/- "
                     f"{np.std([r['base_Q_calf_mlmin'] for r in R], ddof=1):.1f} ml/min; ABI-like "
                     f"{np.mean([r['base_ABI_proxy'] for r in R]):.2f} +/- {np.std([r['base_ABI_proxy'] for r in R], ddof=1):.2f}")
        for q in KEYS:
            for mode in ("tonic", "sync", "random"):
                v = np.array([r[f"{mode}_{q}"] for r in R])
                lines.append(f"  {q:18s} {mode:7s} {v.mean():+7.2f} +/- {v.std(ddof=1):5.2f} %"
                             f"  [{np.percentile(v, 2.5):+.2f}, {np.percentile(v, 97.5):+.2f}]")
        d = np.array([r["sync_Q_calf_mlmin"] - r["random_Q_calf_mlmin"] for r in R])
        t = stats.ttest_1samp(d, 0.0)
        lines.append(f"  sync - random calf-flow gain: {d.mean():+.2f} +/- {d.std(ddof=1):.2f} percentage points "
                     f"(paired t = {t.statistic:.2f}, p = {t.pvalue:.2g}); range [{d.min():+.2f}, {d.max():+.2f}]")
        bp = np.array([r["best_phase"] for r in R])
        lines.append(f"  best start phase: median {np.median(bp):.2f}, range {bp.min():.2f}-{bp.max():.2f}")
        lines.append("")
    txt = "\n".join(lines)
    open(os.path.join(OUT, "uq_summary.txt"), "w").write(txt)
    print(txt)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(13, 4.2))
    cols = {"tonic": "#2a9d8f", "sync": "#1f77b4", "random": "#e76f51"}
    lab = {"tonic": "tonic", "sync": "synchronised (best phase)", "random": "unsynchronised"}
    for j, (q, yl) in enumerate([("Q_calf_mlmin", "calf flow change [%]"),
                                 ("ABI_proxy", "ankle/inlet systolic ratio change [%]")]):
        for i, case in enumerate(("healthy", "pad")):
            R = [r for r in rows if r["case"] == case]
            for k, mode in enumerate(("tonic", "sync", "random")):
                v = [r[f"{mode}_{q}"] for r in R]
                x = i * 4 + k
                ax[j].boxplot([v], positions=[x], widths=0.6, showfliers=False,
                              medianprops=dict(color="k"), boxprops=dict(color=cols[mode]))
                ax[j].scatter(x + rng.uniform(-0.18, 0.18, len(v)), v, s=8, color=cols[mode], alpha=0.6,
                              label=lab[mode] if (i == 0 and j == 0) else None)
        ax[j].set_xticks([1, 5]); ax[j].set_xticklabels(["healthy", "PAD"]); ax[j].set_ylabel(yl)
        ax[j].axhline(0, color="0.6", lw=0.8); ax[j].grid(alpha=0.3)
    ax[0].legend(fontsize=8, loc="upper right")
    for i, case in enumerate(("healthy", "pad")):
        R = [r for r in rows if r["case"] == case]
        d = [r["sync_Q_calf_mlmin"] - r["random_Q_calf_mlmin"] for r in R]
        ax[2].boxplot([d], positions=[i], widths=0.5, showfliers=False, medianprops=dict(color="k"))
        ax[2].scatter(i + rng.uniform(-0.15, 0.15, len(d)), d, s=8, color="0.3", alpha=0.6)
    ax[2].set_xticks([0, 1]); ax[2].set_xticklabels(["healthy", "PAD"])
    ax[2].set_ylabel("sync minus unsync calf-flow gain [pp]"); ax[2].axhline(0, color="0.6", lw=0.8)
    ax[2].grid(alpha=0.3)
    for k, t in enumerate("abc"):
        ax[k].set_title(f"({t})", loc="left", fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "fig7_population.png"), dpi=300)


L._SEG0 = [tuple(s) for s in L.SEGMENTS]
if __name__ == "__main__":
    main()
