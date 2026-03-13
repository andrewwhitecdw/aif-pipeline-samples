# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
# Scene Optimizer Python processor to deduplicate hierarchies using display names
#
# This module finds duplicate prim hierarchies (by display name) and converts them
# to instanceable references or payloads, significantly reducing scene complexity.
#
# NOTE: This is different from Scene Optimizer's "deduplicateGeometry" which only
# handles individual meshes. This processor deduplicates entire hierarchies by
# identifying prims with matching display names and converting duplicates to
# references or payloads pointing to the prototype.
#
# Workflow:
#   1. Find duplicate hierarchies by display name (level by level)
#   2a. Standard: Split meshes by Geom Subsets, then deduplicate geometry
#   2b. Merge mode: Merge all meshes per prototype hierarchy (Scene Optimizer merge)
#   3. Create internal references OR export to files with payloads
#
# Usage (in Kit Script Editor or as Scene Optimizer Python processor):
#   from deduplicate_hierarchies_by_display_name import process_duplicate_hierarchies
#   
#   # With internal references (default):
#   process_duplicate_hierarchies()
#
#   # With internal references + merge prototype meshes:
#   process_duplicate_hierarchies(merge_prototype_hierarchies=True)
#
#   # With external payloads:
#   process_duplicate_hierarchies(use_payloads=True)
#
#   # With debug output to disk:
#   process_duplicate_hierarchies(debug_output="D:/path/to/hierarchies.json")

import omni.usd
import omni.kit.commands
from omni.scene.optimizer.core import ExecutionContext
from pxr import Usd, UsdUtils, Sdf, UsdGeom, UsdShade, Gf
import json
import os
from collections import defaultdict
from pathlib import Path


# =============================================================================
# STEP 1: Find Duplicate Hierarchies
# =============================================================================

def _get_display_name(prim):
    """Get the display name of a prim."""
    return prim.GetDisplayName()


def _has_references_or_payloads(prim):
    """Check if a prim has references or payloads."""
    return prim.HasAuthoredReferences() or prim.HasAuthoredPayloads()


def _is_material_related(prim):
    """Check if a prim is material-related and should be skipped."""
    prim_type = prim.GetTypeName()
    prim_name = prim.GetName()
    prim_path_str = str(prim.GetPath())
    
    # Skip material types
    if prim_type in ("Material", "Shader", "NodeGraph"):
        return True
    # Skip material scopes
    if prim_name in ("Looks", "Materials", "Mesh"):
        return True
    # Skip material texture names
    if prim_name.startswith(("Diffuse", "Specular", "Normal", "Roughness", 
                              "Metallic", "Emissive", "Opacity", "AO", "Displacement")):
        return True
    # Skip paths containing /Mesh/
    if "/Mesh/" in prim_path_str or prim_path_str.endswith("/Mesh"):
        return True
    
    return False


