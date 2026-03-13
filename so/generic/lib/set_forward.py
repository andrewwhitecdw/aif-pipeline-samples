# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Asset Rotation Script
=====================

Before running edit stage metrics, you may want to set the correct forward axis.

Rotates the asset 90 degrees around the Y-axis.
This might be needed if the CAD assets is not aligning with the correct forward direction.

The script applies a 90-degree Y-axis rotation to the first Xform child under the default prim.
"""

import omni.usd
from pxr import UsdGeom, Gf

def find_target_xform(stage):
    """
    Find the target Xform prim to apply rotation to.
    Expects exactly one Xform child under the default prim.
    """
    # Get the default prim (main asset root)
    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        raise RuntimeError("Error: No default prim found in the stage")
    
    print(f"Default prim found at: {default_prim.GetPath()}")
    
    # Find all Xform children
    xform_children = []
    for child in default_prim.GetChildren():
        if child.IsValid() and child.IsA(UsdGeom.Xform):
            xform_children.append(child)
    
    # Validate we have exactly one Xform
    if len(xform_children) == 0:
        raise RuntimeError(f"Error: No Xform prims found under default prim {default_prim.GetPath()}")
    elif len(xform_children) > 1:
        xform_paths = [xform.GetPath() for xform in xform_children]
        raise RuntimeError(f"Error: Multiple Xform prims found under default prim {default_prim.GetPath()}: {xform_paths}")
    
    return xform_children[0]

def ensure_default_prim_xform(stage):
    """
    Ensure the default prim has basic transform operations.
    Adds identity translate, rotate, and scale ops if none exist.
    """
    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        return
    
    # Make prim transformable if it isn't already
    if not default_prim.IsA(UsdGeom.Xformable):
        UsdGeom.Xformable(default_prim)
    
    default_xformable = UsdGeom.Xformable(default_prim)
    
    # Check if transform ops already exist
    existing_ops = default_xformable.GetOrderedXformOps()
    if not existing_ops:
        # Add identity transforms in T-R-S order
        translate_op = default_xformable.AddTranslateOp()
        translate_op.Set(Gf.Vec3d(0.0, 0.0, 0.0))
        
        rotate_op = default_xformable.AddRotateXYZOp()
        rotate_op.Set(Gf.Vec3f(0.0, 0.0, 0.0))
        
        scale_op = default_xformable.AddScaleOp()
        scale_op.Set(Gf.Vec3f(1.0, 1.0, 1.0))
        
        print(f"Added identity transform ops to default prim: {default_prim.GetPath()}")

def set_x_forward():
    """
    Apply 90-degree Y-axis rotation to convert asset from Y-forward to X-forward orientation.
    Decomposes any existing matrix4d transforms into translate, rotate, scale operations.
    """
    stage = omni.usd.get_context().get_stage()

    #Sometimes it is necessary to set the layer to some other up axis in session to fix a lying down asset - bug in converter
    # UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
    # print("Set stage up axis to Y up")
    
    try:
        # Ensure default prim has transform ops
        ensure_default_prim_xform(stage)
        
        # Find the target Xform (must be exactly one under default prim)
        target_xform_prim = find_target_xform(stage)
        prim_path = target_xform_prim.GetPath()
        
        print(f"Found target Xform prim at: {prim_path}")
        
        xformable = UsdGeom.Xformable(target_xform_prim)
        
        # Get the current local transformation matrix (before clearing)
        existing_ops = xformable.GetOrderedXformOps()
        existing_matrix = Gf.Matrix4d(1.0)  # Identity by default
        
        if existing_ops:
            # Compute the accumulated local transform
            existing_matrix = xformable.GetLocalTransformation()
            print(f"Decomposing existing transform matrix")
        
        # Decompose the matrix into translate, rotate, scale components
        translation = existing_matrix.ExtractTranslation()
        
        # Extract rotation as quaternion
        rotation_quat = existing_matrix.ExtractRotationQuat()
        
        # Extract scale by removing rotation and translation
        # Create a matrix with just rotation and translation removed
        rotation_matrix = existing_matrix.RemoveScaleShear()
        
        # Get scale from the original matrix
        # The scale is the length of each basis vector after removing rotation
        mat_no_translate = Gf.Matrix4d(existing_matrix)
        mat_no_translate.SetTranslateOnly(Gf.Vec3d(0, 0, 0))
        
        # Extract scale from the row vectors
        scale = Gf.Vec3d(
            Gf.Vec3d(mat_no_translate.GetRow(0)[:3]).GetLength(),
            Gf.Vec3d(mat_no_translate.GetRow(1)[:3]).GetLength(),
            Gf.Vec3d(mat_no_translate.GetRow(2)[:3]).GetLength()
        )
        
        # Clear existing transform ops and remove their attributes
        # First clear the order
        xformable.ClearXformOpOrder()
        
        # Then remove all xformOp attributes from the prim
        prim_attrs = target_xform_prim.GetAttributes()
        for attr in prim_attrs:
            attr_name = attr.GetName()
            if attr_name.startswith("xformOp:"):
                target_xform_prim.RemoveProperty(attr_name)
                print(f"  Removed attribute: {attr_name}")
        
        # Add transform ops in T-R-S order
        # Translate: Preserve existing translation
        translate_op = xformable.AddTranslateOp()
        translate_op.Set(translation)
        
        # Rotate: Add 90 degrees around Y-axis (replacing existing rotation)
        # NOTE: Adjust this line to rotate on different axis as needed:
        #   X-axis: Gf.Vec3f(90.0, 0.0, 0.0)
        #   Y-axis: Gf.Vec3f(0.0, 90.0, 0.0)
        #   Z-axis: Gf.Vec3f(0.0, 0.0, 90.0)
        rotate_op = xformable.AddRotateXYZOp()
        new_rotation = Gf.Vec3f(0.0, 90.0, 0.0)
        rotate_op.Set(new_rotation)
        
        # Scale: Preserve existing scale
        scale_op = xformable.AddScaleOp()
        scale_op.Set(Gf.Vec3f(scale[0], scale[1], scale[2]))
        
        print(f"Replaced matrix4d with decomposed T-R-S transform on {prim_path}")
        print(f"  - Translate: ({translation[0]:.6f}, {translation[1]:.6f}, {translation[2]:.6f})")
        print(f"  - Rotate XYZ: ({new_rotation[0]}, {new_rotation[1]}, {new_rotation[2]}) degrees")
        print(f"  - Scale: ({scale[0]:.6f}, {scale[1]:.6f}, {scale[2]:.6f})")
        
    except RuntimeError as e:
        print(f"Failed to apply rotation: {e}")
        raise

# Execute rotation when script is run directly
if __name__ == "__main__":
    set_x_forward()
