# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
# Split Non-Composed Meshes by Geom Subsets
#
# This script splits meshes by their Geom Subsets, skipping any meshes that
# are composed (part of a reference, payload, or sublayer).
#
# Use this instead of SO's built-in splitMeshes processor when you need to
# preserve composed meshes. Splitting by Geom Subsets is often required 
# before geometry deduplication to enable proper mesh matching.
#
# Usage (in Kit Script Editor):
#   from split_non_composed_by_geom_subsets import split_all_meshes
#   split_all_meshes()
#
#   # Or split specific paths:
#   split_meshes_at_paths(["/World/MyAsset", "/World/OtherAsset"])

import omni.usd
import omni.kit.commands
from omni.scene.optimizer.core import ExecutionContext
from pxr import Usd, UsdGeom, UsdUtils, Sdf
import json


def _get_context(stage, report=False, verbose=True):
    """Get an execution context for Scene Optimizer."""
    context = ExecutionContext()
    context.usdStageId = UsdUtils.StageCache().Get().Insert(stage).ToLongInt()
    if verbose:
        context.verbose = 1
    if report:
        context.generateReport = 1
    return context


def _is_composed(prim):
    """
    Check if a prim is composed from external sources.
    
    Returns True if the prim comes from:
    - A reference
    - A payload
    - A sublayer (not the root layer)
    """
    if not prim.IsValid():
        return False
    
    # Check if prim has authored references or payloads
    if prim.HasAuthoredReferences() or prim.HasAuthoredPayloads():
        return True
    
    # Check if prim is defined in a layer other than the root layer
    stage = prim.GetStage()
    root_layer = stage.GetRootLayer()
    prim_stack = prim.GetPrimStack()
    
    for prim_spec in prim_stack:
        if prim_spec.layer != root_layer:
            # Check if it's from a sublayer (not just session layer)
            if prim_spec.layer != stage.GetSessionLayer():
                return True
    
    return False


def _is_ancestor_composed(prim):
    """Check if any ancestor of the prim is composed."""
    parent = prim.GetParent()
    while parent and parent.IsValid() and parent != prim.GetStage().GetPseudoRoot():
        if _is_composed(parent):
            return True
        parent = parent.GetParent()
    return False


def find_splittable_meshes(verbose=True):
    """
    Find all meshes that can be split (not composed).
    
    Returns:
        List of mesh prim paths that are not composed
    """
    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("ERROR: No stage is currently open")
        return []
    
    default_prim = stage.GetDefaultPrim()
    if not default_prim:
        print("ERROR: No default prim found in stage")
        return []
    
    if verbose:
        print(f"\n{'='*60}")
        print("Finding Splittable Meshes")
        print(f"{'='*60}")
        print(f"Default prim: {default_prim.GetPath()}")
    
    splittable = []
    skipped_composed = 0
    skipped_no_subsets = 0
    
    # Traverse all prims under default prim
    for prim in Usd.PrimRange(default_prim):
        # Only process Mesh prims
        if not prim.IsA(UsdGeom.Mesh):
            continue
        
        prim_path = str(prim.GetPath())
        
        # Skip if composed (from reference, payload, or sublayer)
        if _is_composed(prim) or _is_ancestor_composed(prim):
            skipped_composed += 1
            continue
        
        # Check if mesh has Geom Subsets
        mesh = UsdGeom.Mesh(prim)
        subsets = UsdGeom.Subset.GetAllGeomSubsets(mesh)
        
        if not subsets:
            skipped_no_subsets += 1
            continue
        
        splittable.append(prim_path)
    
    if verbose:
        print(f"\nFound {len(splittable)} splittable meshes")
        print(f"Skipped {skipped_composed} composed meshes (refs/payloads/sublayers)")
        print(f"Skipped {skipped_no_subsets} meshes without Geom Subsets")
    
    return splittable


def split_meshes_at_paths(prim_paths, verbose=True):
    """
    Split meshes by Geom Subsets at the given paths.
    
    Args:
        prim_paths: List of prim paths to split
        verbose: Print progress information
        
    Returns:
        True if successful, False otherwise
    """
    if not prim_paths:
        if verbose:
            print("No paths to split")
        return True
    
    stage = omni.usd.get_context().get_stage()
    
    if verbose:
        print(f"\n{'='*60}")
        print(f"Splitting {len(prim_paths)} meshes by Geom Subsets")
        print(f"{'='*60}")
    
    context = _get_context(stage, report=True, verbose=verbose)
    
    args = {
        "paths": prim_paths,
        "splitOn": 1,  # Geom Subsets
        "method": 1,   # Output as Meshes
        "splitCollocatedPoints": False,
        "originalGeomOption": 1,  # Delete original
        "spatialMode": 0,
        "considerMaterials": False,
        "mergePoint": 0,
        "rootPath": "",
        "considerAllAttributes": False,
        "spatialThreshold": 10.0,
        "spatialMaxSize": 0.0,
        "spatialVertexCount": 10000,
        "spatialDebug": False,
        "multiCluster": "",
    }
    
    success, _ = omni.kit.commands.execute(
        "SceneOptimizerOperation", 
        operation="splitMeshes", 
        context=context, 
        args=json.dumps(args)
    )
    
    if verbose:
        if success:
            print("\nMesh splitting completed successfully")
        else:
            print("\nMesh splitting FAILED")
    
    return success


def split_all_meshes(verbose=True):
    """
    Main function to find and split all non-composed meshes by Geom Subsets.
    
    This function:
    1. Finds all meshes that have Geom Subsets and are not composed
    2. Splits them using Scene Optimizer's splitMeshes processor
    
    Args:
        verbose: Print progress information
        
    Returns:
        True if successful, False otherwise
    """
    print(f"\n{'='*60}")
    print("SPLIT MESHES BY GEOM SUBSETS")
    print(f"{'='*60}")
    
    # Find splittable meshes
    mesh_paths = find_splittable_meshes(verbose=verbose)
    
    if not mesh_paths:
        print("\nNo meshes to split. Done.")
        return True
    
    # Split the meshes
    success = split_meshes_at_paths(mesh_paths, verbose=verbose)
    
    # Save stage
    if success:
        stage = omni.usd.get_context().get_stage()
        if stage:
            stage.GetRootLayer().Save()
            print("Stage saved")
    
    print(f"\n{'='*60}")
    print("COMPLETED" if success else "FAILED")
    print(f"{'='*60}")
    
    return success


# Note: When using exec(compile(...)) to load this script in Scene Optimizer Python processors,
# __name__ defaults to "__main__", so code in an "if __name__ == '__main__':" block would auto-execute.
# To avoid this, call the function explicitly from your processor after exec().
# See generic_preset.json for usage example.
#
# if __name__ == "__main__":
#     split_all_meshes()