def find_duplicate_hierarchies(verbose=True, first_level_only=False):
    """
    Find duplicate hierarchies using display names, level by level.
    
    Algorithm:
    1. Start at top level (direct children of default prim)
    2. Group prims by display name (including prims whose NAME matches a display name)
    3. Prims in matched groups are excluded from further exploration
    4. Unmatched prims' children become the next level
    5. Repeat until no more levels
    
    Args:
        verbose: Print progress information
        first_level_only: If True, process children of the single xform under root (for payload mode).
                         If there's only one child under the default prim, it processes that child's children.
                         If there are multiple children, it processes those directly.
    
    Returns:
        Dictionary mapping key prim paths to lists of value prim paths
    """
    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("ERROR: No stage is currently open")
        return {}
    
    default_prim = stage.GetDefaultPrim()
    if not default_prim:
        print("ERROR: No default prim found in stage")
        return {}
    
    if verbose:
        print(f"\n{'='*60}")
        print("Finding Duplicate Hierarchies by Display Name")
        print(f"{'='*60}")
        print(f"Default prim: {default_prim.GetPath()}")
    
    all_duplicates = {}
    
    # Determine starting level based on mode
    if first_level_only:
        # In payload mode: find the single Xform under default prim and start with its children
        first_level_children = list(default_prim.GetChildren())
        
        if len(first_level_children) == 0:
            if verbose:
                print("\nNo children under default prim")
            return {}
        
        # Filter to only Xform type prims (excludes Scopes like "Looks" folders)
        xform_children = [p for p in first_level_children if p.IsA(UsdGeom.Xform)]
        
        if verbose:
            print(f"\nPayload mode: Found {len(first_level_children)} total children, {len(xform_children)} Xform prims")
        
        if len(xform_children) == 1:
            # Single Xform found - process its children (third level: defaultPrim -> Xform -> children)
            single_xform = xform_children[0]
            current_level_prims = list(single_xform.GetChildren())
            if verbose:
                print(f"Processing children of {single_xform.GetPath()}")
                print(f"Found {len(current_level_prims)} prims to check")
        elif len(xform_children) > 1:
            # Multiple Xforms at first level - use them directly
            current_level_prims = xform_children
            if verbose:
                print(f"Processing first level ({len(current_level_prims)} Xform prims)")
        else:
            if verbose:
                print("No Xform children under default prim")
            return {}
    else:
        # Internal reference mode: start with direct children of default prim
        current_level_prims = list(default_prim.GetChildren())
    
    level = 1
    
    while current_level_prims:
        if verbose:
            print(f"\n--- Level {level} ---")
            print(f"Checking {len(current_level_prims)} prims...")
        
        # Group prims by display name
        display_name_groups = defaultdict(list)
        prims_without_display_name = []
        
        for prim in current_level_prims:
            if _is_material_related(prim):
                if verbose:
                    print(f"  SKIP (material-related): {prim.GetPath()}")
                continue
            
            display_name = _get_display_name(prim)
            
            if display_name:
                display_name_groups[display_name].append(prim)
                if verbose:
                    print(f"  Prim: {prim.GetPath()} | Display Name: '{display_name}' | Name: '{prim.GetName()}'")
            else:
                prims_without_display_name.append(prim)
                if verbose:
                    print(f"  Prim: {prim.GetPath()} | NO Display Name | Name: '{prim.GetName()}'")
        
        # Second pass: add prims whose NAME matches a display name group
        for prim in prims_without_display_name:
            prim_name = prim.GetName()
            if prim_name in display_name_groups:
                display_name_groups[prim_name].append(prim)
                if verbose:
                    print(f"  MATCHED by name: {prim.GetPath()} -> group '{prim_name}'")
        
        # Find duplicates (groups with 2+ prims)
        matched_prims = set()
        level_duplicates = 0
        
        if verbose:
            print(f"\n  Display name groups found:")
            for display_name, prim_group in display_name_groups.items():
                print(f"    '{display_name}': {len(prim_group)} prims")
                if len(prim_group) >= 2:
                    for p in prim_group:
                        print(f"      - {p.GetPath()}")
        
        for display_name, prim_group in display_name_groups.items():
            if len(prim_group) >= 2:
                # Mark ALL prims as matched (exclude from further exploration)
                for p in prim_group:
                    matched_prims.add(str(p.GetPath()))
                
                # In payload mode, include ALL prims regardless of refs/payloads
                # In reference mode, filter out prims that already have refs/payloads
                if first_level_only:
                    # Payload mode - include all prims
                    valid_prims = prim_group
                else:
                    # Reference mode - filter out prims with refs/payloads
                    valid_prims = [p for p in prim_group if not _has_references_or_payloads(p)]
                
                if len(valid_prims) >= 2:
                    key_path = str(valid_prims[0].GetPath())
                    value_paths = [str(p.GetPath()) for p in valid_prims[1:]]
                    all_duplicates[key_path] = value_paths
                    level_duplicates += 1
                    if verbose:
                        print(f"  DUPLICATE GROUP '{display_name}': {len(valid_prims)} prims")
                        print(f"    Key: {key_path}")
                        for vp in value_paths:
                            print(f"    Value: {vp}")
        
        if verbose:
            print(f"Found {level_duplicates} duplicate groups at this level")
            print(f"Matched prims (excluded): {len(matched_prims)}")
        
        # Build next level - children of unmatched prims only
        next_level_prims = []
        
        # Break if first_level_only mode (only check first level under root)
        if first_level_only:
            break
        
        for prim in current_level_prims:
            prim_path = str(prim.GetPath())
            prim_name = prim.GetName()
            if prim_path not in matched_prims:
                if prim_name not in ("Looks", "Materials", "Mesh"):
                    next_level_prims.extend(prim.GetChildren())
        
        current_level_prims = next_level_prims
        level += 1
    
    if verbose:
        total_keys = len(all_duplicates)
        total_values = sum(len(v) for v in all_duplicates.values())
        print(f"\n{'='*60}")
        print(f"Found {total_keys} duplicate groups ({total_values} duplicate prims)")
        print(f"{'='*60}")
    
    return all_duplicates


