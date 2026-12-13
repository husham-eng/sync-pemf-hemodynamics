"""Concept drawings of the EMPULSE bench system (SVG). python3 draw_concept.py outdir"""
import sys, os
out = sys.argv[1] if len(sys.argv) > 1 else '.'
os.makedirs(out, exist_ok=True)
F = "font-family='DejaVu Sans'"


def T(x, y, s, size=15, w='normal', c='#1a1a1a', a='middle', halo=False):
    h = " stroke='white' stroke-width='4' paint-order='stroke' stroke-linejoin='round'" if halo else ''
    return f"<text x='{x}' y='{y}' {F} font-size='{size}' font-weight='{w}' fill='{c}' text-anchor='{a}'{h}>{s}</text>"


def box(x, y, w, h, fill, stroke='#333', r=10, sw=2, extra=''):
    return f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{r}' fill='{fill}' stroke='{stroke}' stroke-width='{sw}' {extra}/>"


def line(pts, c='#333', w=3, dash=None, marker=True):
    d = 'M' + ' L'.join(f'{x},{y}' for x, y in pts)
    da = f" stroke-dasharray='{dash}'" if dash else ''
    m = " marker-end='url(#ar)'" if marker else ''
    return f"<path d='{d}' fill='none' stroke='{c}' stroke-width='{w}'{da}{m}/>"


def coil(cx, cy, w, h, turns=9, c='#b5651d'):
    s = [box(cx - w / 2, cy - h / 2, w, h, '#f3e0c8', '#8d4a12', 6, 2)]
    for i in range(turns):
        x = cx - w / 2 + (i + 0.5) * w / turns
        s.append(f"<line x1='{x}' y1='{cy - h / 2}' x2='{x}' y2='{cy + h / 2}' stroke='{c}' stroke-width='4'/>")
    return ''.join(s)


DEFS = """<defs><marker id='ar' markerUnits='userSpaceOnUse' markerWidth='16' markerHeight='16' viewBox='0 0 10 10' refX='8' refY='5' orient='auto'>
<path d='M0,0 L10,5 L0,10 z' fill='#333'/></marker>
<marker id='arb' markerWidth='10' markerHeight='10' refX='8' refY='5' orient='auto'><path d='M0,0 L10,5 L0,10 z' fill='#1565c0'/></marker>
<linearGradient id='water' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#d6f0ff'/><stop offset='1' stop-color='#9fd3f5'/></linearGradient>
<linearGradient id='metal' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='#eceff1'/><stop offset='1' stop-color='#b0bec5'/></linearGradient>
</defs>"""


