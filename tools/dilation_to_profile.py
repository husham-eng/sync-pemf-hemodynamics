#!/usr/bin/env python3
"""
dilation_to_profile.py -- turn the camera tracker output into simulation inputs.

Reads diameter.csv written by diameter_tracker.py (t_s, frame, D_mm, led), where
`led` marks the frames in which the coil was ON. For every stimulation pulse it
takes the pre-pulse baseline diameter, computes the % diameter change, averages
all pulses aligned to pulse onset, and writes:

  profile.csv   phase,dilation_pct   -> python limb_sim.py --mode sync --profile-csv profile.csv
  and prints peak dilation [%] (-> --dilation) and response time constant tau [s] (-> --tau)

Cardiac phase of each sample = (delay_ms/1000 + time since pulse onset) / RR,
so give the SYNC delay and the RR interval used on the bench (from the ESP32 log).

Usage:
  python dilation_to_profile.py diameter.csv --delay-ms 80 --rr-ms 833
"""
import argparse
import csv
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--delay-ms", type=float, required=True, help="pulse delay after the R-wave [ms]")
    ap.add_argument("--rr-ms", type=float, required=True, help="RR interval (cardiac period) [ms]")
    ap.add_argument("--baseline-s", type=float, default=0.3, help="pre-pulse window for baseline [s]")
    ap.add_argument("--out", default="profile.csv")
    a = ap.parse_args()

    d = np.genfromtxt(a.csv, delimiter=",", names=True)
    t, D, led = d["t_s"], d["D_mm"], d["led"].astype(bool)
    T = a.rr_ms / 1000.0
    onsets = np.where(led[1:] & ~led[:-1])[0] + 1
    if len(onsets) == 0:
        raise SystemExit("no stimulation pulses (led column never switches on)")

    dt = np.median(np.diff(t))
    n = int(round(T / dt))                          # one cardiac period after each onset
    traces = []
    for i in onsets:
        pre = (t >= t[i] - a.baseline_s) & (t < t[i]) & ~led
        if pre.sum() < 2 or i + n > len(t):
            continue
        base = np.median(D[pre])
        traces.append(100.0 * (D[i:i + n] - base) / base)
    if not traces:
        raise SystemExit("not enough data around the pulses")
    prof = np.mean(traces, axis=0)
    tt = np.arange(n) * dt
    phase = ((a.delay_ms / 1000.0 + tt) / T) % 1.0

    order = np.argsort(phase)
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["phase", "dilation_pct"])
        for p, v in zip(phase[order], prof[order]):
            w.writerow([f"{p:.4f}", f"{v:.4f}"])

    k = int(np.argmax(prof)); peak = prof[k]
    tau = float("nan")
    if peak > 0:
        hit = np.where(prof[:k + 1] >= 0.632 * peak)[0]
        tau = tt[hit[0]] if len(hit) else float("nan")
    print(f"pulses averaged       : {len(traces)}")
    print(f"peak dilation         : {peak:.2f} %   -> --dilation {peak:.2f}")
    print(f"time to 63 % of peak  : {tau:.3f} s  -> --tau {tau:.3f} (first-order estimate)")
    print(f"profile written to    : {a.out}  -> --mode sync --profile-csv {a.out}")


if __name__ == "__main__":
    main()
