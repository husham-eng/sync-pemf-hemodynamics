#!/usr/bin/env python3
"""
run_study.py -- reproduces every figure and table of the study.
Run:  python run_study.py            (about 10-20 min on a laptop, uses all CPU cores)
      python run_study.py --quick    (coarser grids, ~3 min)
Outputs go to ./results/
"""
import argparse, csv, os, math
from multiprocessing import Pool
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from limb_sim import LimbModel, DilationProtocol, MMHG, MLMIN, CALF_BEDS

COL = ["#257de0", "#f47230", "#00b894", "#f2a600"]       # fixed categorical order
MK = ["o", "s", "^", "D"]
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "lines.linewidth": 2})
OUT = "results"
PAD_STENOSIS = 0.75


def job(args):
    case, sten, mode, dmax, phase, duty, tau = args
    m = LimbModel(stenosis=sten)
    n_warm = max(10, math.ceil(6 * tau / m.T))
    s = m.simulate(DilationProtocol(mode, dmax, phase, duty, tau=tau), n_warm=n_warm, n_beats=6)
    r = m.metrics(s)
    r.update(case=case, stenosis=sten, mode=mode, dmax=dmax, phase=phase, duty=duty, tau=tau)
    return r


def run(pool, jobs):
    return pool.map(job, jobs)


def save(rows, name):
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys, restval=""); w.writeheader(); w.writerows(rows)


