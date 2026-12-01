# AstraSentinel

AstraSentinel is a Windows-based aerial perception workstation developed for [CipherCop 2026](https://www.ciphercop.net/), Track 1: Drone Surveillance & Geospatial Mapping. It receives live video from a DJI Mavic Air, performs local computer vision inference and presents frame-aligned observations through a desktop operations console.

The project began as a low-latency drone video monitor and evolved into a modular research platform for multi-model perception, session reporting and experimental mapping. The live video and object-detection pipeline is operational on the development workstation. Geospatial mapping remains a research objective rather than a completed capability.

## Repository status

| Branch | Role |
| --- | --- |
| [`main`](https://github.com/dsreecharan/AstraSentinel/tree/main) | Original integrated video and YOLO baseline; project documentation |
| [`release/astrasentinel-v1.0`](https://github.com/dsreecharan/AstraSentinel/tree/release/astrasentinel-v1.0) | Consolidated application checkpoint; recommended starting point for the extended console |
| [`feature/mk4-2d-mapping`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk4-2d-mapping) | Latest mapping experiment; not a replacement for the release |

The release branch preserves the integrated application before the MK-IV reconstruction and mapping experiments. Research branches are retained independently so that their results, dependencies and limitations remain reproducible. A branch being implemented does not mean that every feature on it has passed field validation.

## Application capabilities

The core application provides:

- Local RTMP reception from DJI GO 4 through MediaMTX, with FFmpeg decoding to 1280 × 720 RGB frames.
- Independent video and inference workers, bounded latest-frame buffering, reconnect handling and decoder diagnostics.
- CUDA-accelerated YOLO object detection, configurable model, confidence, inference resolution, precision and rate; CPU inference is also supported.
- Raw and annotated video, displayed-frame snapshots, class counts, confidence scores and live performance metrics.

The v1.0 checkpoint additionally includes:

- YOLO11 model selection, model-specific custom checkpoint support, Open Images V7 integration and experimental YOLO-World / combined perception modes.
- An optional Florence-2 secondary worker and sampled combined preview.
- Inline frame and session observations, timestamped session archives and CSV reporting.
- Separate controlled-image inspection and synthetic evaluation utilities, including a fictional optical target calibration mode.

Inference is local once the necessary packages and weights have been installed. Optional models are not all required for the normal YOLO workflow. The live application is a monitoring system; the pilot retains control through the DJI remote controller and DJI GO 4.

## Architecture

```mermaid
flowchart TD
    A["DJI Mavic Air / Remote Controller"] --> B["DJI GO 4"]
    B -->|"RTMP over private LAN"| C["MediaMTX"]
    C --> D["FFmpeg decoder"]
    D --> E["Latest decoded frame"]
    E --> F["Raw preview"]
    E --> G["YOLO / PyTorch CUDA"]
    G --> H["Frame-aligned inference result"]
    F --> I["Tkinter operations console"]
    H --> I
    H --> J["Session counters and CSV reporting"]
    H --> K["Optional Florence-2 worker"]
    K --> I
    E -.-> L["MK-IV semantic mapping experiment"]
    H -.-> L
    L -.-> I
```

The diagram represents the extended release and the optional MK-IV branch; the baseline on `main` does not contain all of these modules. A detector result retains the frame from which it was produced. The console rejects stale or mismatched results rather than displaying old annotations on a newer image. Optional workers reuse the existing feed rather than opening additional RTMP readers.

## Development branches

### Core application and perception

| Branch | Implementation | Status / evidence |
| --- | --- | --- |
| [`main`](https://github.com/dsreecharan/AstraSentinel/tree/main) | Integrated RTMP server management, decoding, YOLO inference, raw and annotated previews, snapshots, diagnostics and recovery. | Core pipeline demonstrated on the development workstation; baseline tests documented in [INTEGRATED_SETUP.md](https://github.com/dsreecharan/AstraSentinel/blob/main/INTEGRATED_SETUP.md). |
| [`feature/advanced-perception`](https://github.com/dsreecharan/AstraSentinel/tree/feature/advanced-perception) | Additional COCO profiles; YOLO-World traffic, infrastructure and hazard candidates; same-frame dual-model scheduling and overlapping detection suppression. | Implemented extension; hazard and open-vocabulary outputs are exploratory. [PHASE2.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/advanced-perception/PHASE2.md) |
| [`release/astrasentinel-v1.0`](https://github.com/dsreecharan/AstraSentinel/tree/release/astrasentinel-v1.0) | Consolidated model controls, optional secondary perception, inline observations, CSV reporting, local checkpoint utilities and controlled laboratories. | Preserved application checkpoint. Individual experimental capabilities retain their original validation limits. |

### MK-II — Controlled vision research

| Branch | Implementation | Status / evidence |
| --- | --- | --- |
| [`feature/mk2-plate-inspection`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk2-plate-inspection) | Separate still-image inspection interface, image quality screening and controlled inspection workflow. | Laboratory implementation; not live registration recognition. [MK2.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk2-plate-inspection/MK2.md) |
| [`feature/mk2-model-lab`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk2-model-lab) | Fixed fictional fixtures, detector evaluation, localization metrics and optional known-crop text evaluation. | Synthetic benchmark harness. [MK2_LAB.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk2-model-lab/MK2_LAB.md) |
| [`feature/local-vision-lab`](https://github.com/dsreecharan/AstraSentinel/tree/feature/local-vision-lab) | Isolated Florence-2 environment, vision-language smoke tests and comparative offline text recognition on fictional fixtures. | Local inference demonstrated within laboratory scope. [VLM_LAB.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/local-vision-lab/VLM_LAB.md) |
| [`feature/mk2-completion`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk2-completion) | Text-region, stress, repeatability and object-boundary experiments; consolidated acceptance report. | Research checkpoint; 72/72 tests reported at stage C4, but the physical plate localization objective was not met. [MK2_VALIDATION.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk2-completion/MK2_VALIDATION.md) |

### MK-III — Operational observations and secondary perception

| Branch | Implementation | Status / evidence |
| --- | --- | --- |
| [`feature/mk3-environmental-observations`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk3-environmental-observations) | Aggregate human and vehicle observations, sampled session totals, peak counts, reporting and timestamped session archives. | Implemented reporting checkpoint; aggregate counts are not unique individuals or vehicles. [MK3_REPORTING.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk3-environmental-observations/MK3_REPORTING.md) |
| [`feature/mk3-florence-integration`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk3-florence-integration) | Optional Florence-2 environmental context, exact-frame combined samples, inline observations, recording status, CSV-only monitoring and isolated synthetic demo recording. | Integrated experimental secondary perception. [MK3_SCENE_CONTEXT.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk3-florence-integration/MK3_SCENE_CONTEXT.md) |
| [`feature/florence-plate-preview`](https://github.com/dsreecharan/AstraSentinel/tree/feature/florence-plate-preview) | Candidate masking preview, controlled inspection utilities, fictional optical target test, custom/Open Images model controls and model-only console selection. | Experimental preview; not reliable anonymization or validated live registration recognition. [MK3_PLATE_MASK_PREVIEW.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/florence-plate-preview/MK3_PLATE_MASK_PREVIEW.md) · [MODEL_ONLY_CONTROLS.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/florence-plate-preview/MODEL_ONLY_CONTROLS.md) |

### MK-IV — Spatial and mapping research

| Branch | Implementation | Status / evidence |
| --- | --- | --- |
| [`feature/mk4-spatial-calibration`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk4-spatial-calibration) | Synthetic planar camera coverage, timestamp matching, telemetry quality checks, spatial visualization and historical aircraft instrument replay. | Simulation and replay laboratory; no validated live geographic registration. [MK4.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk4-spatial-calibration/MK4.md) · [MK4_REPLAY.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk4-spatial-calibration/MK4_REPLAY.md) |
| [`feature/mk4-winsdk-checkpoint`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk4-winsdk-checkpoint) | DJI Windows SDK build, deployment and activation checkpoint; credential-free source template. | Independent SDK feasibility work. No integrated live telemetry in the Python console. [winsdk/README.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk4-winsdk-checkpoint/winsdk/README.md) |
| [`feature/mk4-3d-reconstruction`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk4-3d-reconstruction) | Offline COLMAP sparse reconstruction, dense stereo, point-cloud fusion, surface mesh generation and Open3D viewing. | Sparse reconstruction demonstrated; dense processing was too slow for the intended live workflow. Archived research direction. [MK4_RECONSTRUCTION.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk4-3d-reconstruction/MK4_RECONSTRUCTION.md) · [MK4_DENSE.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk4-3d-reconstruction/MK4_DENSE.md) |
| [`feature/mk4-2d-mapping`](https://github.com/dsreecharan/AstraSentinel/tree/feature/mk4-2d-mapping) | Offline planar mosaic laboratory; live SegFormer semantic regions, contour rendering, dynamic legend, CUDA preference with CPU fallback and same-frame aggregate YOLO observations. | Model loading and early unit tests passed; visual mapping quality remains insufficient. Not an orthomosaic, surveyed map or geographic information system. [MK4_2D_MAPPING.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk4-2d-mapping/MK4_2D_MAPPING.md) · [MK4_LIVE_SEMANTIC.md](https://github.com/dsreecharan/AstraSentinel/blob/feature/mk4-2d-mapping/MK4_LIVE_SEMANTIC.md) |

## Getting started

### Reference development environment

| Component | Configuration |
| --- | --- |
| Operating system | Windows |
| Aircraft and mobile application | DJI Mavic Air (original), DJI GO 4 |
| GPU | NVIDIA GeForce RTX 5050 Laptop GPU, 8 GB VRAM |
| Python | 3.11 |
| PyTorch / Torchvision | 2.11.0 / 0.26.0, CUDA 12.8 builds |
| Ultralytics | 8.4.220 |
| OpenCV / NumPy | 5.1.0 / 2.4.6 |
| Video transport | MediaMTX, RTMP, FFmpeg |
| Desktop UI | Tkinter, Pillow |
| Default detector | YOLO11s |

### Installation

For a fresh Windows checkout, use Command Prompt:

```cmd
git clone --branch release/astrasentinel-v1.0 https://github.com/dsreecharan/AstraSentinel.git
cd AstraSentinel
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe check_gpu.py
```

If an existing environment already works, reuse it. The dependency lock records the reference Windows setup and is not a portable Linux/macOS lock. Select a compatible PyTorch build for other GPU hardware using the [official installation guide](https://pytorch.org/get-started/locally/).

Install [FFmpeg](https://ffmpeg.org/download.html) and ensure it is on PATH. Obtain the Windows AMD64 [MediaMTX executable](https://github.com/bluenviron/mediamtx/releases) separately and place it in `MediaMTX/` alongside the supplied configuration. Download the trusted primary checkpoint with:

```cmd
.venv\Scripts\python.exe -c "from ultralytics import YOLO; YOLO('yolo11s.pt')"
```

For the optional Florence-2 worker, follow the branch-specific [VLM_LAB.md](https://github.com/dsreecharan/AstraSentinel/blob/release/astrasentinel-v1.0/VLM_LAB.md). Its isolated environment is not necessary for normal video and YOLO operation. Other optional research dependencies are documented in their respective branches.

### Launch and connect

```cmd
.venv\Scripts\python.exe flight_console.py
```

1. Connect the aircraft and remote controller to DJI GO 4.
2. Connect the phone and PC to a trusted private network or hotspot.
3. Start MediaMTX in the console and select the PC's reachable IPv4 address.
4. Copy the publishing URL into the custom RTMP streaming option in DJI GO 4.
5. Select **Connect video**, verify the raw feed, then select **Start AI detection**.

| Endpoint | Address |
| --- | --- |
| DJI GO 4 publishing URL | `rtmp://PC_IP:1935/live/drone` |
| Local FFmpeg reader | `rtmp://127.0.0.1:1935/live/drone` |

Replace `PC_IP` with the actual reachable PC address. If needed, permit MediaMTX inbound TCP 1935 through Windows Firewall on the trusted private network. The supplied configuration is not an authenticated public streaming service; do not expose it to the internet.

### Testing

Run the regression suite from the selected branch:

```cmd
.venv\Scripts\python.exe -m unittest discover -v
```

For the common baseline only:

```cmd
.venv\Scripts\python.exe -m unittest test_integrated_feed test_integrated_detection test_integrated_console -v
```

A successful synthetic or mocked test verifies the tested logic, not operational accuracy. Model inference, driver compatibility and actual live-stream behavior must be assessed separately on the target workstation.

## Validation and performance

The baseline README recorded a standalone YOLO11s FP32 benchmark on the RTX 5050, inference size 960, batch size 1, using a synthetic 1280 × 720 frame and ten post-warm-up predictions.

| Metric | Recorded result |
| --- | ---: |
| Mean inference | 7.86 ms |
| Inference range | 6.85–10.11 ms |
| Mean preprocessing | 2.34 ms |
| Mean postprocessing | 0.40 ms |

These are model timings on synthetic input, not total camera-to-display latency or field detection accuracy. Decoder FPS, AI FPS and local frame age in the console are measured at different stages. Local frame age begins at decoded-frame receipt, not aircraft exposure.

Other recorded evidence includes the MK-II synthetic laboratory regression results, a successful SegFormer weight integrity check and offline inference smoke test, and five passing initial semantic-map/console tests on Windows. Later mapping changes and CUDA performance have not been independently benchmarked for this README. No full-application certification or real-world mapping accuracy is claimed.

## Source organization

The common entry points are present on the baseline and the extended release; additional modules depend on the selected branch.

```text
flight_console.py          Desktop application and view management
integrated_feed.py         FFmpeg decoding and frame lifecycle
integrated_server.py       MediaMTX lifecycle and network configuration
integrated_detection.py    Model inference and frame annotations
check_gpu.py               CUDA diagnostics
MediaMTX/                  Streaming configuration
requirements*.txt         Dependency specifications

# Extended release
perception_profiles.py     Model vocabulary and inference profiles
perception_fusion.py       Same-frame multi-model perception
florence_overlay.py        Optional secondary preview
session_counter.py         Aggregate observations
session_archive.py         Local session lifecycle
session_reporting.py       CSV reporting

# MK-IV research branches
spatial_lab.py             Synthetic spatial calibration
winsdk/                    Windows SDK checkpoint
geospatial/                Offline 3D reconstruction
mapping2d/                 Mosaic and semantic-map experiments
```

Model weights, virtual environments, recordings and local credentials are intentionally excluded from the repository. See the selected branch's documentation before installing optional components.

## Mapping direction

The intended mapping interface is a locally generated, Google Maps-inspired representation of observed environmental features, including roads, buildings and vegetation, with aggregate human and vehicle observations from the existing AI pipeline. The current semantic map is camera-relative. RTMP does not supply verified synchronized aircraft position and camera orientation, and a segmentation mask is not a surveyed overhead map.

Remaining engineering work includes suitable aerial validation footage, camera calibration, overhead geometry, reliable static-scene registration and accumulation, and an interactive cartographic interface. The existing application remains usable independently of this work.

## Operational scope and licensing

AstraSentinel is a research and development prototype, not a certified flight-control, emergency-response, identification or navigation system. Model outputs are candidate observations and require human verification. Session counts represent repeated sampled detections rather than unique individuals or vehicles. Use authorized imagery, minimize identifiable-data retention, and do not rely on experimental candidate masking to anonymize footage.

The repository uses [Python](https://www.python.org/), [PyTorch](https://pytorch.org/), [Ultralytics](https://github.com/ultralytics/ultralytics), [OpenCV](https://opencv.org/), [FFmpeg](https://ffmpeg.org/), [MediaMTX](https://github.com/bluenviron/mediamtx), [Pillow](https://python-pillow.org/) and optional [Transformers](https://github.com/huggingface/transformers) components. Third-party components and model checkpoints retain their respective licenses. Review those terms, including [Ultralytics licensing](https://www.ultralytics.com/license), before redistribution or commercial deployment. A separate project-level license has not been declared; public repository visibility does not grant an open-source license.
