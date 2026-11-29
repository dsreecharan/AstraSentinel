# MK-IV-B: offline static-scene reconstruction

Separate from the working flight console. Use the existing .venv and the
locally extracted CUDA COLMAP 4.1.0.dev0 (5b76f53). No new installation.
Use authorized footage of static scenery with no identifiable people or plates.
Do not use this prototype for live target geolocation.

## Windows CMD

    cd /d D:\FlightMonitor
    .venv\Scripts\python.exe -m unittest test_geospatial_reconstruction -v
    mkdir recordings\geospatial\input

Copy a 30–60 second clip with textured surfaces, smooth translation and
overlap to recordings\geospatial\input\sample.mp4. Avoid pure rotation,
motion blur and moving subjects. Stop the existing inference application
before benchmarking to avoid GPU contention.

    .venv\Scripts\python.exe -m geospatial.reconstruct --video "recordings\geospatial\input\sample.mp4" --static-test-scene
    .venv\Scripts\python.exe -m geospatial.viewer

If GPU extraction or matching fails, preserve the logs and retry in a new
session using --cpu. Every session is distinct and ignored by Git. The
pipeline extracts 2 frames/s for at most 60 seconds by default, runs SIFT
extraction and sequential matching, incremental SfM and PLY export.
Bundle adjustment runs on CPU initially. Camera intrinsics are estimated,
not calibrated; only use a fixed camera/zoom configuration.

Outputs: images, database.db, sparse models, per-stage logs, cloud_N.ply,
pointcloud.ply and report.json. The default cloud is the model with the
most vertices, not necessarily the most accurate model. Inspect it before
using it. COLMAP models retain the estimated camera geometry; the viewer
currently displays only points. No metric scale, geographic registration,
dense mesh, live updates or detection fusion are implemented. No changes
to the main flight console or requirements files.

Tests cover option construction and PLY header parsing only. Actual
Windows/CUDA execution and reconstruction quality must be validated locally.
