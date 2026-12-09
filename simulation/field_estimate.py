#!/usr/bin/env python3
"""
field_estimate.py -- magnetostatic estimates for the two planned applicators.

Axisymmetric superposition of circular current loops (exact elliptic-integral
field of a loop). The soft-iron core is replaced by an equivalent surface
current K = M on its cylindrical surface, with M = H_coil / N_d (high-permeability
rod limited by its demagnetising factor N_d), capped at saturation. This is an
order-of-magnitude model, NOT a finite-element solution: it ignores the B-H curve,
eddy currents and flux leakage details. It must be checked with FEMM and a gaussmeter.

Outputs: results/field_summary.json, results/fig10_field_depth.png
"""
import json
import os

import numpy as np
from scipy.special import ellipe, ellipk

MU0 = 4e-7 * np.pi
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")


def loop_field(a, z0, I, r, z):
    """B_r, B_z [T] of a loop radius a at axial position z0 carrying I, at points (r, z)."""
    r = np.asarray(r, float); z = np.asarray(z, float) - z0
    r = np.where(r < 1e-9, 1e-9, r)
    q = (a + r) ** 2 + z ** 2
    m = 4 * a * r / q
    K, E = ellipk(m), ellipe(m)
    d = (a - r) ** 2 + z ** 2
    c = MU0 * I / (2 * np.pi * np.sqrt(q))
    Bz = c * (K + (a * a - r * r - z * z) / d * E)
    Br = c * z / r * (-K + (a * a + r * r + z * z) / d * E)
    return Br, Bz


def solenoid(r_in, r_out, z1, z2, NI, r, z, nl=6, nz=40):
    Br = np.zeros_like(np.asarray(r, float)); Bz = np.zeros_like(Br)
    for a in np.linspace(r_in, r_out, nl):
        for zz in np.linspace(z1, z2, nz):
            br, bz = loop_field(a, zz, NI / (nl * nz), r, z)
            Br += br; Bz += bz
    return Br, Bz


def iron_coil(I, r, z, z_face=0.0, sign=1, N=500, Lc=0.045, a_core=0.008, r_out=0.017, Nd=0.10, Bsat=1.6):
    """Coil with core occupying z in [z_face - Lc, z_face] (sign=+1, pole faces +z) or mirrored (sign=-1)."""
    H0 = N * I / Lc
    M = min(H0 / Nd, Bsat / MU0)
    if sign > 0:
        z1, z2 = z_face - Lc, z_face
    else:
        z1, z2 = z_face, z_face + Lc
    Br1, Bz1 = solenoid(a_core + 0.0005, r_out, z1, z2, N * I, r, z)
    Br2, Bz2 = solenoid(a_core, a_core, z1, z2, M * Lc, r, z, nl=1, nz=120)
    return Br1 + Br2, Bz1 + Bz2, M


def induced_E(Bz_plane, rgrid, t_rise):
    """E_phi(r) = (1/(2 pi r)) dPhi/dt for a linear ramp of the whole field pattern in t_rise."""
    dr = rgrid[1] - rgrid[0]
    phi = np.cumsum(Bz_plane * 2 * np.pi * rgrid) * dr
    return phi / (2 * np.pi * np.maximum(rgrid, 1e-9)) / t_rise