def find_duplicate_hierarchies_excluding_payloads(exclude_prim_paths, verbose=True):
    """
    Find duplicate hierarchies using display names, excluding prims that have payloads.
    
    This is used in payload mode after the first level has been processed with payloads.
    It recursively searches through remaining hierarchy levels for duplicates.
    
    Algorithm:
    1. Start with all prims that don't have payloads (not in exclude list)
    2. Group prims by display name at each level
    3. Prims in matched groups are excluded from further exploration
    4. Unmatched prims' children become the next level
    5. Repeat until no more levels
    
    Args:
        exclude_prim_paths: Set of prim paths to exclude (those with payloads)
        verbose: Print progress information
    
    Returns:
        Dictionary mapping key prim paths to lists of value prim paths
    """
    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("ERROR: No stage is currently open")
        return {}
    
    default_prim = stage.GetDefaultPrim()
    if not default_prim:
        print("ERROR: No default prim found in stage")
        return {}
    
    if verbose:
        print(f"\n{'='*60}")
        print("Finding Additional Duplicate Hierarchies (excluding payloads)")
        print(f"{'='*60}")
        print(f"Excluding {len(exclude_prim_paths)} prims with payloads")
    
    all_duplicates = {}
    
    # Start with direct children of default prim that don't have payloads
    first_level_children = list(default_prim.GetChildren())
    current_level_prims = [p for p in first_level_children if str(p.GetPath()) not in exclude_prim_paths]
    
    if verbose:
        print(f"Starting with {len(current_level_prims)} prims (after excluding payloads)")
    
    level = 1
    
    while current_level_prims:
        if verbose:
            print(f"\n--- Level {level} ---")
            print(f"Checking {len(current_level_prims)} prims...")
        
        # Group prims by display name
        display_name_groups = defaultdict(list)
        prims_without_display_name = []
        
        for prim in current_level_prims:
            # Skip prims that are in the exclude list
            if str(prim.GetPath()) in exclude_prim_paths:
                if verbose:
                    print(f"  SKIP (has payload): {prim.GetPath()}")
                continue
            
            if _is_material_related(prim):
                if verbose:
                    print(f"  SKIP (material-related): {prim.GetPath()}")
                continue
            
            display_name = _get_display_name(prim)
            
            if display_name:
                display_name_groups[display_name].append(prim)
                if verbose:
                    print(f"  Prim: {prim.GetPath()} | Display Name: '{display_name}' | Name: '{prim.GetName()}'")
            else:
                prims_without_display_name.append(prim)
                if verbose:
                    print(f"  Prim: {prim.GetPath()} | NO Display Name | Name: '{prim.GetName()}'")
        
        # Second pass: add prims whose NAME matches a display name group
        for prim in prims_without_display_name:
            prim_name = prim.GetName()
            if prim_name in display_name_groups:
                display_name_groups[prim_name].append(prim)
                if verbose:
                    print(f"  MATCHED by name: {prim.GetPath()} -> group '{prim_name}'")
        
        # Find duplicates (groups with 2+ prims)
        matched_prims = set()
        level_duplicates = 0
        
        if verbose:
            print(f"\n  Display name groups found:")
            for display_name, prim_group in display_name_groups.items():
                print(f"    '{display_name}': {len(prim_group)} prims")
                if len(prim_group) >= 2:
                    for p in prim_group:
                        print(f"      - {p.GetPath()}")
        
        for display_name, prim_group in display_name_groups.items():
            if len(prim_group) >= 2:
                # Mark ALL prims as matched (exclude from further exploration)
                for p in prim_group:
                    matched_prims.add(str(p.GetPath()))
                
                # Filter out prims that already have refs/payloads
                valid_prims = [p for p in prim_group if not _has_references_or_payloads(p)]
                
                if len(valid_prims) >= 2:
                    key_path = str(valid_prims[0].GetPath())
                    value_paths = [str(p.GetPath()) for p in valid_prims[1:]]
                    all_duplicates[key_path] = value_paths
                    level_duplicates += 1
                    if verbose:
                        print(f"  DUPLICATE GROUP '{display_name}': {len(valid_prims)} prims")
                        print(f"    Key: {key_path}")
                        for vp in value_paths:
                            print(f"    Value: {vp}")
        
        if verbose:
            print(f"Found {level_duplicates} duplicate groups at this level")
            print(f"Matched prims (excluded): {len(matched_prims)}")
        
        # Build next level - children of unmatched prims only
        next_level_prims = []
        
        for prim in current_level_prims:
            prim_path = str(prim.GetPath())
            prim_name = prim.GetName()
            
            # Skip if this prim was matched or has a payload
            if prim_path not in matched_prims and prim_path not in exclude_prim_paths:
                if prim_name not in ("Looks", "Materials", "Mesh"):
                    next_level_prims.extend(prim.GetChildren())
        
        current_level_prims = next_level_prims
        level += 1
    
    if verbose:
        total_keys = len(all_duplicates)
        total_values = sum(len(v) for v in all_duplicates.values())
        print(f"\n{'='*60}")
        print(f"Found {total_keys} duplicate groups ({total_values} duplicate prims)")
        print(f"{'='*60}")
    
    return all_duplicates


# =============================================================================
# STEP 2: Scene Optimizer Operations
# =============================================================================

def _get_context(stage, report=False, verbose=True):
    """Get an execution context for Scene Optimizer."""
    context = ExecutionContext()
    context.usdStageId = UsdUtils.StageCache().Get().Insert(stage).ToLongInt()
    if verbose:
        context.verbose = 1
    if report:
        context.generateReport = 1
    return context


def _save_stage():
    """Save the stage to persist modifications."""
    stage = omni.usd.get_context().get_stage()
    if stage:
        stage.GetRootLayer().Save()
        print("Stage saved")


def _split_meshes(prim_paths, verbose=True):
    """
    Split meshes by Geom Subsets for the given prim paths.
    """
    stage = omni.usd.get_context().get_stage()
    
    if verbose:
        print(f"\n{'='*60}")
        print(f"Splitting meshes by Geom Subsets ({len(prim_paths)} hierarchies)")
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
        print("Mesh splitting completed" if success else "Mesh splitting FAILED")
    return success


def _deduplicate_geometry(prim_paths, verbose=True):
    """
    Deduplicate geometry within each hierarchy (one at a time).
    """
    if verbose:
        print(f"\n{'='*60}")
        print(f"Deduplicating geometry ({len(prim_paths)} hierarchies)")
        print(f"{'='*60}")
    
    all_success = True
    
    for i, prim_path in enumerate(prim_paths, 1):
        stage = omni.usd.get_context().get_stage()
        
        if verbose:
            print(f"  [{i}/{len(prim_paths)}] {prim_path}")
        
        context = _get_context(stage, report=False, verbose=False)
        
        args = {
            "meshPrimPaths": [f"{prim_path}//"],
            "tolerance": 0.001,
            "duplicateMethod": 2,  # Instanceable Reference
            "ignoreAttributes": [],
            "fuzzy": True,
            "allowScaling": False,
            "considerDeepTransforms": True,
            "useGpu": False,
        }
        
        success, _ = omni.kit.commands.execute(
            "SceneOptimizerOperation", 
            operation="deduplicateGeometry", 
            context=context, 
            args=json.dumps(args)
        )
        
        if not success:
            all_success = False
            if verbose:
                print(f"    FAILED")
    
    if verbose:
        print("Deduplication completed" if all_success else "Some deduplication FAILED")
    return all_success


