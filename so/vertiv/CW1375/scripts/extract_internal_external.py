# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Extract Internal/External USD Files

Creates internal.usd and external.usd files by splitting geometry based on visibility states.
This module processes USD files to separate visible (external) and invisible (internal) meshes
into separate payload files, then creates a main file with payload references.

Process Overview:
1. Force show a list of prim paths
2. Analyze mesh visibility states (invisible=internal, visible=external)
3. Create internal.usd - keeps invisible meshes, deletes visible meshes
4. Create external.usd - keeps visible meshes, deletes invisible meshes
5. Restructure hierarchy by moving children and renaming default prim
6. Remove occluder meshes and empty leaf nodes
7. Set all remaining prims to visible state
8. Create new main file with payload references to both files
9. Deactivate internal payload prim in main file

This script is designed to work within the Scene Optimizer framework and expects
to be called without if __name__ == "__main__" guards.
""" 

import omni.usd
from pxr import UsdGeom, Usd, Sdf, UsdShade, Kind, UsdGeom
import os
from urllib.parse import unquote
DEFAULT_PRIM_NAME = "CW375"


def find_target_xform(stage):
    """
    Find target Xform prim for asset processing.
    USD concepts: default prim, scene hierarchy, Xform schema validation
    """
    # Get the default prim
    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        raise RuntimeError("Error: No default prim found in the stage")
    
    # Find all xform children under the default prim
    xform_children = []
    for child in default_prim.GetChildren():
        if child.IsValid() and child.IsA(UsdGeom.Xform):
            xform_children.append(child)
    
    # Validate we have exactly one xform
    if len(xform_children) == 0:
        raise RuntimeError(f"Error: No Xform prims found under default prim {default_prim.GetPath()}")
    elif len(xform_children) > 1:
        xform_paths = [xform.GetPath() for xform in xform_children]
        raise RuntimeError(f"Error: Multiple Xform prims found under default prim {default_prim.GetPath()}: {xform_paths}")
    
    return xform_children[0]


def find_meshes_with_visibility_state(stage):
    """
    Analyze mesh visibility to determine internal vs. external components.
    USD concepts: visibility attributes, UsdGeom.Imageable, computed visibility
    
    Returns:
        dict: {mesh_path: is_visible} (True=external, False=internal)
    """
    # Find the target hierarchy automatically
    try:
        root_prim = find_target_xform(stage)
        print(f"Searching for meshes under: {root_prim.GetPath()}")
    except RuntimeError as e:
        print(f"Failed to find target xform: {e}")
        return {}
    
    mesh_visibility = {}
    
    def traverse_hierarchy(prim):
        # Check if this is a mesh
        if prim.IsA(UsdGeom.Mesh):
            # Get visibility state using UsdGeom
            imageable = UsdGeom.Imageable(prim)
            if imageable:
                # Get the computed visibility (takes inheritance into account)
                visibility_attr = imageable.GetVisibilityAttr()
                if visibility_attr and visibility_attr.IsValid():
                    visibility_value = visibility_attr.Get()
                    # Convert USD visibility token to boolean
                    # "invisible" = False (internal), "inherited"/"visible" = True (external)
                    is_visible = (visibility_value != "invisible")
                    mesh_visibility[str(prim.GetPath())] = is_visible
                else:
                    # If no visibility attribute, assume inherited/visible (external)
                    mesh_visibility[str(prim.GetPath())] = True
        
        # Traverse children
        for child in prim.GetAllChildren():
            traverse_hierarchy(child)
    
    traverse_hierarchy(root_prim)
    return mesh_visibility


def delete_meshes_by_visibility(stage, keep_visible=True):
    """
    Split geometry by removing meshes based on visibility state.
    USD concepts: prim removal, visibility-based filtering
    
    Args:
        keep_visible: True=create external file, False=create internal file
    """
    # Find all meshes with their visibility state
    mesh_visibility = find_meshes_with_visibility_state(stage)
    
    if not mesh_visibility:
        print("No meshes found!")
        return
    
    meshes_to_delete = []
    
    if keep_visible:
        # Keep visible meshes (external), delete invisible meshes (internal)
        print("Keeping external meshes (visible), deleting internal meshes (invisible)")
        meshes_to_delete = [path for path, is_visible in mesh_visibility.items() if not is_visible]
    else:
        # Keep invisible meshes (internal), delete visible meshes (external)
        print("Keeping internal meshes (invisible), deleting external meshes (visible)")
        meshes_to_delete = [path for path, is_visible in mesh_visibility.items() if is_visible]
    
    print(f"Deleting {len(meshes_to_delete)} meshes...")
    
    # Delete the meshes
    for mesh_path in meshes_to_delete:
        mesh_prim = stage.GetPrimAtPath(mesh_path)
        if mesh_prim.IsValid():
            print(f"Deleting mesh: {mesh_path}")
            stage.RemovePrim(mesh_path)
        else:
            print(f"Warning: Mesh not found: {mesh_path}")
    
    print(f"Mesh deletion complete!")


def prune_empty_leaf_nodes(stage, ignore_look_scopes=True):
    """
    Remove empty leaf nodes, ignoring look scopes.
    
    Args:
        stage: USD Stage
        ignore_look_scopes: If True, don't prune look scopes even if empty
    """
    print("Pruning empty leaf nodes...")
    
    def is_prim_empty(prim):
        """Check if a prim is empty and can be pruned."""
        # Don't prune looks scopes if specified
        if ignore_look_scopes and (prim.GetTypeName() == "Scope" and "looks" in prim.GetName().lower()):
            return False
        
        # Don't prune if it's a mesh
        if prim.IsA(UsdGeom.Mesh):
            return False
        
        # Check if it has any children
        children = prim.GetAllChildren()
        if children:
            # If all children are empty, this prim is effectively empty
            return all(is_prim_empty(child) for child in children)
        
        # If it's a leaf node, check if it has meaningful content
        # Keep transform nodes even if empty
        if prim.IsA(UsdGeom.Xform) or prim.IsA(UsdGeom.Xformable):
            xformable = UsdGeom.Xformable(prim)
            if xformable and xformable.GetOrderedXformOps():
                return False  # Has transforms, keep it
        
        # Check for custom attributes
        custom_attrs = [attr for attr in prim.GetAttributes() 
                       if not attr.GetName().startswith('xformOp:') and 
                          attr.GetName() not in ['visibility', 'purpose']]
        if custom_attrs:
            return False  # Has custom attributes, keep it
        
        return True  # Truly empty
    
    def prune_recursive(prim):
        """Recursively prune empty children."""
        children_to_remove = []
        for child in prim.GetAllChildren():
            prune_recursive(child)
            if is_prim_empty(child):
                children_to_remove.append(child.GetPath())
        
        for child_path in children_to_remove:
            print(f"  Pruning empty node: {child_path}")
            stage.RemovePrim(child_path)
    
    # Start pruning from root
    for prim in stage.Traverse():
        if prim.GetPath() != "/":  # Skip root
            prune_recursive(prim)


def copy_transform_values(stage, source_prim, target_prim):
    """
    Copy all transform values from source prim to target prim.
    This preserves rotation, translation, scale, and other transform operations.
    
    Args:
        stage: USD Stage
        source_prim: Source prim with transforms to copy
        target_prim: Target prim to receive transforms
    """
    if not source_prim or not source_prim.IsValid():
        print("    Warning: Source prim is invalid, cannot copy transforms")
        return
        
    if not target_prim or not target_prim.IsValid():
        print("    Warning: Target prim is invalid, cannot copy transforms")
        return
    
    # Check if source prim is transformable (has Xformable schema)
    if not source_prim.IsA(UsdGeom.Xformable):
        print(f"    Warning: Source prim {source_prim.GetPath()} is not Xformable, no transforms to copy")
        return
    
    # Make target prim transformable if it isn't already
    if not target_prim.IsA(UsdGeom.Xformable):
        UsdGeom.Xformable(target_prim)
        print(f"    Applied Xformable schema to target prim: {target_prim.GetPath()}")
    
    source_xformable = UsdGeom.Xformable(source_prim)
    target_xformable = UsdGeom.Xformable(target_prim)
    
    # Get all transform operations from source
    source_ops = source_xformable.GetOrderedXformOps()
    
    if not source_ops:
        print("    No transform operations found on source prim")
        return
    
    print(f"    Copying {len(source_ops)} transform operations:")
    
    # Get existing XformOps on target to avoid creating duplicates
    existing_target_ops = target_xformable.GetOrderedXformOps()
    
    # Copy each transform operation
    for source_op in source_ops:
        op_name = source_op.GetOpName()
        op_type = source_op.GetOpType()
        op_precision = source_op.GetPrecision()
        
        # Get the transform value
        transform_value = source_op.Get()
        
        if transform_value is None:
            print(f"      Skipping {op_name} - no value set")
            continue
        
        print(f"      {op_name} ({op_type}): {transform_value}")
        
        # Look for existing matching XformOp on target (by type and precision)
        target_op = None
        for existing_op in existing_target_ops:
            if (existing_op.GetOpType() == op_type and 
                existing_op.GetPrecision() == op_precision):
                # Found matching existing op - use it instead of creating new one
                target_op = existing_op
                print(f"      Using existing XformOp: {existing_op.GetOpName()}")
                break
        
        # If no matching existing op found, create a new one
        if target_op is None:
            try:
                if op_type == UsdGeom.XformOp.TypeTranslate:
                    target_op = target_xformable.AddTranslateOp(op_precision)
                elif op_type == UsdGeom.XformOp.TypeRotateXYZ:
                    target_op = target_xformable.AddRotateXYZOp(op_precision)
                elif op_type == UsdGeom.XformOp.TypeRotateX:
                    target_op = target_xformable.AddRotateXOp(op_precision)
                elif op_type == UsdGeom.XformOp.TypeRotateY:
                    target_op = target_xformable.AddRotateYOp(op_precision)
                elif op_type == UsdGeom.XformOp.TypeRotateZ:
                    target_op = target_xformable.AddRotateZOp(op_precision)
                elif op_type == UsdGeom.XformOp.TypeScale:
                    target_op = target_xformable.AddScaleOp(op_precision)
                elif op_type == UsdGeom.XformOp.TypeTransform:
                    target_op = target_xformable.AddTransformOp(op_precision)
                elif op_type == UsdGeom.XformOp.TypeOrient:
                    target_op = target_xformable.AddOrientOp(op_precision)
                else:
                    print(f"      Warning: Unsupported transform operation type: {op_type}")
                    continue
                    
                print(f"      Created new XformOp: {target_op.GetOpName()}")
                
            except Exception as e:
                print(f"      Error creating XformOp for {op_name}: {e}")
                continue
        
        # Set the transform value on the target op (existing or newly created)
        try:
            target_op.Set(transform_value)
            print(f"      Successfully set value on {target_op.GetOpName()}")
            
        except Exception as e:
            print(f"      Error setting value on {target_op.GetOpName()}: {e}")
    
    print(f"    Transform inheritance complete for {target_prim.GetPath()}")


def restructure_hierarchy(stage, new_default_name="internal"):
    """
    Restructure USD hierarchy for payload-based scene composition.
    Uses dynamic discovery to find the target hierarchy and moves all children
    to a new default prim with proper transform inheritance.
    
    Args:
        stage: USD Stage
        new_default_name: New name for the default prim ("internal" or "external")
    """
    print(f"Restructuring hierarchy - moving to '{new_default_name}'...")
    
    try:
        # Use dynamic discovery to find the target xform
        target_xform = find_target_xform(stage)
        old_root_path = target_xform.GetPath()
        
        # Get the parent path (default prim)
        parent_path = target_xform.GetParent().GetPath()
        
        print(f"Target xform: {old_root_path}")
        print(f"Parent path: {parent_path}")
    except RuntimeError as e:
        print(f"Failed to find target xform for restructuring: {e}")
        return
    
    old_root = stage.GetPrimAtPath(old_root_path)
    parent_prim = stage.GetPrimAtPath(parent_path)
    
    if not old_root.IsValid():
        print(f"Warning: Old root prim not found: {old_root_path}")
        return
    
    if not parent_prim.IsValid():
        print(f"Warning: Parent prim not found: {parent_path}")
        return
    
    # CRITICAL: Create new default prim FIRST and copy transforms BEFORE moving children
    # This ensures children maintain their world transforms when moved
    new_default_path = f"/{new_default_name}"
    
    print(f"  Step 1: Creating new default prim and copying transforms")
    # Create new default prim
    new_default_prim = stage.DefinePrim(new_default_path)
    stage.SetDefaultPrim(new_default_prim)
    
    # Set Kind to "subcomponent" - indicates this is part of a larger component
    # USD CONCEPT: subcomponent = model-like part of a component, cannot stand alone
    Usd.ModelAPI(new_default_prim).SetKind(Kind.Tokens.subcomponent)
    print(f"  Set Kind=subcomponent on {new_default_path}")
    
    # Copy parent prim attributes and metadata to new default prim
    for attr in parent_prim.GetAttributes():
        if attr.IsValid():
            target_attr = new_default_prim.CreateAttribute(attr.GetName(), attr.GetTypeName())
            value = attr.Get()
            if value is not None:
                target_attr.Set(value)
    
    # Copy transforms from target xform to new default prim BEFORE removing it
    print(f"  Copying transforms from target xform {old_root_path} to new default prim {new_default_path}")
    copy_transform_values(stage, target_xform, new_default_prim)
    
    # Copy metadata from parent to new default prim BEFORE removing parent
    try:
        all_metadata = parent_prim.GetAllMetadata()
        for key, value in all_metadata.items():
            if value is not None:
                new_default_prim.SetMetadata(key, value)
    except Exception as e:
        print(f"    Warning: Could not copy metadata: {e}")
    
    # Store child paths and names before any prim modifications
    children_to_move = [(str(child.GetPath()), child.GetName()) for child in old_root.GetAllChildren()]
    
    print(f"  Step 2: Moving {len(children_to_move)} children directly from {old_root_path} to {new_default_path}")
    
    # Check specifically for Looks folder
    looks_found = False
    for child_path, child_name in children_to_move:
        if child_name == "Looks":
            looks_found = True
            print(f"    Found Looks folder to move: {child_path}")
            break
    
    if not looks_found:
        # Check if Looks folder exists elsewhere in the hierarchy
        looks_path_parent = f"{parent_path}/Looks"
        looks_prim_parent = stage.GetPrimAtPath(looks_path_parent)
        if looks_prim_parent.IsValid():
            print(f"    Looks folder found at parent level: {looks_path_parent}")
            print(f"      Adding to children_to_move for proper relocation")
            children_to_move.append((looks_path_parent, "Looks"))
        else:
            print(f"    Warning: No Looks folder found in expected locations")
    
    # Move all children directly from target_xform to new default prim
    # Since new default prim has same transforms as target_xform, children maintain world orientation
    for child_path, child_name in children_to_move:
        target_path = f"{new_default_path}/{child_name}"
        
        # Verify the source prim still exists before moving
        source_prim = stage.GetPrimAtPath(child_path)
        if source_prim.IsValid():
            if child_name == "Looks":
                print(f"    Moving Looks folder: {child_path} -> {target_path}")
            else:
                print(f"    Moving: {child_path} -> {target_path}")
            move_prim_with_children(stage, child_path, target_path)
        else:
            print(f"    Warning: Source prim no longer exists: {child_path}")
    
    # Step 3: Remove the old target xform prim
    print(f"  Step 3: Removing target xform: {old_root_path}")
    stage.RemovePrim(old_root_path)
    
    # Step 4: Remove the old parent prim entirely  
    print(f"  Step 4: Removing parent prim: {parent_path}")
    stage.RemovePrim(parent_path)
    
    print(f"  Completed hierarchy restructuring: {parent_path} -> {new_default_path}")


def move_prim_with_children(stage, source_path, target_path):
    """Move a prim and all its children to a new location."""
    source_prim = stage.GetPrimAtPath(source_path)
    if not source_prim.IsValid():
        return
    
    # Create target prim with same type
    type_name = source_prim.GetTypeName()
    if type_name:
        target_prim = stage.DefinePrim(target_path, type_name)
    else:
        target_prim = stage.DefinePrim(target_path)
    
    # Copy all attributes
    for attr in source_prim.GetAttributes():
        if attr.IsValid():
            target_attr = target_prim.CreateAttribute(attr.GetName(), attr.GetTypeName())
            value = attr.Get()
            if value is not None:
                target_attr.Set(value)
    
    # Copy all relationships
    for rel in source_prim.GetRelationships():
        if rel.IsValid():
            target_rel = target_prim.CreateRelationship(rel.GetName())
            targets = rel.GetTargets()
            if targets:
                target_rel.SetTargets(targets)
    
    # Copy metadata
    try:
        all_metadata = source_prim.GetAllMetadata()
        for key, value in all_metadata.items():
            if value is not None:
                target_prim.SetMetadata(key, value)
    except Exception as e:
        print(f"    Warning: Could not copy metadata for {source_path}: {e}")
    
    # Recursively move children
    for child in source_prim.GetAllChildren():
        child_target = f"{target_path}/{child.GetName()}"
        move_prim_with_children(stage, str(child.GetPath()), child_target)


def remove_occluder_mesh(stage):
    """
    Remove occluder geometry used for Scene Optimizer processing.
    USD concepts: prim removal by name, cleanup post-processing
    """
    print("Removing 'Occluder' meshes...")
    
    occluders_to_remove = []
    for prim in stage.Traverse():
        if (prim.GetName() == "Occluder" or prim.GetName() == "Occluder_2") and prim.IsA(UsdGeom.Mesh):
            occluders_to_remove.append(str(prim.GetPath()))

    
    for occluder_path in occluders_to_remove:
        print(f"  Removing Occluder: {occluder_path}")
        stage.RemovePrim(occluder_path)
    
    if not occluders_to_remove:
        print("  No Occluder meshes found")


def set_all_prims_visible(stage):
    """
    Reset all prims to visible state for payload files.
    USD concepts: visibility attributes, UsdGeom.Imageable
    """
    print("Setting all prims to visible...")
    
    count = 0
    for prim in stage.Traverse():
        if prim.IsA(UsdGeom.Imageable):
            imageable = UsdGeom.Imageable(prim)
            visibility_attr = imageable.GetVisibilityAttr()
            if visibility_attr and visibility_attr.IsValid():
                current_value = visibility_attr.Get()
                if current_value == "invisible":
                    visibility_attr.Set("inherited")
                    count += 1
    
    print(f"  Set {count} prims to visible")


def update_material_bindings(stage, new_default_name="internal"):
    """
    Update material binding paths after hierarchy restructuring.
    Uses dynamic discovery to automatically find old hierarchy paths.
     
    Args:
        stage: USD Stage
        new_default_name: New default prim name ("internal" or "external")
    """
    
    # Use dynamic discovery to find the actual original hierarchy paths
    try:
        # Find the current default prim and target xform to understand the original structure
        default_prim = stage.GetDefaultPrim()
        if not default_prim or not default_prim.IsValid():
            print("Warning: No default prim found, cannot update material bindings")
            return
            
        # The original structure before restructuring would have been:
        # /DefaultPrimName/TargetXformName/...
        # After restructuring it becomes: /internal/ or /external/
        default_prim_name = default_prim.GetName()
        
        # Try to find if there are any material paths that need updating
        # Look for common material path patterns
        old_prefixes = [
            f"/{default_prim_name}/",
            "/World/",  # Common default name
            f"/{default_prim_name}/World/",  # Nested structure
        ]
        
        print(f"Updating material binding paths to /{new_default_name}")
        print(f"Checking for old prefixes: {old_prefixes}")
        
    except Exception as e:
        print(f"Warning: Could not determine original paths, using fallback: {e}")
        old_prefixes = ["/World/"]
    
    new_prefix = f"/{new_default_name}/"
    
    updated_count = 0
    
    # Traverse all prims to find material bindings
    for prim in stage.Traverse():
        # Check for material bindings
        if prim.HasAPI(UsdShade.MaterialBindingAPI):
            material_binding_api = UsdShade.MaterialBindingAPI(prim)
            
            # Get direct material binding
            material_binding = material_binding_api.GetDirectBinding()
            if material_binding.GetMaterial():
                material_path = material_binding.GetMaterialPath()
                if material_path:
                    material_path_str = str(material_path)
                    
                    # Check each possible old prefix
                    binding_updated = False
                    for old_prefix in old_prefixes:
                        if material_path_str.startswith(old_prefix) and not binding_updated:
                            # Update the path to reference the new hierarchy
                            new_material_path_str = material_path_str.replace(old_prefix, new_prefix, 1)
                            
                            # Verify the new material exists before rebinding
                            new_material_prim = stage.GetPrimAtPath(new_material_path_str)
                            if new_material_prim.IsValid():
                                try:
                                    new_material = UsdShade.Material(new_material_prim)
                                    material_binding_api.Bind(
                                        new_material,
                                        material_binding.GetBindingStrength(),
                                        material_binding.GetMaterialPurpose()
                                    )
                                    
                                    print(f"  Updated material binding: {material_path_str} -> {new_material_path_str}")
                                    updated_count += 1
                                    binding_updated = True
                                except Exception as e:
                                    print(f"  Error updating binding for {prim.GetPath()}: {e}")
                            else:
                                # Try without the first path component (sometimes the material path is nested differently)
                                path_parts = material_path_str.strip('/').split('/')
                                if len(path_parts) > 1:
                                    alt_material_path = f"/{new_default_name}/" + '/'.join(path_parts[1:])
                                    alt_material_prim = stage.GetPrimAtPath(alt_material_path)
                                    if alt_material_prim.IsValid():
                                        try:
                                            new_material = UsdShade.Material(alt_material_prim)
                                            material_binding_api.Bind(
                                                new_material,
                                                material_binding.GetBindingStrength(),
                                                material_binding.GetMaterialPurpose()
                                            )
                                            print(f"  Updated material binding (alt path): {material_path_str} -> {alt_material_path}")
                                            updated_count += 1
                                            binding_updated = True
                                        except Exception as e:
                                            print(f"  Error updating alt binding for {prim.GetPath()}: {e}")
                    
                    if not binding_updated:
                        print(f"  Warning: Could not update material binding {material_path_str} - target not found")
            
            # Also check collection-based bindings
            for collection_binding in material_binding_api.GetCollectionBindings():
                if collection_binding.GetMaterial():
                    material_path = collection_binding.GetMaterialPath()
                    if material_path:
                        material_path_str = str(material_path)
                        
                        # Check each possible old prefix for collection bindings
                        collection_updated = False
                        for old_prefix in old_prefixes:
                            if material_path_str.startswith(old_prefix) and not collection_updated:
                                new_material_path_str = material_path_str.replace(old_prefix, new_prefix, 1)
                                
                                # Verify the new material exists before rebinding
                                new_material_prim = stage.GetPrimAtPath(new_material_path_str)
                                if new_material_prim.IsValid():
                                    try:
                                        new_material = UsdShade.Material(new_material_prim)
                                        
                                        # Rebind the collection material
                                        material_binding_api.Bind(
                                            collection_binding.GetCollection(),
                                            new_material,
                                            collection_binding.GetBindingStrength(),
                                            collection_binding.GetMaterialPurpose()
                                        )
                                        
                                        print(f"  Updated collection material binding: {material_path_str} -> {new_material_path_str}")
                                        updated_count += 1
                                        collection_updated = True
                                    except Exception as e:
                                        print(f"  Error updating collection binding for {prim.GetPath()}: {e}")
                                else:
                                    # Try alternative path structure
                                    path_parts = material_path_str.strip('/').split('/')
                                    if len(path_parts) > 1:
                                        alt_material_path = f"/{new_default_name}/" + '/'.join(path_parts[1:])
                                        alt_material_prim = stage.GetPrimAtPath(alt_material_path)
                                        if alt_material_prim.IsValid():
                                            try:
                                                new_material = UsdShade.Material(alt_material_prim)
                                                material_binding_api.Bind(
                                                    collection_binding.GetCollection(),
                                                    new_material,
                                                    collection_binding.GetBindingStrength(),
                                                    collection_binding.GetMaterialPurpose()
                                                )
                                                print(f"  Updated collection material binding (alt): {material_path_str} -> {alt_material_path}")
                                                updated_count += 1
                                                collection_updated = True
                                            except Exception as e:
                                                print(f"  Error updating alt collection binding for {prim.GetPath()}: {e}")
                        
                        if not collection_updated:
                            print(f"  Warning: Could not update collection material binding {material_path_str}")
        
        # Also check for relationships that might reference materials
        for rel in prim.GetRelationships():
            if "material" in rel.GetName().lower():
                targets = rel.GetTargets()
                updated_targets = []
                targets_updated = False
                
                for target in targets:
                    target_str = str(target)
                    target_updated = False
                    
                    # Check each possible old prefix for relationship targets
                    for old_prefix in old_prefixes:
                        if target_str.startswith(old_prefix) and not target_updated:
                            new_target_str = target_str.replace(old_prefix, new_prefix, 1)
                            # Verify the new target exists
                            if stage.GetPrimAtPath(new_target_str).IsValid():
                                updated_targets.append(Sdf.Path(new_target_str))
                                targets_updated = True
                                print(f"  Updated relationship target: {target_str} -> {new_target_str}")
                                updated_count += 1
                                target_updated = True
                            else:
                                # Try alternative path structure
                                path_parts = target_str.strip('/').split('/')
                                if len(path_parts) > 1:
                                    alt_target_str = f"/{new_default_name}/" + '/'.join(path_parts[1:])
                                    if stage.GetPrimAtPath(alt_target_str).IsValid():
                                        updated_targets.append(Sdf.Path(alt_target_str))
                                        targets_updated = True
                                        print(f"  Updated relationship target (alt): {target_str} -> {alt_target_str}")
                                        updated_count += 1
                                        target_updated = True
                    
                    if not target_updated:
                        updated_targets.append(target)  # Keep original if no update worked
                
                if targets_updated:
                    try:
                        rel.SetTargets(updated_targets)
                    except Exception as e:
                        print(f"  Error updating relationship targets for {prim.GetPath()}: {e}")
    
    print(f"  Updated {updated_count} material binding paths")


def create_internal_external_files():
    """
    Create internal.usd and external.usd files, then create a new main file with payloads.
    Uses dynamic discovery to automatically find the target hierarchy.
    """
    # Get current stage and its file path
    usd_context = omni.usd.get_context()
    stage = usd_context.get_stage()
    
    if not stage:
        print("Error: No stage is currently open!")
        return
    
    # Get the current stage file path
    current_stage_url = usd_context.get_stage_url()
    if not current_stage_url:
        print("Error: Current stage has no file path! Please save the stage first.")
        return
    
    # Convert URL to local file path and get directory
    def convert_url_to_path(url):
        """
        Convert various URL formats to local file path.
        Handles URL encoding (e.g., %20 for spaces).
        """
        if not url:
            return ""
        
        # Handle different URL schemes
        if url.startswith("omniverse://"):
            path = url[12:]  # Remove "omniverse://"
        elif url.startswith("file://"):
            path = url[7:]   # Remove "file://"
        elif url.startswith("file:/"):
            path = url[6:]   # Remove "file:/"
        elif url.startswith("file:"):
            path = url[5:]   # Remove "file:"
        else:
            path = url       # Assume it's already a local path
        
        # Remove leading slash on Windows
        if path.startswith("/") and len(path) > 1:
            path = path[1:]
        
        # Decode URL encoding (e.g., %20 -> space)
        path = unquote(path)
        
        return path
    
    stage_path = convert_url_to_path(current_stage_url)
    
    stage_dir = os.path.dirname(stage_path)
    stage_name = os.path.splitext(os.path.basename(stage_path))[0]
    stage_ext = os.path.splitext(os.path.basename(stage_path))[1]
    
    # Define file paths - organize in payloads folder
    payloads_dir = os.path.join(stage_dir, "payloads")
    
    # Create payloads directory if it doesn't exist
    if not os.path.exists(payloads_dir):
        os.makedirs(payloads_dir)
        print(f"Created payloads directory: {payloads_dir}")
    
    internal_path = os.path.join(payloads_dir, "internal.usd")
    external_path = os.path.join(payloads_dir, "external.usd")
    
    print(f"Current stage: {stage_path}")
    print(f"Payloads directory: {payloads_dir}")
    print(f"Will create: {internal_path}")
    print(f"Will create: {external_path}")
    
    # Find all meshes with their visibility state first to show what we're working with
    print("\nAnalyzing mesh visibility states...")
    mesh_visibility = find_meshes_with_visibility_state(stage)
    
    if not mesh_visibility:
        print("No meshes found!")
        return
    
    internal_count = sum(1 for is_visible in mesh_visibility.values() if not is_visible)
    external_count = sum(1 for is_visible in mesh_visibility.values() if is_visible)
    
    print(f"Found {len(mesh_visibility)} meshes:")
    print(f"  - Internal (invisible): {internal_count} meshes")
    print(f"  - External (visible): {external_count} meshes")
    
    # Step 1: Create internal.usd file from current stage
    print(f"\n=== Step 1: Creating internal.usd ===")
    print(f"Creating internal.usd from current stage...")
    
    # Export current stage to internal.usd
    stage.Export(internal_path)
    
    # Open the internal file and process it
    print("Opening internal.usd and processing...")
    internal_stage = Usd.Stage.Open(internal_path)
    if internal_stage:
        # Step 1: Delete external (visible) meshes
        delete_meshes_by_visibility(internal_stage, keep_visible=False)
        
        # Step 2: Prune empty leaf nodes
        prune_empty_leaf_nodes(internal_stage, ignore_look_scopes=True)
        
        # Step 3: Restructure hierarchy
        restructure_hierarchy(internal_stage, "internal")
        
        # Step 4: Update material binding paths
        update_material_bindings(internal_stage, "internal")
        
        # Step 5: Remove Occluder mesh
        remove_occluder_mesh(internal_stage)
        
        # Step 6: Set all prims to visible
        set_all_prims_visible(internal_stage)
        
        internal_stage.Save()
        print(f"Completed processing internal.usd with {internal_count} internal meshes")
    else:
        print(f"Error: Could not open {internal_path}")
        return
    
    # Step 2: Create external.usd file from current stage
    print(f"\n=== Step 2: Creating external.usd ===")
    print(f"Creating external.usd from current stage...")
    
    # Export current stage to external.usd
    stage.Export(external_path)
    
    # Open the external file and process it
    print("Opening external.usd and processing...")
    external_stage = Usd.Stage.Open(external_path)
    if external_stage:
        # Step 1: Delete internal (invisible) meshes
        delete_meshes_by_visibility(external_stage, keep_visible=True)
        
        # Step 2: Prune empty leaf nodes
        prune_empty_leaf_nodes(external_stage, ignore_look_scopes=True)
        
        # Step 3: Restructure hierarchy
        restructure_hierarchy(external_stage, "external")
        
        # Step 4: Update material binding paths
        update_material_bindings(external_stage, "external")
        
        # Step 5: Remove Occluder mesh
        remove_occluder_mesh(external_stage)
        
        # Step 6: Set all prims to visible
        set_all_prims_visible(external_stage)
        
        external_stage.Save()
        print(f"Completed processing external.usd with {external_count} external meshes")
    else:
        print(f"Error: Could not open {external_path}")
        return
    
    # Step 3: Create new main file with payloads
    print(f"\n=== Step 3: Creating new main file with payloads ===")
    
    # Create new main file path
    main_file_path = os.path.join(stage_dir, f"{stage_name}_main{stage_ext}")
    
    # Create a completely new stage for the main file
    main_stage = Usd.Stage.CreateNew(main_file_path)
    
    # Copy stage metadata from original
    up_axis = UsdGeom.GetStageUpAxis(stage)
    UsdGeom.SetStageUpAxis(main_stage, up_axis)
    
    meters_per_unit = UsdGeom.GetStageMetersPerUnit(stage)
    UsdGeom.SetStageMetersPerUnit(main_stage, meters_per_unit)
    
    # Copy preset directory metadata from original stage to main stage
    source_root_layer = stage.GetRootLayer()
    source_custom_data = source_root_layer.customLayerData
    if source_custom_data and "sceneOptimizerPresetDir" in source_custom_data:
        preset_dir = source_custom_data["sceneOptimizerPresetDir"]
        main_root_layer = main_stage.GetRootLayer()
        main_custom_data = dict(main_root_layer.customLayerData) if main_root_layer.customLayerData else {}
        main_custom_data["sceneOptimizerPresetDir"] = preset_dir
        main_root_layer.customLayerData = main_custom_data
        print(f"\n[OK] Copied preset directory metadata to main stage: {preset_dir}")
    else:
        print(f"\n[WARNING] No preset directory metadata found on source stage to copy")
    
    # Create default prim as Xform
    default_prim_path = f"/{DEFAULT_PRIM_NAME}"
    default_prim = UsdGeom.Xform.Define(main_stage, default_prim_path).GetPrim()
    main_stage.SetDefaultPrim(default_prim)
    
    # Set Kind to "component" - indicates this is a complete, referenceable asset
    # USD CONCEPT: Kind metadata helps tools understand asset hierarchy and purpose
    Usd.ModelAPI(default_prim).SetKind(Kind.Tokens.component)
    print(f"  Created default prim (Xform) with Kind=component: {default_prim_path}")
    
    # Create external payload prim (active)
    external_prim_path = f"{default_prim_path}/external"
    external_prim = main_stage.DefinePrim(external_prim_path)
    
    # Add payload to external file (use forward slashes and ./ prefix for USD)
    external_file_rel = os.path.relpath(external_path, os.path.dirname(main_file_path)).replace("\\", "/")
    external_file_rel = f"./{external_file_rel}"
    external_prim.GetPayloads().AddPayload(external_file_rel, "/external")
    print(f"  Added external payload: {external_file_rel}")
    
    # Create internal payload prim (inactive)
    internal_prim_path = f"{default_prim_path}/internal"
    internal_prim = main_stage.DefinePrim(internal_prim_path)
    
    # Add payload to internal file (use forward slashes and ./ prefix for USD)
    internal_file_rel = os.path.relpath(internal_path, os.path.dirname(main_file_path)).replace("\\", "/")
    internal_file_rel = f"./{internal_file_rel}"
    internal_prim.GetPayloads().AddPayload(internal_file_rel, "/internal")
    
    # Deactivate the internal payload prim
    internal_prim.SetActive(False)
    print(f"  Added internal payload: {internal_file_rel} (deactivated)")
    
    # Save the main stage
    main_stage.Save()
    print(f"  Saved main stage: {main_file_path}")

    # Close the current stage before opening the new one
    # Clear pending edits to avoid save prompt
    omni.usd.get_context().set_pending_edit(False)
    omni.usd.get_context().close_stage()
    
    # Open the new main stage in Kit
    print(f"\n=== Opening converted file in Kit ===")
    print(f"  Type of main_file_path: {type(main_file_path)}")
    print(f"  Value of main_file_path: {main_file_path}")
    omni.usd.get_context().open_stage(main_file_path)
    print(f"  Opened: {main_file_path}")
    
    print(f"\n=== Process Complete! ===")
    print(f"Created files:")
    print(f"  - {internal_path} (contains {internal_count} internal meshes)")
    print(f"  - {external_path} (contains {external_count} external meshes)")
    print(f"  - {main_file_path} (new main file with payloads)")
    print(f"Original file unchanged: {stage_path}")
    print(f"\nFile structure:")
    print(f"  {stage_name}{stage_ext}           <- Original file")
    print(f"  {stage_name}_main{stage_ext}     <- Main working file") 
    print(f"  payloads/")
    print(f"    |-- internal.usd       <- Internal meshes")
    print(f"    +-- external.usd       <- External meshes")


def force_show_prims():
    prim_paths_to_show = [
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__347239P1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__342291P1_ASM_ASM_1_1_/tn__342291P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__340749G3_ASM_ASM_1_/tn__334009P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__340749G3_ASM_ASM_1_/tn__342270P5_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__340749G3_ASM_ASM_1_/tn__342277P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__341551G1_ASM_ASM_1_/tn__341547P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__341551G1_ASM_ASM_1_/tn__341546P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__341547P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__341546P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086389G1_ASM_1_/tn__333176G1_ASM_ASM_1_/tn__333176P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086389G1_ASM_1_/tn__184724P1_DA250_01_PAR_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__342398G1_ASM_ASM_1_1_/tn__342398P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__342290P1_ASM_ASM_1_/tn__342290P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__342289P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__347241P1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__342291P1_ASM_ASM_1_1_/tn__342291P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__342288P1_ASM_ASM_1_1_/tn__342288P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__342289P1_PSM_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__341551G1_ASM_ASM_1_/tn__341587P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__342493P1_PSM_1_2_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__334231G2_ASM_ASM_1_1_/tn__340367P1_NONSYMMETRICAL_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__342493P1_PSM_1_3_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__334231G2_ASM_ASM_1_/tn__340367P1_NONSYMMETRICAL_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086389G1_ASM_1_/tn__184724P1_DA250_02_PAR_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__341551G1_ASM_ASM_1_/tn__341554P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__341546P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__341554P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__184724P1_CW250_09_1_2_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__184724P1_CW250_09_1_3_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__184724P1_CW250_07_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__184724P1_CW250_07_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__184724P1_CW250_06_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__184724P1_CW250_04_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__347227GX_SE_ASM_1_/tn__342138P1_PSM_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__347227GX_SE_ASM_1_/tn__343817P1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__301094P1_1_2_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__301094P1_1_2_/surface_1",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__301094P1_1_2_/surface_2",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__304940P1_PAR_1_2_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__304940P1_PAR_1_2_/surface_1",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__304940P1_PAR_1_2_/surface_3",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__1A12743P2_REV8_1_2_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__1A12743P2_REV8_1_2_/surface_1",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__1A12743P2_REV8_1_2_/surface_2",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__301094P1_1_3_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__301094P1_1_3_/surface_1",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__301094P1_1_3_/surface_2",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__304940P1_PAR_1_3_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__304940P1_PAR_1_3_/surface_1",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__304940P1_PAR_1_3_/surface_2",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__1A12743P2_REV8_1_3_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__1A12743P2_REV8_1_3_/surface_1",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__1A12743P2_REV8_1_3_/surface_2",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__340749G3_ASM_ASM_1_/tn__334009P1_PSM_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__10020270G1_ASM_1_/tn__184724P1_DA250_ORIFICE_PAR_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__10020270G1_ASM_1_2_/tn__184724P1_DA250_ORIFICE_PAR_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__10020270G1_ASM_1_1_/tn__184724P1_DA250_ORIFICE_PAR_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__342291P1_ASM_ASM_1_/tn__342291P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341117G0_ASM_ASM_1_/tn__341109P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__340745GX_ASM_1_/tn__340745G0_ASM_ASM_1_/tn__340749G3_ASM_ASM_1_/tn__333999P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__347227GX_SE_ASM_1_/tn__339887P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__10024919G2_ASM_1_/tn__P222A_1_1_mD/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__10024919G1_ASM_1_/tn__P222A_1_1_mD/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__347227GX_SE_ASM_1_/tn__347236P1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__347227GX_SE_ASM_1_/tn__10021693P1_1_2_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__347227GX_SE_ASM_1_/tn__10021693P1_1_3_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__347227GX_SE_ASM_1_/tn__347235P1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__10087275P1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__10087275P3_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10087032G02_ASM_1_/tn__10087048P1_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10087032G02_ASM_1_/tn__P150170_1_oD/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10087032G02_ASM_1_/tn__P150170_1_1_lG/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__10086408G1_ASM_1_/tn__340201P1_PSM_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086410G2_ASM_1_/tn__340010G00_ASM_ASM_1_/tn__10031037P1_PSM_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_13_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_12_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_11_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_10_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_9_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_8_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_7_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_6_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_5_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_4_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_3_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_2_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_/tn__333254P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_2_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_3_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_4_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_5_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_6_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_7_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_8_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_9_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_10_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_11_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_12_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__341551G1_ASM_ASM_1_1_/tn__333254P1_PSM_1_13_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10087032G02_ASM_1_/tn__10087048P1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__10024919G2_ASM_1_/tn__10024919P2_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__10024919G1_ASM_1_/tn__10024919P1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_2_/tn__182673P8_INSERT_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_2_/tn__182673P8_CLAMP_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_2_/tn__182673P8_CLAMP_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_2_/tn__182673_STUD_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_1_/tn__182673P8_INSERT_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_/tn__182673P8_INSERT_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_/tn__182673P8_CLAMP_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_/tn__182673P8_CLAMP_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_1_/tn__182673P8_CLAMP_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_1_/tn__182673P8_CLAMP_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_1_/tn__182673_STUD_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__10086385G2_ASM_1_/tn__182673P8_ASM_ASM_1_/tn__182673_STUD_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_1_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_2_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_3_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_4_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_5_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_6_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_7_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_8_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_9_/surface_0",
        "/World/CW375/CW375_ETO_E214846_SUBMITTAL_ASM/tn__339059P1_PAR_1_/tn__339059P1_PAR_1_10_/surface_0",

    ]
    usd_context = omni.usd.get_context()
    stage = usd_context.get_stage()
    for prim_path in prim_paths_to_show:
        prim = stage.GetPrimAtPath(prim_path)
        if prim.IsValid():
            imageable = UsdGeom.Imageable(prim)
            if imageable:
                imageable.MakeVisible()
                print(f"Force-showed prim: {prim_path}")
            else:
                print(f"Warning: Prim is not imageable: {prim_path}")

force_show_prims()
create_internal_external_files()
# # Example usage and test functions
# if __name__ == "__main__":
#     print("This script will:")
#     print("1. Create payloads/ directory for organization")
#     print("2. Create payloads/internal.usd from current stage (invisible meshes)")
#     print("3. Create payloads/external.usd from current stage (visible meshes)")  
#     print("4. Restructure hierarchy: /internal/Looks/Material1 (remove intermediate prim)")
#     print("5. Update material binding paths after hierarchy changes")
#     print("6. Create NEW main file with payloads (avoids UI prim invalidation)")
#     print("7. Open the new main file in Kit")
#     print("=" * 80)
    
#     # Execute the asset splitting workflow
#     force_show_prims()
#     create_internal_external_files()