def main():
    os.makedirs(OUT, exist_ok=True)
    res = {}
    # ---------- single iron-core coil, field vs depth from the pole face
    depth = np.linspace(0.0005, 0.10, 200)
    out = {}
    for Nd in (0.07, 0.10, 0.15):
        _, Bz, M = iron_coil(3.0, np.zeros_like(depth), depth, Nd=Nd)
        out[Nd] = Bz
        res[f"single_Nd{Nd}"] = dict(M_T=MU0 * M, B_face_mT=1e3 * Bz[0], **{f"B_{int(d*1000)}mm_mT": float(1e3 * np.interp(d, depth, Bz)) for d in (0.01, 0.02, 0.03, 0.05)})
    # ---------- opposed pair across a calf (gap 100 mm), series aiding, field at midline
    gap = 0.10
    zz = np.linspace(-gap / 2 + 0.0005, gap / 2 - 0.0005, 201)
    _, B1, _ = iron_coil(3.0, np.zeros_like(zz), zz, z_face=-gap / 2, sign=+1)
    _, B2, _ = iron_coil(3.0, np.zeros_like(zz), zz, z_face=+gap / 2, sign=-1)
    Bpair = B1 + B2
    res["pair_gap100mm"] = dict(B_face_mT=float(1e3 * Bpair[0]), B_mid_mT=float(1e3 * Bpair[100]),
                                B_30mm_from_face_mT=float(1e3 * np.interp(-gap / 2 + 0.03, zz, Bpair)))
    # current needed for 10 mT at the midline (linear scaling below saturation; check saturation)
    I10 = 3.0 * 0.010 / Bpair[100]
    res["pair_gap100mm"]["I_for_10mT_mid_A"] = float(I10)
    # ---------- induced E in tissue for the pair: plane 5 mm in front of a pole face
    rg = np.linspace(0, 0.06, 241)
    Epk = {}
    for zp in (0.005, 0.03, 0.05):
        zpl = -gap / 2 + zp
        _, b1, _ = iron_coil(3.0, rg, np.full_like(rg, zpl), z_face=-gap / 2, sign=+1)
        _, b2, _ = iron_coil(3.0, rg, np.full_like(rg, zpl), z_face=+gap / 2, sign=-1)
        Ez = induced_E(b1 + b2, rg, 0.010)
        Epk[zp] = Ez
        res[f"pair_E_plane_{int(zp*1000)}mm"] = dict(E_max_V_per_m=float(Ez.max()), r_at_max_mm=float(1e3 * rg[np.argmax(Ez)]))
    # ---------- organ-bath solenoid: multilayer, 1.0 mm wire
    Nt, Ls, rin, d_w = 600, 0.060, 0.020, 0.00105
    per_layer = int(Ls / d_w); layers = int(np.ceil(Nt / per_layer)); rout = rin + layers * d_w
    rmean = (rin + rout) / 2; wire_len = Nt * 2 * np.pi * rmean
    Rcu = 1.72e-8 * wire_len / (np.pi * (0.0005) ** 2)
    _, Bc = solenoid(rin, rout, -Ls / 2, Ls / 2, Nt * 1.0, np.array([0.0]), np.array([0.0]), nl=layers, nz=per_layer)
    I50 = 0.050 / Bc[0]
    zs = np.linspace(-0.015, 0.015, 31)
    _, Bax = solenoid(rin, rout, -Ls / 2, Ls / 2, Nt * I50, np.zeros_like(zs), zs, nl=layers, nz=per_layer)
    res["bath_solenoid"] = dict(turns=Nt, wire_mm=1.0, layers=layers, r_out_mm=1e3 * rout, wire_length_m=wire_len, R_ohm=Rcu,
                                B_per_A_mT=1e3 * Bc[0], I_for_50mT_A=I50, P_pulse_W=I50 ** 2 * Rcu,
                                P_mean_25pct_W=0.25 * I50 ** 2 * Rcu, E_per_pulse_J_250ms=I50 ** 2 * Rcu * 0.25,
                                uniformity_pm15mm_pct=float(100 * (1 - Bax.min() / Bax.max())),
                                bath_25ml_heating_rate_if_all_heat_K_per_s=0.25 * I50 ** 2 * Rcu / (0.025 * 4186))
    json.dump(res, open(os.path.join(OUT, "field_summary.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))

    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    for Nd, ls in ((0.07, "--"), (0.10, "-"), (0.15, ":")):
        ax[0].semilogy(depth * 1e3, out[Nd] * 1e3, ls, color="#1f77b4", label=f"N_d = {Nd}")
    ax[0].axhspan(10, 50, color="#2a9d8f", alpha=.12)
    ax[0].set_xlabel("depth from pole face [mm]"); ax[0].set_ylabel("B on axis [mT]"); ax[0].legend(fontsize=8)
    ax[0].set_title("(a) single iron-core coil, 3 A", loc="left", fontsize=9)
    ax[1].plot((zz + gap / 2) * 1e3, Bpair * 1e3, color="#e76f51")
    ax[1].axhspan(10, 50, color="#2a9d8f", alpha=.12)
    ax[1].set_xlabel("distance from left pole face [mm]"); ax[1].set_ylabel("B on axis [mT]")
    ax[1].set_title("(b) opposed pair, 100 mm gap, 3 A", loc="left", fontsize=9); ax[1].set_yscale("log")
    for zp, c in ((0.005, "#1f77b4"), (0.03, "#e76f51"), (0.05, "#2a9d8f")):
        ax[2].plot(rg * 1e3, Epk[zp], color=c, label=f"{int(zp*1000)} mm from face")
    ax[2].axhline(0.4, color="k", ls="--", lw=.8); ax[2].text(1, 0.41, "ICNIRP public 0.4 V/m", fontsize=7)
    ax[2].set_xlabel("radius from coil axis [mm]"); ax[2].set_ylabel("peak induced E [V/m] (10 ms ramp)")
    ax[2].set_title("(c) pair: induced E in tissue planes", loc="left", fontsize=9); ax[2].legend(fontsize=8)
    for x_ in ax: x_.grid(alpha=.3, which="both")
    fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig10_field_depth.png"), dpi=300)


if __name__ == "__main__":
    main()
