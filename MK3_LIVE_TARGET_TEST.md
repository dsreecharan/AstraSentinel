# Live fictional target calibration

Reference: https://github.com/sm-junior0/Auto-Number-Plate-Recognition
The upstream README describes classical OpenCV geometry, fictional test
images, OCR and temporal CSV logging. It has no standard license file.
This independent calibration implementation copies none of its source.
It is not a complete ANPR integration.

The normal Flight Monitor launcher now offers LIVE TEST TARGET:
Off or Fictional marker test. This replaces the still-image launcher
in the main panel; the prior standalone inspection modules remain.
This mode uses the actual RTMP-fed YOLO frame, recognizes only a fixed
printed ArUco marker, and displays optical detection latency and the
exact-frame overlay in Combined sample. It uses CPU OpenCV, not
license_plate_detector.pt. No OCR, registration matching, tracking,
registration logs, or additional data export are provided.
Existing raw video, YOLO, Florence and CSV features are unchanged.
The new worker needs a compatible existing OpenCV ArUco API.

Windows CMD:
    .venv\Scripts\python.exe -m unittest test_live_target_test -v
    .venv\Scripts\python.exe live_target_test.py
    call "Run Integrated Flight Monitor.bat"

Print fictional_camera_target.png, use a controlled test area, connect
the camera and start YOLO. Select Fictional marker test and Combined
sample. Disable the test or stop AI/disconnect to clear the test result.
Hardware, GUI and live timing have not been validated here.
