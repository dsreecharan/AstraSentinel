# MK-III — Experimental Florence-2 scene context

This branch starts at MK-III 68d2d45, not either SDK or the MK-II
completion branch. No changes to FFmpeg, model profiles, existing
analytics recording, CSV schema or session folder behavior.

Launch the normal integrated console, connect video, and open
**Scene context** in the Diagnostics toolbar. Click Start context
explicitly. The separate window reports broad, unverified categories
(sky, vegetation, built structures, road-like surface, water, indoor-like
setting), never raw captions, OCR, vehicle identifiers, individual
records or location inference. Categories are simple word matches from
a generated caption, not calibrated classifications. No suggestions
does not mean a scene is empty or safe.

The existing reader supplies only its latest frame; parent reduces
1280x720 RGB to 64x36 before sending pixels to a local subprocess in
the existing .venv-vlm. Coarse resolution reduces detail but is not
an anonymity guarantee. No raw caption leaves the worker, and the new
feature does not write frames, captions or results to disk. Existing
snapshot tools and aggregate recordings retain their prior behavior.
No registration or OCR tasks are used.

Worker starts only by explicit request, uses the pinned cached
Florence model and CUDA BF16 (FP32 fallback if unsupported), no
remote code, network model downloads or additional packages.
One request at a time, at least two seconds between submissions;
no queue. Old results are hidden after five seconds, after reader
attempt changes or when fresh video is unavailable. Stop, close
panel, disconnect and close console terminate the owned subprocess.
Startup timeout 90 seconds; request timeout 15 seconds while the
panel is open. Worker stderr is suppressed; failure is reported
generically in the panel, not as a reason to restart the feed.
The existing feed and detector do not depend on this process.

## Validation

From CMD in repository root:
```cmd
.venv\Scripts\python.exe -m unittest discover -v
"Run Integrated Flight Monitor.bat"
```

Expected 84 unit tests (76 expected on MK-III + 8 new). No model
inference or GUI acceptance test is performed by the new unit tests.
Validate live preview, start/stop context, stale feed handling, and
the existing analytics MP4/CSV session exports on Windows. Compare
decode and AI FPS before and after enabling context. Concurrent
GPU load and actual category accuracy remain unverified. Use a
controlled non-identifying scene for acceptance; no automatic
registration recognition is implemented. This is an experimental
feature, not a safety or incident decision system.
