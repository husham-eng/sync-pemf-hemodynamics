// EMPULSE bench controller - ESP32, Arduino core 3.x
#include <OneWire.h>
#include <DallasTemperature.h>

// ---------- Pins ----------
const int PIN_RPWM = 26, PIN_LPWM = 27, PIN_EN = 14;   // BTS7960
const int PIN_PUMP = 13;                                // pump MOSFET
const int PIN_ECG_DAC = 25, PIN_ECG_IN = 34;            // synthetic ECG out / R-wave input
const int PIN_HALL = 35, PIN_P1 = 32, PIN_P2 = 33;      // analog sensors
const int PIN_LED = 4, PIN_OW = 15, PIN_ESTOP = 18;
const uint32_t PWM_FREQ = 20000; const uint8_t PWM_BITS = 10;
const int DUTY_MAX = 970;                               // ~95 %

enum Mode  { OFF, SHAM, CONTINUOUS, ASYNC, SYNC };
enum Trig  { T_INT, T_ECG, T_PRES };
enum Shape { SQUARE, HALFSINE };

// ---------- Parameters (serial-settable) ----------
Mode mode = OFF; Trig trig = T_INT; Shape shape = SQUARE;
float hrBpm = 72, hrvMs = 0;            // internal heart
float Bset = 30.0;                       // target field, mT
uint32_t delayMs = 80, widthMs = 250;    // pulse timing after R
float asyncHz = 1.3;                     // async control frequency
float Kp = 4.0, Ki = 150.0, ff = 12.0;   // PI gains, feed-forward (duty/mT)
float hallZeroMv = 1650, hallMvPerMt = 15.0;  // calibrate with gaussmeter
float T_MAX = 45.0; float pumpDuty = 0.8; uint32_t pumpSysMs = 300;
bool adapt = false;

// ---------- State ----------
uint32_t lastR = 0, nextIntBeat = 0, rrMs = 833, beat = 0, lastAsync = 0;
uint32_t lastIntR = 0;
float integ = 0, Bmeas = 0, P1 = 0, P2 = 0, Tcoil = 25, Tfluid = 25;
int duty = 0; bool fault = false, stimOn = false;
float ecgPeak = 300, ecgBase = 1000, pPrev = 0;
// extremum seeking
float metricSum = 0; int metricN = 0; float lastMean = NAN; int dir = 1;
const int ES_BEATS = 10, ES_STEP = 20;

OneWire ow(PIN_OW); DallasTemperature temps(&ow);

float ecgShape(float t) {                 // t in s relative to R
  auto g = [](float t, float m, float s, float a) { return a * expf(-0.5f * sq((t - m) / s)); };
  return g(t,-0.20,0.025,0.12) + g(t,-0.025,0.010,-0.10) + g(t,0,0.012,1.0)
       + g(t,0.025,0.010,-0.25) + g(t,0.30,0.050,0.30);
}
float mpxKpa(int pin) {                   // MPX5050GP through 2/3 divider
  float v = analogReadMilliVolts(pin) / 1000.0f / (2.0f / 3.0f);
  return (v / 5.0f - 0.04f) / 0.018f;
}
void onBeat(uint32_t now) {               // a new R-wave was detected
  if (now - lastR > 250) {                // refractory period
    if (lastR) rrMs = now - lastR;
    lastR = now; beat++;
  }
}
void setCoil(int d) {
  duty = constrain(d, 0, DUTY_MAX);
  ledcWrite(PIN_RPWM, fault ? 0 : duty); ledcWrite(PIN_LPWM, 0);
}

void setup() {
  Serial.begin(921600);
  pinMode(PIN_EN, OUTPUT); pinMode(PIN_LED, OUTPUT); pinMode(PIN_ESTOP, INPUT_PULLUP);
  ledcAttach(PIN_RPWM, PWM_FREQ, PWM_BITS); ledcAttach(PIN_LPWM, PWM_FREQ, PWM_BITS);
  ledcAttach(PIN_PUMP, 1000, 8);
  digitalWrite(PIN_EN, HIGH);
  temps.begin(); temps.setWaitForConversion(false); temps.requestTemperatures();
  Serial.println("t_ms,beat,mode,delay,stim,Bset,Bmeas,duty,P1_mmHg,P2_mmHg,Tcoil,Tfluid");
}

