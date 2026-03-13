# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Scene Optimizer Occluder Creation
=================================

Creates reference geometry to help Scene Optimizer's "findHiddenMeshes" processor
more easily identify internal components. The processor tests for hidden geometry
and uses this occluder as a reference to simplify internal component detection.

Workflow: Create Occluder -> findHiddenMeshes Testing -> Hide Internal Components

USD Concepts: Kit mesh commands, transform ops, scene hierarchy
"""

import omni.kit.commands
import omni.usd
from pxr import UsdGeom


def get_default_prim_path():
    """
    Find appropriate parent prim for occluder geometry.
    USD concepts: stage traversal, default prim, hierarchical paths
    """
    stage = omni.usd.get_context().get_stage()
    
    # USD: Get active stage context
    if not stage:
        print("Error: No stage available!")
        return None
    
    # USD: Get primary asset root from stage metadata
    default_prim = stage.GetDefaultPrim()
    
    if default_prim and default_prim.IsValid():
        default_path = str(default_prim.GetPath())
        print(f"Found default prim: {default_path}")
        return default_path
    else:
        # USD: Fallback to first valid prim in scene hierarchy
        for prim in stage.Traverse():
            if prim.GetPath() != "/":  # Skip pseudoroot
                default_path = str(prim.GetPath())
                print(f"No default prim found, using first prim: {default_path}")
                return default_path
        
        # If no prims exist, use root
        print("No prims found, using root path")
        return "/"


def create_cube_mesh():
    """
    Create reference geometry to assist Scene Optimizer's "findHiddenMeshes" processor.
    This geometry helps the processor identify internal components more efficiently.
    USD concepts: Kit commands, mesh primitives, transform operations
    """
    print("Creating 'Occluder' cube mesh using CreateMeshPrimCommand...")
    
    # Get the default prim path
    default_path = get_default_prim_path()
    
    if default_path is None:
        print("Could not determine default prim path")
        return None
    
    # USD: Build hierarchical path for occluder
    if default_path == "/":
        cube_path = "/Occluder"
    else:
        cube_path = f"{default_path}/Occluder"
    
    try:
        # Kit: High-level mesh creation (handles vertices, faces, normals, UVs)
        result, path = omni.kit.commands.execute(
            "CreateMeshPrimCommand",
            prim_type="Cube",
            prim_path=cube_path
        )
        
        if result:
            print(f"Successfully created cube at: {path}")
            
            # USD: Access newly created prim for transform setup
            stage = omni.usd.get_context().get_stage()
            cube_prim = stage.GetPrimAtPath(path)
            
            if cube_prim.IsValid():
                print("Setting transform properties...")
                
                # USD: Apply Xformable schema for transform operations
                xformable = UsdGeom.Xformable(cube_prim)
                
                # USD: Position reference geometry to assist hidden mesh detection
                translate_op = xformable.GetTranslateOp()
                if not translate_op:
                    translate_op = xformable.AddTranslateOp()
                translate_op.Set((-0.00987, -0.30165, 1.72061))
                print(f"Set translation: (-0.00987, -0.30165, 1.72061)")

                # USD: Identity rotation (axis-aligned cube)
                rotate_op = xformable.GetRotateXYZOp()
                if not rotate_op:
                    rotate_op = xformable.AddRotateXYZOp()
                rotate_op.Set((0, 0, 0))
                print(f"Set rotation: (0, 0, 0)")
                
                # USD: Reference dimensions to help processor identify internal geometry
                scale_op = xformable.GetScaleOp()
                if not scale_op:
                    scale_op = xformable.AddScaleOp()
                scale_op.Set((1.35821, 2.87143, 3.2))  # Helps processor distinguish internal components
                print(f" Set scale: (1.35821, 2.87143, 3.2)")
                
                print("Transform properties set successfully!")
            else:
                print("Warning: Could not access created prim to set transforms")
            
            return path
        else:
            print("Failed to create cube with CreateMeshPrimCommand")
            return None
    
    except Exception as e:
        print(f"Error with CreateMeshPrimCommand: {e}")
        return None

def create_cube_mesh_2():
    """
    Create reference geometry to assist Scene Optimizer's "findHiddenMeshes" processor.
    This geometry helps the processor identify internal components more efficiently.
    USD concepts: Kit commands, mesh primitives, transform operations
    """
    print("Creating 'Occluder' cube mesh using CreateMeshPrimCommand...")
    
    # Get the default prim path
    default_path = get_default_prim_path()
    
    if default_path is None:
        print("Could not determine default prim path")
        return None
    
    # USD: Build hierarchical path for occluder
    if default_path == "/":
        cube_path = "/Occluder_2"
    else:
        cube_path = f"{default_path}/Occluder_2"
    
    try:
        # Kit: High-level mesh creation (handles vertices, faces, normals, UVs)
        result, path = omni.kit.commands.execute(
            "CreateMeshPrimCommand",
            prim_type="Cube",
            prim_path=cube_path
        )
        
        if result:
            print(f"Successfully created cube_2 at: {path}")
            
            # USD: Access newly created prim for transform setup
            stage = omni.usd.get_context().get_stage()
            cube_prim = stage.GetPrimAtPath(path)
            
            if cube_prim.IsValid():
                print("Setting transform properties...")
                
                # USD: Apply Xformable schema for transform operations
                xformable = UsdGeom.Xformable(cube_prim)
                
                # USD: Position reference geometry to assist hidden mesh detection
                translate_op = xformable.GetTranslateOp()
                if not translate_op:
                    translate_op = xformable.AddTranslateOp()
                translate_op.Set((-0.00987, 1.41829, 1.11213))
                print(f"Set translation: (-0.00987, 1.41829, 1.11213)")

                # USD: Identity rotation (axis-aligned cube)
                rotate_op = xformable.GetRotateXYZOp()
                if not rotate_op:
                    rotate_op = xformable.AddRotateXYZOp()
                rotate_op.Set((0, 0, 0))
                print(f"Set rotation: (0, 0, 0)")
                
                # USD: Reference dimensions to help processor identify internal geometry
                scale_op = xformable.GetScaleOp()
                if not scale_op:
                    scale_op = xformable.AddScaleOp()
                scale_op.Set((1.4027, 0.69557, 2.1425))  # Helps processor distinguish internal components
                print(f" Set scale: (1.4027, 0.69557, 2.1425)")
                
                print("Transform properties set successfully!")
            else:
                print("Warning: Could not access created prim to set transforms")
            
            return path
        else:
            print("Failed to create cube with CreateMeshPrimCommand")
            return None
    
    except Exception as e:
        print(f"Error with CreateMeshPrimCommand: {e}")
        return None

create_cube_mesh()
create_cube_mesh_2()

# # Scene Optimizer preprocessing: Create reference geometry to assist findHiddenMeshes processor
# if __name__ == "__main__":
#     create_cube_mesh()
#     create_cube_mesh_2()
