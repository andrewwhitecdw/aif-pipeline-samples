# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""Capture BEFORE stats - add at START of Scene Optimizer preset"""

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

stats = get_stats()
print("\n=== BEFORE OPTIMIZATION ===")
print(f"  Prims:     {stats['prims']:,}")
print(f"  Meshes:    {stats['meshes']:,}")
print(f"  Faces:     {stats['faces']:,}")
print(f"  Vertices:  {stats['vertices']:,}")
print(f"  Materials: {stats['materials']:,}")

# Save to temp file for after comparison
temp_path = os.path.join(tempfile.gettempdir(), "so_stats_before.json")
with open(temp_path, 'w') as f:
    json.dump(stats, f)
print(f"  (saved to {temp_path})")

