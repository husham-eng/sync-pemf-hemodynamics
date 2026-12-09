#!/usr/bin/env python3
"""
limb_sim.py  --  0D (lumped-parameter) model of the lower-limb arterial tree
=========================================================================

Electrical analogy (for engineers):
    pressure  P  [Pa]      <->  voltage
    flow      Q  [m^3/s]   <->  current
    viscous resistance R   <->  resistor     R = 8*mu*l/(pi*r^4)   (Poiseuille)
    blood inertia      L   <->  inductor     L = rho*l/(pi*r^2)
    wall compliance    C   <->  capacitor    C = A*l/(rho*c^2)     (c = pulse wave speed)
    peripheral bed         <->  3-element Windkessel  R1 - (C || R2) to venous pressure
    stenosis               <->  nonlinear resistor (Young & Tsai 1973)

The PEMF effect is NOT predicted here. The user supplies the vessel diameter
change that was MEASURED experimentally (e.g. 0-15 %), and its timing in the
cardiac cycle. The model then computes what that dilation does to flow,
pressure, resistance and wall shear stress in a healthy and a stenosed limb.

Only numpy, scipy and matplotlib are needed.
"""
import argparse
import csv
import numpy as np
from scipy.integrate import solve_ivp

MMHG = 133.322                  # Pa
MLMIN = 1e-6 / 60.0             # m^3/s

# ----------------------------------------------------------------------------
# Default physiological parameters (resting adult, supine). Change freely.
# ----------------------------------------------------------------------------
BLOOD = dict(rho=1060.0, mu=3.5e-3)        # kg/m^3, Pa.s
PWV = 8.0                                  # m/s, pulse wave velocity in leg arteries
P_VEN = 5.0 * MMHG                         # venous (outflow) pressure
TAU_BED = 0.30                             # s, RC time constant of each peripheral bed

# name, parent, radius [mm], length [cm], resting target flow [ml/min] if terminal bed
SEGMENTS = [
    ("CIA", None,  4.0,  6.0, None),   # common iliac
    ("IIA", "CIA", 2.5,  5.0, 200.0),  # internal iliac -> pelvis bed
    ("EIA", "CIA", 3.2, 14.0, None),   # external iliac
    ("CFA", "EIA", 3.0,  4.0, None),   # common femoral
    ("PFA", "CFA", 2.2, 12.0, 190.0),  # profunda (deep) femoral -> thigh bed
    ("SFA", "CFA", 2.6, 25.0, None),   # superficial femoral  (stenosis site)
    ("POP", "SFA", 2.2, 15.0, None),   # popliteal
    ("ATA", "POP", 1.3, 30.0, 25.0),   # anterior tibial  -> calf/foot bed
    ("PTA", "POP", 1.4, 30.0, 30.0),   # posterior tibial -> calf/foot bed
    ("PER", "POP", 1.2, 30.0, 20.0),   # peroneal         -> calf/foot bed
]
CALF_BEDS = ("ATA", "PTA", "PER")      # region under the PEMF coil (default)


def inlet_pressure_shape(phase):
    """Normalised (0..1) periodic iliac pressure waveform: systolic upstroke,
    dicrotic notch at ~0.36 of the cycle, exponential diastolic run-off."""
    ph = np.linspace(0, 1, 2000, endpoint=False)
    sys_ = np.where(ph < 0.36, np.sin(np.pi * ph / 0.40), 0.0)
    x = np.clip(ph - 0.36, 0, None)
    dia = np.where(ph >= 0.36, 0.42 * (np.exp(-x / 0.30) - np.exp(-0.64 / 0.30) * x / 0.64)
                   + 0.06 * np.exp(-((ph - 0.44) / 0.04) ** 2), 0.0)
    raw = sys_ + dia
    k = np.exp(-0.5 * (np.fft.fftfreq(ph.size, d=ph[1]) * 2 * np.pi * 0.012) ** 2)
    g = np.real(np.fft.ifft(np.fft.fft(raw) * k))          # circular smoothing
    return np.interp(np.asarray(phase) % 1.0, np.append(ph, 1.0), np.append(g, g[0]))


_PH = np.linspace(0, 1, 2001)
_G = inlet_pressure_shape(_PH)
_GMIN, _GMAX = _G.min(), _G.max()


