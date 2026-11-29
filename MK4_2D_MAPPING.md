# MK-IV: 2D aerial mosaic laboratory

Uses existing .venv, OpenCV and NumPy. No COLMAP or Open3D. No changes to
the existing flight console or AI detection pipeline. Offline, authorized
static scenery only; no identifiable people or registration plates.

From Windows CMD:

    .venv\Scripts\python.exe -m unittest test_mapping2d -v
    mkdir recordings\map2d\input

Use a short downward-looking video with steady translation, fixed camera
orientation/height and overlapping textured static surfaces. An oblique
orbit around a tower is not suitable for this planar alignment prototype.

    .venv\Scripts\python.exe -m mapping2d.mosaic --video "recordings\map2d\input\sample.mp4" --static-test-scene

Open the printed map.html path in a browser with start "" "PATH".
No internet or local server is needed. Map uses natural image colors and
transparent areas for unseen coverage, plus zoom controls and a legend.
Output is under recordings/map2d/sessions, already excluded by recordings/
in .gitignore. No geographic coordinates, metric scale or north claim.

ORB + ratio test + RANSAC partial affine alignment. Alignment requires
sufficient spatially distributed inliers, caps sample count at 30 and
canvas dimensions at 4096. Preserves earlier imagery; adds uncovered
pixels. Not orthorectification; seams, drift and perspective artifacts
can occur. Rejected frames are logged. No live processing, location
tracking or AI map overlays in this milestone. Tests use synthetic texture;
actual Windows execution and imagery validation are required.
