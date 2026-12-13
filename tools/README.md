# Analysis tools

```
pip install -r requirements.txt
```

## `diameter_tracker.py`
Tracks the outer diameter of a vessel in a camera or video stream with sub-pixel edge detection, and detects the stimulus LED in the frame so every sample is tagged with coil ON/OFF.

```
python diameter_tracker.py --src 0 --mm-per-px 0.0125 --port COM5
```
- `--src`: camera index or video file; `--mm-per-px`: scale from a ruler in the frame; `--port` (optional): ESP32 serial port, to send the per-beat response `M <dD_um>` for closed-loop delay adaptation.
- On start, draw a box around the vessel (vessel horizontal) and then around the LED.
- Output: `diameter.csv` with `t_s, frame, D_mm, led`.

## `dilation_to_profile.py`
Converts `diameter.csv` into inputs for `simulation/limb_sim.py`: averaged % dilation over one cardiac period aligned to the pulse, its peak and a first-order response time.

```
python dilation_to_profile.py diameter.csv --delay-ms 80 --rr-ms 833
python ../simulation/limb_sim.py --case pad --mode sync --profile-csv profile.csv --tau <printed tau>
```

## `bench_gui.py`
Desktop control panel for the controller (Tkinter + matplotlib): mode and trigger buttons, field / timing settings, live plots of field, coil current, pressures and load, CSV recording with sample metadata, and a **blinded randomised protocol runner**.

```
python bench_gui.py --port COM5 --protocol protocol_example.json
python bench_gui.py --port SIM        # practice without hardware
```
- `protocol_example.json`: baseline, then sham / time control / continuous / async / sync-systole / sync-diastole in a new random order in each block, with washouts. The conditions appear only as letter codes; the key is written to `runs/<session>_KEY.json`. Keep it from whoever scores the video until analysis is finished.
- The GUI owns the serial port. Run the camera tracker with `--udp 127.0.0.1:5005` and the GUI forwards each per-beat metric to the controller for delay adaptation.

![gui](../hardware/images/bench_gui.png)
