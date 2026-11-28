# AstraSentinel

**Real-time aerial perception for emergency response and traffic situational awareness.**

AstraSentinel turns a live drone camera feed into a local, GPU-accelerated computer vision workspace. It combines low-latency video acquisition, object detection and an operator console designed to help responders understand what is visible in an area.

Developed for [CipherCop 2026](https://www.ciphercop.net/) — Track 1: Drone Surveillance & Geospatial Mapping.

The current implementation focuses on the perception layer. Geospatial projection and additional recognition capabilities are subsequent development milestones, not features of the current release.

## Capabilities

- **Live video** — DJI GO 4 publishes an RTMP stream to a local MediaMTX server; FFmpeg decodes the video for display and inference.
- **Object detection** — YOLO11 detects people, vehicles and other supported COCO objects, with bounding boxes, confidence scores and per-frame class counts.
- **Local GPU inference** — CUDA acceleration through PyTorch, with an explicit CPU option and configurable model, resolution, confidence threshold, precision and inference rate.
- **Operator console** — switch between raw and annotated video, freeze a frame, capture snapshots and inspect live performance metrics.
- **Connection recovery** — automatic reader reconnection, decoder compatibility fallback and diagnostic logging.

Inference runs locally. Once dependencies and model weights are installed, video processing does not require a cloud inference service.

## Architecture

~~~mermaid
flowchart TD
    A[DJI Mavic Air] --> B[Remote controller / DJI GO 4]
    B -->|RTMP over local network| C[MediaMTX]
    C --> D[FFmpeg decoder]
    D --> E[Latest-frame buffer]
    E --> F[Raw video]
    E --> G[YOLO / PyTorch CUDA]
    G --> H[Frame-aligned detections]
    F --> I[Tkinter operations console]
    H --> I
~~~

Video acquisition and inference run in independent workers. The detector consumes the most recent available frame rather than building an unbounded queue. Each annotated result retains its source frame, so bounding boxes and counts remain aligned with the image being displayed. Stale results are suppressed during connection loss or slow inference.

## Getting started

### Requirements

The reference environment is Windows 11 with Python 3.11, FFmpeg, MediaMTX and an NVIDIA CUDA-capable GPU. CPU inference is available, but its performance has not been benchmarked.

| Component | Reference configuration |
| --- | --- |
| Drone | Original DJI Mavic Air, DJI GO 4 |
| Video input | RTMP / H.264, 1280 × 720 decoded frames |
| GPU | NVIDIA GeForce RTX 5050 Laptop GPU, 8 GB VRAM |
| Python | 3.11 |
| PyTorch / Torchvision | 2.11.0 / 0.26.0, CUDA 12.8 builds |
| Ultralytics | 8.4.220 |
| Primary model | YOLO11s |

### Install

Run the following commands in Windows Command Prompt. Skip installation if you already have a working AstraSentinel environment.

~~~cmd
git clone https://github.com/dsreecharan/AstraSentinel.git
cd AstraSentinel
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe check_gpu.py
~~~

Use the CUDA build appropriate for your hardware and driver if they differ from the reference environment. The lock file records the tested Windows Python environment; it is not a cross-platform lock file. See [PyTorch installation instructions](https://pytorch.org/get-started/locally/) for alternatives. The existing Setup.bat installs the base GUI dependencies only.

Install FFmpeg if it is not already available:

~~~cmd
winget install --id Gyan.FFmpeg -e
~~~

Download the Windows AMD64 build of [MediaMTX](https://github.com/bluenviron/mediamtx/releases) (the reference version is v1.21.4). Place mediamtx.exe in the repository's MediaMTX directory, retaining the supplied drone.yml configuration. Verify FFmpeg is on PATH in a fresh terminal.

Download the primary and lightweight detection models:

~~~cmd
.venv\Scripts\python.exe -c "from ultralytics import YOLO; YOLO('yolo11s.pt'); YOLO('yolo11n.pt')"
~~~

The virtual environment, model weights and streaming executable are deliberately excluded from Git.

### Run

~~~cmd
"Run Integrated Flight Monitor.bat"
~~~

1. Connect the drone and remote controller to DJI GO 4.
2. Connect the PC and phone through a private local network or the phone's hotspot.
3. Start the MediaMTX server in the console, select the PC's local IPv4 address and copy the publishing URL.
4. In DJI GO 4, start Custom RTMP streaming using that URL.
5. Select **Connect video** and verify the raw feed.
6. Select **Start AI detection** and switch to **AI overlay**.

The phone publishes to an address of the form rtmp://PC_IP:1935/live/drone. The local decoder reads rtmp://127.0.0.1:1935/live/drone. Replace PC_IP with the actual reachable IPv4 address shown in the console.

Allow inbound TCP 1935 for the MediaMTX executable on the trusted private network if Windows Firewall blocks the stream. The supplied server configuration does not authenticate publishers; keep it on an isolated, trusted network and do not expose the port to the internet.

## Inference configuration

| Setting | Default |
| --- | --- |
| Model | YOLO11s |
| Device | CUDA GPU |
| Inference size | 960 |
| Confidence threshold | 0.30 |
| Inference rate cap | 30 FPS |
| Precision | FP32 |
| Classes | People + vehicles |

YOLO11n, YOLO11m and YOLOv8n are alternative model selections. Optional weights may be downloaded on first use. Stop detection before changing settings. FP16 is optional and requires CUDA; the reference benchmark uses FP32. All COCO objects mode enables the selected pretrained model's full class vocabulary, not arbitrary object recognition.

## Performance

Measured on the RTX 5050 Laptop GPU using YOLO11s at inference size 960, batch size 1, on a synthetic 1280 × 720 frame. Ten predictions were measured after an initial warm-up.

| Metric | Observed result |
| --- | ---: |
| Mean inference | 7.86 ms |
| Inference range | 6.85–10.11 ms |
| Mean preprocessing | 2.34 ms |
| Mean postprocessing | 0.40 ms |

These measurements characterize the standalone model on a blank input. They do not establish live-stream throughput, end-to-end latency or detection accuracy in real aerial scenes.

The console reports observed decoder and inference rates, prediction-and-annotation time and local frame age. Local frame age starts at decoded-frame receipt, not camera exposure. Counts are per displayed frame; they are not unique object counts across a session.

## Source layout

~~~text
AstraSentinel/
├── flight_console.py          Desktop operations console
├── integrated_feed.py         FFmpeg acquisition and recovery
├── integrated_detection.py    YOLO inference and annotation
├── integrated_server.py       MediaMTX lifecycle and network discovery
├── check_gpu.py               CUDA diagnostics
├── MediaMTX/                  Streaming configuration
├── requirements*.txt          Dependencies and reference versions
├── test_integrated_*.py       Component and integration tests
└── INTEGRATED_SETUP.md        Detailed operating notes
~~~

### Tests

~~~cmd
.venv\Scripts\python.exe -m unittest test_integrated_feed test_integrated_detection test_integrated_console -v
~~~

The tests cover decoder behavior, synthetic video, mocked inference and stale-result filtering. The development tests and standalone CUDA inference have passed; full integrated live-drone validation on Windows remains a separate acceptance test.

## Development status

The baseline supports local drone video reception and general object perception. [Advanced perception (PR #1)](https://github.com/dsreecharan/AstraSentinel/pull/1) introduces experimental traffic and hazard profiles and a controlled still-image number-plate demonstration on a separate branch.

Future work includes validation against aerial imagery, aggregate crowd and traffic analytics, telemetry acquisition, calibrated geospatial projection and map visualization. Face processing is not implemented in the baseline. The present RTMP stream carries video, not structured aircraft GPS or camera orientation, so the application cannot reliably assign real-world coordinates to detections yet.

## Operational boundaries

AstraSentinel is a development prototype, not a certified emergency response or flight-control system. Keep DJI GO 4 and the physical controller as the primary piloting interface. Treat model outputs as observations requiring human verification, especially for distant or occluded objects. Use authorized imagery and minimize retention of identifiable data.

## Dependencies and licensing

Built with [Python](https://www.python.org/), [PyTorch](https://pytorch.org/), [Ultralytics](https://github.com/ultralytics/ultralytics), [FFmpeg](https://ffmpeg.org/), [MediaMTX](https://github.com/bluenviron/mediamtx) and [Pillow](https://python-pillow.org/).

Third-party components retain their respective licenses. Review [Ultralytics licensing](https://www.ultralytics.com/license) before redistribution or commercial deployment. The MediaMTX license is included in its directory. No separate project-level license has been declared.

---

AstraSentinel · CipherCop 2026 · Drone Surveillance & Geospatial Mapping
