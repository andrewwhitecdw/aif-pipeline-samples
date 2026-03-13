# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""Capture AFTER stats - add at END of Scene Optimizer preset"""

import omni.usd
import json
import tempfile
import os
from pxr import Usd, UsdGeom

def get_stats():
    stage = omni.usd.get_context().get_stage()
    stats = {"prims": 0, "meshes": 0, "faces": 0, "vertices": 0, "materials": 0}
    for prim in stage.Traverse():
        stats["prims"] += 1
        if prim.IsA(UsdGeom.Mesh):
            stats["meshes"] += 1
            mesh = UsdGeom.Mesh(prim)
            points = mesh.GetPointsAttr().Get()
            faces = mesh.GetFaceVertexCountsAttr().Get()
            if points: stats["vertices"] += len(points)
            if faces: stats["faces"] += len(faces)
        elif prim.GetTypeName() == "Material":
            stats["materials"] += 1
    return stats

after = get_stats()
print("\n=== AFTER OPTIMIZATION ===")
print(f"  Prims:     {after['prims']:,}")
print(f"  Meshes:    {after['meshes']:,}")
print(f"  Faces:     {after['faces']:,}")
print(f"  Vertices:  {after['vertices']:,}")
print(f"  Materials: {after['materials']:,}")

# Load before stats and compare
temp_path = os.path.join(tempfile.gettempdir(), "so_stats_before.json")
try:
    with open(temp_path, 'r') as f:
        before = json.load(f)
    
    print("\n" + "=" * 60)
    print("  OPTIMIZATION SUMMARY")
    print("=" * 60)
    print(f"  {'Metric':<12} {'Before':>12} {'After':>12} {'Change':>15}")
    print(f"  {'-'*51}")
    
    for key in ["prims", "meshes", "faces", "vertices", "materials"]:
        b, a = before[key], after[key]
        diff = a - b
        pct = ((diff / b) * 100) if b > 0 else 0
        sign = "+" if diff > 0 else ""
        print(f"  {key.capitalize():<12} {b:>12,} {a:>12,} {sign}{diff:>10,} ({sign}{pct:.1f}%)")
    
    print("=" * 60)
    
    # Save summary to file for parent script to read
    stage = omni.usd.get_context().get_stage()
    stage_path = stage.GetRootLayer().realPath if stage else ""
    if stage_path:
        summary_path = os.path.splitext(stage_path)[0] + ".optimization_summary.txt"
        with open(summary_path, 'w') as f:
            f.write("OPTIMIZATION SUMMARY\n")
            f.write("=" * 60 + "\n")
            f.write(f"{'Metric':<12} {'Before':>12} {'After':>12} {'Change':>15}\n")
            f.write("-" * 55 + "\n")
            for key in ["prims", "meshes", "faces", "vertices", "materials"]:
                b, a = before[key], after[key]
                diff = a - b
                pct = ((diff / b) * 100) if b > 0 else 0
                sign = "+" if diff > 0 else ""
                f.write(f"{key.capitalize():<12} {b:>12,} {a:>12,} {sign}{diff:>10,} ({sign}{pct:.1f}%)\n")
            f.write("=" * 60 + "\n")
        print(f"  (Summary saved to {summary_path})")
    
    # Cleanup temp file
    os.remove(temp_path)
except FileNotFoundError:
    print("\n  (No 'before' stats found - add capture_stats_before.py at start of preset)")