def _merge_prototype_meshes(hierarchies_dict, verbose=True):
    """
    Merge all meshes within each prototype hierarchy using Scene Optimizer,
    then clean up the resulting geometry and regenerate normals.

    For each prototype (key) in the hierarchies dictionary, runs a merge
    operation that combines all child meshes into a single mesh.  This is
    intended to run AFTER finding duplicates and BEFORE creating instanceable
    references so that every instance inherits the merged result.

    Steps (per prototype):
      1. Merge all descendant meshes into one
    Steps (batch, on all merged meshes):
      2. Mesh cleanup (merge vertices, remove degenerates, etc.)
      3. Generate normals

    Merge parameters:
        meshPrimPaths  - {prim_path}//  (all descendant meshes)
        mergePoint     - 0  (Stage)
        rootPath       - {prim_path}/{prim_name}_Merged  (full output path, uses
                         prim name which is always path-safe)
    """
    stage = omni.usd.get_context().get_stage()

    prototype_paths = list(hierarchies_dict.keys())

    if verbose:
        print(f"\n{'='*60}")
        print(f"Merging meshes in prototype hierarchies ({len(prototype_paths)} prototypes)")
        print(f"{'='*60}")

    all_success = True
    merged_mesh_paths = []

    for i, prim_path in enumerate(prototype_paths, 1):
        prim = stage.GetPrimAtPath(prim_path)
        if not prim or not prim.IsValid():
            if verbose:
                print(f"  [{i}/{len(prototype_paths)}] SKIP (not found): {prim_path}")
            continue

        # Use prim name (always path-safe) for the merged mesh output path
        prim_name = prim.GetName()
        root_path = f"{prim_path}/{prim_name}_Merged"

        if verbose:
            print(f"  [{i}/{len(prototype_paths)}] {prim_path}")
            print(f"    meshPrimPaths: {prim_path}//")
            print(f"    rootPath:      {root_path}")

        context = _get_context(stage, report=True, verbose=verbose)

        args = {
            "meshPrimPaths": [f"{prim_path}//"],
            "considerMaterials": False,
            "materialAlbedoAsVertexColors": False,
            "originalGeomOption": 1,
            "mergePoint": 0,
            "rootPath": root_path,
            "considerAllAttributes": False,
            "allowSingleMeshes": False,
            "spatialMode": 0,
            "spatialThreshold": 10.0,
            "spatialMaxSize": 0.0,
            "spatialVertexCount": 10000,
            "treatAsPrimvars": [],
            "spatialDebug": False,
        }

        success, _ = omni.kit.commands.execute(
            "SceneOptimizerOperation",
            operation="merge",
            context=context,
            args=json.dumps(args),
        )

        if not success:
            all_success = False
            if verbose:
                print(f"    FAILED")
        else:
            merged_mesh_paths.append(root_path)
            if verbose:
                print(f"    OK")

    if verbose:
        status = "completed" if all_success else "completed with errors"
        print(f"Prototype mesh merging {status}")

    # -- Post-merge: geometry cleanup and normals on merged meshes only --
    # Save and reload first so the newly-created merged prims are fully
    # composed before downstream SO operations try to access them.
    if merged_mesh_paths:
        _save_stage()
        stage.Reload()
        if verbose:
            print("Stage saved and reloaded before post-merge cleanup")

        if not _cleanup_meshes(merged_mesh_paths, verbose=verbose):
            all_success = False
        if not _generate_normals(merged_mesh_paths, verbose=verbose):
            all_success = False

    return all_success


def _cleanup_meshes(mesh_paths, verbose=True):
    """
    Run mesh cleanup (geometry cleaning) on the given mesh paths.

    Merges vertices, removes degenerate faces/edges, removes isolated
    vertices and duplicate faces.
    """
    if verbose:
        print(f"\n{'='*60}")
        print(f"Mesh cleanup ({len(mesh_paths)} meshes)")
        print(f"{'='*60}")
        for p in mesh_paths:
            print(f"  {p}")

    stage = omni.usd.get_context().get_stage()
    context = _get_context(stage, report=True, verbose=verbose)

    args = {
        "paths": mesh_paths,
        "mergeVertices": True,
        "tolerance": 0.0,
        "mergeBoundaries": True,
        "mergeNeighbors": True,
        "contractDegenerateEdges": True,
        "removeDegenerateFaces": True,
        "removeIsolatedVertices": True,
        "removeDuplicateFaces": True,
        "makeManifold": False,
    }

    success, _ = omni.kit.commands.execute(
        "SceneOptimizerOperation",
        operation="meshCleanup",
        context=context,
        args=json.dumps(args),
    )

    if verbose:
        print("Mesh cleanup completed" if success else "Mesh cleanup FAILED")
    return success


def _generate_normals(mesh_paths, verbose=True):
    """
    Generate normals on the given mesh paths.
    """
    if verbose:
        print(f"\n{'='*60}")
        print(f"Generate normals ({len(mesh_paths)} meshes)")
        print(f"{'='*60}")
        for p in mesh_paths:
            print(f"  {p}")

    stage = omni.usd.get_context().get_stage()
    context = _get_context(stage, report=True, verbose=verbose)

    args = {
        "paths": mesh_paths,
        "sharpnessAngle": 60.0,
        "replaceExisting": True,
        "binding": 0,
        "weightmode": 0,
        "gpuThreshold": 500000,
    }

    success, _ = omni.kit.commands.execute(
        "SceneOptimizerOperation",
        operation="generateNormals",
        context=context,
        args=json.dumps(args),
    )

    if verbose:
        print("Normal generation completed" if success else "Normal generation FAILED")
    return success


def _create_instanceable_references(hierarchies_dict, verbose=True):
    """
    Create internal references from value prims to key prims.
    
    For each key-value pair:
    1. Delete children of value prim
    2. Add internal reference to key prim
    3. Set value prim as instanceable
    """
    stage = omni.usd.get_context().get_stage()
    
    total_values = sum(len(v) for v in hierarchies_dict.values())
    
    if verbose:
        print(f"\n{'='*60}")
        print(f"Creating instanceable references ({total_values} prims)")
        print(f"{'='*60}")
    
    all_success = True
    count = 0
    
    for key_path, value_paths in hierarchies_dict.items():
        for value_path in value_paths:
            count += 1
            value_prim = stage.GetPrimAtPath(value_path)
            
            if not value_prim.IsValid():
                if verbose:
                    print(f"  [{count}/{total_values}] SKIP (not found): {value_path}")
                continue
            
            try:
                # Delete children
                for child in list(value_prim.GetChildren()):
                    stage.RemovePrim(child.GetPath())
                
                # Add internal reference
                refs = value_prim.GetReferences()
                refs.ClearReferences()
                refs.AddInternalReference(Sdf.Path(key_path))
                
                # Set instanceable
                value_prim.SetInstanceable(True)
                
            except Exception as e:
                all_success = False
                if verbose:
                    print(f"  [{count}/{total_values}] ERROR: {value_path} - {e}")
    
    if verbose:
        print("Instanceable references created" if all_success else "Some references FAILED")
    return all_success