# ============================================================ 1. system overview
def overview():
    W, H = 1800, 1150
    s = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'>", DEFS,
         f"<rect width='{W}' height='{H}' fill='white'/>",
         T(W / 2, 42, 'EMPULSE bench system: cardiac-synchronised PEMF on a perfused ex-vivo artery', 26, 'bold'),
         T(W / 2, 74, 'منظومة EMPULSE المخبرية: مجال مغناطيسي نابض متزامن مع القلب على شريان معزول مُروّى', 20, 'normal', '#37474f')]

    # --- PC
    s += [box(40, 130, 300, 200, '#263238', '#111', 12), box(58, 148, 264, 150, '#e3f2fd', '#90a4ae', 4),
          '<polyline points="70,270 110,230 140,250 180,190 220,260 260,215 300,240" fill="none" stroke="#1565c0" stroke-width="3"/>',
          T(190, 175, 'bench_gui.py', 15, 'bold', '#0d47a1'), T(190, 197, 'control · live plots · CSV · blinded protocol', 11, 'normal', '#37474f'),
          f"<path d='M20,330 L360,330 L340,350 L40,350 z' fill='#455a64'/>",
          T(190, 380, 'Laptop / PC  (الحاسوب)', 17, 'bold'),
          T(190, 402, 'diameter_tracker.py → per-beat response', 13, 'normal', '#455a64')]

    # --- control box
    cx, cy, cw, ch = 470, 120, 520, 330
    s += [box(cx, cy, cw, ch, '#cfd8dc', '#37474f', 16, 3),
          T(cx + cw / 2, cy + 30, 'CONTROL BOX  (صندوق التحكم)', 19, 'bold'),
          box(cx + 25, cy + 50, 230, 160, '#1b7a4f', '#0d4d30', 6),
          box(cx + 120, cy + 70, 70, 120, '#212121', '#000', 3),
          T(cx + 155, cy + 135, 'ESP32', 13, 'bold', 'white'),
          T(cx + 140, cy + 228, 'EMPULSE PCB 135×115 mm', 13, 'bold'),
          box(cx + 280, cy + 50, 215, 95, '#d32f2f', '#7f0000', 6),
          T(cx + 387, cy + 90, 'BTS7960', 17, 'bold', 'white'), T(cx + 387, cy + 115, 'H-bridge 43 A', 13, 'normal', 'white'),
          box(cx + 280, cy + 160, 215, 70, '#78909c', '#37474f', 6),
          T(cx + 387, cy + 192, '24 V / 10 A PSU', 15, 'bold', 'white'), T(cx + 387, cy + 214, 'مزود القدرة', 13, 'normal', 'white'),
          f"<circle cx='{cx + cw - 50}' cy='{cy + 290}' r='26' fill='#d50000' stroke='#7f0000' stroke-width='3'/>",
          f"<circle cx='{cx + cw - 50}' cy='{cy + 290}' r='36' fill='none' stroke='#ffd600' stroke-width='8'/>",
          T(cx + cw - 120, cy + 285, 'E-STOP', 15, 'bold', '#b71c1c', 'end'), T(cx + cw - 120, cy + 305, 'زر الطوارئ', 13, 'normal', '#b71c1c', 'end'),
          T(cx + 30, cy + 270, 'Panel: J7 coil · J8 Hall · J9/J10 pressure', 12, 'normal', '#263238', 'start'),
          T(cx + 30, cy + 290, 'J11/J12 temperature · J13 ECG · J16 PPG', 12, 'normal', '#263238', 'start'),
          T(cx + 30, cy + 310, 'J15 load cell · J17 camera LED · J5 pump', 12, 'normal', '#263238', 'start')]
    s.append(line([(340, 230), (cx, 230)], '#1565c0', 4))
    s.append(T(405, 220, 'USB', 14, 'bold', '#1565c0'))

    # --- organ bath with solenoid applicator
    bx, by, bw, bh = 1080, 560, 560, 240
    s += [box(bx - 30, by - 30, bw + 60, bh + 60, '#eceff1', '#78909c', 18, 2),
          T(bx + 90, by - 78, 'Water-jacketed organ bath, Krebs 37 °C, 95% O₂ / 5% CO₂', 15, 'bold', '#1a1a1a', 'start'),
          T(bx + 90, by - 56, 'حمّام الأعضاء: محلول كربس 37°م مُشبع بالأكسجين', 14, 'normal', '#37474f', 'start'),
          box(bx, by, bw, bh, 'url(#water)', '#1976d2', 8, 3)]
    # solenoid around the bath (front windings)
    for i in range(16):
        x = bx + 40 + i * 30
        s.append(f"<ellipse cx='{x}' cy='{by + bh / 2}' rx='9' ry='{bh / 2 + 32}' fill='none' stroke='#b5651d' stroke-width='6' opacity='0.85'/>")
    s += [T(bx + bw / 2 - 40, by + bh + 95, 'APPLICATOR = solenoid coil around the bath (600 turns, Ø60 mm, ≤4 A → up to ~50 mT)', 15, 'bold', '#8d4a12'),
          T(bx + bw / 2 - 40, by + bh + 118, 'المُطبِّق هو الملف وليس أقطاباً — المجال يمر عبر الوعاء دون تلامس', 14, 'normal', '#8d4a12'),
          T(bx + bw / 2 - 40, by + bh + 140, 'alt: two opposed iron-core coils (500 t) ≈ 5 mT at midline, 10–50 mT only near the pole face', 13, 'normal', '#5d4037')]
    # artery + cannulas
    ay = by + bh / 2
    s += [f"<rect x='{bx - 120}' y='{ay - 7}' width='{150}' height='14' fill='url(#metal)' stroke='#555'/>",
          f"<rect x='{bx + bw - 30}' y='{ay - 7}' width='{150}' height='14' fill='url(#metal)' stroke='#555'/>",
          f"<path d='M{bx + 30},{ay - 16} C{bx + 180},{ay - 26} {bx + 380},{ay - 26} {bx + bw - 30},{ay - 16} L{bx + bw - 30},{ay + 16} C{bx + 380},{ay + 26} {bx + 180},{ay + 26} {bx + 30},{ay + 16} z' fill='#e57373' stroke='#b71c1c' stroke-width='3'/>",
          f"<path d='M{bx + 30},{ay - 7} C{bx + 180},{ay - 13} {bx + 380},{ay - 13} {bx + bw - 30},{ay - 7} L{bx + bw - 30},{ay + 7} C{bx + 380},{ay + 13} {bx + 180},{ay + 13} {bx + 30},{ay + 7} z' fill='#ffcdd2'/>",
          T(bx + 280, ay + 52, 'Ex-vivo artery (sheep/bovine), cannulated', 14, 'bold', '#b71c1c', halo=True),
          T(bx + 280, ay + 74, 'شريان معزول من المسلخ مثبت على قُنيتين', 13, 'normal', '#b71c1c', halo=True)]
    # Hall probe & temp probes
    s += [f"<rect x='{bx + 260}' y='{by + 12}' width='16' height='70' fill='#424242'/>", f"<rect x='{bx + 256}' y='{by + 78}' width='24' height='10' fill='#ffeb3b' stroke='#333'/>",
          T(bx + 288, by + 40, 'Hall DRV5055 (J8)', 12, 'bold', '#212121', 'start', True),
          f"<rect x='{bx + 470}' y='{by + 12}' width='8' height='90' fill='#9e9e9e'/>", T(bx + 462, by + 70, 'DS18B20 bath (J12)', 12, 'bold', '#212121', 'end', True)]

    # --- flow loop
    ly = ay
    rx, ry = 520, 870
    s += [box(rx, ry, 130, 120, 'url(#water)', '#1976d2', 8, 3), T(rx + 65, ry + 145, 'Reservoir', 14, 'bold'), T(rx + 65, ry + 165, 'خزان كربس', 13),
          f"<circle cx='760' cy='930' r='45' fill='#90a4ae' stroke='#37474f' stroke-width='3'/>",
          f"<path d='M760,895 L760,965 M725,930 L795,930' stroke='#37474f' stroke-width='4'/>",
          T(760, 1000, 'Pulsatile pump (J5)', 14, 'bold'), T(760, 1020, 'مضخة نابضة', 13),
          box(860, 880, 70, 100, '#e1f5fe', '#0277bd', 30, 3), T(895, 1000, 'Compliance', 13, 'bold'), T(895, 1018, 'غرفة مرونة', 12)]
    s.append(line([(650, 930), (715, 930)], '#1565c0', 5))
    s.append(line([(805, 930), (860, 930)], '#1565c0', 5))
    s.append(line([(930, 930), (980, 930), (980, ly), (bx - 125, ly)], '#1565c0', 5))
    s.append(line([(bx + bw + 125, ly), (1730, ly), (1730, 1062), (480, 1062), (480, 930), (518, 930)], '#1565c0', 5))
    # pressure sensors
    for px, lab in ((990, 'P1 MPX5050 (J9)'), (1700, 'P2 MPX5050 (J10)')):
        s += [box(px - 30, ly - 110, 60, 50, '#fff8e1', '#f9a825', 6, 3), line([(px, ly - 60), (px, ly - 8)], '#f9a825', 3, marker=False),
              T(px, ly - 120, lab, 13, 'bold')]
    s += [T(1000, ly - 145, 'pressure upstream', 12, 'normal', '#5d4037'), T(1690, ly - 145, 'pressure downstream', 12, 'normal', '#5d4037'),
          box(1690, 860, 80, 50, '#ffccbc', '#bf360c', 6, 2), T(1730, 930, 'resistance clamp', 12, 'bold')]

    # --- camera + LED
    s += [box(1290, 240, 130, 90, '#37474f', '#111', 10), f"<rect x='1325' y='330' width='60' height='80' fill='#263238'/>",
          f"<ellipse cx='1355' cy='412' rx='34' ry='10' fill='#90caf9' stroke='#111'/>",
          T(1450, 270, 'USB camera ≥60 fps + macro lens', 14, 'bold', '#212121', 'start'),
          T(1450, 292, 'كاميرا لقياس قطر الوعاء نبضة بنبضة', 13, 'normal', '#37474f', 'start'),
          line([(1355, 425), (1355, by - 95)], '#90a4ae', 2, '6,6'),
          f"<circle cx='{bx + 70}' cy='{by + 30}' r='11' fill='#ff1744' stroke='#7f0000' stroke-width='2'/>",
          T(bx + 90, by + 70, 'Sync LED (J17)', 12, 'bold', '#b71c1c', 'start', True)]

    # --- sync sources
    sx, sy = 40, 520
    s += [box(sx, sy, 380, 270, '#fafafa', '#9e9e9e', 12, 2, "stroke-dasharray='8,5'"),
          T(sx + 190, sy + 30, 'CARDIAC TIMING SOURCES', 16, 'bold'), T(sx + 190, sy + 52, 'مصادر توقيت القلب', 14, 'normal', '#37474f'),
          box(sx + 20, sy + 70, 160, 80, '#e8f5e9', '#2e7d32', 8), T(sx + 100, sy + 100, 'Internal ECG', 14, 'bold'),
          T(sx + 100, sy + 120, '(ESP32 DAC, default)', 12), T(sx + 100, sy + 140, 'نبض اصطناعي', 12),
          box(sx + 200, sy + 70, 160, 80, '#fff3e0', '#ef6c00', 8), T(sx + 280, sy + 100, 'AD8232 ECG', 14, 'bold'),
          T(sx + 280, sy + 120, '(J13) or ECG simulator', 12), T(sx + 280, sy + 140, 'تخطيط القلب', 12)]
    # electrodes figure
    ex, ey = sx + 230, sy + 175
    s += [f"<circle cx='{ex}' cy='{ey + 10}' r='16' fill='#fff' stroke='#ef6c00' stroke-width='3'/>",
          f"<circle cx='{ex + 60}' cy='{ey + 10}' r='16' fill='#fff' stroke='#ef6c00' stroke-width='3'/>",
          f"<circle cx='{ex + 120}' cy='{ey + 10}' r='16' fill='#fff' stroke='#ef6c00' stroke-width='3'/>",
          T(ex, ey + 15, 'RA', 11, 'bold'), T(ex + 60, ey + 15, 'LA', 11, 'bold'), T(ex + 120, ey + 15, 'RL', 11, 'bold'),
          T(ex + 60, ey + 50, '3 snap ECG electrodes', 12, 'bold', '#e65100'),
          T(ex + 60, ey + 68, 'SENSING ONLY — no current to tissue', 11, 'bold', '#b71c1c'),
          f"<path d='M{sx + 40},{ey} q20,-30 60,-10 l40,20 q10,10 -5,20 l-90,10 z' fill='#ffe0b2' stroke='#8d6e63' stroke-width='2'/>",
          f"<rect x='{sx + 95}' y='{ey - 8}' width='50' height='30' rx='6' fill='#424242'/>",
          T(sx + 100, ey + 50, 'MAX30102 PPG clip (J16)', 12, 'bold'), T(sx + 100, ey + 68, 'حساس نبض بالإصبع', 11)]
    s.append(line([(sx + 380, sy + 120), (cx + 60, cy + ch)], '#ef6c00', 3, '8,5'))
    # control box -> coil and sensors
    s.append(line([(cx + 495, cy + 97), (bx + 40, cy + 97), (bx + 40, by - 50)], '#8d4a12', 6))
    s.append(T(bx + 25, 300, 'coil current to the applicator', 13, 'bold', '#8d4a12', 'end'))
    s.append(T(bx + 25, 320, '20 kHz PWM, PI-controlled field', 13, 'bold', '#8d4a12', 'end'))
    s.append(T(bx + 25, 340, 'تيار الملف', 13, 'normal', '#8d4a12', 'end'))
    s.append(line([(cx + cw, cy + 70), (1280, cy + 70), (1280, 280), (1290, 280)], '#455a64', 2, '5,5'))
    s.append(line([(cx + 100, cy + ch), (cx + 100, 830), (bx - 60, 830), (bx - 60, ly + 60)], '#f9a825', 2, '5,5', False))
    s.append(T(cx + 300, 822, 'sensor leads: Hall · P1 · P2 · temperature · load cell', 13, 'normal', '#795548'))

    s += [box(40, 1080, 1720, 52, '#fff3e0', '#ef6c00', 8, 2),
          T(900, 1104, 'Bench / ex-vivo research prototype — not for use on people. Electrodes on a person need a medically isolated ECG front end (battery or USB isolator).', 14, 'bold', '#bf360c'),
          T(900, 1124, 'نموذج بحثي مخبري فقط. توصيل الأقطاب بإنسان يتطلب عزلاً كهربائياً طبياً.', 13, 'normal', '#bf360c')]
    s.append('</svg>')
    open(os.path.join(out, 'concept_system.svg'), 'w').write('\n'.join(s))


