"""EMPULSE bench GUI: control the ESP32 controller, plot live signals, log CSV and run blinded protocols.

    python bench_gui.py                      # pick the serial port in the window
    python bench_gui.py --port SIM           # built-in simulated controller (no hardware), for practice
    python bench_gui.py --protocol protocol_example.json

The GUI owns the serial port. To close the delay-adaptation loop, run the camera tracker with
    python diameter_tracker.py --src 0 --mm-per-px 0.0125 --udp 127.0.0.1:5005
and the GUI forwards each per-beat metric ("M <dD_um>") to the controller.

Research prototype for in-vitro / ex-vivo work only. Not for use on people.
"""
import argparse, csv, json, math, os, queue, random, socket, threading, time
from collections import deque
from datetime import datetime

COLUMNS = ['t_ms', 'beat', 'mode', 'delay', 'stim', 'Bset', 'Bmeas', 'duty', 'coil_A', 'relay',
           'P1_mmHg', 'P2_mmHg', 'Tcoil', 'Tfluid', 'load_g', 'ppg_ir', 'ecg_lead_off', 'fault']


# ----------------------------------------------------------------------------- protocol
def build_schedule(protocol, seed=None):
    """Return (segments, key). Each segment: dict(code, condition, commands, duration_s, kind).

    Conditions are shuffled inside every block (balanced randomisation) and shown only by a
    neutral code, so the operator scoring the video stays blind. Washout segments run MODE OFF.
    """
    rng = random.Random(seed)
    names = list(protocol['conditions'])
    codes = protocol.get('codes') or [chr(ord('A') + i) for i in range(len(names))]
    shuffled_codes = codes[:len(names)]
    rng.shuffle(shuffled_codes)
    key = dict(zip(shuffled_codes, names))
    code_of = {v: k for k, v in key.items()}
    segs = []
    for cmd in protocol.get('setup', []):
        segs.append(dict(code='SETUP', condition='setup', commands=[cmd], duration_s=0, kind='setup'))
    if protocol.get('baseline_s'):
        segs.append(dict(code='BASE', condition='baseline', commands=['MODE OFF'],
                         duration_s=protocol['baseline_s'], kind='baseline'))
    for b in range(protocol.get('blocks', 1)):
        order = names[:]
        rng.shuffle(order)
        for name in order:
            segs.append(dict(code=code_of[name], condition=name, block=b + 1,
                             commands=protocol['conditions'][name],
                             duration_s=protocol['duration_s'], kind='stim'))
            if protocol.get('washout_s'):
                segs.append(dict(code='WASH', condition='washout', block=b + 1, commands=['MODE OFF'],
                                 duration_s=protocol['washout_s'], kind='washout'))
    return segs, key


# ----------------------------------------------------------------------------- links
class SerialLink:
    def __init__(self, port):
        import serial
        self.s = serial.Serial(port, 921600, timeout=0.05)

    def write(self, line):
        self.s.write((line.strip() + '\n').encode())

    def readline(self):
        return self.s.readline().decode(errors='replace').strip()

    def close(self):
        self.s.close()


