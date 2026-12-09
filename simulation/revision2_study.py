#!/usr/bin/env python3
"""
revision2_study.py -- analyses added in response to the second pre-submission review.

 A. Pre-specified fixed delay vs unsynchronised delivery in the virtual population
    (removes the best-of-N selection bias of uncertainty_study.py).
 B. Extremum-seeking delay adaptation with beat-to-beat measurement noise
    (surrogate: each limb's simulated phase-response curve + Gaussian noise on J).
 C. Collateral pathway around the SFA stenosis (sweep of collateral resistance).
 D. Analytical (small-signal) estimates compared with the model.
 E. Full calibrated parameter set (R1, R2, Cb, stenosis coefficients).
 F. Recalibration to measured resting flows (Shields et al., Exp Physiol 2019:
    CFA 354 +/- 67, SFA 121 +/- 42 ml/min) and re-run of the key outcomes.

Outputs go to results/rev2_*.csv|json and results/fig8_fixed_delay_es.png, fig9_collateral.png.
Usage: python revision2_study.py [--n 40] [--jobs 4]
"""
import argparse
import csv
import json
import os
from multiprocessing import Pool

import numpy as np

import limb_sim as L

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
PH = np.round(np.arange(0.0, 1.0, 0.05), 3)          # 20 start phases
PHI_FIXED = 0.25                                    # pre-specified: best phase of the reference limbs (Fig. 4 of run_study)
DMAX = 0.10
RANGES = dict(hr=(55, 95), p_sys=(110, 150), p_dia=(65, 90), pwv=(6.0, 12.0),
              tau_bed=(0.20, 0.45), r_scale=(0.85, 1.15), stenosis=(0.60, 0.85))   # identical to uncertainty_study
SEG0 = [tuple(s) for s in L.SEGMENTS]


def build(p, case, targets=None, **kw):
    L.PWV, L.TAU_BED = p.get("pwv", 8.0), p.get("tau_bed", 0.30)
    segs = []
    for s in SEG0:
        s = list(s); s[2] *= p.get("r_scale", 1.0)
        if targets and s[0] in targets:
            s[4] = targets[s[0]]
        segs.append(tuple(s))
    L.SEGMENTS[:] = segs
    return L.LimbModel(hr=p.get("hr", 70), p_sys=p.get("p_sys", 130), p_dia=p.get("p_dia", 80),
                       stenosis=p.get("stenosis", 0.75) if case == "pad" else 0.0, **kw)


def qcalf(m, **dkw):
    return m.metrics(m.simulate(L.DilationProtocol(**dkw)))["Q_calf_mlmin"]


# ------------------------------------------------------------------ A: population
def limb_curve(args):
    k, case, p = args
    m = build(p, case)
    q0 = qcalf(m, mode="none")
    curve = [100 * (qcalf(m, mode="sync", dmax=DMAX, phase=ph) / q0 - 1) for ph in PH]
    fixed = 100 * (qcalf(m, mode="sync", dmax=DMAX, phase=PHI_FIXED) / q0 - 1)
    return dict(limb=k, case=case, hr=p["hr"], curve=curve, fixed=fixed)


