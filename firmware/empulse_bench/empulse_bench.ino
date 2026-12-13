// EMPULSE bench controller v2.0 - firmware for the EMPULSE controller PCB (hardware/kicad)
// ESP32-DevKitC-V4, Arduino core 3.x. Libraries: OneWire, DallasTemperature,
// and (only if USE_PPG is 1) "SparkFun MAX3010x Pulse and Proximity Sensor Library".
// Research prototype for in-vitro / ex-vivo work only. Not for use on people.
#include <OneWire.h>
#include <DallasTemperature.h>
#define USE_PPG 1          // set to 0 if no MAX30102 is connected (removes the library dependency)
#if USE_PPG
#include <Wire.h>
#include "MAX30105.h"      // the SparkFun library drives the MAX30102 too
MAX30105 ppg; bool ppgOk = false;
#endif

#define FW_VERSION "2.0"
// ---------- Pins (match hardware/kicad/empulse_controller.kicad_sch) ----------
const int PIN_RPWM = 26, PIN_LPWM = 27, PIN_EN = 14;   // BTS7960 via 74AHCT125 (3.3 -> 5 V)
const int PIN_IS = 2;                                   // BTS7960 IS_R current sense (ADC2, WiFi unused)
const int PIN_PUMP = 13;                                // IRLZ44N pump driver
const int PIN_RELAY = 17;                               // K1 sham relay: HIGH = coils opposing (sham)
const int PIN_ECG_DAC = 25, PIN_ECG_IN = 34;            // synthetic ECG out / ECG in (select with JP1)
const int PIN_ECG_LOP = 36, PIN_ECG_LOM = 39;           // AD8232 lead-off flags
const int PIN_HALL = 35, PIN_P1 = 32, PIN_P2 = 33;      // DRV5055, MPX5050 x2 (2/3 dividers)
const int PIN_LED = 4, PIN_OW = 15, PIN_ESTOP = 18;     // camera LED + stim LED, DS18B20, E-stop sense
const int PIN_HX_DT = 19, PIN_HX_SCK = 23;              // HX711 load cell
const int PIN_SDA = 21, PIN_SCL = 22;                   // MAX30102
const uint32_t PWM_FREQ = 20000; const uint8_t PWM_BITS = 10;
const int DUTY_MAX = 970;                               // ~95 %

enum Mode  { OFF, SHAM, CONTINUOUS, ASYNC, SYNC };
enum Trig  { T_INT, T_ECG, T_PRES, T_PPG };
enum Shape { SQUARE, HALFSINE };
const char* MODE_NAMES[] = {"OFF", "SHAM", "CONT", "ASYNC", "SYNC"};
const char* TRIG_NAMES[] = {"INT", "ECG", "PRES", "PPG"};

// ---------- Parameters (serial-settable) ----------
Mode mode = OFF; Trig trig = T_INT; Shape shape = SQUARE;
float hrBpm = 72, hrvMs = 0;             // internal heart
float Bset = 30.0;                       // target field, mT
uint32_t delayMs = 80, widthMs = 250;    // pulse timing after the beat
float asyncHz = 1.3;                     // ASYNC repetition rate
float Kp = 4.0, Ki = 150.0, ff = 12.0;   // PI gains, feed-forward (duty per mT)
float hallZeroMv = 1650, hallMvPerMt = 7.5;   // DRV5055A3 at 3.3 V: 7.5 mV/mT (+-85 mT); calibrate!
float isOhm = 1000, isRatio = 8500;      // BTS7960 IS: I_load = V_IS / R7 * kILIS
float T_MAX = 45.0; float pumpDuty = 0.8; uint32_t pumpSysMs = 300;
float hxScale = 420.0; long hxOffset = 0; // counts per gram, set with CAL
bool adapt = false;

// ---------- State ----------
uint32_t lastR = 0, nextIntBeat = 0, rrMs = 833, beat = 0, lastAsync = 0, lastIntR = 0;
float integ = 0, Bmeas = 0, P1 = 0, P2 = 0, Tcoil = 25, Tfluid = 25, coilA = 0, loadG = 0;
long hxRaw = 0; uint32_t ppgIr = 0;
int duty = 0; bool fault = false, stimOn = false;
String faultWhy = "";
bool relayWant = false, relayIs = false; uint32_t relaySettleUntil = 0;   // sham relay state machine
float ecgPeak = 300, ecgBase = 1000, pPrev = 0, ppgBase = 0, ppgPrev = 0;
float metricSum = 0; int metricN = 0; float lastMean = NAN; int dir = 1;  // extremum seeking
const int ES_BEATS = 10, ES_STEP = 20;

