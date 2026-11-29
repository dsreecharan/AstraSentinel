# MK-IV-C: dense static-scene reconstruction

Reuse the existing sparse session and its original images and camera model.
Do not delete the session. Use only authorized static-scene footage without
identifiable subjects. Offline processing only, no target geolocation.
Stop the AI console during the initial GPU benchmark.

Windows CMD, from repository root:

    .venv\Scripts\python.exe -m unittest test_geospatial_dense -v
    .venv\Scripts\python.exe -m geospatial.dense --static-test-scene
    .venv\Scripts\python.exe -m geospatial.dense_viewer
    .venv\Scripts\python.exe -m geospatial.dense_viewer --cloud

Defaults: 960 pixels maximum dimension, 10 source images, geometric depth
consistency, GPU index 0, 4 GB cache parameter, Poisson depth 10.
Cache is not a GPU memory limit. Actual memory consumption depends on data.
If needed, retry in a new workspace with --size 640 --sources 5 --cache 2.
Choose a specific sparse session with --session PATH. Default is latest complete.
Each attempt creates a separate dense workspace, report and stage logs.
No sparse files are overwritten.

Optional --texture exports COLMAP's mesh and atlas into textured/.
The Open3D viewer displays the vertex-colored Poisson mesh or dense cloud,
not the optional atlas; texture format/rendering has not been validated.
Dense reconstruction may fail on low overlap, blur or poor sparse geometry.
Poisson may invent surfaces across holes; inspect outputs critically.
The model is not geographically anchored or metric scaled. No live updates.
Tests cover command construction only; run locally on Windows.
