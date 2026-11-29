"""Offline, local-coordinate sparse reconstruction of a static test scene."""
import argparse
import datetime as dt
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
SESSIONS = ROOT / "recordings" / "geospatial" / "sessions"
COLMAP = ROOT / "tools" / "COLMAP" / "bin" / "colmap.exe"


def run(command, log, env=None):
    command = [str(x) for x in command]
    print("\n>>>", subprocess.list2cmdline(command), flush=True)
    with log.open("w", encoding="utf-8") as out:
        out.write(subprocess.list2cmdline(command) + "\n")
        with subprocess.Popen(command, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True,
                              encoding="utf-8", errors="replace", env=env) as proc:
            for line in proc.stdout:
                print(line, end="", flush=True)
                out.write(line)
            if proc.wait():
                raise RuntimeError(f"Command failed ({proc.returncode}); see {log}")


def colmap_env(exe):
    env = os.environ.copy()
    env["PATH"] = str(exe.parent) + os.pathsep + env.get("PATH", "")
    plugins = exe.parent.parent / "plugins"
    if plugins.is_dir():
        env["QT_PLUGIN_PATH"] = str(plugins)
    return env


def ply_vertices(path):
    """Read only the PLY header; support ASCII and binary PLY."""
    with path.open("rb") as f:
        if f.readline().strip() != b"ply":
            raise ValueError(f"Invalid PLY: {path}")
        count = None
        for _ in range(1000):
            line = f.readline(4096).strip()
            if line.startswith(b"element vertex "):
                count = int(line.split()[2])
            if line == b"end_header":
                if count is None or count < 0:
                    raise ValueError(f"Missing vertex count: {path}")
                return count
            if not line:
                break
    raise ValueError(f"Incomplete PLY header: {path}")


def feature_args(exe, database, images, gpu):
    return [exe, "feature_extractor", "--database_path", database,
            "--image_path", images, "--ImageReader.single_camera", "1",
            "--ImageReader.camera_model", "SIMPLE_RADIAL",
            "--FeatureExtraction.type", "SIFT",
            "--FeatureExtraction.use_gpu", str(int(gpu)),
            "--FeatureExtraction.max_image_size", "1280",
            "--SiftExtraction.max_num_features", "4096"]


def matching_args(exe, database, gpu):
    return [exe, "sequential_matcher", "--database_path", database,
            "--FeatureMatching.type", "SIFT_BRUTEFORCE",
            "--FeatureMatching.use_gpu", str(int(gpu)),
            "--SequentialMatching.overlap", "10",
            "--SequentialMatching.loop_detection", "0"]


def reconstruct(args):
    video = Path(args.video).resolve()
    exe = Path(args.colmap).resolve()
    ffmpeg = shutil.which("ffmpeg")
    if not video.is_file():
        raise ValueError("Input must be an existing local video file.")
    if not exe.is_file():
        raise ValueError(f"COLMAP not found: {exe}")
    if not ffmpeg:
        raise ValueError("FFmpeg not found on PATH.")
    if not (math.isfinite(args.fps) and 0.25 <= args.fps <= 4):
        raise ValueError("FPS must be between 0.25 and 4.")
    if not (math.isfinite(args.seconds) and 5 <= args.seconds <= 120):
        raise ValueError("Duration must be between 5 and 120 seconds.")
    if not args.static_test_scene:
        raise ValueError("Use authorized static-scene footage without identifiable people or plates; confirm --static-test-scene.")
    session = SESSIONS / dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    images = session / "images"
    sparse = session / "sparse"
    logs = session / "logs"
    for folder in (images, sparse, logs):
        folder.mkdir(parents=True, exist_ok=False)
    database = session / "database.db"
    report = {"status": "running", "coordinate_system": "local_arbitrary_scale",
              "fps": args.fps, "max_seconds": args.seconds,
              "gpu_requested": not args.cpu, "models": []}
    start = time.monotonic()
    def save():
        report["elapsed_seconds"] = round(time.monotonic() - start, 2)
        (session / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    save()
    print(f"Session: {session}", flush=True)
    try:
        run([ffmpeg, "-hide_banner", "-nostdin", "-n", "-i", video,
             "-t", str(args.seconds), "-map", "0:v:0", "-an",
             "-vf", f"fps={args.fps},scale=w='min(1280,iw)':h=-2",
             "-q:v", "3", images / "frame_%06d.jpg"], logs / "01_frames.log")
        count = len(list(images.glob("frame_*.jpg")))
        report["keyframes"] = count
        if count < 10:
            raise RuntimeError(f"Only {count} frames; use a longer overlapping static-scene clip.")
        env = colmap_env(exe)
        run(feature_args(exe, database, images, not args.cpu),
            logs / "02_features.log", env)
        run(matching_args(exe, database, not args.cpu),
            logs / "03_matching.log", env)
        run([exe, "mapper", "--database_path", database, "--image_path", images,
             "--output_path", sparse, "--Mapper.ba_use_gpu", "0"],
            logs / "04_mapper.log", env)
        for model in sorted(sparse.iterdir()):
            if not model.is_dir() or not (model / "points3D.bin").is_file():
                continue
            ply = session / f"cloud_{model.name}.ply"
            run([exe, "model_converter", "--input_path", model,
                 "--output_path", ply, "--output_type", "PLY"],
                logs / f"05_export_{model.name}.log", env)
            vertices = ply_vertices(ply)
            report["models"].append({"model": model.name, "vertices": vertices,
                                     "ply": ply.name})
        valid = [m for m in report["models"] if m["vertices"] > 0]
        if not valid:
            raise RuntimeError("No nonempty reconstruction. Try footage with texture, translation and overlap.")
        best = max(valid, key=lambda m: m["vertices"])
        report["selected_model"] = best
        shutil.copyfile(session / best["ply"], session / "pointcloud.ply")
        report["status"] = "complete"
        print(f"\nPoint cloud: {session / 'pointcloud.ply'}")
        print(f"Vertices: {best['vertices']} (largest cloud, not a quality guarantee)")
    except (Exception, KeyboardInterrupt) as exc:
        report["status"] = "failed"
        report["error"] = str(exc) or type(exc).__name__
        raise
    finally:
        save()
    return session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", required=True)
    parser.add_argument("--colmap", default=str(COLMAP))
    parser.add_argument("--fps", type=float, default=2)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--cpu", action="store_true", help="CPU feature extraction and matching")
    parser.add_argument("--static-test-scene", action="store_true",
                        help="Confirm authorized static scene with no identifiable subjects")
    args = parser.parse_args()
    try:
        reconstruct(args)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