OneWire ow(PIN_OW); DallasTemperature temps(&ow);

float ecgShape(float t) {                 // synthetic PQRST, t in s relative to R
  auto g = [](float t, float m, float s, float a) { return a * expf(-0.5f * sq((t - m) / s)); };
  return g(t,-0.20,0.025,0.12) + g(t,-0.025,0.010,-0.10) + g(t,0,0.012,1.0)
       + g(t,0.025,0.010,-0.25) + g(t,0.30,0.050,0.30);
}
float mpxKpa(int pin) {                   // MPX5050 (5 V) through 10k/20k divider
  float v = analogReadMilliVolts(pin) / 1000.0f / (2.0f / 3.0f);
  return (v / 5.0f - 0.04f) / 0.018f;
}
void onBeat(uint32_t now) {
  if (now - lastR > 250) { if (lastR) rrMs = now - lastR; lastR = now; beat++; }
}
void setCoil(int d) {
  // the relay may only move while the coil carries no current: hold the drive at 0 until it settles
  if (fault || relayWant != relayIs || millis() < relaySettleUntil) d = 0;
  duty = constrain(d, 0, DUTY_MAX);
  ledcWrite(PIN_RPWM, duty); ledcWrite(PIN_LPWM, 0);
}
void serviceRelay() {                     // switch K1 only at zero drive, then wait 30 ms
  static uint32_t zeroSince = 0;
  if (relayWant == relayIs) { zeroSince = 0; return; }
  if (duty != 0) return;
  if (!zeroSince) { zeroSince = millis(); return; }
  if (millis() - zeroSince >= 20) {       // coil current decayed (L/R of a few ms)
    relayIs = relayWant; digitalWrite(PIN_RELAY, relayIs); relaySettleUntil = millis() + 30; zeroSince = 0;
  }
}
// ---- HX711, channel A gain 128, bit-banged, non-blocking (call often) ----
bool hxRead(long &out) {
  if (digitalRead(PIN_HX_DT)) return false;            // not ready
  long v = 0;
  noInterrupts();
  for (int i = 0; i < 24; i++) { digitalWrite(PIN_HX_SCK, 1); delayMicroseconds(1);
    v = (v << 1) | digitalRead(PIN_HX_DT); digitalWrite(PIN_HX_SCK, 0); delayMicroseconds(1); }
  digitalWrite(PIN_HX_SCK, 1); delayMicroseconds(1); digitalWrite(PIN_HX_SCK, 0);   // 25th pulse: A/128
  interrupts();
  if (v & 0x800000) v |= ~0xFFFFFFL;
  out = v; return true;
}
void tripFault(const char* why) { if (!fault) { fault = true; faultWhy = why; Serial.printf("# FAULT %s\n", why); } }

void printInfo() {
  Serial.printf("# EMPULSE fw %s mode=%s trig=%s shape=%s B=%.1f delay=%lu width=%lu hr=%.1f hrv=%.0f async=%.2f "
                "adapt=%d relay=%d fault=%d(%s) hallZero=%.0f hallSens=%.2f hxScale=%.2f ppg=%d\n",
                FW_VERSION, MODE_NAMES[mode], TRIG_NAMES[trig], shape == HALFSINE ? "HALFSINE" : "SQUARE",
                Bset, delayMs, widthMs, hrBpm, hrvMs, asyncHz, adapt, relayIs, fault, faultWhy.c_str(),
                hallZeroMv, hallMvPerMt, hxScale,
#if USE_PPG
                ppgOk
#else
                0
#endif
               );
}
const char* HEADER = "t_ms,beat,mode,delay,stim,Bset,Bmeas,duty,coil_A,relay,P1_mmHg,P2_mmHg,Tcoil,Tfluid,load_g,ppg_ir,ecg_lead_off,fault";

void setup() {
  Serial.begin(921600);
  pinMode(PIN_EN, OUTPUT); digitalWrite(PIN_EN, LOW);
  pinMode(PIN_LED, OUTPUT); pinMode(PIN_RELAY, OUTPUT); digitalWrite(PIN_RELAY, LOW);
  pinMode(PIN_ESTOP, INPUT);                       // external divider: ~2.6 V = 24 V present, 0 V = E-stop pressed
  pinMode(PIN_ECG_LOP, INPUT); pinMode(PIN_ECG_LOM, INPUT);
  pinMode(PIN_HX_DT, INPUT); pinMode(PIN_HX_SCK, OUTPUT); digitalWrite(PIN_HX_SCK, LOW);
  analogSetPinAttenuation(PIN_IS, ADC_11db);
  ledcAttach(PIN_RPWM, PWM_FREQ, PWM_BITS); ledcAttach(PIN_LPWM, PWM_FREQ, PWM_BITS);
  ledcAttach(PIN_PUMP, 1000, 8);
  temps.begin(); temps.setWaitForConversion(false); temps.requestTemperatures();
#if USE_PPG
  Wire.begin(PIN_SDA, PIN_SCL);
  ppgOk = ppg.begin(Wire, I2C_SPEED_FAST);
  if (ppgOk) ppg.setup(0x1F, 4, 2, 400, 411, 4096);  // LED power, avg 4, red+IR, 400 Hz, 411 us, 4096 nA
#endif
  digitalWrite(PIN_EN, HIGH);
  printInfo(); Serial.println(HEADER);
}

