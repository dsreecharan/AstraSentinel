# Flight Monitor — Integrated Operations Console

An additive release for the existing D:\FlightMonitor project. Extract the ZIP directly into that folder. Do not remove or overwrite the previous viewer, AI add-on, MediaMTX configuration, model weights, or .venv. Close any running Flight Monitor viewer before starting the integrated console. An existing standalone MediaMTX process can remain running.

## Start

In CMD at D:\FlightMonitor:

```
"Run Integrated Flight Monitor.bat"
```

Use Start server if no server is already listening on 1935. The server manager prefers the previous D:\DJI Proj\MediaMTX installation (if present), to reuse its firewall rule, otherwise it uses the existing project-local MediaMTX. The listener status only indicates that TCP port 1935 is open; successful video acquisition verifies the RTMP stream. If publishing fails with the project-local server, check the Windows Private network firewall rule for that executable. Do not disable the firewall.

Connect the PC to your phone hotspot, select the PC hotspot IPv4, copy the publishing URL, and start Custom RTMP in DJI GO 4. The reader always uses rtmp://127.0.0.1:1935/live/drone. Click Connect video. Once raw video is present, click Start AI detection. It is also possible to start AI first; it waits for fresh video.

Defaults: YOLO11s, CUDA GPU, 960, confidence 0.30, 30 FPS cap, FP32, people + vehicles. Your already installed PyTorch/Ultralytics and downloaded yolo11s.pt are reused. No new dependencies. YOLO11m and YOLOv8n are optional and may download weights if missing. FP16 is optional and requires benchmarking; stick to FP32 for the first flight test. Stop AI before changing model settings, then restart. Auto selects GPU if CUDA is available, CPU otherwise; explicit CUDA never silently falls back to CPU. FP16 is used only with CUDA.

## Features and semantics
- One FFmpeg reader, one independent detector worker, bounded latest-frame handoff.
- Raw video / AI overlay switch; AI boxes, class counts, and confidence scores refer to the same inferred frame. While AI is loading or no recent AI result is available, the console explicitly shows raw video. An annotated image can be older than the latest raw frame; local age is shown. AI results older than one second are not shown as live. Explicit frozen frames remain labeled frozen.
- Count is per displayed frame, not a unique-person/vehicle count over time. Top % is the highest score for that class in the displayed frame. All COCO objects is limited to the model's pretrained classes. People + vehicles includes person, bicycle, car, motorcycle, bus, truck, train, boat and airplane.
- Decoder FPS and AI FPS are observed rates; AI WORK ms includes prediction and annotation; local age begins when FFmpeg emits a decoded frame, not when the camera captures it. None of these is measured total flight latency.
- Snapshots save the displayed 1280x720 frame, with overlays only if the selected frame has them. No automatic recordings, identities, tracking, telemetry, maps, or flight controls.
- Server owned by the console can be stopped by it; externally started servers remain running. FFmpeg automatically reconnects, with compatibility fallback when low-latency mode receives no frames. Diagnostics saved in flight_monitor_diagnostics.log; Copy includes AI status. Keep the DJI RC / GO 4 as the primary piloting view.

## Tests

```
.venv\Scripts\python.exe -m unittest test_integrated_feed test_integrated_detection test_integrated_console -v
```

Seven tests passed in the development environment, including synthetic FFmpeg decoding, retries, mock detection lifecycle, and stale-result filtering. A separate Tk GUI smoke test passed on Linux with synthetic video and mock detections. The Windows GUI, actual YOLO integration and live drone behavior remain to be verified on your hardware. If anything fails, copy the diagnostics and share the message; previous launchers are unmodified.