def _export_hierarchy_to_file(stage, prim_path, output_file_path, verbose=True):
    """
    Export a prim hierarchy to a new USD file preserving all content and stage metadata.
    
    Uses omni.usd.duplicate_prim to copy the entire hierarchy WITH all composition
    properly resolved but WITHOUT flattening (which would destroy GeomSubsets and create prototypes).
    This is the same approach Kit uses for "Save Selected".
    
    Args:
        stage: The source USD stage
        prim_path: Path to the prim hierarchy to export
        output_file_path: Full path to the output USD file
        verbose: Print progress information
        
    Returns:
        True if successful, False otherwise
    """
    try:
        import omni.usd
        
        source_prim = stage.GetPrimAtPath(prim_path)
        if not source_prim.IsValid():
            if verbose:
                print(f"  ERROR: Source prim not found at {prim_path}")
            return False
        
        # Create the target layer and stage
        target_layer = Sdf.Layer.CreateNew(str(output_file_path))
        export_stage = Usd.Stage.Open(target_layer)
        
        # Copy stage metadata from source stage BEFORE copying prims
        # Preserve metersPerUnit
        if stage.HasAuthoredMetadata('metersPerUnit'):
            meters_per_unit = UsdGeom.GetStageMetersPerUnit(stage)
            UsdGeom.SetStageMetersPerUnit(export_stage, meters_per_unit)
        
        # Preserve upAxis
        up_axis = UsdGeom.GetStageUpAxis(stage)
        UsdGeom.SetStageUpAxis(export_stage, up_axis)
        
        # Create target path (use prim name as root)
        source_path = Sdf.Path(prim_path)
        prim_name = source_prim.GetName()
        target_path = Sdf.Path(f"/{prim_name}")
        
        # Use omni.usd.duplicate_prim to copy the entire hierarchy
        # This properly handles composition without flattening
        # It copies all the prim specs from the layer stack
        omni.usd.duplicate_prim(
            stage,  # source stage
            str(source_path),  # source prim path
            str(target_path),  # target prim path (in export stage)
            duplicate_layers=False  # Don't duplicate sublayers, just copy the composed result
        )
        
        # The duplicate was created in the source stage, now we need to move it to export stage
        # Get the edit target layer from the source stage where the duplicate was written
        source_edit_layer = stage.GetEditTarget().GetLayer()
        
        # Copy the duplicated prim from source stage's edit target to export stage
        if source_edit_layer.GetPrimAtPath(target_path):
            Sdf.CopySpec(source_edit_layer, target_path, target_layer, target_path)
            
            # Remove the temporary duplicate from source stage
            stage.RemovePrim(target_path)
        else:
            if verbose:
                print(f"  ERROR: Duplicate prim not found at {target_path} in source stage")
            return False
        
        # Set the default prim to the exported root
        export_stage.SetDefaultPrim(export_stage.GetPrimAtPath(target_path))
        
        # Clear any instanceable flags
        for prim in export_stage.Traverse():
            if prim.IsInstanceable():
                prim.SetInstanceable(False)
        
        # STEP 1: Find all materials referenced by the SOURCE hierarchy in the SOURCE stage
        # We need to do this BEFORE the materials are copied, so we look at the source
        referenced_materials = set()
        prim_to_material_map = {}  # Maps source prim path -> material path
        
        if verbose:
            print(f"  Scanning source hierarchy for material bindings...")
        
        # Traverse the SOURCE hierarchy to find material bindings
        for source_descendant in Usd.PrimRange(source_prim):
            if source_descendant.HasAPI(UsdShade.MaterialBindingAPI):
                binding_api = UsdShade.MaterialBindingAPI(source_descendant)
                direct_binding = binding_api.GetDirectBinding()
                
                if direct_binding:
                    bound_material = direct_binding.GetMaterial()
                    if bound_material:
                        material_path = str(bound_material.GetPath())
                        referenced_materials.add(material_path)
                        # Map the source prim to its material for later updating in export stage
                        # We'll need to translate the source prim path to export prim path
                        relative_path = source_descendant.GetPath().MakeRelativePath(source_prim.GetPath())
                        export_prim_path = target_path.AppendPath(relative_path)
                        prim_to_material_map[str(export_prim_path)] = material_path
        
        if verbose and referenced_materials:
            print(f"  Found {len(referenced_materials)} referenced materials")
            print(f"  Found {len(prim_to_material_map)} prims with material bindings")
        
        # STEP 2: Copy materials from source stage to exported stage
        materials_copied = 0
        material_path_mapping = {}  # old_path -> new_path
        
        if referenced_materials:
            # Create a Looks scope under the root prim
            looks_path = target_path.AppendChild("Looks")
            looks_scope = UsdGeom.Scope.Define(export_stage, looks_path)
            
            for old_material_path in referenced_materials:
                # Get the material from the source stage
                source_material_prim = stage.GetPrimAtPath(old_material_path)
                if not source_material_prim or not source_material_prim.IsA(UsdShade.Material):
                    if verbose:
                        print(f"    Warning: Material not found in source: {old_material_path}")
                    continue
                
                # Create new material path in export stage
                material_name = source_material_prim.GetName()
                new_material_path = looks_path.AppendChild(material_name)
                
                # We need to copy the material prim with all its children (shaders, etc.)
                # Use the flatten approach to get all the material's composed properties
                try:
                    # Get the layer stack for the material to copy all its specs
                    # Find which layer has this material defined
                    source_material_spec = None
                    for layer in stage.GetLayerStack():
                        spec = layer.GetPrimAtPath(Sdf.Path(old_material_path))
                        if spec:
                            source_material_spec = spec
                            source_material_layer = layer
                            break
                    
                    if source_material_spec:
                        # Copy the material spec from source layer to target layer
                        if Sdf.CopySpec(source_material_layer, Sdf.Path(old_material_path), 
                                       target_layer, Sdf.Path(new_material_path)):
                            material_path_mapping[old_material_path] = str(new_material_path)
                            materials_copied += 1
                            if verbose:
                                print(f"    Copied: {material_name}")
                        else:
                            if verbose:
                                print(f"    Warning: Failed to copy material: {old_material_path}")
                    else:
                        if verbose:
                            print(f"    Warning: Material spec not found: {old_material_path}")
                except Exception as e:
                    if verbose:
                        print(f"    Error copying material {old_material_path}: {e}")
            
            if verbose and materials_copied > 0:
                print(f"  Copied {materials_copied} materials to {looks_path}")
        
        # STEP 3: Update material bindings directly in the layer to point to new material locations
        # We need to edit the layer directly because the bindings were copied during duplicate_prim
        bindings_updated = 0
        bindings_cleared = 0
        bindings_not_found = 0
        
        if verbose:
            print(f"  Updating {len(prim_to_material_map)} material binding(s)...")
        
        for export_prim_path, old_material_path in prim_to_material_map.items():
            prim = export_stage.GetPrimAtPath(export_prim_path)
            
            if not prim or not prim.IsValid():
                if verbose:
                    print(f"    Warning: Prim not found: {export_prim_path}")
                continue
            
            # Get the prim spec in the target layer (where we can edit)
            prim_spec = target_layer.GetPrimAtPath(Sdf.Path(export_prim_path))
            
            if not prim_spec:
                bindings_not_found += 1
                if verbose:
                    print(f"    Warning: No prim spec in layer for: {export_prim_path}")
                continue
            
            # Check if there's a material:binding relationship
            binding_rel_name = 'material:binding'
            if binding_rel_name in prim_spec.relationships:
                # Get the relationship
                binding_rel = prim_spec.relationships[binding_rel_name]
                
                if verbose:
                    print(f"    Found binding: {export_prim_path}")
                    print(f"      Old: {old_material_path}")
                
                # If we successfully copied this material, update the binding
                if old_material_path in material_path_mapping:
                    new_material_path = material_path_mapping[old_material_path]
                    # Clear existing targets and set new one
                    binding_rel.targetPathList.explicitItems = [Sdf.Path(new_material_path)]
                    bindings_updated += 1
                    if verbose:
                        print(f"      New: {new_material_path}")
                else:
                    # Material wasn't copied, clear the binding
                    binding_rel.targetPathList.explicitItems = []
                    bindings_cleared += 1
                    if verbose:
                        print(f"      Cleared (material not copied)")
            else:
                bindings_not_found += 1
                if verbose:
                    print(f"    Warning: No material:binding relationship found for: {export_prim_path}")
        
        if verbose:
            print(f"  Binding update summary:")
            if bindings_updated > 0:
                print(f"    Updated: {bindings_updated}")
            if bindings_cleared > 0:
                print(f"    Cleared: {bindings_cleared}")
            if bindings_not_found > 0:
                print(f"    Not found: {bindings_not_found}")
        
        # Save the export stage
        export_stage.Save()
        
        if verbose:
            print(f"  Exported to: {output_file_path}")
            print(f"  Preserved metersPerUnit: {UsdGeom.GetStageMetersPerUnit(export_stage)}")
            print(f"  Preserved upAxis: {UsdGeom.GetStageUpAxis(export_stage)}")
        
        return True
        
    except Exception as e:
        if verbose:
            print(f"  ERROR exporting {prim_path}: {e}")
            import traceback
            traceback.print_exc()
        return False


