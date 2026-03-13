# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
# Group prims under a new Xform
#
# Moves a list of prim paths under a new Xform prim created beneath the
# stage's default prim.  Edit PRIM_PATHS below to specify which prims to
# group, then call group_prims() with the desired group name.
#
# Uses pure USD/pxr operations (no Kit commands) so it is safe to run
# inside Scene Optimizer Python processors.
#
# Usage (in Kit Script Editor or as Scene Optimizer Python processor):
#   from group import group_prims
#
#   group_prims("MyGroup")             # uses PRIM_PATHS defined below
#   group_prims("MyGroup", custom_paths=["/World/A", "/World/B"])

import omni.usd
from pxr import Sdf, Usd, UsdGeom, Gf


# =============================================================================
# CONFIGURATION - edit these paths to match your scene
# =============================================================================

PRIM_PATHS = [
    "/external/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI/tn__01_GOLDBEZEL_NVGB_gP/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh",
    "/external/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI/tn__01_GOLDBEZELLOGO_NVGB_aV0D/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh",
    "/external/tn__01_TORBEZELKIT2U_DGX_qTCG/tn__01_GOLDBEZEL_NVGB_gP/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh",
    "/external/tn__01_TORBEZELKIT2U_DGX_qTCG/tn__01_GOLDBEZELLOGO_NVGB_aV0D/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh",
]


# =============================================================================
# IMPLEMENTATION
# =============================================================================

def group_prims(group_name, custom_paths=None, verbose=True):
    """
    Create a new Xform under the default prim and reparent the listed prims
    into it, preserving their world-space transforms.

    Uses Sdf.BatchNamespaceEdit for the reparent (a direct layer operation
    that works reliably inside Scene Optimizer processors) and manually
    compensates each prim's local transform so its world position is kept.

    Args:
        group_name:   Name for the new Xform group prim.
        custom_paths: Optional list of prim path strings.  When None the
                      module-level PRIM_PATHS variable is used instead.
        verbose:      Print progress information.

    Returns:
        True if successful, False otherwise.
    """
    paths = custom_paths if custom_paths is not None else PRIM_PATHS

    if not paths:
        print("No prim paths specified - nothing to group.")
        return False

    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("No active USD stage.")
        return False

    # Determine parent path (default prim, or stage root as fallback)
    default_prim = stage.GetDefaultPrim()
    if default_prim and default_prim.IsValid():
        parent_path = default_prim.GetPath().pathString
    else:
        parent_path = "/"

    group_path = f"{parent_path}/{group_name}" if parent_path != "/" else f"/{group_name}"

    if verbose:
        print(f"{'='*60}")
        print(f"GROUP PRIMS")
        print(f"{'='*60}")
        print(f"  Group:  {group_path}")
        print(f"  Prims:  {len(paths)}")

    # Create the group Xform (identity transform)
    group_prim = stage.GetPrimAtPath(group_path)
    if group_prim and group_prim.IsValid():
        if verbose:
            print(f"  Group prim already exists - reusing {group_path}")
    else:
        UsdGeom.Xform.Define(stage, group_path)
        if verbose:
            print(f"  Created Xform: {group_path}")

    # -- Step 1: capture each prim's current world transform --
    xform_cache = UsdGeom.XformCache(Usd.TimeCode.Default())
    world_transforms = {}

    valid_paths = []
    for src_path in paths:
        prim = stage.GetPrimAtPath(src_path)
        if not prim or not prim.IsValid():
            if verbose:
                print(f"    SKIP (not found): {src_path}")
            continue
        world_transforms[src_path] = xform_cache.GetLocalToWorldTransform(prim)
        valid_paths.append(src_path)
        if verbose:
            print(f"    {src_path}")

    if not valid_paths:
        print("No valid prims to move.")
        return False

    # -- Step 2: reparent via Sdf namespace edit (pure layer operation) --
    # Use Move (not Reparent) to handle name collisions: all prims might
    # share the same leaf name (e.g. "Mesh"), so we generate unique names.
    edit = Sdf.BatchNamespaceEdit()
    name_counts = {}
    move_map = {}  # src_path -> new_path

    for src_path in valid_paths:
        prim_name = Sdf.Path(src_path).name
        # Track duplicates and append a suffix to make names unique
        count = name_counts.get(prim_name, 0)
        name_counts[prim_name] = count + 1
        unique_name = prim_name if count == 0 else f"{prim_name}_{count}"
        new_path = f"{group_path}/{unique_name}"

        # Add(oldPath, newPath) performs a move/reparent+rename
        edit.Add(Sdf.Path(src_path), Sdf.Path(new_path))
        move_map[src_path] = new_path

    if not stage.GetRootLayer().Apply(edit):
        print("  FAILED: Sdf namespace edit could not be applied")
        return False

    # -- Step 3: compensate local transforms so world position is preserved --
    # The new group Xform has identity transform, so we need:
    #   new_local = world_of_prim * inverse(new_parent_world)
    # Since the group is directly under default prim with identity xform,
    # new_parent_world = world transform of the group prim.
    group_prim = stage.GetPrimAtPath(group_path)
    xform_cache_after = UsdGeom.XformCache(Usd.TimeCode.Default())
    group_world = xform_cache_after.GetLocalToWorldTransform(group_prim)
    group_world_inv = group_world.GetInverse()

    for src_path, new_path in move_map.items():
        prim = stage.GetPrimAtPath(new_path)
        if not prim or not prim.IsValid():
            if verbose:
                print(f"    WARN: could not find reparented prim at {new_path}")
            continue

        old_world = world_transforms[src_path]
        new_local = old_world * group_world_inv

        xformable = UsdGeom.Xformable(prim)
        # Clear existing xform ops and set a single matrix transform
        xformable.ClearXformOpOrder()
        xform_op = xformable.AddTransformOp()
        xform_op.Set(Gf.Matrix4d(new_local))

    # Save the stage so subsequent scripts/processors see the updated hierarchy
    stage.GetRootLayer().Save()

    # Force full recomposition so the next processor sees a consistent stage.
    # Without this, Sdf-level edits can leave the composed stage with stale
    # caches, causing crashes in downstream Scene Optimizer operations.
    stage.Reload()

    if verbose:
        print(f"  Moved {len(valid_paths)}/{len(paths)} prims into {group_path}")
        print(f"  Stage saved and reloaded")
        print(f"{'='*60}")

    return len(valid_paths) == len(paths)


group_prims("bezel_back_plates")
# Note: When using exec(compile(...)) to load this script in Scene Optimizer
# Python processors, __name__ defaults to "__main__", so code in an
# "if __name__ == '__main__':" block would auto-execute.
# To avoid this, call group_prims() explicitly after exec().
#
# if __name__ == "__main__":
#     group_prims("MyGroup")