void handleSerial() {
  if (!Serial.available()) return;
  String c = Serial.readStringUntil('\n'); c.trim(); if (!c.length()) return;
  int sp = c.indexOf(' ');
  String k = sp < 0 ? c : c.substring(0, sp); String a = sp < 0 ? "" : c.substring(sp + 1); a.trim();
  float v = a.toFloat(); k.toUpperCase(); a.toUpperCase();
  if (k == "MODE") {
    mode = a == "SYNC" ? SYNC : a == "ASYNC" ? ASYNC : a == "CONT" ? CONTINUOUS : a == "SHAM" ? SHAM : OFF;
    relayWant = (mode == SHAM);                    // sham = coils in opposition (bifilar), same current
  }
  else if (k == "TRIG")  trig = a == "ECG" ? T_ECG : a == "PRES" ? T_PRES : a == "PPG" ? T_PPG : T_INT;
  else if (k == "SHAPE") shape = a.endsWith("SINE") ? HALFSINE : SQUARE;
  else if (k == "B") Bset = constrain(v, 0, 60);
  else if (k == "DELAY") delayMs = max(0.0f, v);  else if (k == "WIDTH") widthMs = constrain(v, 5, 2000);
  else if (k == "HR") hrBpm = constrain(v, 20, 240); else if (k == "HRV") hrvMs = max(0.0f, v);
  else if (k == "ASYNC") asyncHz = constrain(v, 0.1, 20); else if (k == "ADAPT") adapt = v > 0;
  else if (k == "PUMP") pumpDuty = constrain(v, 0, 1); else if (k == "SYSMS") pumpSysMs = v;
  else if (k == "KP") Kp = v; else if (k == "KI") Ki = v; else if (k == "FF") ff = v;
  else if (k == "HALLSENS") hallMvPerMt = v;
  else if (k == "ZERO") { if (duty == 0) hallZeroMv = analogReadMilliVolts(PIN_HALL); else Serial.println("# ZERO refused: coil on"); }
  else if (k == "TARE") hxOffset = hxRaw;
  else if (k == "CAL" && v > 0) hxScale = (hxRaw - hxOffset) / v;   // CAL <grams on the cell>
  else if (k == "RESET") { if (digitalRead(PIN_ESTOP) == HIGH) { fault = false; faultWhy = ""; } else Serial.println("# RESET refused: E-stop open"); }
  else if (k == "INFO") printInfo();
  else if (k == "HEADER") Serial.println(HEADER);
  else if (k == "M") {                             // per-beat response metric from diameter_tracker / GUI
    metricSum += v; metricN++;
    if (adapt && mode == SYNC && metricN >= ES_BEATS) {
      float mean = metricSum / metricN;
      if (!isnan(lastMean) && mean < lastMean) dir = -dir;
      long d = (long)delayMs + dir * ES_STEP;
      delayMs = constrain(d, 0, (long)(rrMs - widthMs));
      lastMean = mean; metricSum = 0; metricN = 0;
      Serial.printf("# ADAPT delay=%lu mean=%.3f\n", delayMs, mean);
    }
    return;
  }
  else { Serial.printf("# ? %s\n", c.c_str()); return; }
  Serial.printf("# OK %s\n", c.c_str());
}

