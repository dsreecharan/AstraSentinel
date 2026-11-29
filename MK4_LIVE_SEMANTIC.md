# Live 2D semantic map (experimental)

Uses existing RTMP feed, no second connection, no GPS or 3D. Select 2D map
in the existing flight console. Model runs on CPU at most once per second
while selected. Existing YOLO is unchanged. If available, its exact source
frame is used and only whole-frame person/vehicle counts are displayed.
No individual markers, tracks or coordinate exports. Otherwise use raw
feed and mark YOLO counts unavailable. Environmental grid is camera-relative,
not a top-down conversion. No unobserved regions are inferred.

Existing .venv only. Check transformers first. If missing, preview and install:

    .venv\Scripts\python.exe -m pip install --dry-run transformers==5.24.1
    .venv\Scripts\python.exe -m pip install transformers==5.24.1

Do not proceed if resolver wants to change torch, numpy or OpenCV.
Download just the approved model artifacts before launching, using the
same revision as the worker:

    .venv\Scripts\python.exe -c "from huggingface_hub import snapshot_download; print(snapshot_download('nvidia/segformer-b0-finetuned-ade-512-512',revision='489d5cd',allow_patterns=['config.json','preprocessor_config.json','model.safetensors']))"

The model runs offline from cache. ADE20K is not aerial-specific; verify
accuracy with controlled footage and review model license before deployment.
Input is reduced to 160x90 and output to 16x9 environmental cells. Unknown,
uncertain and unsupported classes stay unclassified. CPU latency and
accuracy must be measured; stale samples are suppressed. No map persistence
or geographic registration. Existing snapshot button can save the rendered map.
Switch away and back to retry after a model error.

    .venv\Scripts\python.exe -m unittest test_semantic_map test_integrated_console -v
    .venv\Scripts\python.exe flight_console.py

Tests cover synthetic labels, rendering, aggregate counts and freshness.
Windows GUI, actual model load and inference are not yet validated.
