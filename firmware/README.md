# ESP32 bench controller (`empulse_bench`, v2.0)

Arduino sketch for an ESP32 (Arduino core 3.x) that drives the PEMF coils through a BTS7960 H-bridge and closes a PI loop on the field measured by a Hall sensor. v2.0 matches the EMPULSE controller PCB in `../hardware`. It adds the automatic sham relay, coil-current sensing, the HX711 load cell, the MAX30102 PPG trigger and ECG lead-off flags. It has not yet been compiled against real hardware: build it and test it on the bench with the coil disconnected first.

## Build
1. Arduino IDE 2 → Boards Manager → install **esp32 by Espressif** (3.x).
2. Library Manager → install **OneWire**, **DallasTemperature** and **SparkFun MAX3010x Pulse and Proximity Sensor Library** (or set `USE_PPG 0`).
3. Open `empulse_bench/empulse_bench.ino`, select your ESP32 board and port, upload.
4. Serial monitor at **921600 baud**, line ending *Newline*.

## Pins (EMPULSE controller PCB)
| Signal | GPIO | Board |
|---|---|---|
| BTS7960 RPWM / LPWM / EN (via 74AHCT125) | 26 / 27 / 14 | J4 |
| BTS7960 IS current sense | 2 | J4 pin 5 → R6/R7 |
| Pump MOSFET (PWM) | 13 | Q1, J5 |
| Sham relay K1 (HIGH = sham) | 17 | Q2, K1 |
| Synthetic ECG out (DAC) / ECG in | 25 / 34 | JP1 selects AD8232 or DAC |
| AD8232 lead-off LO+ / LO− | 36 / 39 | J13 |
| Hall sensor DRV5055 | 35 | J8 |
| Pressure P1 / P2 (MPX5050 via 2/3 divider) | 32 / 33 | J9 / J10 |
| Stimulus LED + camera LED | 4 | D6, J17 |
| DS18B20 1-Wire (coil, bath) | 15 | J11 / J12 |
| E-stop sense (24 V divider, LOW = pressed) | 18 | R22/R23 |
| HX711 DT / SCK | 19 / 23 | J15 |
| I2C SDA / SCL (MAX30102) | 21 / 22 | J16 |

## Serial commands
| Command | Effect |
|---|---|
| `MODE OFF\|SHAM\|CONT\|ASYNC\|SYNC` | stimulation mode (SHAM drives the bifilar sham coil open-loop) |
| `TRIG INT\|ECG\|PRES\|PPG` | beat source: internal synthetic heart, ECG R-wave, pressure upstroke, or MAX30102 pulse |
| `SHAPE SQUARE\|HALFSINE` | pulse envelope |
| `B <mT>` | target field (0–60 mT) |
| `DELAY <ms>` / `WIDTH <ms>` | pulse delay after the R-wave and pulse width |
| `HR <bpm>` / `HRV <ms>` | internal heart rate and random RR jitter |
| `ASYNC <Hz>` | repetition rate in ASYNC mode |
| `ADAPT 1\|0` | extremum-seeking delay adaptation from per-beat metrics |
| `M <value>` | per-beat response metric (sent automatically by `tools/diameter_tracker.py`) |
| `ZERO` | zero the Hall sensor (**coil must be off**) |
| `RESET` | clear a latched fault (refused while the E-stop is open) |
| `TARE` / `CAL <g>` | zero the load cell / set its scale with a known weight |
| `PUMP <0-1>` / `SYSMS <ms>` | pump duty and systolic on-time |
| `KP` `KI` `FF <v>` | field-loop gains |
| `HALLSENS <mV/mT>` | Hall sensitivity (DRV5055A3 at 3.3 V = 7.5) |
| `INFO` / `HEADER` | print settings / CSV header |

Log columns (200 Hz CSV): `t_ms,beat,mode,delay,stim,Bset,Bmeas,duty,coil_A,relay,P1_mmHg,P2_mmHg,Tcoil,Tfluid,load_g,ppg_ir,ecg_lead_off,fault`. Lines starting with `#` are messages. Use `tools/bench_gui.py` to control, plot and record.

## Calibration and safety
- Calibrate `hallMvPerMt` and `hallZeroMv` against a gaussmeter before experiments; tune `Kp`, `Ki`, `ff` for your coil.
- The coil drive latches off if the coil temperature exceeds `T_MAX` (45 °C), the coil current exceeds 6 A, or the E-stop removes the 24 V supply. Keep the fluid temperature logged: heating, not the field, is the usual confounder in vessel-bath experiments.
- This code is a bench prototype for in-vitro / ex-vivo work only and has not been reviewed for use on people.
