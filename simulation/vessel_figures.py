#!/usr/bin/env python3
"""
vessel_figures.py -- illustrative "before / after" vessel figures from the 0D model.

All figures are SIMULATED. The treatment is represented only by an ASSUMED
arteriolar dilation delta (default 10 %, tonic) imposed on the crural beds;
the model does not compute the magnetic field or the biological response.
For reference, the modelled iron-core applicator gives only ~5-8 mT at
calf-artery depth (manuscript Sec. on applicator budgets), below 10-50 mT.

Run:  python vessel_figures.py [--dilation 10] [--out results]
"""
import argparse, json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.colors import LogNorm, TwoSlopeNorm, LinearSegmentedColormap
from matplotlib.patches import Circle, Polygon
from limb_sim import LimbModel, DilationProtocol, MMHG, MLMIN, CALF_BEDS, SEGMENTS

COL = ["#257de0", "#f47230", "#00b894", "#f2a600"]
INK, INK2 = "#222222", "#6b6b6b"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": 0.25, "lines.linewidth": 2})
SEQ = LinearSegmentedColormap.from_list("seq", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
DIV = LinearSegmentedColormap.from_list("div", ["#c2410c", "#f47230", "#fbd2bd", "#e6e6e6",
                                                "#b6d5f8", "#338ced", "#0e3d7e"])
PAD_STEN = 0.75
PHASE_SYNC = 0.25


def note(d):
    return (f"SIMULATED (0D model). Treatment = assumed {d:g}% arteriolar dilation of the crural beds, "
            "not a computed field effect. Modelled applicator field at calf-artery depth ≈ 5–8 mT.")


def run(sten, dil):
    m = LimbModel(stenosis=sten)
    s = m.simulate(dil, n_beats=4)
    return m, s, m.metrics(s)


def seg_means(m, s):
    n = len(SEGMENTS)
    q = {m.names[i]: float(np.mean(s["Q"][i][:-1])) / MLMIN for i in range(n)}
    p = {m.names[i]: float(np.mean(s["P"][i][:-1])) / MMHG for i in range(n)}
    p["in"] = float(np.mean(s["Pin"][:-1])) / MMHG
    return q, p


# anatomical layout (x medial->lateral, y head->foot), arbitrary units
POS = {"in": (0.0, 10.0), "CIA": (0.6, 9.2), "IIA": (-0.6, 8.4), "EIA": (1.1, 7.9), "CFA": (1.2, 7.3),
       "PFA": (2.0, 5.6), "SFA": (1.0, 4.0), "POP": (1.1, 2.6), "ATA": (1.9, -0.6),
       "PTA": (0.6, -0.7), "PER": (1.25, -0.4)}
START = {nm: ("in" if par is None else par) for nm, par, *_ in SEGMENTS}


def draw_tree(ax, m, values, norm, cmap, title, sten=0.0, label_fmt=None, labels=()):
    ax.set_aspect("equal"); ax.axis("off")
    rmax = max(m.r0)
    for nm, *_ in SEGMENTS:
        a, b = POS[START[nm]], POS[nm]
        lw = 2.0 + 9.0 * m.r0[m.idx[nm]] / rmax
        ax.plot(*zip(a, b), color=cmap(norm(values[nm])), lw=lw, solid_capstyle="round", zorder=2)
    if sten > 0:                                    # mark the stenosis on the SFA
        a, b = np.array(POS["CFA"]), np.array(POS["SFA"])
        c = a + 0.55 * (b - a)
        ax.scatter(*c, s=70, marker="X", color=COL[1], edgecolor="white", linewidth=1, zorder=4)
        ax.text(c[0] - 0.3, c[1], f"{sten:.0%}\nstenosis", fontsize=6.5, color=INK2, va="center", ha="right")
    for nm in ("IIA", "PFA", "ATA", "PTA", "PER"):  # peripheral beds
        x, y = POS[nm]
        ax.scatter(x, y, s=40, color=cmap(norm(values[nm])), edgecolor="white", linewidth=1.2, zorder=3)
    for nm in labels:
        x, y = POS[nm]
        dx = 0.25 if nm not in ("PTA", "IIA") else -0.25
        ax.text(x + dx, y, label_fmt(values[nm]), fontsize=6.5, color=INK, ha="left" if dx > 0 else "right",
                va="center")
    ax.set_title(title, fontsize=8.5)
    ax.set_xlim(-1.6, 3.2); ax.set_ylim(-1.3, 10.4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dilation", type=float, default=10.0)
    ap.add_argument("--out", default="results")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    d = a.dilation / 100

    cases = {}
    for case, sten in (("Healthy", 0.0), ("PAD", PAD_STEN)):
        cases[case] = dict(
            sten=sten,
            before=run(sten, DilationProtocol()),
            tonic=run(sten, DilationProtocol("tonic", d)),
            sync=run(sten, DilationProtocol("sync", d, PHASE_SYNC, 0.3)))

    # ------------------------------------------------------------------ Fig A: trees, absolute flow
    fig, axs = plt.subplots(1, 4, figsize=(9.6, 5.2))
    qall = []
    for c in cases.values():
        for k in ("before", "tonic"):
            q, _ = seg_means(*c[k][:2]); qall += list(q.values())
    norm = LogNorm(vmin=min(qall) * 0.9, vmax=max(qall) * 1.05)
    i = 0
    for case, c in cases.items():
        for k, lab in (("before", "before"), ("tonic", f"after ({a.dilation:g}% tonic)")):
            m, s, met = c[k]
            q, p = seg_means(m, s)
            draw_tree(axs[i], m, q, norm, SEQ, f"{case}: {lab}", c["sten"],
                      lambda v: f"{v:.0f}", labels=("CFA", "PFA", "POP", "ATA", "PTA", "PER"))
            axs[i].text(0.5, -0.04, f"calf flow {met['Q_calf_mlmin']:.0f} mL/min\n"
                        f"ankle systolic {met['P_ankle_sys_mmHg']:.0f} mmHg",
                        transform=axs[i].transAxes, ha="center", va="top", fontsize=7.5)
            i += 1
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=SEQ), ax=axs, fraction=0.025, pad=0.01)
    cb.set_label("mean flow [mL/min]  (numbers on tree = segment flow)")
    fig.suptitle(note(a.dilation), fontsize=7.5, color=INK2, y=0.995)
    fig.savefig(f"{a.out}/figV1_tree_flow.png", dpi=250, bbox_inches="tight"); plt.close(fig)

    # ------------------------------------------------------------------ Fig B: trees, % change
    fig, axs = plt.subplots(1, 4, figsize=(9.6, 5.2))
    panels = []
    for case, c in cases.items():
        qb, pb = seg_means(*c["before"][:2]); qa, pa = seg_means(*c["tonic"][:2])
        panels.append((case, "flow", {k: 100 * (qa[k] - qb[k]) / qb[k] for k in qb}, c))
    for case, c in cases.items():
        qb, pb = seg_means(*c["before"][:2]); qa, pa = seg_means(*c["tonic"][:2])
        panels.append((case, "mean pressure", {k: 100 * (pa[k] - pb[k]) / pb[k] for k in pb}, c))
    lim = 45
    normd = TwoSlopeNorm(vmin=-lim, vcenter=0, vmax=lim)
    for ax, (case, what, v, c) in zip(axs, panels):
        draw_tree(ax, c["before"][0], v, normd, DIV, f"{case}:\nchange in {what}", c["sten"],
                  lambda x: f"{x:+.1f}%", labels=("CFA", "PFA", "POP", "PTA"))
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=normd, cmap=DIV), ax=axs, fraction=0.025, pad=0.01)
    cb.set_label(f"change after {a.dilation:g}% tonic dilation [%]")
    fig.suptitle(note(a.dilation), fontsize=7.5, color=INK2, y=0.995)
    fig.savefig(f"{a.out}/figV2_tree_change.png", dpi=250, bbox_inches="tight"); plt.close(fig)

    # ------------------------------------------------------------------ Fig C: lumen + velocity + WSS along SFA
    fig = plt.figure(figsize=(9.6, 5.6))
    gs = fig.add_gridspec(3, 2, height_ratios=[1.15, 1.15, 1], hspace=0.55, wspace=0.18)
    m0 = cases["PAD"]["before"][0]; isfa = m0.idx["SFA"]
    r0 = m0.r0[isfa] * 1e3; L = m0.l[isfa] * 100
    x = np.linspace(0, L, 600)                      # cm along SFA
    xc, Ls = L * 0.55, 3.0                          # stenosis centre, length (cm)
    def radius(sten):
        prof = np.where(np.abs(x - xc) < Ls / 2, 0.5 * (1 + np.cos(2 * np.pi * (x - xc) / Ls)), 0.0)
        return r0 * (1 - sten * prof)               # mm
    vmax_all = 0
    rows = []
    for case in ("Healthy", "PAD"):
        c = cases[case]; r = radius(c["sten"])
        for k in ("before", "tonic"):
            m, s, met = c[k]
            Q = met["Q_SFA_mlmin"] * MLMIN
            v = Q / (np.pi * (r * 1e-3) ** 2) * 100          # cm/s, mean velocity
            wss = 4 * m.mu * Q / (np.pi * (r * 1e-3) ** 3)   # Pa, Poiseuille
            rows.append((case, k, r, v, wss, met)); vmax_all = max(vmax_all, v.max())
    vnorm = LogNorm(vmin=1, vmax=vmax_all)
    for j, case in enumerate(("Healthy", "PAD")):
        for i_k, k in enumerate(("before", "tonic")):
            case_, k_, r, v, wss, met = [rw for rw in rows if rw[0] == case and rw[1] == k][0]
            ax = fig.add_subplot(gs[i_k, j])
            pts = np.array([x, np.zeros_like(x)]).T
            ax.imshow(v[None, :], extent=[0, L, -r0, r0], aspect="auto", cmap=SEQ, norm=vnorm, zorder=0)
            for sgn in (1, -1):
                ax.fill_between(x, sgn * r0, sgn * (r0 + 0.6), color="#e9d7cf", lw=0, zorder=1)  # wall
                ax.fill_between(x, sgn * r, sgn * (r0 + 0.01), color="#f2c14e", lw=0, zorder=1)  # plaque
                ax.plot(x, sgn * r, color="#8a5a44", lw=1, zorder=2)
            if case == "PAD" and i_k == 0:
                ax.text(xc + Ls / 2 + 0.4, r0 - 0.5, "plaque", fontsize=6.5, color=INK2)
            ax.set_xlim(0, L); ax.set_ylim(-r0 - 0.8, r0 + 0.8); ax.grid(False)
            ax.set_yticks([-r0, 0, r0]); ax.set_yticklabels([f"{-r0:.1f}", "0", f"{r0:.1f}"], fontsize=7)
            ax.set_ylabel("r [mm]", fontsize=7.5)
            lab = "before" if k == "before" else f"after {a.dilation:g}% tonic"
            ax.set_title(f"{case} SFA, {lab}:  Q = {met['Q_SFA_mlmin']:.0f} mL/min,  "
                         f"peak mean velocity {v.max():.0f} cm/s", fontsize=7.5)
            if i_k == 0: ax.set_xticklabels([])
        ax = fig.add_subplot(gs[2, j])
        for i_k, k in enumerate(("before", "tonic")):
            case_, k_, r, v, wss, met = [rw for rw in rows if rw[0] == case and rw[1] == k][0]
            ax.plot(x, wss, color=COL[i_k], ls="-" if k == "before" else "--",
                    label="before" if k == "before" else f"after {a.dilation:g}% tonic")
        ax.set_yscale("log"); ax.set_xlim(0, L); ax.set_ylim(0.15, 40)
        ax.set_xlabel("distance along SFA [cm]"); ax.set_ylabel("mean WSS [Pa]")
        ax.legend(frameon=False, fontsize=7)
    cax = fig.add_axes([0.92, 0.42, 0.012, 0.42])
    cb = fig.colorbar(plt.cm.ScalarMappable(norm=vnorm, cmap=SEQ), cax=cax)
    cb.set_label("cycle-mean velocity [cm/s]", fontsize=7.5)
    fig.suptitle(note(a.dilation) + "\nLumen drawn to scale radially (×1); WSS = 4μQ/(πr³), "
                 "a Poiseuille estimate of the cycle mean.", fontsize=7.5, color=INK2, y=1.0)
    fig.savefig(f"{a.out}/figV3_sfa_lumen_wss.png", dpi=250, bbox_inches="tight"); plt.close(fig)

    # ------------------------------------------------------------------ Fig D: arteriole cross-section
    fig, axs = plt.subplots(1, 3, figsize=(9.6, 3.3), gridspec_kw=dict(width_ratios=[1, 1, 1.5]))
    ra = 1.0; rb = 1.0 + d
    for ax, rr, ttl in ((axs[0], ra, "arteriole, before"), (axs[1], rb, f"arteriole, after (+{a.dilation:g}% diameter)")):
        ax.set_aspect("equal"); ax.axis("off")
        ax.add_patch(Circle((0, 0), rr + 0.35, color="#e9d7cf"))
        ax.add_patch(Circle((0, 0), rr, color="#b03a2e", alpha=0.85))
        ax.add_patch(Circle((0, 0), ra, fill=False, ls="--", lw=1, color=INK2))
        ax.set_xlim(-1.7, 1.7); ax.set_ylim(-1.7, 1.7); ax.set_title(ttl, fontsize=8.5)
    axs[0].text(0, -1.6, "dashed = original lumen", ha="center", fontsize=7, color=INK2)
    ax = axs[2]; ax.axis("off")
    rows_t = [["", "Healthy", "PAD (75% SFA)"]]
    for key, lab, f in (("R_calf_PRU", "Calf resistance", "{:+.1f}%"),
                        ("Q_calf_mlmin", "Calf flow", "{:+.1f}%"),
                        ("P_ankle_sys_mmHg", "Ankle systolic pressure", "{:+.1f}%")):
        row = [lab]
        for case in ("Healthy", "PAD"):
            b, t = cases[case]["before"][2][key], cases[case]["tonic"][2][key]
            row.append(f.format(100 * (t - b) / b))
        rows_t.append(row)
    row = ["Arteriolar WSS*"]
    for case in ("Healthy", "PAD"):
        g = cases[case]["tonic"][2]["Q_calf_mlmin"] / cases[case]["before"][2]["Q_calf_mlmin"]
        row.append(f"{100 * (g / (1 + d) ** 3 - 1):+.1f}%")
    rows_t.append(row)
    tb = ax.table(cellText=rows_t, loc="center", cellLoc="center", colWidths=[0.5, 0.22, 0.32])
    tb.auto_set_font_size(False); tb.set_fontsize(8); tb.scale(1, 1.6)
    for (r_, c_), cell in tb.get_celld().items():
        cell.set_edgecolor("#dddddd")
        if r_ == 0: cell.set_text_props(weight="bold")
    ax.set_title(f"Model response to {a.dilation:g}% tonic dilation", fontsize=8.5)
    ax.text(0.5, 0.02, "*scaled from bed flow: WSS ∝ Q/r³, same number of arterioles",
            transform=ax.transAxes, ha="center", fontsize=6.5, color=INK2)
    fig.suptitle(note(a.dilation), fontsize=7.5, color=INK2, y=1.02)
    fig.savefig(f"{a.out}/figV4_arteriole.png", dpi=250, bbox_inches="tight"); plt.close(fig)

    # ------------------------------------------------------------------ Fig E: waveforms before/after
    fig, axs = plt.subplots(2, 3, figsize=(9.6, 5.2), sharex=True)
    for rI, case in enumerate(("Healthy", "PAD")):
        c = cases[case]
        for i, (k, lab, ls) in enumerate((("before", "before", "-"), ("tonic", f"{a.dilation:g}% tonic", "-"),
                                          ("sync", f"{a.dilation:g}% synchronized pulse", "--"))):
            m, s, met = c[k]; I = m.idx; kk = 2 * s["pts"] + 1; t = s["t"][:kk]
            qc = sum(s["Q"][I[b]][:kk] for b in CALF_BEDS) / MLMIN
            axs[rI, 0].plot(t, qc, color=COL[i], ls=ls, label=lab)
            axs[rI, 1].plot(t, s["P"][I["PTA"]][:kk] / MMHG, color=COL[i], ls=ls, label=lab)
            axs[rI, 2].plot(t, m.wss(s["Q"][I["POP"]][:kk], m.r[I["POP"]]), color=COL[i], ls=ls, label=lab)
        axs[rI, 0].set_ylabel(f"{case}\ncalf flow [mL/min]")
        axs[rI, 1].set_ylabel("ankle pressure [mmHg]")
        axs[rI, 2].set_ylabel("popliteal WSS [Pa]")
    axs[0, 0].legend(frameon=False, fontsize=7)
    for ax in axs[1]: ax.set_xlabel("time [s]")
    fig.suptitle(note(a.dilation) + f"\nSynchronized pulse: start phase {PHASE_SYNC}, width 30% of cycle "
                 "(same peak dilation, delivered once per beat).",
                 fontsize=7.5, color=INK2)
    fig.tight_layout(); fig.savefig(f"{a.out}/figV5_waveforms_before_after.png", dpi=250); plt.close(fig)

    summ = {case: {k: cases[case][k][2] for k in ("before", "tonic", "sync")} for case in cases}
    json.dump(summ, open(f"{a.out}/vessel_figures_summary.json", "w"), indent=1)
    print("done:", [f for f in os.listdir(a.out) if f.startswith("figV")])


if __name__ == "__main__":
    main()