# ------------------------------------------------------------------ B: extremum seeking
def es_run(curve, T, sigma, rng, n_beats=600, N=10, step_ms=20.0, width=0.30, phi0=0.60, reps=200):
    """Surrogate of the firmware's ES loop on a periodic phase-response curve (percent flow gain)."""
    ph = np.append(PH, 1.0); cv = np.append(curve, curve[0])
    f = lambda x: np.interp(np.mod(x, 1.0), ph, cv)
    step = step_ms / 1000.0 / T
    lo, hi = 0.0, 1.0 - width
    phi = np.full(reps, phi0); d = np.ones(reps); last = np.full(reps, np.nan)
    acc = np.zeros(reps); true_hist = np.zeros((reps, n_beats))
    for b in range(n_beats):
        g = f(phi); true_hist[:, b] = g
        acc += g + rng.normal(0, sigma, reps)
        if (b + 1) % N == 0:
            mean = acc / N; acc[:] = 0
            worse = (~np.isnan(last)) & (mean < last)
            d = np.where(worse, -d, d)
            phi = np.clip(phi + d * step, lo, hi)
            last = mean
    return true_hist


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--jobs", type=int, default=os.cpu_count())
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    res = {}

    # ---- A
    rng = np.random.default_rng(a.seed)
    jobs = [(k, case, {n: float(rng.uniform(*r)) for n, r in RANGES.items()})
            for case in ("healthy", "pad") for k in range(a.n)]
    with Pool(a.jobs) as pool:
        rows = pool.map(limb_curve, jobs, chunksize=1)
    with open(os.path.join(OUT, "rev2_population_curves.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["case", "limb", "hr", "fixed_0.25"] + [f"ph_{p:.2f}" for p in PH])
        for r in rows:
            w.writerow([r["case"], r["limb"], r["hr"], r["fixed"]] + r["curve"])
    pct = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    for case in ("healthy", "pad"):
        R = [r for r in rows if r["case"] == case]
        rnd = np.array([np.mean(r["curve"]) for r in R])
        fix = np.array([r["fixed"] for r in R])
        best = np.array([np.max(r["curve"]) for r in R])
        dfix, dbest = fix - rnd, best - rnd
        res[f"A_{case}"] = dict(
            random=[float(rnd.mean()), float(rnd.std(ddof=1))] + pct(rnd),
            fixed=[float(fix.mean()), float(fix.std(ddof=1))] + pct(fix),
            fixed_minus_random=[float(dfix.mean()), float(dfix.std(ddof=1)), float(dfix.min()), float(dfix.max())] + pct(dfix),
            n_negative=int((dfix < 0).sum()),
            best_minus_random_oracle=[float(dbest.mean()), float(dbest.std(ddof=1))] + pct(dbest))

    # ---- B
    rngB = np.random.default_rng(a.seed + 1)
    es = {}
    for case in ("healthy", "pad"):
        R = [r for r in rows if r["case"] == case]
        for sigma in (0.5, 2.0, 5.0):
            adv, conv = [], []
            for r in R:
                T = 60.0 / r["hr"]
                hist = es_run(np.array(r["curve"]), T, sigma, rngB)
                rnd = np.mean(r["curve"]); best = np.max(r["curve"][: int(0.7 / 0.05) + 1])
                adv.append(hist[:, 300:].mean() - rnd)
                # beats until running 50-beat mean true gain is within 0.5*(best-rnd) of best
                thr = best - 0.5 * (best - rnd)
                mm = np.convolve(hist.mean(axis=0), np.ones(50) / 50, mode="valid")
                idx = np.argmax(mm >= thr) if np.any(mm >= thr) else len(mm)
                conv.append(idx + 50)
            adv = np.array(adv)
            es[f"{case}_sigma{sigma}"] = dict(advantage_vs_random=[float(adv.mean()), float(adv.std(ddof=1))] + pct(adv),
                                              beats_to_half_gain_median=float(np.median(conv)))
    res["B_extremum_seeking"] = es

    # ---- C: collateral sweep (reference PAD limb + an 'occluded' 90 % case)
    col = []
    for sten in (0.75, 0.90):
        for rc in (None, 100.0, 50.0, 20.0, 10.0, 5.0):
            m = build({"stenosis": sten}, "pad", r_col_pru=rc)
            b = m.metrics(m.simulate(L.DilationProtocol("none")))
            t = m.metrics(m.simulate(L.DilationProtocol("tonic", dmax=DMAX)))
            sy = [m.metrics(m.simulate(L.DilationProtocol("sync", dmax=DMAX, phase=ph)))["Q_calf_mlmin"] for ph in PH[::2]]
            q0 = b["Q_calf_mlmin"]
            col.append(dict(stenosis=sten, r_col_pru=("none" if rc is None else rc),
                            abi=b["ABI_proxy"], q_calf=q0,
                            tonic_dQ=100 * (t["Q_calf_mlmin"] / q0 - 1),
                            tonic_dPank=100 * (t["P_ankle_sys_mmHg"] / b["P_ankle_sys_mmHg"] - 1),
                            fixed_minus_random=100 * (qcalf(m, mode="sync", dmax=DMAX, phase=PHI_FIXED) - np.mean(sy)) / q0))
    res["C_collateral"] = col

    # ---- D: analytical estimates
    an = {}
    for case in ("healthy", "pad"):
        m = build({}, case)
        s = m.simulate(L.DilationProtocol("none"))
        mt = m.metrics(s)
        I = m.idx
        q = mt["Q_calf_mlmin"] * 1e-6 / 60
        p_in, p_pop, pv = mt["Pin_mean_mmHg"] * L.MMHG, mt["P_pop_mean_mmHg"] * L.MMHG, L.P_VEN
        # series approximation for the calf path: upstream (in->pop, shared with thigh) and calf bed
        Rb = (p_pop - pv) / q
        # effective upstream resistance seen by the calf: Thevenin from d(P_pop)/d(Q_calf) using the tonic run
        t = m.metrics(m.simulate(L.DilationProtocol("tonic", dmax=DMAX)))
        dq = (t["Q_calf_mlmin"] - mt["Q_calf_mlmin"]) * 1e-6 / 60
        dp = (t["P_pop_mean_mmHg"] - mt["P_pop_mean_mmHg"]) * L.MMHG
        Rth = -dp / dq
        # Thevenin estimate of tonic gain (R2 fraction of bed resistance)
        tb = [m.term.index(m.idx[b_]) for b_ in L.CALF_BEDS]
        R2f = np.mean([m.R2[m.idx[b_]] / (m.R1[m.idx[b_]] + m.R2[m.idx[b_]]) for b_ in L.CALF_BEDS])
        Rb_new = Rb * ((1 - R2f) + R2f / (1 + DMAX) ** 4)
        gain_th = 100 * ((Rth + Rb) / (Rth + Rb_new) - 1)
        dpop_th = -Rth * (q * ((Rth + Rb) / (Rth + Rb_new) - 1))
        # small-signal synchronisation advantage: cross-correlation of normalised bed pressure and conductance modulation
        Pt = np.mean([s["Pt"][k] for k in tb], axis=0)
        one = Pt[: s["pts"]]
        ptil = (one - pv) / np.mean(one - pv) - 1
        x = np.linspace(0, 1, s["pts"], endpoint=False)
        cyc = lambda tau: None
        out = {}
        for tau in (0.0, 0.2, 0.5, 1.0):
            dl = np.where(x < 0.3, np.sin(np.pi * x / 0.3) ** 2, 0.0) * DMAX
            if tau > 0:                                   # periodic steady state of first-order lag
                T = m.T; dt = T / len(x); y = 0.0
                for _ in range(50):
                    ys = []
                    for v in dl:
                        y += dt / tau * (v - y); ys.append(y)
                dl = np.array(ys)
            g = (1 + dl) ** 4 - 1
            g = R2f * g                                     # only R2 part of the bed is modulated
            xc = [np.mean(ptil * np.roll(g, k)) for k in range(len(x))]
            out[f"tau_{tau}"] = 100 * (max(xc) - 0.0) * (Rb / (Rth + Rb))   # flow-weighted by the bed's share of total resistance
        an[case] = dict(R_bed_PRU=Rb / L.MMHG * 1e-6, R_upstream_thevenin_PRU=Rth / L.MMHG * 1e-6,
                        tonic_gain_analytic=gain_th, tonic_gain_model=100 * (t["Q_calf_mlmin"] / mt["Q_calf_mlmin"] - 1),
                        dPpop_analytic_mmHg=dpop_th / L.MMHG, dPpop_model_mmHg=(t["P_pop_mean_mmHg"] - mt["P_pop_mean_mmHg"]),
                        sync_adv_analytic=out, bed_pulse_ratio=float((one.max() - one.min()) / np.mean(one - pv)))
    res["D_analytic"] = an

    # ---- E: parameters
    m = build({}, "pad")
    par = []
    for i in m.term:
        par.append(dict(bed=m.names[i], R1_PRU=m.R1[i] / L.MMHG * 1e-6, R2_PRU=m.R2[i] / L.MMHG * 1e-6,
                        Cb_ml_per_mmHg=m.Ct[i] * L.MMHG * 1e6))
    i = m.sten_i
    res["E_params"] = dict(beds=par, Kq_SFA_mmHg_s2_per_ml2=float(m.Kq[i] / L.MMHG * 1e-12),
                           R_SFA_lin_PRU=float(m.R[i] / L.MMHG * 1e-6))

    # ---- F: recalibration to Shields et al. 2019
    tg = {"IIA": 200.0, "PFA": 233.0, "ATA": 40.0, "PTA": 48.0, "PER": 33.0}
    F = {}
    for case in ("healthy", "pad"):
        m = build({}, case, targets=tg)
        b = m.metrics(m.simulate(L.DilationProtocol("none")))
        t = m.metrics(m.simulate(L.DilationProtocol("tonic", dmax=DMAX)))
        sy = [qcalf(m, mode="sync", dmax=DMAX, phase=ph) for ph in PH]
        q0 = b["Q_calf_mlmin"]
        F[case] = dict(CFA=b["Q_CFA_mlmin"], SFA=b["Q_SFA_mlmin"], ABI=b["ABI_proxy"],
                       tonic_dQ=100 * (t["Q_calf_mlmin"] / q0 - 1),
                       tonic_dPank=100 * (t["P_ankle_sys_mmHg"] / b["P_ankle_sys_mmHg"] - 1),
                       fixed_minus_random=100 * (qcalf(m, mode="sync", dmax=DMAX, phase=PHI_FIXED) - np.mean(sy)) / q0)
    # default calibration for comparison
    for case in ("healthy", "pad"):
        m = build({}, case); b = m.metrics(m.simulate(L.DilationProtocol("none")))
        F[case + "_default"] = dict(CFA=b["Q_CFA_mlmin"], SFA=b["Q_SFA_mlmin"], ABI=b["ABI_proxy"])
    res["F_recalibration"] = F
    L.SEGMENTS[:] = SEG0

    json.dump(res, open(os.path.join(OUT, "rev2_summary.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))

    # ---- figures
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(13, 4.0))
    rj = np.random.default_rng(0)
    for i, case in enumerate(("healthy", "pad")):
        R = [r for r in rows if r["case"] == case]
        d = [r["fixed"] - np.mean(r["curve"]) for r in R]
        ax[0].boxplot([d], positions=[i], widths=0.5, showfliers=False, medianprops=dict(color="k"))
        ax[0].scatter(i + rj.uniform(-.15, .15, len(d)), d, s=9, color="0.3", alpha=.6)
    ax[0].axhline(0, color="0.5", lw=.8); ax[0].set_xticks([0, 1]); ax[0].set_xticklabels(["healthy", "PAD"])
    ax[0].set_ylabel("fixed 0.25 phase minus unsync calf-flow gain [pp]"); ax[0].set_title("(a)", loc="left")
    for i, case in enumerate(("healthy", "pad")):
        R = [r for r in rows if r["case"] == case]
        for r in R[:40]:
            ax[1].plot(PH, np.array(r["curve"]) - np.mean(r["curve"]), color=("#1f77b4" if case == "healthy" else "#e76f51"), lw=.6, alpha=.5)
    ax[1].axvline(PHI_FIXED, color="k", ls=":"); ax[1].set_xlabel("pulse start phase"); ax[1].set_ylabel("gain minus unsync [pp]")
    ax[1].set_title("(b) blue healthy, orange PAD", loc="left", fontsize=9)
    labs = ["0.5", "2", "5"]
    for i, case in enumerate(("healthy", "pad")):
        m_ = [es[f"{case}_sigma{s}"]["advantage_vs_random"][0] for s in (0.5, 2.0, 5.0)]
        e_ = [es[f"{case}_sigma{s}"]["advantage_vs_random"][1] for s in (0.5, 2.0, 5.0)]
        ax[2].errorbar(np.arange(3) + (i - .5) * .15, m_, yerr=e_, fmt="o-", capsize=3, label=case)
    ax[2].axhline(0, color="0.5", lw=.8); ax[2].set_xticks(range(3)); ax[2].set_xticklabels(labs)
    ax[2].set_xlabel("beat-to-beat noise SD on J [pp]"); ax[2].set_ylabel("ES-achieved minus unsync gain [pp]")
    ax[2].legend(); ax[2].set_title("(c)", loc="left")
    for x_ in ax: x_.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig8_fixed_delay_es.png"), dpi=300)

    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    for sten, c in ((0.75, "#1f77b4"), (0.90, "#e76f51")):
        C = [r for r in col if r["stenosis"] == sten]
        x = [r["abi"] for r in C]
        ax[0].plot(x, [r["tonic_dQ"] for r in C], "o-", color=c, label=f"{int(sten*100)} % stenosis")
        ax[1].plot(x, [r["tonic_dPank"] for r in C], "o-", color=c)
        ax[2].plot(x, [r["fixed_minus_random"] for r in C], "o-", color=c)
    ax[0].set_ylabel("calf flow change, 10 % tonic [%]"); ax[1].set_ylabel("ankle systolic change [%]")
    ax[2].set_ylabel("fixed-phase minus unsync [pp]")
    for k, x_ in enumerate(ax):
        x_.set_xlabel("baseline ankle-brachial index (more collateral to the right)"); x_.grid(alpha=.3); x_.set_title(f"({'abc'[k]})", loc="left")
    ax[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig9_collateral.png"), dpi=300)


if __name__ == "__main__":
    main()
