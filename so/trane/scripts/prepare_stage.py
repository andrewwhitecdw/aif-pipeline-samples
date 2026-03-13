# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Stage Preparation Script for Scene Optimizer
=============================================

This script prepares USD stages for optimization by:
- Setting the correct up-axis (Y-up)
- Applying clean transform operations to the scene hierarchy
- Removing unwanted prims specific to this asset

USD Concepts Demonstrated:
- Stage metrics (up-axis configuration)
- XformOps: USD's composable transform operations (translate, rotate, scale)
- Transform Stack: How USD evaluates transforms in specific order
- Prim removal for scene cleanup

Usage:
    This script is designed to be called via Scene Optimizer's pythonScript operation.
"""

import omni.usd
from pxr import UsdGeom, Gf, Sdf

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

def prepare_stage():
    """
    Prepare stage for optimization: set up axis, apply transforms, and remove unwanted prims.
    
    This function:
    - Sets the stage up-axis to Y
    - Ensures the default prim has proper transform operations
    - Applies identity transforms to the target xform for clean transform stack
    - Removes unwanted prims specific to this asset
    
    USD Concepts:
    - Stage metrics (up-axis)
    - XformOps and transform composition
    - Prim removal for scene cleanup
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
        
        # Get the Xformable (we already know it's an Xform)
        xformable = UsdGeom.Xformable(target_xform_prim)
        
        # USD Transform Reset: Clear existing ops to ensure clean transform stack
        # This prevents accumulation of transforms from previous operations
        xformable.ClearXformOpOrder()
        
        # USD Transform Composition: Build complete transform stack
        # Standard T-R-S order ensures predictable transform evaluation
        
        # Position Transform: No offset needed (keep at origin)
        translate_op = xformable.AddTranslateOp()
        translate_op.Set(Gf.Vec3d(0.0, 0.0, 0.0))  # Origin position
        
        # Orientation Transform: 90-degree Y-rotation converts Y-forward to X-forward
        # In USD, rotations are specified in degrees (not radians)
        rotate_op = xformable.AddRotateXYZOp()
        rotate_op.Set(Gf.Vec3f(0.0, 0.0, 0.0))  # Y-axis rotation for coordinate conversion
        
        # Scale Transform: Maintain original proportions
        scale_op = xformable.AddScaleOp()
        scale_op.Set(Gf.Vec3f(1.0, 1.0, 1.0))  # Unity scale (no size change)
        
        print(f"Applied transform ops to {prim_path}:")
        print("  - Translate: (0, 0, 0)")
        print("  - Rotate XYZ: (0, 0, 0) degrees (X-forward orientation)")
        print("  - Scale: (1, 1, 1)")
        print("Transform widget should now be available for this prim")
        
        # Delete unwanted prim
        prim_to_delete = "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/tn__45390501_SK_"
        if stage.GetPrimAtPath(prim_to_delete).IsValid():
            stage.RemovePrim(Sdf.Path(prim_to_delete))
            print(f"Deleted prim: {prim_to_delete}")
        else:
            print(f"Prim not found (already deleted or doesn't exist): {prim_to_delete}")
        
    except RuntimeError as e:
        print(f"Failed to apply rotation: {e}")
        raise

prepare_stage()

