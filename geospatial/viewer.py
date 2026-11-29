"""Inspect a reconstructed local-coordinate point cloud."""
import argparse
import json
from pathlib import Path

from .reconstruct import SESSIONS


def latest_cloud():
    for report in sorted(SESSIONS.glob("*/report.json"), reverse=True):
        try:
            state = json.loads(report.read_text(encoding="utf-8"))
            cloud = report.parent / "pointcloud.ply"
            if state.get("status") == "complete" and cloud.is_file():
                return cloud
        except (OSError, ValueError):
            continue
    raise FileNotFoundError("No completed reconstruction. Run geospatial.reconstruct first.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cloud", type=Path)
    args = parser.parse_args()
    import open3d as o3d
    try:
        cloud_path = args.cloud or latest_cloud()
        if not cloud_path.is_file():
            raise FileNotFoundError(cloud_path)
        cloud = o3d.io.read_point_cloud(str(cloud_path))
        cloud.remove_non_finite_points()
        if not cloud.has_points():
            raise ValueError("Point cloud has no valid points.")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")
    print(f"{cloud_path}: {len(cloud.points)} points; local arbitrary scale")
    o3d.visualization.draw_geometries(
        [cloud], window_name="AstraSentinel MK-IV | Local 3D Reconstruction",
        width=1280, height=800)


if __name__ == "__main__":
    main()
