# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Stage Transform Configuration
=============================

Applies transforms to the asset's root Xform.

This module provides a unified function to orient assets correctly. CAD assets 
may not be properly aligned (facing the wrong direction) and need to be rotated 
to face forward (X-forward) for use in Omniverse.

Main Function:
    transform_stage(translate, rotate, scale, up_axis)

Parameters:
    translate: (x, y, z) translation in scene units (default: (0, 0, 0))
    rotate: (x, y, z) rotation in degrees (default: (0, 0, 0))
    scale: (x, y, z) scale factors (default: (1, 1, 1))
    up_axis: 'Y', 'Z', or None to skip (default: None - don't change up-axis)

Note on up_axis:
    Setting the up-axis via stage metadata (UsdGeom.SetStageUpAxis) is typically
    only needed as a workaround for CAD converter bugs that produce incorrect
    up-axis metadata. In most cases, leave up_axis=None and use rotation to
    orient the asset correctly.

Common Use Cases:
    # Rotate 90 degrees around Y to change forward direction
    transform_stage(rotate=(0, 90, 0))
    
    # Apply translation offset
    transform_stage(translate=(0, 108, 0))
    
    # Full transform configuration
    transform_stage(translate=(0, 0, 0), rotate=(0, 90, 0), scale=(1, 1, 1))
    
    # Override up-axis (only for converter bug workaround)
    transform_stage(up_axis='Y')

USD Concepts: XformOps (translate, rotate, scale), transform composition
"""

import omni.usd
from pxr import UsdGeom, Gf


def find_target_xform(stage):
    """
    Find the target Xform prim to apply transforms to.
    Expects exactly one Xform child under the default prim.
    
    Returns:
        The first Xform child prim under the default prim
        
    Raises:
        RuntimeError: If no default prim, no Xform children, or multiple Xform children
    """
    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        raise RuntimeError("Error: No default prim found in the stage")
    
    print(f"Default prim: {default_prim.GetPath()}")
    
    # Find all Xform children
    xform_children = []
    for child in default_prim.GetChildren():
        if child.IsValid() and child.IsA(UsdGeom.Xform):
            xform_children.append(child)
    
    if len(xform_children) == 0:
        raise RuntimeError(f"Error: No Xform prims found under default prim {default_prim.GetPath()}")
    elif len(xform_children) > 1:
        xform_paths = [str(xform.GetPath()) for xform in xform_children]
        raise RuntimeError(f"Error: Multiple Xform prims found: {xform_paths}")
    
    return xform_children[0]


def ensure_default_prim_xform(stage):
    """
    Ensure the default prim has basic transform operations.
    Adds identity translate, rotate, and scale ops if none exist.
    """
    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        return
    
    if not default_prim.IsA(UsdGeom.Xformable):
        UsdGeom.Xformable(default_prim)
    
    default_xformable = UsdGeom.Xformable(default_prim)
    
    existing_ops = default_xformable.GetOrderedXformOps()
    if not existing_ops:
        translate_op = default_xformable.AddTranslateOp()
        translate_op.Set(Gf.Vec3d(0.0, 0.0, 0.0))
        
        rotate_op = default_xformable.AddRotateXYZOp()
        rotate_op.Set(Gf.Vec3f(0.0, 0.0, 0.0))
        
        scale_op = default_xformable.AddScaleOp()
        scale_op.Set(Gf.Vec3f(1.0, 1.0, 1.0))
        
        print(f"Added identity transform ops to default prim: {default_prim.GetPath()}")


def clear_xform_ops(prim, xformable):
    """Clear all xform operations from a prim."""
    xformable.ClearXformOpOrder()
    
    # Remove all xformOp attributes
    for attr in prim.GetAttributes():
        attr_name = attr.GetName()
        if attr_name.startswith("xformOp:"):
            prim.RemoveProperty(attr_name)


def transform_stage(
    translate=(0.0, 0.0, 0.0),
    rotate=(0.0, 0.0, 0.0),
    scale=(1.0, 1.0, 1.0),
    up_axis=None
):
    """
    Apply transform to the asset's root Xform, optionally setting stage up-axis.
    
    Args:
        translate: (x, y, z) translation in scene units (default: (0, 0, 0))
        rotate: (x, y, z) rotation in degrees (default: (0, 0, 0))
        scale: (x, y, z) scale factors (default: (1, 1, 1))
        up_axis: 'Y', 'Z', or None to skip (default: None - don't change up-axis)
                 Note: Only use this as a workaround for CAD converter bugs.
    
    Returns:
        bool: True if successful
        
    Raises:
        RuntimeError: If stage is invalid or target xform cannot be found
    """
    stage = omni.usd.get_context().get_stage()
    if not stage:
        raise RuntimeError("Error: No active stage found")
    
    # Set stage up axis only if explicitly requested (workaround for converter bugs)
    if up_axis is not None:
        up_axis = up_axis.upper()
        if up_axis == 'Y':
            UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
            print("Set stage up axis to Y-up (converter bug workaround)")
        elif up_axis == 'Z':
            UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
            print("Set stage up axis to Z-up (converter bug workaround)")
        else:
            raise ValueError(f"Invalid up_axis '{up_axis}'. Must be 'Y', 'Z', or None.")
    
    # Ensure default prim has transform ops
    ensure_default_prim_xform(stage)
    
    # Find target xform
    target_xform_prim = find_target_xform(stage)
    prim_path = target_xform_prim.GetPath()
    print(f"Target Xform: {prim_path}")
    
    xformable = UsdGeom.Xformable(target_xform_prim)
    
    # Clear existing transform ops
    clear_xform_ops(target_xform_prim, xformable)
    
    # Apply new transform ops in T-R-S order
    final_translate = Gf.Vec3d(*translate)
    final_rotate = Gf.Vec3f(*rotate)
    final_scale = Gf.Vec3f(*scale)
    
    translate_op = xformable.AddTranslateOp()
    translate_op.Set(final_translate)
    
    rotate_op = xformable.AddRotateXYZOp()
    rotate_op.Set(final_rotate)
    
    scale_op = xformable.AddScaleOp()
    scale_op.Set(final_scale)
    
    print(f"Applied transform to {prim_path}:")
    print(f"  Translate: ({final_translate[0]:.3f}, {final_translate[1]:.3f}, {final_translate[2]:.3f})")
    print(f"  Rotate XYZ: ({final_rotate[0]:.1f}, {final_rotate[1]:.1f}, {final_rotate[2]:.1f}) degrees")
    print(f"  Scale: ({final_scale[0]:.3f}, {final_scale[1]:.3f}, {final_scale[2]:.3f})")
    
    return True


# Convenience functions for common operations

def set_z_up():
    """Set stage up-axis to Z (workaround for converter bugs only)."""
    return transform_stage(up_axis='Z')


def set_y_up():
    """Set stage up-axis to Y (workaround for converter bugs only)."""
    return transform_stage(up_axis='Y')


def rotate_x(degrees=90):
    """Rotate around X-axis by specified degrees (default: 90)."""
    return transform_stage(rotate=(degrees, 0, 0))


def rotate_y(degrees=90):
    """Rotate around Y-axis by specified degrees (default: 90)."""
    return transform_stage(rotate=(0, degrees, 0))


def rotate_z(degrees=90):
    """Rotate around Z-axis by specified degrees (default: 90)."""
    return transform_stage(rotate=(0, 0, degrees))


def identity_transform():
    """Apply identity transform (reset to origin with no rotation/scale)."""
    return transform_stage()


# Note: When using exec(compile(...)) to load this script in Scene Optimizer Python processors,
# __name__ defaults to "__main__", so code in an "if __name__ == '__main__':" block would auto-execute.
# To avoid this, call the function explicitly from your processor after exec().
# See generic_preset.json for usage example.
#
# Example usage:
#
# # Simple rotation to face forward
# rotate_y(90)
#
# # Full transform with all parameters
# transform_stage(
#     translate=(0, 108, 0),      # Move up 108 units
#     rotate=(0, 90, 0),          # Rotate 90 degrees around Y
#     scale=(1, 1, 1),            # No scaling
#     up_axis='Y'                 # Set Y-up (only for converter bug workaround)
# )