def pct(a, b):
    return 100 * (a - b) / b


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--quick", action="store_true")
    q = ap.parse_args().quick
    os.makedirs(OUT, exist_ok=True)
    duty = 0.3
    phases = np.linspace(0, 1, 10 if q else 20, endpoint=False)
    doses = [0, 0.05, 0.10, 0.15] if q else [0, 0.025, 0.05, 0.075, 0.10, 0.125, 0.15]
    taus = [0, 0.2, 1.0, 3.0] if q else [0, 0.05, 0.2, 0.5, 1.0, 2.0, 5.0]
    stens = [0, 0.5, 0.65, 0.75, 0.85] if q else [0, 0.4, 0.5, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85]
    cases = {"healthy": 0.0, "PAD": PAD_STENOSIS}

    with Pool() as pool:
        base = {c: job((c, s, "none", 0, 0, duty, 0)) for c, s in cases.items()}

        # ---- Study 1: timing of a per-beat dilation pulse (10 %) -----------------
        J = [(c, s, "sync", 0.10, p, duty, 0) for c, s in cases.items() for p in phases]
        R1 = run(pool, J); save(R1, "study1_phase_sweep.csv")
        best, worst = {}, {}
        for c in cases:
            rr = [r for r in R1 if r["case"] == c]
            g = [r["Q_calf_mlmin"] for r in rr]
            best[c] = float(rr[int(np.argmax(g))]["phase"]); worst[c] = float(rr[int(np.argmin(g))]["phase"])

        # ---- Study 2: dose-response, 4 delivery modes --------------------------
        J = []
        for c, s in cases.items():
            for d in doses[1:]:
                J.append((c, s, "tonic", d, 0, duty, 0))
                J.append((c, s, "sync", d, best[c], duty, 0))
                J.append((c, s, "sync", d, worst[c], duty, 0))
                J += [(c, s, "sync", d, p, duty, 0) for p in phases]      # random phase = average
        R2 = run(pool, J); save(R2, "study2_dose_raw.csv")

        def dose_curve(c, key, sel):
            ys = [0.0]
            for d in doses[1:]:
                rr = [r for r in R2 if r["case"] == c and r["dmax"] == d and sel(r)]
                ys.append(pct(np.mean([r[key] for r in rr]), base[c][key]))
            return ys
        sel = lambda c: {
            "tonic (sustained)": lambda r: r["mode"] == "tonic",
            "synchronised, best timing": lambda r: r["mode"] == "sync" and r["phase"] == best[c],
            "synchronised, worst timing": lambda r: r["mode"] == "sync" and r["phase"] == worst[c],
            "unsynchronised (random timing)": lambda r: r["mode"] == "sync",
        }
        # note: the random-timing curve averages all phases (best/worst included once more -> tiny bias, documented)
        summary = []
        for c in cases:
            for mname, f in sel(c).items():
                for k in ("Q_calf_mlmin", "R_calf_PRU", "P_ankle_sys_mmHg", "WSS_POP_mean_Pa", "ABI_proxy"):
                    ys = dose_curve(c, k, f)
                    for d, y in zip(doses, ys):
                        summary.append(dict(case=c, mode=mname, dilation_pct=100 * d, metric=k, change_pct=y))
        save(summary, "study2_dose_response_summary.csv")

        # ---- Study 3: vascular response time constant ---------------------------
        J = []
        for t in taus:
            J.append(("PAD", PAD_STENOSIS, "tonic", 0.10, 0, duty, t))
            J += [("PAD", PAD_STENOSIS, "sync", 0.10, p, duty, t) for p in phases]
        R3 = run(pool, J); save(R3, "study3_tau.csv")

        # ---- Study 4: stenosis severity, tonic 10 % ------------------------------
        J = [("s", s, "none", 0, 0, duty, 0) for s in stens] + [("s", s, "tonic", 0.10, 0, duty, 0) for s in stens]
        R4 = run(pool, J); save(R4, "study4_severity.csv")

        # ---- waveforms for figure 2 --------------------------------------------
        wf = {}
        for lab, s, dil in (("healthy", 0, DilationProtocol()), ("PAD", PAD_STENOSIS, DilationProtocol()),
                            ("PAD + 10 % tonic", PAD_STENOSIS, DilationProtocol("tonic", 0.10)),
                            ("PAD + 10 % synchronised", PAD_STENOSIS, DilationProtocol("sync", 0.10, best["PAD"], duty))):
            m = LimbModel(stenosis=s); wf[lab] = (m, m.simulate(dil, n_beats=2))

    # ============================== FIGURES ====================================
    # Fig 1: network schematic
    fig, ax = plt.subplots(figsize=(6.5, 4.2)); ax.axis("off")
    pos = {"in": (0, 6), "CIA": (1.2, 6), "IIA": (2.6, 7.3), "EIA": (2.6, 5.4), "CFA": (3.9, 5.4), "PFA": (5.3, 6.6),
           "SFA": (5.3, 4.2), "POP": (6.6, 3.2), "ATA": (8.2, 4.4), "PTA": (8.2, 3.2), "PER": (8.2, 2.0)}
    edges = [("in", "CIA"), ("CIA", "IIA"), ("CIA", "EIA"), ("EIA", "CFA"), ("CFA", "PFA"), ("CFA", "SFA"),
             ("SFA", "POP"), ("POP", "ATA"), ("POP", "PTA"), ("POP", "PER")]
    for a, b in edges:
        ax.plot(*zip(pos[a], pos[b]), color="#9c9c9c", lw=3, zorder=1)
    for k, (x, y) in pos.items():
        if k == "in": ax.text(x, y + 0.45, "P_in(t)\nmeasured /\nsynthetic", ha="center", fontsize=7); continue
        c = COL[1] if k == "SFA" else (COL[0] if k in CALF_BEDS else "#555555")
        ax.scatter(x, y, s=260, color=c, zorder=2, edgecolor="white", linewidth=2)
        ax.text(x, y - 0.6, k, ha="center", fontsize=8)
    for k in ("IIA", "PFA", "ATA", "PTA", "PER"):
        x, y = pos[k]; ax.text(x + 0.35, y, "  RCR bed", fontsize=7, va="center", color="#555555")
    ax.text(5.0, -0.2, "orange = stenosis site (SFA)      blue = treated beds (dilation input δ(t))\n"
            "each segment = R–L–C;  each bed = R1–(C ‖ R2(δ));  R2 ∝ (1+δ)^-4", ha="center", fontsize=7.5)
    ax.set_xlim(-0.5, 10); ax.set_ylim(-0.6, 8)
    fig.savefig(f"{OUT}/fig1_network.png", dpi=200, bbox_inches="tight"); plt.close(fig)

    # Fig 2: waveforms
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.4))
    for i, (lab, (m, s)) in enumerate(wf.items()):
        I = m.idx; t = s["t"]
        if i == 0: ax[0].plot(t, s["Pin"] / MMHG, color="#555555", lw=1, label="iliac inlet")
        ax[0].plot(t, s["P"][I["PTA"]] / MMHG, color=COL[i], label=f"ankle: {lab}")
        ax[1].plot(t, sum(s["Q"][I[b]] for b in CALF_BEDS) / MLMIN, color=COL[i], label=lab)
    ax[0].set(xlabel="time [s]", ylabel="pressure [mmHg]", title="Pressure")
    ax[1].set(xlabel="time [s]", ylabel="flow [ml/min]", title="Total flow into the calf arteries")
    ax[0].legend(fontsize=6.5, frameon=False); ax[1].legend(fontsize=6.5, frameon=False)
    fig.tight_layout(); fig.savefig(f"{OUT}/fig2_waveforms.png", dpi=200); plt.close(fig)

    # Fig 3: dose response
    labels = {"Q_calf_mlmin": "Calf flow change [%]", "R_calf_PRU": "Calf vascular resistance change [%]",
              "WSS_POP_mean_Pa": "Popliteal mean WSS change [%]", "P_ankle_sys_mmHg": "Ankle systolic pressure change [%]"}
    fig, ax = plt.subplots(2, 4, figsize=(13, 6), sharex=True)
    for r_, c in enumerate(cases):
        for j, (k, lab) in enumerate(labels.items()):
            for i, mname in enumerate(sel(c)):
                ys = [row["change_pct"] for row in summary if row["case"] == c and row["mode"] == mname and row["metric"] == k]
                ax[r_, j].plot([100 * d for d in doses], ys, marker=MK[i], ms=4, color=COL[i], label=mname)
            ax[r_, j].set_title(f"{c}: {lab}", fontsize=8)
            if r_ == 1: ax[r_, j].set_xlabel("measured arteriolar dilation δ [%]")
    ax[0, 0].legend(fontsize=7, frameon=False)
    fig.suptitle("Tonic = dilation held all the time.  Pulsed modes = one sin² pulse of peak δ per beat "
                 f"(width {duty:.0%} of cycle, time-averaged dilation ≈ {duty/2:.2f}·δ)", fontsize=8.5)
    fig.tight_layout(); fig.savefig(f"{OUT}/fig3_dose_response.png", dpi=200); plt.close(fig)

    # Fig 4: phase sweep
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    m0 = LimbModel(); ph = np.linspace(0, 1, 200)
    ax2 = ax.inset_axes([0.0, -0.42, 1, 0.25], sharex=ax)
    ax2.plot(ph, [m0.p_in(p * m0.T) / MMHG for p in ph], color="#555555", lw=1)
    ax2.set_ylabel("inlet\nmmHg", fontsize=7); ax2.tick_params(labelsize=7)
    for i, c in enumerate(cases):
        rr = sorted([r for r in R1 if r["case"] == c], key=lambda r: r["phase"])
        rr = rr + [dict(rr[0], phase=1.0)]                     # periodic: phase 1 == phase 0
        ax.plot([r["phase"] for r in rr], [pct(r["Q_calf_mlmin"], base[c]["Q_calf_mlmin"]) for r in rr],
                marker=MK[i], ms=4, color=COL[i], label=c)
    ax.set(ylabel="calf flow change [%]", title=f"10 % dilation pulse (width {duty:.0%} of cycle): effect of its start time")
    ax.legend(frameon=False, fontsize=8); ax2.set_xlabel("pulse start, fraction of cardiac cycle (0 = pressure upstroke)")
    fig.savefig(f"{OUT}/fig4_timing.png", dpi=200, bbox_inches="tight"); plt.close(fig)

    # Fig 5: tau
    b = base["PAD"]["Q_calf_mlmin"]
    tb, tr, tt = [], [], []
    for t in taus:
        rr = [r for r in R3 if r["tau"] == t and r["mode"] == "sync"]
        g = [pct(r["Q_calf_mlmin"], b) for r in rr]
        tb.append(max(g)); tr.append(np.mean(g))
        tt.append(pct([r for r in R3 if r["tau"] == t and r["mode"] == "tonic"][0]["Q_calf_mlmin"], b))
    fig, ax = plt.subplots(figsize=(6, 3.5))
    xs = [max(t, 0.02) for t in taus]
    ax.plot(xs, tb, marker="o", color=COL[0], label="synchronised, best timing")
    ax.plot(xs, tr, marker="s", color=COL[1], label="unsynchronised (random timing)")
    ax.plot(xs, tt, marker="^", color=COL[2], label="tonic 10 % (reference)")
    ax.set_xscale("log"); ax.set(xlabel="vascular response time constant τ [s]  (0 plotted at 0.02)",
                                 ylabel="PAD calf flow change [%]",
                                 title="PAD limb: timing advantage of synchronisation is small and fades as the vessel response slows")
    ax.title.set_fontsize(8.5); ax.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(f"{OUT}/fig5_response_time.png", dpi=200); plt.close(fig)

    # Fig 6: severity
    fig, ax = plt.subplots(1, 3, figsize=(11, 3.3))
    nb = {r["stenosis"]: r for r in R4 if r["mode"] == "none"}; tn = {r["stenosis"]: r for r in R4 if r["mode"] == "tonic"}
    S = [100 * s for s in stens]
    ax[0].plot(S, [nb[s]["ABI_proxy"] for s in stens], marker="o", color=COL[0], label="no treatment")
    ax[0].plot(S, [tn[s]["ABI_proxy"] for s in stens], marker="s", color=COL[1], label="10 % tonic dilation")
    ax[0].set(ylabel="ankle / inlet systolic ratio (ABI-like)"); ax[0].legend(frameon=False, fontsize=8)
    ax[1].plot(S, [nb[s]["Q_calf_mlmin"] for s in stens], marker="o", color=COL[0])
    ax[1].plot(S, [tn[s]["Q_calf_mlmin"] for s in stens], marker="s", color=COL[1]); ax[1].set(ylabel="calf flow [ml/min]")
    ax[2].plot(S, [pct(tn[s]["Q_calf_mlmin"], nb[s]["Q_calf_mlmin"]) for s in stens], marker="o", color=COL[0])
    ax[2].set(ylabel="flow gain from 10 % dilation [%]")
    for x in ax: x.set_xlabel("SFA stenosis, diameter reduction [%]")
    fig.tight_layout(); fig.savefig(f"{OUT}/fig6_severity.png", dpi=200); plt.close(fig)

    # key-number table
    with open(f"{OUT}/key_results.txt", "w") as f:
        f.write(f"Baseline (no dilation):\n")
        for c in cases:
            r = base[c]
            f.write(f"  {c:8s} calf flow {r['Q_calf_mlmin']:.1f} ml/min, ankle sys {r['P_ankle_sys_mmHg']:.1f} mmHg, "
                    f"ABI-like {r['ABI_proxy']:.2f}, R_calf {r['R_calf_PRU']:.1f} PRU, SFA dP {r['dP_SFA_mean_mmHg']:.1f} mmHg\n")
        f.write(f"Best/worst pulse start phase: {best} / {worst}\n\n")
        for row in summary:
            if row["dilation_pct"] in (5.0, 10.0, 15.0):
                f.write(f"  {row['case']:8s} {row['mode']:32s} d={row['dilation_pct']:4.1f}%  {row['metric']:18s} {row['change_pct']:+7.2f} %\n")
        f.write("\nResponse-time study (PAD, 10 %): tau, best-sync, random, tonic\n")
        for t, a, bb, c in zip(taus, tb, tr, tt):
            f.write(f"  tau={t:5.2f}s  {a:+6.2f}  {bb:+6.2f}  {c:+6.2f}\n")
    print(open(f"{OUT}/key_results.txt").read())


if __name__ == "__main__":
    main()