# ============================================================ 2. applicator + enclosure
def details():
    W, H = 1800, 900
    s = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}'>", DEFS,
         f"<rect width='{W}' height='{H}' fill='white'/>",
         T(450, 45, 'A. Applicator options (المُطبِّقات)', 24, 'bold'),
         T(1350, 45, 'B. Control box layout, front panel (اللوحة الأمامية)', 24, 'bold')]
    # A1 bath solenoid cross-section
    s += [T(450, 95, 'A1  Bath solenoid (recommended for 10–50 mT)', 17, 'bold', '#8d4a12')]
    s += [box(130, 130, 640, 180, 'url(#water)', '#1976d2', 10, 3)]
    for i in range(20):
        x = 150 + i * 31
        s += [f"<circle cx='{x}' cy='118' r='10' fill='#c77c3a' stroke='#6d3b0b' stroke-width='2'/>",
              f"<circle cx='{x}' cy='322' r='10' fill='#c77c3a' stroke='#6d3b0b' stroke-width='2'/>"]
    s += [f"<path d='M180,212 C300,200 600,200 720,212 L720,228 C600,240 300,240 180,228 z' fill='#e57373' stroke='#b71c1c' stroke-width='2'/>"]
    for y in (160, 185, 255, 280):
        s.append(line([(160, y), (740, y)], '#1565c0', 2, '10,6'))
    s += [T(450, 152, 'B (axial, uniform over the vessel)', 13, 'bold', '#0d47a1'),
          T(450, 360, '600 turns 0.8 mm Cu on a Ø60 mm PVC former; B ≈ μ₀·N·I / L ≈ 50 mT at 4 A, L = 60 mm', 13),
          T(450, 380, 'DS18B20 taped on the winding (J11): the firmware cuts the drive above 45 °C', 13),
          T(450, 400, 'Sham: bifilar winding, relay K1 reverses half → same current and heat, ~0 field', 13, 'bold', '#2e7d32')]
    # A2 iron-core pair
    s += [T(450, 460, 'A2  Two opposed iron-core coils (existing design)', 17, 'bold', '#8d4a12')]
    for x0, flip in ((150, 1), (560, -1)):
        s += [f"<rect x='{x0}' y='500' width='190' height='120' fill='#9e9e9e' stroke='#424242' stroke-width='3' rx='4'/>",
              coil(x0 + 95, 560, 140, 150)]
    s += [f"<rect x='370' y='535' width='160' height='50' rx='8' fill='url(#water)' stroke='#1976d2' stroke-width='2'/>",
          f"<ellipse cx='450' cy='560' rx='18' ry='18' fill='#e57373' stroke='#b71c1c' stroke-width='3'/>",
          T(450, 650, 'gap 40 mm: ≈ 5 mT at the vessel (midline); 10–50 mT only ≤5 mm from a pole face', 13),
          T(450, 670, 'cheaper, but field is weaker and non-uniform; use for the small-gap ring-segment chamber', 13)]
    # A3 load cell ring
    s += [T(450, 730, 'A3  Optional isometric ring segment (wire-myograph style)', 17, 'bold', '#8d4a12'),
          f"<circle cx='450' cy='800' r='28' fill='none' stroke='#e57373' stroke-width='12'/>",
          line([(450, 772), (450, 750), (650, 750)], '#424242', 3, marker=False), line([(450, 828), (450, 860)], '#424242', 3, marker=False),
          box(650, 730, 110, 40, '#b0bec5', '#37474f', 4), T(705, 756, 'load cell', 13, 'bold'),
          T(510, 815, 'HX711 (J15): tension = dilation / constriction', 13, 'normal', '#212121', 'start'),
          T(510, 835, 'viability first: KCl 60 mM, then acetylcholine', 13, 'normal', '#212121', 'start')]
    # B enclosure front panel
    ex, ey, ew, eh = 960, 90, 780, 420
    s += [box(ex, ey, ew, eh, '#cfd8dc', '#37474f', 18, 4),
          box(ex + 20, ey + 20, 230, 70, '#263238', '#000', 6), T(ex + 135, ey + 52, 'EMPULSE', 22, 'bold', '#80cbc4'),
          T(ex + 135, ey + 76, 'PEMF bench controller', 12, 'normal', '#b2dfdb'),
          f"<circle cx='{ex + ew - 80}' cy='{ey + 80}' r='40' fill='#d50000' stroke='#7f0000' stroke-width='4'/>",
          f"<circle cx='{ex + ew - 80}' cy='{ey + 80}' r='54' fill='none' stroke='#ffd600' stroke-width='10'/>",
          T(ex + ew - 80, ey + 160, 'E-STOP', 16, 'bold', '#b71c1c'),
          f"<circle cx='{ex + 300}' cy='{ey + 55}' r='9' fill='#00e676'/>", T(ex + 300, ey + 85, '5 V', 12),
          f"<circle cx='{ex + 350}' cy='{ey + 55}' r='9' fill='#ff1744'/>", T(ex + 350, ey + 85, 'STIM', 12)]
    conns = [('COIL A1 A2 B1 B2', '#8d4a12', 4), ('HALL', '#212121', 3), ('P1', '#f9a825', 3), ('P2', '#f9a825', 3),
             ('T COIL', '#616161', 3), ('T BATH', '#616161', 3), ('LOAD', '#00838f', 4), ('ECG', '#ef6c00', 6), ('PPG', '#6a1b9a', 4),
             ('CAM LED', '#c62828', 2), ('PUMP 24V', '#1565c0', 2), ('24V IN', '#212121', 2), ('USB', '#1565c0', 1)]
    for i, (lab, col, pins) in enumerate(conns):
        col_i, row_i = i % 5, i // 5
        x = ex + 40 + col_i * 145; y = ey + 205 + row_i * 72
        s += [box(x, y, 110, 34, '#eceff1', col, 6, 3)]
        for p in range(pins):
            s.append(f"<circle cx='{x + 55 - (pins - 1) * 8 + p * 16}' cy='{y + 17}' r='5' fill='{col}'/>")
        s.append(T(x + 55, y + 52, lab, 12, 'bold'))
    s += [T(ex + ew / 2, ey + eh + 35, 'Inside: EMPULSE PCB + ESP32 · BTS7960 on a heatsink · 24 V PSU · fan', 14, 'bold'),
          T(ex + ew / 2, ey + eh + 57, 'aviation (GX16) or JST-XH panel connectors; coil leads ≥1 mm² twisted pair', 13),
          T(ex + ew / 2, ey + eh + 79, 'داخل الصندوق: اللوحة + ESP32 + مشغّل BTS7960 على مبدد حرارة + مزود 24 فولت + مروحة', 13, 'normal', '#37474f')]
    # data flow
    s += [T(1350, 650, 'C. Signal flow (مسار الإشارة)', 20, 'bold')]
    steps = ['beat: ECG / PPG / P', 'delay + width', 'B target', 'PI + Hall', 'coil current', 'vessel Δd (camera)', 'adapt delay (ES)']
    for i, st in enumerate(steps):
        x = 980 + (i % 4) * 195; y = 680 + (i // 4) * 100
        s += [box(x, y, 170, 50, '#e3f2fd', '#1565c0', 8, 2), T(x + 85, y + 31, st, 12, 'bold')]
        if i % 4 != 3 and i < len(steps) - 1:
            s.append(line([(x + 170, y + 25), (x + 193, y + 25)], '#1565c0', 2))
    s.append(line([(1640, 730), (1640, 755), (1065, 755), (1065, 778)], '#1565c0', 2))
    s.append(line([(1550, 805), (1600, 805), (1600, 860), (960, 860), (960, 705), (978, 705)], '#2e7d32', 2, '6,4'))
    s.append('</svg>')
    open(os.path.join(out, 'concept_details.svg'), 'w').write('\n'.join(s))


overview(); details()
print('ok')
