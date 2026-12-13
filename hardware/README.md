# EMPULSE controller hardware

ESP32 carrier board and bench system for cardiac-synchronised PEMF experiments on ex-vivo arteries.
**Research prototype for in-vitro / ex-vivo use only. Not a medical device; not for use on people.**

![system](images/concept_system.png)

| Folder | Content |
|---|---|
| `kicad/` | KiCad 7 project: schematic, 2-layer PCB (135 × 115 mm, all through-hole), symbol + footprint libraries |
| `fabrication/` | Gerber + Excellon zip (send to JLCPCB / PCBWay), schematic PDF, `BOM.csv`, DRC report |
| `images/` | schematic, PCB renders (top, bottom, assembled), concept drawings, GUI screenshot |
| `generator/` | Python scripts that build the whole project from `design.py` (`bash build.sh WORKDIR`) |

## Board summary
| Block | Parts | Notes |
|---|---|---|
| Power | J1 24 V in, F1 10 A blade fuse, D1 SB560 reverse protection, J2 external NC E-stop, U2 R-78E5.0 (24 → 5 V) | E-stop breaks `+24V_SW` (coil + pump); R22/R23 tell the ESP32 (GPIO18) |
| Coil drive | U3 74AHCT125 3.3 → 5 V, J4 to BTS7960 module, R6/R7/D3 current sense to GPIO2 | coil current up to 4 A through the BTS7960, not through this board's logic |
| Sham | K1 G2RL-2 DPDT relay on Q2, J7 coil A1 A2 B1 B2 | relay off = windings aiding (active), on = opposing (sham, ~0 field, same current and heat). Firmware switches it only at zero drive |
| Pump | Q1 IRLZ44N, D4 1N5822, J5 | pulsatile pump synchronised to the internal heart |
| Sensors | J8 DRV5055 Hall, J9/J10 MPX5050 pressure (2/3 dividers), J11/J12 DS18B20, J15 HX711 load cell | all on JST-XH 2.5 mm |
| Sync | J13 AD8232 ECG, JP1 ECG source jumper (module or DAC), J14 synthetic ECG out, J16 MAX30102 PPG, J17 camera LED, D6 stim LED | |

GPIO map: see `../firmware/README.md`.

## Before ordering
1. **Check your ESP32-DevKitC row spacing.** The footprint uses 25.4 mm between the two 1 × 19 sockets (DevKitC-V4, 38 pin). Some clones are 22.86 or 27.94 mm: measure yours and edit `kicad/empulse.pretty/ESP32-DevKitC-V4_Socket.kicad_mod` if needed.
2. Order with **2 oz copper** (the 24 V tracks are 1.8 mm wide; coil current flows in the BTS7960 module, but the pump and relay paths carry ~2–4 A).
3. Open `kicad/empulse_controller.kicad_pro` and run DRC. Expected: 0 unconnected pads; remaining items are silkscreen overlap warnings, one starved thermal on U2 GND, and "footprint differs from library" notices when your KiCad library version differs.
4. The board was laid out and routed by script (custom grid router). Review the routing yourself or have a second person check it before ordering.

## Assembly order
Low parts first: resistors, diodes, U3 socket, C (small), JST connectors, Q1/Q2, LEDs, relay, terminal blocks, C1, U2, ESP32 sockets.
Power up with **no ESP32 and no BTS7960**: check 5.0 V at C3 and ~2.6 V on GPIO18 pad with the E-stop closed (0 V with it pressed). Then fit the ESP32, flash `firmware/empulse_bench`, and only then connect the BTS7960 and coil.

## Applicators (coils), electrodes and sensors
![details](images/concept_details.png)
- The PEMF **applicator is a coil**, not an electrode. For 10–50 mT at the vessel use a solenoid wound around the bath (600 turns, Ø60 mm, ≤4 A ≈ 50 mT). The opposed iron-core pair gives only ≈5 mT at a 40 mm midline.
- ECG **electrodes are only for timing** (AD8232). Default to the internal synthetic ECG or an ECG simulator. If electrodes are ever placed on a person, the ECG front end must be medically isolated (battery-powered or USB isolator) and the coil supply must be separate.
- Calibrate the Hall sensor against a gaussmeter, and the pressure sensors against a mercury / water column, before experiments.