void loop() {
  static uint32_t lastCtl = 0, lastLog = 0, lastT = 0;
  handleSerial();
  long hv; if (hxRead(hv)) { hxRaw = hv; loadG = (hxRaw - hxOffset) / hxScale; }
#if USE_PPG
  if (ppgOk) { ppg.check(); while (ppg.available()) { ppgIr = ppg.getFIFOIR(); ppg.nextSample(); } }
#endif
  uint32_t nowUs = micros(); if (nowUs - lastCtl < 1000) return;   // 1 kHz control loop
  float dt = (nowUs - lastCtl) * 1e-6f; lastCtl = nowUs; uint32_t now = millis();

  // ---- internal heart: synthetic ECG on the DAC + pulsatile pump ----
  if (now >= nextIntBeat) {
    lastIntR = now;
    float rr = 60000.0f / hrBpm + (hrvMs > 0 ? random(-(long)hrvMs, (long)hrvMs) : 0);
    nextIntBeat = now + (uint32_t)rr;
    if (trig == T_INT) onBeat(now);
  }
  float tR = (now - lastIntR) / 1000.0f; if (now + 250 > nextIntBeat) tR = -((nextIntBeat - now) / 1000.0f);
  dacWrite(PIN_ECG_DAC, constrain(80 + (int)(120 * ecgShape(tR)), 0, 255));
  ledcWrite(PIN_PUMP, (now - lastIntR) < pumpSysMs ? (int)(255 * pumpDuty) : 0);

  // ---- sensors ----
  Bmeas = (analogReadMilliVolts(PIN_HALL) - hallZeroMv) / hallMvPerMt;
  P1 = mpxKpa(PIN_P1) * 7.50062f; P2 = mpxKpa(PIN_P2) * 7.50062f;
  coilA = analogReadMilliVolts(PIN_IS) / 1000.0f / isOhm * isRatio;
  bool leadOff = digitalRead(PIN_ECG_LOP) || digitalRead(PIN_ECG_LOM);
  if (trig == T_ECG && !leadOff) {                 // adaptive-threshold R detector
    float x = analogReadMilliVolts(PIN_ECG_IN);
    ecgBase += 0.002f * (x - ecgBase); float y = x - ecgBase;
    ecgPeak = max(ecgPeak * 0.9995f, y);
    if (y > 0.6f * ecgPeak) onBeat(now);
  }
  if (trig == T_PRES) {                            // pressure upstroke
    float dP = (P1 - pPrev) / dt; pPrev = P1;
    if (dP > 150.0f) onBeat(now);                  // mmHg/s, tune to your loop
  }
  if (trig == T_PPG && ppgIr > 50000) {            // PPG upstroke (finger on sensor)
    float x = ppgIr; ppgBase += 0.01f * (x - ppgBase);
    float d = (ppgPrev - x) / dt; ppgPrev = x;     // IR falls when blood volume rises
    static float dPeak = 1000; dPeak = max(dPeak * 0.999f, d);
    if (d > 0.5f * dPeak) onBeat(now);
  }
  if (now - lastT > 1000) { lastT = now;
    Tcoil = temps.getTempCByIndex(0); Tfluid = temps.getTempCByIndex(1); temps.requestTemperatures(); }

  // ---- safety (latched; RESET to clear) ----
  if (Tcoil > T_MAX) tripFault("coil over-temperature");
  if (digitalRead(PIN_ESTOP) == LOW) tripFault("E-stop / 24 V missing");
  if (coilA > 6.0f) tripFault("coil over-current");
  digitalWrite(PIN_EN, fault ? LOW : HIGH);

  // ---- scheduling: target field B(t) ----
  float target = 0; uint32_t w = min(widthMs, (uint32_t)(0.6f * rrMs));
  uint32_t tw = 0; bool inWin = false;
  if (mode == SYNC || mode == SHAM) { uint32_t s = now - lastR;
    inWin = lastR && s >= delayMs && s < delayMs + w; tw = s - delayMs; }
  else if (mode == ASYNC) { uint32_t per = 1000.0f / asyncHz;
    if (now - lastAsync >= per) lastAsync = now; tw = now - lastAsync; inWin = tw < w; }
  else if (mode == CONTINUOUS) { inWin = true; tw = 0; }
  if (inWin) target = Bset * (shape == HALFSINE && mode != CONTINUOUS ? sinf(PI * tw / (float)w) : 1.0f);
  stimOn = inWin; digitalWrite(PIN_LED, inWin);

  // ---- field control: feed-forward + PI (open loop in SHAM: B is ~0 by design) ----
  serviceRelay();
  if (target <= 0 || fault) { integ = 0; setCoil(0); }
  else if (mode == SHAM) setCoil((int)(ff * target));
  else { float e = target - Bmeas; integ = constrain(integ + e * dt, -3, 3);
         setCoil((int)(ff * target + Kp * e + Ki * integ)); }

  // ---- logging at 200 Hz ----
  if (now - lastLog >= 5) { lastLog = now;
    Serial.printf("%lu,%lu,%d,%lu,%d,%.1f,%.1f,%d,%.2f,%d,%.1f,%.1f,%.1f,%.1f,%.1f,%lu,%d,%d\n", now, beat, mode, delayMs,
                  stimOn, target, Bmeas, duty, coilA, relayIs, P1, P2, Tcoil, Tfluid, loadG, ppgIr, leadOff, fault); }
}