class LimbModel:
    def __init__(self, hr=70.0, p_sys=130.0, p_dia=80.0, inlet_csv=None,
                 stenosis=0.0, sten_len_cm=3.0, sten_seg="SFA",
                 conduit_dilation=0.0, conduit_seg=None, r_col_pru=None):
        self.T = 60.0 / hr
        self.rho, self.mu = BLOOD["rho"], BLOOD["mu"]
        self.p_sys, self.p_dia = p_sys * MMHG, p_dia * MMHG
        self.inlet_tab = None
        if inlet_csv:                         # one beat: time[s], pressure[mmHg]
            d = np.loadtxt(inlet_csv, delimiter=",", skiprows=1)
            t, p = d[:, 0] - d[0, 0], d[:, 1] * MMHG
            self.T = t[-1]
            self.inlet_tab = (t, p)

        self.names = [s[0] for s in SEGMENTS]
        self.idx = {n: i for i, n in enumerate(self.names)}
        self.parent = [None if s[1] is None else self.idx[s[1]] for s in SEGMENTS]
        self.children = [[j for j, p in enumerate(self.parent) if p == i] for i in range(len(SEGMENTS))]
        self.r0 = np.array([s[2] for s in SEGMENTS]) * 1e-3
        self.l = np.array([s[3] for s in SEGMENTS]) * 1e-2
        self.r = self.r0.copy()
        if conduit_seg and conduit_dilation:          # static dilation of a conduit artery
            self.r[self.idx[conduit_seg]] *= (1 + conduit_dilation)
        A = np.pi * self.r ** 2
        self.A = A
        self.R = 8 * self.mu * self.l / (np.pi * self.r ** 4)
        self.L = self.rho * self.l / A
        self.C = A * self.l / (self.rho * PWV ** 2)

        # ---- stenosis (Young & Tsai): dP = (Kv mu/D0) U + Kt rho/2 (A0/As-1)^2 |U|U + Ku rho Ls dU/dt
        self.sten = stenosis
        self.sten_i = self.idx[sten_seg]
        self.Kq = np.zeros(len(SEGMENTS))              # quadratic coefficient on |Q|Q
        if stenosis > 0:
            i = self.sten_i
            r0 = self.r0[i]; A0 = np.pi * r0 ** 2; D0 = 2 * r0
            As = A0 * (1 - stenosis) ** 2; Ls = sten_len_cm * 1e-2
            Kv = 32 * (Ls / D0) * (A0 / As) ** 2
            self.R[i] += Kv * self.mu / (D0 * A0)
            self.Kq[i] = 1.52 * self.rho / 2 * (A0 / As - 1) ** 2 / A0 ** 2
            self.L[i] += 1.2 * self.rho * Ls / A0
            self.r_throat = r0 * (1 - stenosis)
        else:
            self.r_throat = None

        # ---- optional collateral pathway around the stenosis (CFA node -> POP node),
        #      purely resistive, r_col_pru in mmHg.s/ml (None = no collateral)
        self.r_col = None if r_col_pru is None else r_col_pru * MMHG / 1e-6

        # ---- terminal beds, calibrated on the HEALTHY limb so that resting flows match targets
        self.term = [i for i, s in enumerate(SEGMENTS) if s[4] is not None]
        self._calibrate()

    def _calibrate(self):
        n = len(SEGMENTS)
        q = np.zeros(n)
        for i in reversed(range(n)):
            q[i] = (SEGMENTS[i][4] or 0) * MLMIN + sum(q[j] for j in self.children[i])
        r_h = self.r0                       # healthy radii for calibration
        R_h = 8 * self.mu * self.l / (np.pi * r_h ** 4)
        pin_mean = self.mean_inlet()
        p = np.zeros(n)
        for i in range(n):
            pa = pin_mean if self.parent[i] is None else p[self.parent[i]]
            p[i] = pa - R_h[i] * q[i]
        self.RT, self.R1, self.R2, self.Ct = {}, {}, {}, {}
        for i in self.term:
            RT = (p[i] - P_VEN) / q[i]
            Zc = self.rho * PWV / (np.pi * r_h[i] ** 2)
            R1 = min(Zc, 0.2 * RT)
            self.RT[i], self.R1[i], self.R2[i] = RT, R1, RT - R1
            self.Ct[i] = TAU_BED / RT

    # ---------------------------------------------------------------- inlet
    def p_in(self, t):
        if self.inlet_tab is not None:
            tt, pp = self.inlet_tab
            return np.interp(t % self.T, tt, pp)
        g = (np.interp((t / self.T) % 1.0, _PH, _G) - _GMIN) / (_GMAX - _GMIN)
        return self.p_dia + (self.p_sys - self.p_dia) * g

    def mean_inlet(self):
        ts = np.linspace(0, self.T, 2000, endpoint=False)
        return float(np.mean([self.p_in(t) for t in ts]))

    # ------------------------------------------------------------ simulate
    def simulate(self, dil, n_warm=10, n_beats=21, pts_per_beat=300):
        """dil: DilationProtocol. Returns dict of time series (SI units)."""
        n = len(SEGMENTS); m = len(self.term)
        treated = np.array([i in dil.beds_idx(self) for i in self.term])
        use_filter = dil.tau > 0
        nstate = 2 * n + m + (1 if use_filter else 0)
        par, ch, term = self.parent, self.children, self.term
        R, L, C, Kq = self.R, self.L, self.C, self.Kq
        R1 = np.array([self.R1[i] for i in term]); R2 = np.array([self.R2[i] for i in term])
        Ct = np.array([self.Ct[i] for i in term])
        tpos = {i: k for k, i in enumerate(term)}

        icfa, ipop, rcol = self.idx["CFA"], self.idx["POP"], self.r_col

        def rhs(t, y):
            Q, P, Pt = y[:n], y[n:2 * n], y[2 * n:2 * n + m]
            d_now = y[-1] if use_filter else dil.command(t, self.T)
            dy = np.empty_like(y)
            pin = self.p_in(t)
            for i in range(n):
                pa = pin if par[i] is None else P[par[i]]
                dy[i] = (pa - P[i] - R[i] * Q[i] - Kq[i] * abs(Q[i]) * Q[i]) / L[i]
                qout = sum(Q[j] for j in ch[i])
                if i in tpos:
                    qout += (P[i] - Pt[tpos[i]]) / R1[tpos[i]]
                dy[n + i] = (Q[i] - qout) / C[i]
            if rcol is not None:                     # collateral flow CFA -> POP
                qc = (P[icfa] - P[ipop]) / rcol
                dy[n + icfa] -= qc / C[icfa]
                dy[n + ipop] += qc / C[ipop]
            # NOTE: only R2 is changed by dilation; bed compliance Ct stays at its calibrated value
            r2 = np.where(treated, R2 / (1 + d_now) ** 4, R2)
            q1 = (np.array([P[i] for i in term]) - Pt) / R1
            dy[2 * n:2 * n + m] = (q1 - (Pt - P_VEN) / r2) / Ct
            if use_filter:
                dy[-1] = (dil.command(t, self.T) - y[-1]) / dil.tau
            return dy

        y0 = np.zeros(nstate)
        pm = self.mean_inlet()
        y0[n:2 * n] = pm; y0[2 * n:2 * n + m] = pm * 0.9
        t_end = (n_warm + n_beats) * self.T
        t_eval = np.linspace(n_warm * self.T, t_end, n_beats * pts_per_beat + 1)
        sol = solve_ivp(rhs, (0, t_end), y0, method="LSODA", t_eval=t_eval,
                        max_step=self.T / 150, rtol=1e-6, atol=1e-10)
        if not sol.success:
            raise RuntimeError(sol.message)
        Y = sol.y
        dser = Y[-1] if use_filter else np.array([dil.command(t, self.T) for t in sol.t])
        out = dict(t=sol.t - sol.t[0], Q=Y[:n], P=Y[n:2 * n], Pt=Y[2 * n:2 * n + m],
                   Pin=np.array([self.p_in(t) for t in sol.t]), dil=dser,
                   n_beats=n_beats, pts=pts_per_beat, treated=treated)
        return out

    # ------------------------------------------------------------- metrics
    def wss(self, Q, r):
        """Poiseuille wall shear stress [Pa] = 4 mu Q / (pi r^3)."""
        return 4 * self.mu * Q / (np.pi * r ** 3)

    def metrics(self, s):
        I = self.idx; n_b, k = s["n_beats"], s["pts"]
        mean = lambda x: float(np.mean(x[:-1]))
        def beat_max(x):
            return float(np.mean(x[:-1].reshape(n_b, k).max(axis=1)))
        Q, P = s["Q"], s["P"]
        q_calf = sum(Q[I[b]] for b in CALF_BEDS)
        out = {}
        for nm in ("CIA", "CFA", "PFA", "SFA", "POP"):
            out[f"Q_{nm}_mlmin"] = mean(Q[I[nm]]) / MLMIN
        out["Q_calf_mlmin"] = mean(q_calf) / MLMIN
        out["Pin_mean_mmHg"] = mean(s["Pin"]) / MMHG
        out["P_pop_mean_mmHg"] = mean(P[I["POP"]]) / MMHG
        out["P_ankle_sys_mmHg"] = beat_max(P[I["PTA"]]) / MMHG
        out["ABI_proxy"] = beat_max(P[I["PTA"]]) / beat_max(s["Pin"])
        pa = P[I["CFA"]]; pb = P[I["SFA"]]
        out["dP_SFA_mean_mmHg"] = mean(pa - pb) / MMHG
        out["R_calf_PRU"] = (mean(P[I["POP"]]) - P_VEN) / MMHG / (mean(q_calf) / 1e-6)   # mmHg.s/ml
        out["R_limb_PRU"] = (mean(s["Pin"]) - P_VEN) / MMHG / (mean(Q[I["EIA"]]) / 1e-6)
        for nm in ("SFA", "POP", "PTA"):
            w = self.wss(Q[I[nm]], self.r[I[nm]])
            out[f"WSS_{nm}_mean_Pa"] = mean(w); out[f"WSS_{nm}_peak_Pa"] = beat_max(w)
        if self.r_throat is not None:
            w = self.wss(Q[I["SFA"]], self.r_throat)
            out["WSS_throat_mean_Pa"] = mean(w); out["WSS_throat_peak_Pa"] = beat_max(w)
        out["dil_mean_pct"] = 100 * mean(s["dil"])
        return out


