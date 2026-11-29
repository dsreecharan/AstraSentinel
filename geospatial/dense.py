"""Offline dense reconstruction and meshing of an existing static-scene session."""
import argparse
import datetime as dt
import json
from pathlib import Path
import sys
import time

from .reconstruct import COLMAP, SESSIONS, colmap_env, ply_vertices, run


def select_session(explicit=None):
    candidates = [Path(explicit).resolve() / "report.json"] if explicit else sorted(
        SESSIONS.glob("*/report.json"), reverse=True)
    for report in candidates:
        try:
            state = json.loads(report.read_text(encoding="utf-8"))
            if state.get("status") != "complete":
                continue
            name = str(state["selected_model"]["model"])
            if not name.isdecimal():
                continue
            session = report.parent
            model = session / "sparse" / name
            if (session / "images").is_dir() and all(
                    (model / f).is_file() for f in
                    ("cameras.bin", "images.bin", "points3D.bin")):
                return session, model
        except (OSError, ValueError, KeyError, TypeError):
            continue
    raise ValueError("No complete sparse session with original keyframes and binary model.")


def commands(exe, session, model, workspace, size, cache, sources, depth, texture=False):
    fused = workspace / "fused.ply"
    mesh = workspace / "mesh.ply"
    stages = [
        ("01_undistort", [exe, "image_undistorter",
         "--image_path", session / "images", "--input_path", model,
         "--output_path", workspace, "--output_type", "COLMAP",
         "--max_image_size", str(size), "--num_patch_match_src_images", str(sources)]),
        ("02_stereo", [exe, "patch_match_stereo",
         "--workspace_path", workspace, "--workspace_format", "COLMAP",
         "--PatchMatchStereo.max_image_size", str(size),
         "--PatchMatchStereo.gpu_index", "0",
         "--PatchMatchStereo.geom_consistency", "1",
         "--PatchMatchStereo.cache_size", str(cache)]),
        ("03_fusion", [exe, "stereo_fusion",
         "--workspace_path", workspace, "--workspace_format", "COLMAP",
         "--input_type", "geometric", "--output_type", "PLY", "--output_path", fused,
         "--StereoFusion.max_image_size", str(size),
         "--StereoFusion.cache_size", str(cache), "--StereoFusion.use_cache", "1"]),
        ("04_mesh", [exe, "poisson_mesher", "--input_path", fused,
         "--output_path", mesh, "--PoissonMeshing.depth", str(depth),
         "--PoissonMeshing.color", "1"]),
    ]
    if texture:
        stages.append(("05_texture", [exe, "mesh_texturer",
                       "--workspace_path", workspace, "--input_path", mesh,
                       "--output_path", workspace / "textured"]))
    return stages


def reconstruct_dense(args):
    session, model = select_session(args.session)
    exe = Path(args.colmap).resolve()
    if not exe.is_file():
        raise ValueError(f"COLMAP not found: {exe}")
    if not args.static_test_scene:
        raise ValueError("Confirm authorized static-scene footage without identifiable people or plates.")
    workspace = session / ("dense_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    workspace.mkdir()
    logs = workspace / "logs"
    logs.mkdir()
    state = {"status": "running", "coordinate_system": "local_arbitrary_scale",
             "source_model": model.name, "max_image_size": args.size,
             "cache_gb": args.cache, "source_images": args.sources,
             "poisson_depth": args.depth, "texture_requested": args.texture,
             "completed_stages": []}
    start = time.monotonic()
    def save():
        state["elapsed_seconds"] = round(time.monotonic() - start, 2)
        (workspace / "dense_report.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    save()
    print(f"Dense workspace: {workspace}", flush=True)
    try:
        env = colmap_env(exe)
        for name, command in commands(exe, session, model, workspace, args.size,
                                      args.cache, args.sources, args.depth, args.texture):
            if name == "05_texture":
                (workspace / "textured").mkdir()
            run(command, logs / (name + ".log"), env)
            if name in ("03_fusion", "04_mesh"):
                path = workspace / ("fused.ply" if name == "03_fusion" else "mesh.ply")
                count = ply_vertices(path)
                if count == 0:
                    raise RuntimeError(f"Empty geometry: {path}")
                state["dense_vertices" if name == "03_fusion" else "mesh_vertices"] = count
            state["completed_stages"].append(name)
            save()
        state["status"] = "complete"
        print(f"\nDense cloud: {workspace / 'fused.ply'}")
        print(f"Surface mesh: {workspace / 'mesh.ply'}")
    except (Exception, KeyboardInterrupt) as exc:
        state["status"] = "failed"
        state["error"] = str(exc) or type(exc).__name__
        raise
    finally:
        save()
    return workspace


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--session", help="Existing sparse session; defaults to latest complete")
    p.add_argument("--colmap", default=str(COLMAP))
    p.add_argument("--size", type=int, choices=(640, 800, 960, 1280), default=960)
    p.add_argument("--cache", type=int, choices=(2, 4, 8), default=4)
    p.add_argument("--sources", type=int, choices=(5, 8, 10, 15, 20), default=10)
    p.add_argument("--depth", type=int, choices=(8, 9, 10, 11, 12), default=10)
    p.add_argument("--texture", action="store_true", help="Also export COLMAP texture atlas")
    p.add_argument("--static-test-scene", action="store_true")
    args = p.parse_args()
    try:
        reconstruct_dense(args)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