def _create_payload_references(hierarchies_dict, payload_dir, stage_path, verbose=True):
    """
    Export prototype hierarchies to files and create payload references for ALL instances.
    
    For each key-value pair:
    1. Export the key (prototype) hierarchy to a USD file in the payload directory
    2. Replace ALL instances (key + all values) with payload references
    3. Delete children of each prim (keep the xform with transform values)
    4. Add payload reference to the exported file (relative path)
    5. Set each prim as instanceable
    
    Note: In this mode, ALL instances (including the original "prototype") are replaced
    with payloads, so they all load from the same external file.
    
    Args:
        hierarchies_dict: Dictionary mapping key paths to lists of value paths
        payload_dir: Path to directory where payload files should be created
        stage_path: Path to the current stage file (for computing relative paths)
        verbose: Print progress information
        
    Returns:
        True if successful, False otherwise
    """
    stage = omni.usd.get_context().get_stage()
    
    # Ensure payload directory exists
    payload_dir_path = Path(payload_dir)
    payload_dir_path.mkdir(parents=True, exist_ok=True)
    
    total_keys = len(hierarchies_dict)
    total_values = sum(len(v) for v in hierarchies_dict.values())
    
    if verbose:
        print(f"\n{'='*60}")
        print(f"Exporting prototypes and creating payload references")
        print(f"Payload directory: {payload_dir}")
        print(f"Prototypes: {total_keys}, Instances: {total_values}")
        print(f"{'='*60}")
    
    all_success = True
    key_count = 0
    
    # First pass: Export all prototype hierarchies to files
    exported_files = {}  # Map key_path to exported file path
    
    for key_path in hierarchies_dict.keys():
        key_count += 1
        key_prim = stage.GetPrimAtPath(key_path)
        
        if not key_prim.IsValid():
            if verbose:
                print(f"  [{key_count}/{total_keys}] SKIP (not found): {key_path}")
            continue
        
        # Create a unique filename based on the prim name (without "_prototype")
        prim_name = key_prim.GetName()
        # Sanitize the name for filesystem
        safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in prim_name)
        output_filename = f"{safe_name}.usd"
        output_path = payload_dir_path / output_filename
        
        if verbose:
            print(f"  [{key_count}/{total_keys}] Exporting prototype: {key_path}")
        
        # Export the hierarchy to a file
        success = _export_hierarchy_to_file(stage, key_path, output_path, verbose=verbose)
        
        if success:
            exported_files[key_path] = output_path
        else:
            all_success = False
            if verbose:
                print(f"    FAILED to export {key_path}")
    
    # Second pass: Replace ALL instances (including the key/prototype) with payload references
    instance_count = 0
    total_instances = sum(len(v) + 1 for v in hierarchies_dict.values())  # +1 for the key itself
    
    for key_path, value_paths in hierarchies_dict.items():
        if key_path not in exported_files:
            continue  # Skip if export failed
        
        exported_file = exported_files[key_path]
        
        # Compute relative path from stage to payload file
        stage_dir = Path(stage_path).parent
        try:
            relative_path = os.path.relpath(exported_file, stage_dir)
            # Convert Windows paths to forward slashes for USD
            relative_path = relative_path.replace('\\', '/')
        except ValueError:
            # If paths are on different drives (Windows), use absolute path
            relative_path = str(exported_file).replace('\\', '/')
        
        # Process ALL prims: key (prototype) + all values (duplicates)
        all_instance_paths = [key_path] + value_paths
        
        for instance_path in all_instance_paths:
            instance_count += 1
            instance_prim = stage.GetPrimAtPath(instance_path)
            
            if not instance_prim.IsValid():
                if verbose:
                    print(f"  [{instance_count}/{total_instances}] SKIP (not found): {instance_path}")
                continue
            
            try:
                # Delete children (keep the xform with its transform)
                for child in list(instance_prim.GetChildren()):
                    stage.RemovePrim(child.GetPath())
                
                # Clear any existing payloads/references
                instance_prim.GetPayloads().ClearPayloads()
                instance_prim.GetReferences().ClearReferences()
                
                # Add payload with relative path
                # The payload file has the hierarchy at the default prim
                instance_prim.GetPayloads().AddPayload(relative_path)
                
                # Set instanceable
                instance_prim.SetInstanceable(True)
                
                if verbose:
                    print(f"  [{instance_count}/{total_instances}] Payload added: {instance_path} -> {relative_path}")
                
            except Exception as e:
                all_success = False
                if verbose:
                    print(f"  [{instance_count}/{total_instances}] ERROR: {instance_path} - {e}")
    
    if verbose:
        print("Payload references created" if all_success else "Some payloads FAILED")
    return all_success


