# sync-pemf-hemodynamics

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25012083.svg)](https://doi.org/10.5281/zenodo.25012083)

Cardiac-synchronised pulsed electromagnetic field (PEMF, 10–50 mT) therapy for peripheral circulatory disease: hemodynamic simulation, ESP32 bench firmware and vessel-diameter analysis tools.

> **Scope.** The simulation does **not** predict what a magnetic field does to a vessel. It takes the vessel dilation that is *measured* on the bench (ex-vivo arteries) as input and computes what that dilation does to blood flow, pressure, vascular resistance and wall shear stress in a healthy and a stenosed leg.

## Repository layout

| Folder | What it is |
|---|---|
| [`simulation/`](simulation/) | 0D (lumped RLC) model of the lower-limb arterial tree in Python, with a peripheral-arterial-disease (SFA stenosis) case, all study figures, an Arabic step-by-step guide and a methods text for the paper |
| [`firmware/`](firmware/) | ESP32 bench controller: BTS7960 H-bridge coil drive with Hall-sensor PI field control, synthetic ECG / ECG / pressure triggering, SYNC / ASYNC / CONTINUOUS / SHAM modes, safety cut-offs, 200 Hz CSV logging, optional extremum-seeking delay adaptation |
| [`tools/`](tools/) | `diameter_tracker.py` (camera-based sub-pixel vessel diameter tracking, closes the loop with the ESP32) and `dilation_to_profile.py` (turns the tracker output into inputs for the simulation) |

## Workflow

```
ESP32 firmware ──drives coils, logs B(t), pressure──┐
        ▲                                           │
        │  per-beat response "M <dD_um>"            ▼
tools/diameter_tracker.py  ── diameter.csv ──> tools/dilation_to_profile.py
                                                   │  peak dilation %, tau, profile.csv
                                                   ▼
                                simulation/limb_sim.py  (flow, pressure, resistance, WSS)
```

## Quick start (simulation)

```
cd simulation
pip install -r requirements.txt
python limb_sim.py --case pad --dilation 10 --mode sync --phase 0.25
python run_study.py            # regenerates every figure in simulation/results/ (~2 min)
```

Full guide in Arabic: [`simulation/README_AR.md`](simulation/README_AR.md). Methods text for the manuscript: [`simulation/METHODS_EN.md`](simulation/METHODS_EN.md).

## Main simulation findings (default parameters)

- A sustained 10 % arteriolar dilation lowers calf vascular resistance by 29 % and raises calf flow by 40 % (healthy) and 30 % (75 % SFA stenosis).
- In the stenosed leg, ankle systolic pressure falls by 8 %, because the extra flow increases the pressure drop across the stenosis.
- For a per-beat dilation pulse, systolic timing is best, but the gain over random timing is small in the stenosed leg (5.2 % vs 4.8 %) and fades when the vessel needs more than about 0.5 s to respond. The bench experiment should therefore measure both the dilation amplitude and its response time.

## خلاصة بالعربية

هذا المستودع يجمع: نموذج محاكاة لتدفق الدم في الساق (سليمة ومصابة بتضيق) يأخذ نسبة توسع الأوعية المقاسة مخبرياً كمدخل، والبرنامج الثابت لـ ESP32 الذي يشغّل الملفات المغناطيسية بالتزامن مع نبض القلب، وأدوات Python لقياس قطر الوعاء بالكاميرا وتحويل القياس إلى مدخلات للمحاكاة. دليل التشغيل خطوة بخطوة في `simulation/README_AR.md`.

## Design document

Bench prototype and ex-vivo validation plan: https://claude.ai/artifact/34mbhpcS8h7H8mLvcrisjY

## How to cite

Citation metadata is in [`CITATION.cff`](CITATION.cff) (GitHub shows a "Cite this repository" button) and [`.zenodo.json`](.zenodo.json) (used by Zenodo when a GitHub release is archived). Archived on Zenodo: [doi:10.5281/zenodo.25012083](https://doi.org/10.5281/zenodo.25012083).

## License

MIT, see [`LICENSE`](LICENSE).
