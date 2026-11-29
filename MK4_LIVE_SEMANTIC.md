# Live 2D semantic map (experimental)

Uses existing RTMP feed, no second connection, no GPS or 3D. Select 2D map
in the existing flight console. Model prefers CUDA:0 FP32 at a maximum target rate of two samples per second
while selected. CPU fallback targets one sample per second. A 1 GiB free VRAM
check is a heuristic, not a reservation. CUDA OOM falls back to CPU until
console restart. OpenCV/Pillow drawing remains CPU. Existing YOLO is unchanged. If available, its exact source
frame is used and only whole-frame person/vehicle counts are displayed.
No individual markers, tracks or coordinate exports. Otherwise use raw
feed and mark YOLO counts unavailable. Environmental cartography is camera-relative,
not a top-down conversion. No unobserved regions are inferred.

Existing .venv only. Check transformers first. If missing, preview and install:

    .venv\Scripts\python.exe -m pip install --dry-run transformers==5.24.1
    .venv\Scripts\python.exe -m pip install transformers==5.24.1

Do not proceed if resolver wants to change torch, numpy or OpenCV.
Download just the approved model artifacts before launching, using the
same revision as the worker:

    .venv\Scripts\python.exe -m mapping2d.setup_model
    .venv\Scripts\python.exe -m mapping2d.setup_model --check-only

The model runs offline from models/segformer-b0, using the full pinned revision.
Setup verifies the weights checksum and performs a synthetic-frame smoke test. ADE20K is not aerial-specific; verify
accuracy with controlled footage and review model license before deployment.
Input is reduced to 320x180 and preprocessed at 512x288 to preserve aspect ratio.
Output is 80x45 environmental cells, rendered as contiguous colored regions with
simplified contour outlines in a light cartographic palette. Added walls,
barriers, floors and ceilings for indoor tests. Only static environmental
labels above confidence .40 with 60% cell support and at least six connected
cells are rendered. Unknown holes remain unclassified. No new dependencies.
Percentages describe image-region coverage, not real land area. CUDA/CPU latency and
accuracy must be measured; stale samples are suppressed. No map persistence
or geographic registration. Existing snapshot button can save the rendered map.
Switch away and back to retry after a model error.

    .venv\Scripts\python.exe -m unittest test_semantic_map test_integrated_console -v
    .venv\Scripts\python.exe flight_console.py

Tests cover synthetic labels, rendering, aggregate counts and freshness.
CUDA and updated rendering require local validation. --check-only prints
actual device and warmed timing; --check-only --cpu provides a CPU comparison.
The same-frame YOLO result is reused, not run again. Whole-frame environmental
category overlap is reported only where YOLO supplies supported static labels;
this is corroboration, not a measured accuracy score or a geometry correction.
No individual location markers or tracks.
