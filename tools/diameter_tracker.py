# diameter_tracker.py  --  python diameter_tracker.py --src 0 --port COM5 --mm-per-px 0.0125
import argparse, csv, socket, time, cv2, numpy as np, serial

ap = argparse.ArgumentParser()
ap.add_argument('--src', default='0')            # camera index or video file
ap.add_argument('--port', default=None)          # ESP32 serial port for closed loop
ap.add_argument('--udp', default=None)           # host:port of bench_gui.py (use instead of --port when the GUI owns the serial port)
ap.add_argument('--mm-per-px', type=float, required=True)  # from a ruler in the frame
ap.add_argument('--out', default='diameter.csv')
a = ap.parse_args()

cap = cv2.VideoCapture(int(a.src) if a.src.isdigit() else a.src)
ok, f0 = cap.read()
roi = cv2.selectROI('select vessel ROI (vessel horizontal)', f0); led = cv2.selectROI('select LED', f0)
cv2.destroyAllWindows()
ser = serial.Serial(a.port, 921600, timeout=0) if a.port else None
udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) if a.udp else None
udp_addr = (a.udp.rsplit(':', 1)[0], int(a.udp.rsplit(':', 1)[1])) if a.udp else None

def edge_subpx(g):                    # parabolic peak of |gradient|
    i = int(np.argmax(g)); i = min(max(i, 1), len(g) - 2)
    d = g[i-1] - 2*g[i] + g[i+1]
    return i + (0.5 * (g[i-1] - g[i+1]) / d if d != 0 else 0)

def diameter_px(gray):
    x, y, w, h = roi; sub = gray[y:y+h, x:x+w].astype(float)
    ds = []
    for c in range(0, w, 4):          # many columns across the vessel
        p = cv2.GaussianBlur(sub[:, c].reshape(-1, 1), (1, 7), 0).ravel()
        g = np.abs(np.gradient(p)); m = len(g) // 2
        ds.append((m + edge_subpx(g[m:])) - edge_subpx(g[:m]))
    return float(np.median(ds))

w = csv.writer(open(a.out, 'w', newline='')); w.writerow(['t_s', 'frame', 'D_mm', 'led'])
fps = cap.get(cv2.CAP_PROP_FPS) or 30; n = 0; led_prev = False
base, peak, thr = [], 0.0, None
while True:
    ok, fr = cap.read()
    if not ok: break
    g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY); n += 1
    D = diameter_px(g) * a.mm_per_px
    lx, ly, lw, lh = led; lb = g[ly:ly+lh, lx:lx+lw].mean()
    thr = lb if thr is None else thr; on = lb > thr + 40
    w.writerow([n / fps, n, f'{D:.4f}', int(on)])
    if not on: base.append(D); base = base[-15:]       # pre-pulse baseline
    else: peak = max(peak, D)
    if led_prev and not on and base:                    # pulse ended -> one beat response
        dD_um = (peak - np.median(base)) * 1000; peak = 0.0
        print(f'beat response dD = {dD_um:.1f} um')
        if ser: ser.write(f'M {dD_um:.2f}\n'.encode())
        if udp: udp.sendto(f'M {dD_um:.2f}'.encode(), udp_addr)
    led_prev = on