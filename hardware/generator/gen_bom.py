"""Write the BOM (CSV) from design.py, grouped by value+footprint, plus the off-board modules."""
import csv, sys, collections
from design import COMPONENTS
out = sys.argv[1] if len(sys.argv) > 1 else 'BOM.csv'
groups = collections.OrderedDict()
for c in COMPONENTS:
    if c['ref'].startswith(('H', '#')): continue
    k = (c['value'], c['fp'])
    groups.setdefault(k, {'refs': [], 'desc': c['desc'], 'group': c['group']})['refs'].append(c['ref'])
OFFBOARD = [
 ('ESP32-DevKitC-V4 (38-pin, 25.4 mm row spacing)', 1, 'MCU module - check row spacing before ordering sockets'),
 ('2x 1x19 female header 2.54 mm', 2, 'sockets for U1'),
 ('BTS7960 43 A H-bridge module (IBT-2)', 1, 'coil driver, wired to J4 (8-pin) + J3/J6'),
 ('24 V 10 A DIN/benchtop supply', 1, 'J1'),
 ('NC mushroom emergency stop (>=10 A)', 1, 'J2'),
 ('AD8232 ECG module + 3-lead cable + snap electrodes', 1, 'J13; use with ECG simulator by default'),
 ('MAX30102 PPG module (finger clip)', 1, 'J16 (I2C)'),
 ('DRV5055A3 Hall sensor on 3-wire lead (+-85 mT at 3.3 V; A2 = +-42 mT)', 1, 'J8, at coil centre / vessel position'),
 ('MPX5050GP (or DP) pressure sensor', 2, 'J9/J10, upstream / downstream of segment'),
 ('DS18B20 waterproof probe', 2, 'J11 coil temp, J12 bath temp'),
 ('HX711 + 1-5 kg load cell (optional isometric ring tension)', 1, 'J15'),
 ('12-24 V peristaltic / gear pump', 1, 'J5'),
 ('Coil: 0.8 mm enamelled Cu, 500 turns x2 on iron core, or 600-turn bath solenoid', 1, 'J7 A1-A2 / B1-B2; bifilar for sham'),
 ('USB camera (>=60 fps) + macro lens', 1, 'vessel diameter tracking; J17 LED in field of view'),
 ('Ribbon/Dupont leads, JST-XH 3-pin housings, M3 standoffs', 1, 'misc'),
]
with open(out, 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['Item', 'Qty', 'References', 'Value', 'Footprint', 'Section', 'Notes'])
    for i, ((val, fp), g) in enumerate(groups.items(), 1):
        w.writerow([i, len(g['refs']), ' '.join(g['refs']), val, fp.split(':')[-1], g['group'], g['desc']])
    n = len(groups)
    for j, (name, q, note) in enumerate(OFFBOARD, n + 1):
        w.writerow([j, q, '', name, 'off-board', 'MODULES', note])
print('BOM rows:', n + len(OFFBOARD))
