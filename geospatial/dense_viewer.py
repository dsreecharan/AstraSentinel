"""View the offline dense cloud or vertex-colored surface mesh."""
import argparse
import json
from pathlib import Path

from .reconstruct import SESSIONS


def latest_geometry(cloud=False):
    name = "fused.ply" if cloud else "mesh.ply"
    stage = "03_fusion" if cloud else "04_mesh"
    for report in sorted(SESSIONS.glob("*/dense_*/dense_report.json"), reverse=True):
        try:
            state = json.loads(report.read_text(encoding="utf-8"))
            path = report.parent / name
            if stage in state.get("completed_stages", []) and path.is_file():
                return path
        except (OSError, ValueError):
            continue
    raise FileNotFoundError(f"No completed {name} stage; run geospatial.dense.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cloud", action="store_true", help="Show dense points instead of mesh")
    p.add_argument("--path", type=Path, help="Explicit PLY path")
    args = p.parse_args()
    import open3d as o3d
    try:
        path = args.path or latest_geometry(args.cloud)
        if not path.is_file():
            raise FileNotFoundError(path)
        if args.cloud:
            geometry = o3d.io.read_point_cloud(str(path))
            geometry.remove_non_finite_points()
            if not geometry.has_points():
                raise ValueError("Empty point cloud")
            print(f"Dense points: {len(geometry.points)}")
        else:
            geometry = o3d.io.read_triangle_mesh(str(path))
            if not geometry.has_triangles():
                raise ValueError("No triangles; use --cloud for a point cloud")
            geometry.compute_vertex_normals()
            print(f"Vertices: {len(geometry.vertices)}; triangles: {len(geometry.triangles)}")
            print(f"Vertex colors: {geometry.has_vertex_colors()}")
    except (OSError, ValueError) as exc:
        p.exit(1, f"ERROR: {exc}\n")
    print(f"{path} | local arbitrary scale")
    o3d.visualization.draw_geometries([geometry],
        window_name="AstraSentinel MK-IV | Dense Local 3D",
        width=1280, height=800, mesh_show_back_face=True)


if __name__ == "__main__":
    main()
