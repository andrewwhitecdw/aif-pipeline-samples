# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
from pxr import Usd, UsdGeom


def find_meshes_with_attribute(stage=None, attribute_name="hidden", attribute_value=True, root_prim_path="/"):
    """
    Find all meshes with a specific attribute value.
    
    This is a pure getter function with no side effects - it only searches
    and returns matching mesh paths without modifying the stage.
    
    Args:
        stage: USD Stage (if None, uses current stage)
        attribute_name: Name of the attribute to search for (default: "hidden")
        attribute_value: Value to match (default: True). Can be bool, int, float, or string
        root_prim_path: Path to start searching from (default is root)
        
    Returns:
        list: Paths (as strings) of meshes that match the attribute criteria
    
    Examples:
        # Find meshes where hidden=True
        hidden_meshes = find_meshes_with_attribute(stage, "hidden", True)
        
        # Find meshes where quality="low"
        low_quality = find_meshes_with_attribute(stage, "quality", "low")
        
        # Find meshes where LOD=0
        lod_zero = find_meshes_with_attribute(stage, "LOD", 0)
        
        # Search under a specific path
        meshes = find_meshes_with_attribute(
            stage, 
            "material_type", 
            "glass",
            root_prim_path="/World/Building"
        )
    """
    if stage is None:
        print("A stage is required when not in a Kit session")
        return []
        # In a Kit session only:
        # import omni.usd
        # stage = omni.usd.get_context().get_stage()
    
    if not stage:
        print("Error: No stage available!")
        return []
    
    # Find all meshes with the specified attribute value
    matching_meshes = []
    
    def traverse_hierarchy(prim):
        # Check if this is a mesh
        if prim.IsA(UsdGeom.Mesh):
            # Check for the specified attribute
            attr = prim.GetAttribute(attribute_name)
            if attr and attr.IsValid():
                current_value = attr.Get()
                # Compare values (handle different types)
                if current_value == attribute_value:
                    matching_meshes.append(str(prim.GetPath()))
        
        # Traverse children
        for child in prim.GetAllChildren():
            traverse_hierarchy(child)
    
    # Start traversal from root or specified path
    root_prim = stage.GetPrimAtPath(root_prim_path)
    if not root_prim.IsValid():
        print(f"Error: Root prim not found at {root_prim_path}")
        return []
    
    print(f"Searching for meshes with {attribute_name}={attribute_value} under {root_prim_path}...")
    traverse_hierarchy(root_prim)
    
    if not matching_meshes:
        print(f"No meshes found with {attribute_name}={attribute_value}.")
        return []
    
    print(f"\nFound {len(matching_meshes)} matching meshes:")
    for mesh_path in matching_meshes:
        print(f"  {mesh_path}")
    
    return matching_meshes


# Example usage
if __name__ == "__main__":
    import os
    from pathlib import Path
    
    # Determine if we're running in Kit or standalone
    try:
        import omni.usd
        in_kit = True
    except ImportError:
        in_kit = False
    
    if in_kit:
        # Running in USD Composer - use the currently open stage
        print("Running in USD Composer - using current stage")
        stage = omni.usd.get_context().get_stage()
        
        if not stage:
            print("No stage is currently open!")
            print("Please open: scripts/data/stage/test_scene_with_hidden_attr.usda")
        else:
            print(f"Using stage: {stage.GetRootLayer().identifier}")
    else:
        # Running standalone - open the test scene with relative path
        # Get the script directory and build path to test scene
        script_dir = Path(__file__).parent
        test_scene = script_dir / "../data/stage/test_scene_with_hidden_attr.usda"
        
        if not test_scene.exists():
            print(f"Test scene not found at: {test_scene.absolute()}")
            print("Please run from scripts/examples/ directory or update the path")
            stage = None
        else:
            stage = Usd.Stage.Open(str(test_scene))
            print(f"Opened test scene: {test_scene}")
    
    if stage:
        # Example 1: Find meshes where hidden=True
        print("\n" + "="*60)
        hidden_meshes = find_meshes_with_attribute(stage, "hidden", True)
        print(f"\nReturned {len(hidden_meshes)} mesh paths with hidden=True")
        
        # Example 2: Find meshes where hidden=False (explicitly set)
        print("\n" + "="*60)
        visible_meshes = find_meshes_with_attribute(stage, "hidden", False)
        print(f"Found {len(visible_meshes)} meshes with hidden=False")
        
        # Example 3: Find meshes with a custom quality attribute set to "low"
        # low_quality = find_meshes_with_attribute(stage, "quality", "low")
        
        # Example 4: Find meshes where LOD level is 0
        # lod_zero = find_meshes_with_attribute(stage, "LOD", 0)
        
        # Example 5: Search under a specific path
        # meshes = find_meshes_with_attribute(
        #     stage, 
        #     "hidden", 
        #     True,
        #     root_prim_path="/World"
        # )
        
        # You can then process the returned list as needed:
        print("\n" + "="*60)
        print("Meshes with hidden attr set to True found:")
        for mesh_path in hidden_meshes:
            # Do something with each mesh
            prim = stage.GetPrimAtPath(mesh_path)
            print(f"  {mesh_path}")
            # Example: Could hide, delete, or modify these meshes