class DilationProtocol:
    """
    Time course of the fractional diameter change delta(t) of the treated arterioles.
      mode 'none'  : delta = 0
      mode 'tonic' : delta = dmax all the time (sustained vasodilation)
      mode 'sync'  : one sin^2 pulse per heartbeat, starting at cardiac phase `phase`
                     (0 = start of the inlet upstroke ~ R-wave + transit delay), width duty*T
      mode 'async' : same pulse, but repeated at a fixed PEMF rate f_async [Hz],
                     not locked to the heart  -> phase drifts from beat to beat
      profile_csv  : optional measured dilation profile for 'sync': phase(0..1), dilation[%]
      tau          : first-order vascular response time constant [s] (0 = instantaneous)
    """
    def __init__(self, mode="none", dmax=0.0, phase=0.0, duty=0.3, f_async=1.0,
                 tau=0.0, beds=CALF_BEDS, profile_csv=None):
        self.mode, self.dmax, self.phase, self.duty = mode, dmax, phase, duty
        self.f_async, self.tau, self.beds = f_async, tau, beds
        self.prof = None
        if profile_csv:
            d = np.loadtxt(profile_csv, delimiter=",", skiprows=1)
            self.prof = (d[:, 0], d[:, 1] / 100.0)

    def beds_idx(self, model):
        return {model.idx[b] for b in self.beds}

    def _pulse(self, x):           # x = time since pulse start, in units of the window
        return np.sin(np.pi * x) ** 2 if 0.0 <= x < 1.0 else 0.0

    def command(self, t, T):
        if self.mode == "none" or self.dmax == 0:
            return 0.0
        if self.mode == "tonic":
            return self.dmax
        if self.mode == "sync":
            ph = (t / T - self.phase) % 1.0
            if self.prof is not None:
                return float(np.interp((t / T) % 1.0, *self.prof))
            return self.dmax * self._pulse(ph / self.duty)
        if self.mode == "async":
            Tp = 1.0 / self.f_async
            x = ((t - self.phase * T) % Tp) / (self.duty * T)
            return self.dmax * self._pulse(x)
        raise ValueError(self.mode)


