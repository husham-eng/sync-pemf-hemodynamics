# ESP32 bench controller (`empulse_bench`)

Arduino sketch for an ESP32 (Arduino core 3.x) that drives the PEMF coils through a BTS7960 H-bridge and closes a PI loop on the field measured by a Hall sensor.

## Build
1. Arduino IDE 2 → Boards Manager → install **esp32 by Espressif** (3.x).
2. Library Manager → install **OneWire** and **DallasTemperature**.
3. Open `empulse_bench/empulse_bench.ino`, select your ESP32 board and port, upload.
4. Serial monitor at **921600 baud**, line ending *Newline*.

## Pins
| Signal | GPIO |
|---|---|
| BTS7960 RPWM / LPWM / EN | 26 / 27 / 14 |
| Pump MOSFET (PWM) | 13 |
| Synthetic ECG out (DAC) / ECG in | 25 / 34 |
| Hall sensor (DRV5055) | 35 |
| Pressure sensors P1 / P2 (MPX5050GP via 2/3 divider) | 32 / 33 |
| Stimulus LED (seen by the camera) | 4 |
| DS18B20 1-Wire (coil, fluid) | 15 |
| Emergency stop (to GND) | 18 |

## Serial commands
| Command | Effect |
|---|---|
| `MODE OFF\|SHAM\|CONT\|ASYNC\|SYNC` | stimulation mode (SHAM drives the bifilar sham coil open-loop) |
| `TRIG INT\|ECG\|PRES` | beat source: internal synthetic heart, external ECG R-wave, or pressure upstroke |
| `SHAPE SQUARE\|HALFSINE` | pulse envelope |
| `B <mT>` | target field (0–60 mT) |
| `DELAY <ms>` / `WIDTH <ms>` | pulse delay after the R-wave and pulse width |
| `HR <bpm>` / `HRV <ms>` | internal heart rate and random RR jitter |
| `ASYNC <Hz>` | repetition rate in ASYNC mode |
| `ADAPT 1\|0` | extremum-seeking delay adaptation from per-beat metrics |
| `M <value>` | per-beat response metric (sent automatically by `tools/diameter_tracker.py`) |
| `ZERO` | zero the Hall sensor (**coil must be off**) |
| `RESET` | clear a latched fault |

Log columns (200 Hz CSV): `t_ms,beat,mode,delay,stim,Bset,Bmeas,duty,P1_mmHg,P2_mmHg,Tcoil,Tfluid`.

## Calibration and safety
- Calibrate `hallMvPerMt` and `hallZeroMv` against a gaussmeter before experiments; tune `Kp`, `Ki`, `ff` for your coil.
- The coil drive latches off if the coil temperature exceeds `T_MAX` (45 °C) or the E-stop input is pulled low. Keep the fluid temperature logged: heating, not the field, is the usual confounder in vessel-bath experiments.
- This code is a bench prototype for in-vitro / ex-vivo work only and has not been reviewed for use on people.