# =============================================================================
# MAIN ENTRY POINT
# =============================================================================

def process_duplicate_hierarchies(debug_output=None, verbose=True, use_payloads=False,
                                  merge_prototype_hierarchies=False):
    """
    Main function to find and process duplicate hierarchies.
    
    This processor identifies duplicate prim hierarchies by their display names
    and converts them to either internal instanceable references or external
    payload files, reducing scene complexity.
    
    INTERNAL REFERENCES MODE (use_payloads=False, default):
      - Searches all hierarchy levels recursively
      - Keeps the first instance (key) as-is in the stage
      - Replaces duplicates (values) with internal instanceable references to the key
      - All geometry stays in the main stage file
    
    INTERNAL REFERENCES + MERGE MODE (merge_prototype_hierarchies=True):
      - Same duplicate detection as internal-references mode
      - Merges all meshes within each prototype hierarchy (Scene Optimizer merge,
        merge boundary = Stage) BEFORE creating references
      - Skips split-meshes and dedup-geometry steps (assumed done by a prior processor)
      - Duplicates become instanceable references to the merged prototype
    
    EXTERNAL PAYLOADS MODE (use_payloads=True):
      - Processes children of the single xform under root (or first level if multiple prims)
      - Exports the first instance (key) hierarchy to a USD file in payloads/ directory
      - Replaces ALL instances (key + values) with payloads to the exported file
      - All instances load from the same external file
      - Keeps xform with transform values so each instance is positioned correctly
      - Payload files named as {prim_name}.usd (without "_prototype" suffix)
    
    Args:
        debug_output: Optional path to save the hierarchies dictionary as JSON
        verbose: Print progress information
        use_payloads: If True, export to external USD files and use payloads.
                     If False, use internal references (all levels).
        merge_prototype_hierarchies: If True, merge all meshes in each prototype
                     hierarchy before creating instanceable references.
                     Only applies in internal-references mode (use_payloads=False).
        
    Returns:
        True if successful, False otherwise
    """
    print(f"\n{'='*60}")
    print("DEDUPLICATE HIERARCHIES BY DISPLAY NAME")
    if use_payloads:
        print("Mode: External Payloads")
    elif merge_prototype_hierarchies:
        print("Mode: Internal References + Merge Prototypes")
    else:
        print("Mode: Internal References")
    print(f"{'='*60}")
    
    # Get the current stage
    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("ERROR: No stage is currently open")
        return False
    
    # Save the stage to persist any changes from previous operations (e.g. removeSmallGeometry)
    # This ensures duplicate_prim reads the correct state when exporting payloads
    stage.GetRootLayer().Save()
    print("Stage saved - persisting changes from previous operations")
    
    # Get the stage file path using realPath which handles URI conversion
    stage_path = stage.GetRootLayer().realPath
    if not stage_path or stage.GetRootLayer().identifier.startswith("anon:"):
        if use_payloads:
            print("ERROR: Stage must be saved to disk before using payload mode")
            print("Please save the stage and try again.")
            return False
    
    # Step 1: Find duplicate hierarchies
    # In payload mode, only check first level under root
    hierarchies = find_duplicate_hierarchies(verbose=verbose, first_level_only=use_payloads)
    
    if not hierarchies:
        print("\nNo duplicate hierarchies found. Nothing to process.")
        return True
    
    # Debug output
    if debug_output:
        with open(debug_output, 'w') as f:
            json.dump(hierarchies, f, indent=4)
        print(f"\nDebug: Saved hierarchies to {debug_output}")
    
    prim_paths = list(hierarchies.keys())
    
    # Step 2 & 3: Optimization varies by mode
    if merge_prototype_hierarchies and not use_payloads:
        # Merge mode: merge all meshes in each prototype hierarchy
        # Split-meshes and dedup-geometry are skipped (assumed done by prior processor)
        if not _merge_prototype_meshes(hierarchies, verbose=verbose):
            print("FAILED at prototype mesh merging step")
            return False
        
        _save_stage()
    elif not use_payloads:
        # Standard mode: split meshes then deduplicate geometry
        # Step 2: Split meshes
        if not _split_meshes(prim_paths, verbose=verbose):
            print("FAILED at mesh splitting step")
            return False
        
        _save_stage()
        
        # Step 3: Deduplicate geometry
        if not _deduplicate_geometry(prim_paths, verbose=verbose):
            print("FAILED at deduplication step")
            return False
        
        _save_stage()
    else:
        if verbose:
            print("\nPayload mode: Skipping pre-optimization")
            print("Exporting raw hierarchies - optimize payloads independently after export")
    
    # Step 4: Create references or payloads
    if use_payloads:
        # Create payload directory at the same level as the stage file
        stage_dir = Path(stage_path).parent
        payload_dir = stage_dir / "payloads"
        
        if not _create_payload_references(hierarchies, payload_dir, stage_path, verbose=verbose):
            print("FAILED at payload creation step")
            return False
        
        _save_stage()
        
        # Step 5: Process remaining hierarchy levels with internal references
        # Find all prims that now have payloads (these are the ones we just processed)
        payload_prims = set()
        for key_path in hierarchies.keys():
            payload_prims.add(key_path)
        for value_paths in hierarchies.values():
            for value_path in value_paths:
                payload_prims.add(value_path)
        
        if verbose:
            print(f"\n{'='*60}")
            print(f"PHASE 2: Processing remaining hierarchy levels")
            print(f"Skipping {len(payload_prims)} prims with payloads")
            print(f"{'='*60}")
        
        # Find duplicates in remaining hierarchy (excluding payload prims)
        remaining_hierarchies = find_duplicate_hierarchies_excluding_payloads(
            payload_prims, verbose=verbose
        )
        
        if remaining_hierarchies:
            if verbose:
                total_keys = len(remaining_hierarchies)
                total_values = sum(len(v) for v in remaining_hierarchies.values())
                print(f"\nFound {total_keys} additional duplicate groups ({total_values} duplicate prims)")
            
            # Get the prim paths for splitting and deduplication
            remaining_prim_paths = list(remaining_hierarchies.keys())
            
            # Split meshes for remaining hierarchies
            if not _split_meshes(remaining_prim_paths, verbose=verbose):
                print("FAILED at mesh splitting step (remaining hierarchies)")
                return False
            
            _save_stage()
            
            # Deduplicate geometry for remaining hierarchies
            if not _deduplicate_geometry(remaining_prim_paths, verbose=verbose):
                print("FAILED at deduplication step (remaining hierarchies)")
                return False
            
            _save_stage()
            
            # Create internal references for remaining hierarchies
            if not _create_instanceable_references(remaining_hierarchies, verbose=verbose):
                print("FAILED at instanceable reference step (remaining hierarchies)")
                return False
            
            _save_stage()
        else:
            if verbose:
                print("\nNo additional duplicate hierarchies found in remaining levels")
    else:
        # Use internal references (original behavior)
        if not _create_instanceable_references(hierarchies, verbose=verbose):
            print("FAILED at instanceable reference step")
            return False
    
    _save_stage()
    
    print(f"\n{'='*60}")
    print("ALL PROCESSING COMPLETED SUCCESSFULLY")
    print(f"{'='*60}")
    return True

process_duplicate_hierarchies(merge_prototype_hierarchies=True)

# Note: When using exec(compile(...)) to load this script in Scene Optimizer Python processors,
# __name__ defaults to "__main__", so code in an "if __name__ == '__main__':" block would auto-execute.
# To avoid this, call the function explicitly from your processor after exec().
# See generic_preset.json for usage example.

#if __name__ == "__main__":
    # Example usage:
    
    # Default mode with internal references:
    # process_duplicate_hierarchies()
    
    # With merge prototype meshes before instancing:
    # process_duplicate_hierarchies(merge_prototype_hierarchies=True)
    
    # With external payloads:
    # process_duplicate_hierarchies(use_payloads=True)
    
    # With debug output:
    # process_duplicate_hierarchies(
    #     use_payloads=True,
    #     debug_output="D:/build/aif-pipeline-samples/so/generic/hierarchies_debug.json",
    #     verbose=True
    # )
    # pass