def run_case(case="pad", stenosis=0.75, **dkw):
    m = LimbModel(stenosis=stenosis if case == "pad" else 0.0)
    s = m.simulate(DilationProtocol(**dkw))
    return m, s, m.metrics(s)


def main():
    ap = argparse.ArgumentParser(description="Lower-limb 0D blood-flow model with measured vasodilation input")
    ap.add_argument("--case", choices=["healthy", "pad"], default="pad")
    ap.add_argument("--stenosis", type=float, default=75, help="SFA diameter reduction [%%] for --case pad")
    ap.add_argument("--sten-len", type=float, default=3.0, help="stenosis length [cm]")
    ap.add_argument("--dilation", type=float, default=10, help="measured arteriolar diameter increase [%%]")
    ap.add_argument("--mode", choices=["none", "tonic", "sync", "async"], default="sync")
    ap.add_argument("--phase", type=float, default=0.0, help="start of dilation pulse, fraction of cardiac cycle")
    ap.add_argument("--duty", type=float, default=0.3, help="pulse width, fraction of cardiac cycle")
    ap.add_argument("--f-async", type=float, default=1.0, help="PEMF repetition rate for async mode [Hz]")
    ap.add_argument("--tau", type=float, default=0.0, help="vascular response time constant [s]")
    ap.add_argument("--hr", type=float, default=70)
    ap.add_argument("--inlet-csv", help="one-beat inlet pressure: time_s,pressure_mmHg")
    ap.add_argument("--profile-csv", help="measured dilation over one beat: phase,dilation_pct")
    ap.add_argument("--plot", default="single_run.png", help="output figure ('' to skip)")
    a = ap.parse_args()

    kw = dict(hr=a.hr, inlet_csv=a.inlet_csv, sten_len_cm=a.sten_len)
    base_model = LimbModel(stenosis=a.stenosis / 100 if a.case == "pad" else 0, **kw)
    base = base_model.simulate(DilationProtocol("none"))
    trt = base_model.simulate(DilationProtocol(a.mode, a.dilation / 100, a.phase, a.duty,
                                               a.f_async, a.tau, profile_csv=a.profile_csv))
    mb, mt = base_model.metrics(base), base_model.metrics(trt)
    print(f"{'metric':26s} {'baseline':>11s} {'with dilation':>14s} {'change %':>9s}")
    for k in mb:
        ch = 100 * (mt[k] - mb[k]) / mb[k] if mb[k] else float("nan")
        print(f"{k:26s} {mb[k]:11.3f} {mt[k]:14.3f} {ch:9.1f}")
    with open("single_run_metrics.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["metric", "baseline", "with_dilation"])
        for k in mb: w.writerow([k, mb[k], mt[k]])
    if a.plot:
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        I = base_model.idx; k3 = 3 * base["pts"]
        fig, ax = plt.subplots(4, 1, figsize=(8, 10), sharex=True)
        for s, lab, ls in ((base, "baseline", "--"), (trt, f"{a.mode} {a.dilation:g}%", "-")):
            t = s["t"][:k3]
            ax[0].plot(t, s["Pin"][:k3] / MMHG, "k", lw=0.8, label="iliac inlet") if s is base else None
            ax[0].plot(t, s["P"][I["PTA"], :k3] / MMHG, ls, label=f"ankle ({lab})")
            ax[1].plot(t, s["Q"][I["SFA"], :k3] / MLMIN, ls, label=lab)
            qc = sum(s["Q"][I[b], :k3] for b in CALF_BEDS)
            ax[2].plot(t, qc / MLMIN, ls, label=lab)
            ax[3].plot(t, 100 * s["dil"][:k3], ls, label=lab)
        ax[0].set_ylabel("pressure [mmHg]"); ax[0].legend(fontsize=8)
        ax[1].set_ylabel("SFA flow [ml/min]"); ax[2].set_ylabel("calf arteries flow [ml/min]")
        ax[3].set_ylabel("arteriolar dilation [%]"); ax[3].set_xlabel("time [s]")
        for x in ax: x.grid(alpha=.3)
        ax[1].legend(fontsize=8)
        fig.tight_layout(); fig.savefig(a.plot, dpi=150)
        print("figure ->", a.plot)


if __name__ == "__main__":
    main()