class SimLink:
    """Very small stand-in for the controller: synthetic beats, first-order field, pressure pulses."""
    def __init__(self):
        self.p = dict(MODE='OFF', B=30.0, DELAY=80.0, WIDTH=250.0, HR=72.0, ASYNC=1.3)
        self.out = deque(['# EMPULSE fw SIM', ','.join(COLUMNS)])
        self.t0 = time.time(); self.last = 0; self.beat = 0; self.lastR = 0; self.B = 0.0; self.lastA = 0

    def write(self, line):
        parts = line.strip().split(None, 1)
        if not parts:
            return
        k = parts[0].upper(); v = parts[1].upper() if len(parts) > 1 else ''
        if k == 'MODE':
            self.p['MODE'] = v
        elif k in self.p:
            try: self.p[k] = float(v)
            except ValueError: pass
        self.out.append(f'# OK {line.strip()}')

    def readline(self):
        if self.out:
            return self.out.popleft()
        now = int((time.time() - self.t0) * 1000)
        if now - self.last < 5:
            time.sleep(0.002); return ''
        self.last = now
        rr = 60000 / self.p['HR']
        if now - self.lastR >= rr:
            self.lastR = now; self.beat += 1
        s = now - self.lastR; m = self.p['MODE']; w = min(self.p['WIDTH'], 0.6 * rr)
        if m in ('SYNC', 'SHAM'):
            on = self.p['DELAY'] <= s < self.p['DELAY'] + w
        elif m == 'ASYNC':
            per = 1000 / self.p['ASYNC']
            if now - self.lastA >= per: self.lastA = now
            on = now - self.lastA < w
        else:
            on = m == 'CONT'
        tgt = self.p['B'] if on else 0.0
        self.B += (tgt * (0.02 if m == 'SHAM' else 1.0) - self.B) * 0.3
        ph = s / rr
        P1 = 80 + 40 * math.exp(-((ph - 0.15) / 0.08) ** 2) + random.gauss(0, 0.5)
        P2 = 0.85 * P1
        mode_i = ['OFF', 'SHAM', 'CONT', 'ASYNC', 'SYNC'].index(m) if m in ('OFF', 'SHAM', 'CONT', 'ASYNC', 'SYNC') else 0
        row = [now, self.beat, mode_i, int(self.p['DELAY']), int(on), tgt, round(self.B, 1), int(12 * tgt),
               round(self.B * 0.1, 2), int(m == 'SHAM'), round(P1, 1), round(P2, 1), 30.0, 37.0,
               round(random.gauss(0, 0.2), 1), 0, 0, 0]
        return ','.join(str(x) for x in row)

    def close(self):
        pass