void handleSerial() {
  if (!Serial.available()) return;
  String c = Serial.readStringUntil('\n'); c.trim();
  String k = c.substring(0, c.indexOf(' ')); float v = c.substring(c.indexOf(' ') + 1).toFloat();
  if (k == "MODE") { String m = c.substring(5);
    mode = m == "SYNC" ? SYNC : m == "ASYNC" ? ASYNC : m == "CONT" ? CONTINUOUS : m == "SHAM" ? SHAM : OFF; }
  else if (k == "TRIG")  { String m = c.substring(5); trig = m == "ECG" ? T_ECG : m == "PRES" ? T_PRES : T_INT; }
  else if (k == "SHAPE") shape = c.endsWith("SINE") ? HALFSINE : SQUARE;
  else if (k == "B") Bset = constrain(v, 0, 60);
  else if (k == "DELAY") delayMs = v;  else if (k == "WIDTH") widthMs = v;
  else if (k == "HR") hrBpm = v;      else if (k == "HRV") hrvMs = v;
  else if (k == "ASYNC") asyncHz = v; else if (k == "ADAPT") adapt = v > 0;
  else if (k == "ZERO") hallZeroMv = analogReadMilliVolts(PIN_HALL);   // coil off!
  else if (k == "RESET") fault = false;
  else if (k == "M") {                 // per-beat response metric from the camera script
    metricSum += v; metricN++;
    if (adapt && mode == SYNC && metricN >= ES_BEATS) {
      float mean = metricSum / metricN;
      if (!isnan(lastMean) && mean < lastMean) dir = -dir;  // got worse -> reverse
      long d = (long)delayMs + dir * ES_STEP;
      delayMs = constrain(d, 0, (long)(rrMs - widthMs));
      lastMean = mean; metricSum = 0; metricN = 0;
    }
  }
}

void loop() {
  static uint32_t lastCtl = 0, lastLog = 0, lastT = 0;
  handleSerial();
  uint32_t nowUs = micros(); if (nowUs - lastCtl < 1000) return;   // 1 kHz loop
  float dt = (nowUs - lastCtl) * 1e-6f; lastCtl = nowUs; uint32_t now = millis();

  // ---- internal heart: synthetic ECG + pump ----
  if (now >= nextIntBeat) {
    lastIntR = now;
    float rr = 60000.0f / hrBpm + (hrvMs > 0 ? random(-hrvMs, hrvMs) : 0);
    nextIntBeat = now + (uint32_t)rr;
    if (trig == T_INT) onBeat(now);
  }
  float tR = (now - lastIntR) / 1000.0f; if (now + 250 > nextIntBeat) tR = -((nextIntBeat - now) / 1000.0f);
  dacWrite(PIN_ECG_DAC, constrain(80 + (int)(120 * ecgShape(tR)), 0, 255));
  ledcWrite(PIN_PUMP, (now - lastIntR) < pumpSysMs ? (int)(255 * pumpDuty) : 0);

  // ---- sensors ----
  Bmeas = (analogReadMilliVolts(PIN_HALL) - hallZeroMv) / hallMvPerMt;
  P1 = mpxKpa(PIN_P1) * 7.50062f; P2 = mpxKpa(PIN_P2) * 7.50062f;
  if (trig == T_ECG) {                  // simple adaptive-threshold R detector
    float x = analogReadMilliVolts(PIN_ECG_IN);
    ecgBase += 0.002f * (x - ecgBase); float y = x - ecgBase;
    ecgPeak = max(ecgPeak * 0.9995f, y);
    if (y > 0.6f * ecgPeak) onBeat(now);
  }
  if (trig == T_PRES) {                 // pressure upstroke (PPG-like)
    float dP = (P1 - pPrev) / dt; pPrev = P1;
    if (dP > 150.0f) onBeat(now);       // mmHg/s, tune to your loop
  }
  if (now - lastT > 1000) { lastT = now;
    Tcoil = temps.getTempCByIndex(0); Tfluid = temps.getTempCByIndex(1); temps.requestTemperatures(); }

  // ---- safety ----
  if (Tcoil > T_MAX || digitalRead(PIN_ESTOP) == LOW) fault = true;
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
  if (target <= 0 || fault) { integ = 0; setCoil(0); }
  else if (mode == SHAM) setCoil((int)(ff * target));
  else { float e = target - Bmeas; integ = constrain(integ + e * dt, -3, 3);
         setCoil((int)(ff * target + Kp * e + Ki * integ)); }

  // ---- logging at 200 Hz ----
  if (now - lastLog >= 5) { lastLog = now;
    Serial.printf("%lu,%lu,%d,%lu,%d,%.1f,%.1f,%d,%.1f,%.1f,%.1f,%.1f\n", now, beat, mode, delayMs,
                  stimOn, target, Bmeas, duty, P1, P2, Tcoil, Tfluid); }
}