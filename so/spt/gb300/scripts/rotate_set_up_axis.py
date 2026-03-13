# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
import omni.usd
from pxr import UsdGeom, Gf

"""
CAD Coordinate System Conversion Script
======================================

This script handles coordinate system conversion from CAD software to USD/Omniverse standards.
Many CAD applications use Y-forward coordinate systems, while USD typically uses Z-up, X-forward.

USD Transform Concepts Demonstrated:
- XformOps: USD's composable transform operations (translate, rotate, scale)
- Transform Stack: How USD evaluates transforms in specific order
- Stage Composition: Working with USD stages and prims
- Coordinate System Conventions: Industry standards for 3D orientation

Educational Note:
    USD transforms are "composable" - each XformOp contributes to the final transformation matrix.
    The order of operations matters: Translate -> Rotate -> Scale is the standard convention.
"""

import omni.usd
from pxr import UsdGeom, Gf, Sdf
import math

def find_target_xform(stage):
    """
    Find the target Xform prim for coordinate system conversion.
    
    USD Scene Hierarchy Concepts:
    - Default Prim: The root prim that defines the main asset in a USD file
    - Xform Prims: Transform nodes that can contain geometry or other prims
    - Prim Traversal: How to navigate USD's hierarchical scene structure
    
    Educational Note:
        In USD, every geometric transformation is represented by an Xform prim.
        This creates a clear separation between transform data and geometry data.
    """
    # USD Stage Navigation: Get the default prim (main asset root)
    # The default prim is specified in the stage's metadata and represents the primary asset
    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        raise RuntimeError("Error: No default prim found in the stage")
    
    print(f"Default prim found at: {default_prim.GetPath()}")
    
    # USD Prim Type Filtering: Find all Xform prims (transform nodes)
    # IsA() checks if a prim conforms to a specific USD schema (UsdGeom.Xform in this case)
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

def ensure_default_prim_xform(stage):
    """
    Ensure the default prim has basic transform operations.
    
    USD XformOps Concepts:
    - Xformable Interface: Any prim can be made transformable by applying this schema
    - Transform Ops Stack: Ordered list of transform operations (translate, rotate, scale)
    - Identity Transforms: Default values that don't change the geometry
    
    Educational Note:
        USD's transform system is "additive" - you can have multiple transform ops
        that combine to create the final transformation matrix.
    """
    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        return
    
    # USD Schema Application: Make any prim transformable by applying Xformable schema
    # This adds transform capabilities to prims that might not have them initially
    if not default_prim.IsA(UsdGeom.Xformable):
        UsdGeom.Xformable(default_prim)
    
    default_xformable = UsdGeom.Xformable(default_prim)
    
    # USD Transform Op Management: Check existing ops to avoid duplication
    # XformOps are ordered operations that combine to create final transform
    existing_ops = default_xformable.GetOrderedXformOps()
    if not existing_ops:
        # USD Transform Stack: Add identity transforms in standard T-R-S order
        # Translate, Rotate, Scale is the industry-standard transformation order
        
        # Translation Op: 3D position offset from origin
        translate_op = default_xformable.AddTranslateOp()
        translate_op.Set(Gf.Vec3d(0.0, 0.0, 0.0))  # Identity: no movement
        
        # Rotation Op: Euler angles in degrees (X, Y, Z rotation order)
        rotate_op = default_xformable.AddRotateXYZOp()
        rotate_op.Set(Gf.Vec3f(0.0, 0.0, 0.0))  # Identity: no rotation
        
        # Scale Op: Uniform or non-uniform scaling factors
        scale_op = default_xformable.AddScaleOp()
        scale_op.Set(Gf.Vec3f(1.0, 1.0, 1.0))  # Identity: original size
        
        print(f"Added identity transform ops to default prim: {default_prim.GetPath()}")

def set_x_forward_with_transform():
    """
    Convert CAD coordinate system to USD/Omniverse standard (X-forward).
    
    Coordinate System Conversion:
    - CAD Systems: Often use Y-forward, Z-up orientation
    - USD/Omniverse: Uses X-forward, Z-up orientation (right-handed)
    - Conversion: 90-degree rotation around Y-axis transforms Y-forward to X-forward
    
    Educational Note:
        This type of coordinate system conversion is common in digital content pipelines
        where assets flow between different software tools with different conventions.
    """
    stage = omni.usd.get_context().get_stage()
    # Set up axis to Y up
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
    print("Set stage up axis to Y up")

    try:
        # Ensure default prim has xform ops
        ensure_default_prim_xform(stage)
        
        # Find the target xform (must be exactly one under default prim)
        target_xform_prim = find_target_xform(stage)
        prim_path = target_xform_prim.GetPath()
        
        print(f"Found target Xform prim at: {prim_path}")
        
        # Rename the default prim to "GB300"
        # BatchNamespaceEdit is the proper USD way to rename prims atomically
        default_prim = stage.GetDefaultPrim()
        if default_prim and default_prim.IsValid():
            current_name = default_prim.GetName()
            if current_name != "GB300":
                old_path = default_prim.GetPath()
                new_path = old_path.GetParentPath().AppendChild("GB300")
                
                print(f"Renaming default prim from '{old_path}' to '{new_path}'")
                
                # Use BatchNamespaceEdit for atomic rename
                edit = Sdf.BatchNamespaceEdit()
                edit.Add(old_path, new_path)
                
                if stage.GetRootLayer().Apply(edit):
                    print(f"Successfully renamed default prim to: {new_path}")
                    # Update the stage's default prim to point to the new path
                    new_default_prim = stage.GetPrimAtPath(new_path)
                    stage.SetDefaultPrim(new_default_prim)
                    
                    # Update target_xform_prim reference since the parent path changed
                    new_target_path = Sdf.Path(str(prim_path).replace(str(old_path), str(new_path)))
                    target_xform_prim = stage.GetPrimAtPath(new_target_path)
                    prim_path = target_xform_prim.GetPath()
                    print(f"Updated target xform path to: {prim_path}")
                else:
                    print("Warning: Failed to rename default prim")
        
        # Get the Xformable (we already know it's an Xform)
        xformable = UsdGeom.Xformable(target_xform_prim)
        
        # USD Transform Reset: Clear existing ops to ensure clean transform stack
        # This prevents accumulation of transforms from previous operations
        xformable.ClearXformOpOrder()
        
        # USD Transform Composition: Build complete transform stack
        # Standard T-R-S order ensures predictable transform evaluation
        
        # Position Transform: No offset needed (keep at origin)
        translate_op = xformable.AddTranslateOp()
        translate_op.Set(Gf.Vec3d(0.0, 108.0, 0.0))  # Origin position
        
        # Orientation Transform: 90-degree Y-rotation converts Y-forward to X-forward
        # In USD, rotations are specified in degrees (not radians)
        rotate_op = xformable.AddRotateXYZOp()
        rotate_op.Set(Gf.Vec3f(0.0, 90.0, 0.0))  # Y-axis rotation for coordinate conversion
        
        # Scale Transform: Maintain original proportions
        scale_op = xformable.AddScaleOp()
        scale_op.Set(Gf.Vec3f(1.0, 1.0, 1.0))  # Unity scale (no size change)
        
        print(f"Applied transform ops to {prim_path}:")
        print("  - Translate: (0, 108.0, 0)")
        print("  - Rotate XYZ: (0, 90, 0) degrees (X-forward orientation)")
        print("  - Scale: (1, 1, 1)")
        print("Transform widget should now be available for this prim")
        
    except RuntimeError as e:
        print(f"Failed to apply rotation: {e}")
        raise

set_x_forward_with_transform()