# ----------------------------------------------------------------------------- GUI
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', default=None, help='serial port, or SIM for the simulator')
    ap.add_argument('--protocol', default=None, help='protocol JSON (see protocol_example.json)')
    ap.add_argument('--udp', type=int, default=5005, help='UDP port for per-beat metrics from diameter_tracker.py')
    ap.add_argument('--outdir', default='runs')
    ap.add_argument('--send', action='append', default=[], help='command to send after connecting (repeatable)')
    a = ap.parse_args()

    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    import matplotlib
    matplotlib.use('TkAgg')
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

    root = tk.Tk(); root.title('EMPULSE bench'); root.geometry('1280x820')
    rxq = queue.Queue()
    st = dict(link=None, run=False, rec=None, recfile=None, seg=None, seg_i=-1, seg_end=0, sched=[], key={},
              session=None, meta={})
    buf = {c: deque(maxlen=2000) for c in COLUMNS}   # 10 s at 200 Hz

    # ---- link + reader thread
    def reader():
        while st['run']:
            try:
                line = st['link'].readline()
            except Exception as e:  # noqa: BLE001 - show any port error in the console
                rxq.put(f'# LINK ERROR {e}'); st['run'] = False; break
            if line:
                rxq.put(line)

    def connect():
        if st['link']:
            st['run'] = False; time.sleep(0.1); st['link'].close(); st['link'] = None
            btn_conn.config(text='Connect'); return
        port = port_var.get().strip()
        try:
            st['link'] = SimLink() if port.upper() == 'SIM' else SerialLink(port)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror('Serial', str(e)); return
        st['run'] = True; threading.Thread(target=reader, daemon=True).start()
        btn_conn.config(text='Disconnect'); send('INFO')
        for c in a.send:
            send(c)

    def send(cmd):
        if not st['link']:
            log_msg('not connected: ' + cmd); return
        st['link'].write(cmd); log_msg('> ' + cmd)
        if st['rec']:
            st['rec'].writerow(['#cmd', time.time(), cmd])

    # ---- UDP metric forwarder
    def udp_loop():
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            u.bind(('127.0.0.1', a.udp))
        except OSError as e:
            rxq.put(f'# UDP {a.udp} unavailable: {e}'); return
        while True:
            msg = u.recv(256).decode(errors='replace').strip()
            if msg.startswith('M ') and st['link']:
                st['link'].write(msg)
                rxq.put(f'# metric {msg[2:]}')
    threading.Thread(target=udp_loop, daemon=True).start()

    # ---- layout
    top = ttk.Frame(root, padding=4); top.pack(fill='x')
    ports = ['SIM']
    try:
        from serial.tools import list_ports
        ports = [p.device for p in list_ports.comports()] + ['SIM']
    except Exception:  # noqa: BLE001 - pyserial missing: simulator only
        pass
    port_var = tk.StringVar(value=a.port or ports[0])
    ttk.Label(top, text='Port').pack(side='left')
    ttk.Combobox(top, textvariable=port_var, values=ports, width=14).pack(side='left')
    btn_conn = ttk.Button(top, text='Connect', command=connect); btn_conn.pack(side='left', padx=4)
    stop = tk.Button(top, text='STOP (coil off)', bg='#c62828', fg='white', command=lambda: (abort_protocol(), send('MODE OFF')))
    stop.pack(side='left', padx=12)
    for c in ('RESET', 'ZERO', 'TARE', 'INFO'):
        ttk.Button(top, text=c, command=lambda c=c: send(c)).pack(side='left')
    status = ttk.Label(top, text='', foreground='#1b5e20'); status.pack(side='right')

    body = ttk.Frame(root); body.pack(fill='both', expand=True)
    side = ttk.Frame(body, padding=6); side.pack(side='left', fill='y')

    def row(parent, label, cmd, default):
        f = ttk.Frame(parent); f.pack(fill='x', pady=1)
        ttk.Label(f, text=label, width=12).pack(side='left')
        v = tk.StringVar(value=default); ttk.Entry(f, textvariable=v, width=8).pack(side='left')
        ttk.Button(f, text='Set', width=4, command=lambda: send(f'{cmd} {v.get()}')).pack(side='left')

    lf = ttk.LabelFrame(side, text='Stimulation', padding=4); lf.pack(fill='x')
    mf = ttk.Frame(lf); mf.pack(fill='x')
    for m in ('OFF', 'SHAM', 'CONT', 'ASYNC', 'SYNC'):
        ttk.Button(mf, text=m, width=6, command=lambda m=m: send(f'MODE {m}')).pack(side='left')
    tf = ttk.Frame(lf); tf.pack(fill='x', pady=2)
    ttk.Label(tf, text='Trigger').pack(side='left')
    for t in ('INT', 'ECG', 'PRES', 'PPG'):
        ttk.Button(tf, text=t, width=5, command=lambda t=t: send(f'TRIG {t}')).pack(side='left')
    for lab, cmd, d in (('Field mT', 'B', '30'), ('Delay ms', 'DELAY', '80'), ('Width ms', 'WIDTH', '250'),
                        ('Heart bpm', 'HR', '72'), ('HRV ms', 'HRV', '0'), ('Async Hz', 'ASYNC', '1.3'),
                        ('Pump duty', 'PUMP', '0.8'), ('Load cal g', 'CAL', '100')):
        row(lf, lab, cmd, d)
    sf = ttk.Frame(lf); sf.pack(fill='x')
    ttk.Button(sf, text='Square', command=lambda: send('SHAPE SQUARE')).pack(side='left')
    ttk.Button(sf, text='Half-sine', command=lambda: send('SHAPE HALFSINE')).pack(side='left')
    adapt = tk.IntVar(value=0)
    ttk.Checkbutton(sf, text='Adapt delay', variable=adapt, command=lambda: send(f'ADAPT {adapt.get()}')).pack(side='left')

    rf = ttk.LabelFrame(side, text='Recording', padding=4); rf.pack(fill='x', pady=6)
    sample_var = tk.StringVar(value='sample-01'); note_var = tk.StringVar(value='')
    ttk.Label(rf, text='Sample ID').pack(anchor='w'); ttk.Entry(rf, textvariable=sample_var).pack(fill='x')
    ttk.Label(rf, text='Notes').pack(anchor='w'); ttk.Entry(rf, textvariable=note_var).pack(fill='x')
    btn_rec = ttk.Button(rf, text='Start recording'); btn_rec.pack(fill='x', pady=2)

    pf = ttk.LabelFrame(side, text='Blinded protocol', padding=4); pf.pack(fill='x')
    proto_var = tk.StringVar(value=a.protocol or '')
    ttk.Entry(pf, textvariable=proto_var).pack(fill='x')
    ttk.Button(pf, text='Browse...', command=lambda: proto_var.set(filedialog.askopenfilename(
        filetypes=[('JSON', '*.json')]) or proto_var.get())).pack(fill='x')
    btn_proto = ttk.Button(pf, text='Run protocol'); btn_proto.pack(fill='x', pady=2)
    seg_lbl = ttk.Label(pf, text='idle', font=('TkDefaultFont', 14, 'bold')); seg_lbl.pack(fill='x')

    cf = ttk.Frame(side); cf.pack(fill='x', pady=6)
    raw = tk.StringVar(); e = ttk.Entry(cf, textvariable=raw); e.pack(side='left', fill='x', expand=True)
    e.bind('<Return>', lambda _: (send(raw.get()), raw.set('')))
    ttk.Label(side, text='Console').pack(anchor='w')
    console = tk.Text(side, width=44, height=12, font=('Courier', 9)); console.pack(fill='both', expand=True)

    def log_msg(s):
        console.insert('end', s + '\n'); console.see('end')
        if int(console.index('end').split('.')[0]) > 400:
            console.delete('1.0', '100.0')

    fig = Figure(figsize=(8, 7), dpi=90)
    axes = [fig.add_subplot(4, 1, i + 1) for i in range(4)]
    plots = {
        'Bset': axes[0].plot([], [], '--', color='#888', label='B target')[0],
        'Bmeas': axes[0].plot([], [], color='#1565c0', label='B measured')[0],
        'coil_A': axes[1].plot([], [], color='#e65100', label='coil current A')[0],
        'stim': axes[1].plot([], [], color='#c62828', label='stim window')[0],
        'P1_mmHg': axes[2].plot([], [], color='#2e7d32', label='P1 mmHg')[0],
        'P2_mmHg': axes[2].plot([], [], color='#6a1b9a', label='P2 mmHg')[0],
        'load_g': axes[3].plot([], [], color='#00838f', label='load g')[0],
    }
    for ax, yl in zip(axes, ('mT', 'A / on', 'mmHg', 'g')):
        ax.set_ylabel(yl); ax.legend(loc='upper left', fontsize=7); ax.grid(alpha=.3)
    axes[-1].set_xlabel('time (s)'); fig.tight_layout()
    canvas = FigureCanvasTkAgg(fig, master=body); canvas.get_tk_widget().pack(side='left', fill='both', expand=True)

    # ---- recording
    def start_rec():
        if st['rec']:
            st['recfile'].close(); st['rec'] = None; btn_rec.config(text='Start recording')
            log_msg('recording saved'); return
        os.makedirs(a.outdir, exist_ok=True)
        st['session'] = datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + sample_var.get().replace(' ', '_')
        path = os.path.join(a.outdir, st['session'] + '.csv')
        st['recfile'] = open(path, 'w', newline=''); st['rec'] = csv.writer(st['recfile'])
        st['recfile'].write(f'# sample={sample_var.get()}\n# notes={note_var.get()}\n# started={datetime.now().isoformat()}\n'
                            f'# port={port_var.get()}\n# info={st["meta"].get("info", "")}\n')
        st['rec'].writerow(COLUMNS + ['seg_code', 'seg_index'])
        btn_rec.config(text='Stop recording'); log_msg('recording -> ' + path)
    btn_rec.config(command=start_rec)

    # ---- protocol runner
    def abort_protocol():
        if st['sched']:
            st['sched'] = []; st['seg'] = None; seg_lbl.config(text='aborted'); log_msg('protocol aborted')

    def run_protocol():
        if st['sched']:
            abort_protocol(); send('MODE OFF'); return
        try:
            proto = json.load(open(proto_var.get()))
        except Exception as ex:  # noqa: BLE001
            messagebox.showerror('Protocol', str(ex)); return
        if not st['link']:
            messagebox.showerror('Protocol', 'connect first'); return
        seed = proto.get('seed', random.SystemRandom().randrange(1 << 30))
        st['sched'], st['key'] = build_schedule(proto, seed)
        if not st['rec']:
            start_rec()
        kpath = os.path.join(a.outdir, st['session'] + '_KEY.json')   # keep away from the scorer until unblinding
        json.dump(dict(seed=seed, key=st['key'], schedule=[(s['code'], s['condition'], s['duration_s']) for s in st['sched']],
                       protocol=proto), open(kpath, 'w'), indent=1)
        log_msg(f'protocol: {len(st["sched"])} segments, key saved to {kpath}')
        st['seg_i'] = -1; st['seg_end'] = 0
    btn_proto.config(command=run_protocol)

    def tick_protocol():
        if not st['sched'] or time.time() < st['seg_end']:
            return
        st['seg_i'] += 1
        if st['seg_i'] >= len(st['sched']):
            send('MODE OFF'); st['sched'] = []; st['seg'] = None; seg_lbl.config(text='protocol done'); return
        s = st['sched'][st['seg_i']]; st['seg'] = s
        send('MODE OFF')                                   # always pass through OFF (relay switches at zero drive)
        for c in s['commands']:
            send(c)
        st['seg_end'] = time.time() + s['duration_s']
        seg_lbl.config(text=f"{s['code']}  ({st['seg_i'] + 1}/{len(st['sched'])})")

    # ---- UI pump
    def pump():
        n = 0
        while not rxq.empty() and n < 2000:
            line = rxq.get(); n += 1
            if line.startswith('#'):
                if line.startswith('# EMPULSE'):
                    st['meta']['info'] = line[2:]
                if 'FAULT' in line:
                    status.config(text=line[2:], foreground='#c62828')
                log_msg(line); continue
            parts = line.split(',')
            if len(parts) != len(COLUMNS) or not parts[0].isdigit():
                continue
            for c, v in zip(COLUMNS, parts):
                try: buf[c].append(float(v))
                except ValueError: buf[c].append(float('nan'))
            if st['rec']:
                seg = st['seg']
                st['rec'].writerow(parts + [seg['code'] if seg else '', st['seg_i'] if seg else ''])
        tick_protocol()
        if buf['t_ms']:
            t = [x / 1000 for x in buf['t_ms']]
            for c, ln in plots.items():
                ln.set_data(t, list(buf[c]))
            for ax in axes:
                ax.relim(); ax.autoscale_view()
            canvas.draw_idle()
            if 'FAULT' not in status.cget('text') or not buf['fault'][-1]:
                mode = ['OFF', 'SHAM', 'CONT', 'ASYNC', 'SYNC'][int(buf['mode'][-1]) % 5]
                status.config(text=f"{mode}  beat {int(buf['beat'][-1])}  B {buf['Bmeas'][-1]:.1f} mT  "
                                   f"Tcoil {buf['Tcoil'][-1]:.1f} C  Tbath {buf['Tfluid'][-1]:.1f} C",
                              foreground='#1b5e20')
        root.after(100, pump)

    root.after(100, pump)
    if a.port:
        root.after(200, connect)
    root.protocol('WM_DELETE_WINDOW', lambda: (send('MODE OFF') if st['link'] else None,
                                                st['recfile'].close() if st['rec'] else None, root.destroy()))
    root.mainloop()


if __name__ == '__main__':
    main()
