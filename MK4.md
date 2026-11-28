# MK-IV: synthetic spatial calibration baseline

MK-III remains unchanged at 68d2d45 on its own branch. This laboratory adds no live video, real telemetry, external inputs, geographic target projection or flight control. It demonstrates camera coverage on a fictional flat local plane and timestamp matching on simulated samples. Use it to understand coordinate conventions and validate mathematical assumptions before real calibration.

Run from the existing Windows environment:

```cmd
.venv\Scripts\python.exe -m unittest discover -v
.venv\Scripts\python.exe spatial_lab.py
.venv\Scripts\python.exe spatial_viewer.py
```

Camera heading is clockwise from synthetic north. Depression is positive down from horizon; 90 degrees is nadir. Pinhole, zero roll, 16:9 default, no lens distortion or terrain relief. Horizontal FOV 70 degrees is an illustrative input, not a measured Mavic Air specification. The plane is fictional, not GPS or terrain. Reject footprints with any corner at or above horizon; near-horizon values can be large and should not be interpreted as operational coverage. Timing uses one simulated clock, rejects gaps exceeding 100 ms by default, and does not establish synchronization of actual RTMP and telemetry. Ten additional unit tests.

## DJI compatibility investigation

Original Mavic Air is listed in DJI legacy Mobile SDK documentation:
https://developer.dji.com/mobile-sdk/documentation/introduction/product_introduction.html
https://developer.dji.com/mobile-sdk-v4
https://github.com/dji-sdk/Mobile-SDK-Android

MSDK v4 is the candidate, not v5. Android app registration, USB access, current Android compatibility, aircraft firmware and read-only telemetry callbacks require physical device tests. Do not assume a second app can access the controller concurrently with DJI GO 4. Keep RC and DJI GO 4 as the working flight setup. The PC's RTMP video reception clock is not an aircraft capture clock; no GPS/attitude metadata has been verified in it.

Next engineering steps: verify available aircraft state at rest, establish time/reference datum and orientation conventions, calibrate camera on a controlled test site, then validate map registration for environmental context. No claim of real-world geolocation precision, live telemetry availability or operational map integration.
