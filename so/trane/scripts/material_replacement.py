# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
USD Dynamic Material Replacement
================================

Replaces CAD-imported materials with standardized target materials using template mapping
and fallback strategies.

USD Concepts: UsdShade.Material, shader inputs, MaterialBindingAPI, Looks organization
Workflow: Analyze Materials -> Create Targets -> Replace Bindings -> Validate Results
"""

import omni.usd
from pxr import Usd, UsdShade, Sdf, UsdGeom
import omni.kit.commands

# Target material definitions
TARGET_MATERIALS = {
    "base": {
        "diffuse_color": (0.612, 0.47291, 0.31427),  # Beige
        "roughness": 0.21,
        "metallic": 0.21,
        "specular_level": 0.72
    },
    "screen": {
        "diffuse_color": (0.79151, 0.79151, 0.79151),  # Very light gray
        "roughness": 0.05,
        "metallic": 0.04,
        "specular_level": 1.0
    },
    "gray_plastic": {
        "diffuse_color": (0.14672, 0.14672, 0.14672),  # Light gray
        "roughness": 0.65,
        "metallic": 0.1,
        "specular_level": 1.0
    },
    "black_plastic": {
        "diffuse_color": (0.015, 0.015, 0.015),  # Black
        "roughness": 0.65,
        "metallic": 0.1,
        "specular_level": 1.0
    },
}

# Material replacement templates (relative to default prim)
MATERIAL_REPLACEMENT_TEMPLATES = {
    # Materials that become gray_plastic
    "Looks/Diffuse_45": "gray_plastic",

    # Materials that become black_plastic
    "Looks/Diffuse_9": "black_plastic",

    
    # Materials that become screen (light)
    "Looks/Diffuse": "screen",
}

# Fallback material for any unspecified materials
FALLBACK_MATERIAL = "base"

# Prim path overrides: Assign specific materials to specific prim paths
# If the path is an Xform, all meshes under it will receive the material
# Format: "prim_path": "target_material_name"
PRIM_PATH_MATERIAL_OVERRIDES = {
    # Example: Override specific components with materials
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/EVAPORATOR_MODULE/EVAP_150/tn__454310470001_": "base",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/EVAPORATOR_MODULE/EVAP_150/tn__454301730001_": "base",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/ECONOMIZER_PIPING_MODULE/tn__454321250001_SW_": "base",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/tn__454901610100_/tn__454106110300_1_": "base",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/tn__454901610100_/tn__454106110300_": "base",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/PURGE_MODULE/tn__454189170001_SW_/Mesh_137": "black_plastic",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/PURGE_MODULE/tn__454189170001_SW_/Mesh_138": "black_plastic",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/PURGE_MODULE/tn__454189170001_SW_/Mesh_15": "black_plastic",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/PURGE_MODULE/tn__454189170001_SW_/Mesh_17": "black_plastic",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/PURGE_MODULE/tn__454189170001_SW_/Mesh_18": "black_plastic",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/CONTROL_PANEL_MODULE/X62207771010/Mesh/Diffuse_51": "gray_plastic",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/CONTROL_PANEL_MODULE/X62207771010/Mesh/Diffuse_12":"black_plastic",
    "/tn__220LLstp_lC/tn__220LL_COPY_NVIDIA_27AUGUST_ASM_/CONTROL_PANEL_MODULE/DISPLAY_ARM": "gray_plastic",
}


def get_dynamic_material_replacements():
    """
    Build dynamic material replacement mapping using template patterns and fallbacks.
    USD concepts: default prim navigation, UsdShade.Material discovery, path construction
    """
    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("Error: No active stage found")
        return {}
    
    # USD: Get default prim path for relative material addressing
    default_prim = stage.GetDefaultPrim()
    if default_prim and default_prim.IsValid():
        default_prim_path = str(default_prim.GetPath())
    else:
        # USD fallback: extract from layer metadata 
        root_layer = stage.GetRootLayer()
        default_prim_name = root_layer.defaultPrim or "World"
        default_prim_path = f"/{default_prim_name}"
    
    print(f"Building material replacements for: {default_prim_path}")
    
    # USD: Build absolute material paths from relative templates
    dynamic_replacements = {}
    for template_path, target_material in MATERIAL_REPLACEMENT_TEMPLATES.items():
        full_path = f"{default_prim_path}/{template_path}"  # Convert to absolute path
        dynamic_replacements[full_path] = target_material
    
    # UsdShade: Discover all materials in Looks folder for fallback handling
    looks_path = f"{default_prim_path}/Looks"
    looks_prim = stage.GetPrimAtPath(looks_path)
    
    fallback_count = 0
    if looks_prim.IsValid():
        for child in looks_prim.GetAllChildren():
            if child.IsA(UsdShade.Material):  # USD material schema filtering
                material_path = str(child.GetPath())
                if material_path not in dynamic_replacements:
                    dynamic_replacements[material_path] = FALLBACK_MATERIAL
                    fallback_count += 1
    
    print(f"  {len(MATERIAL_REPLACEMENT_TEMPLATES)} explicit + {fallback_count} fallback = {len(dynamic_replacements)} total replacements")
    return dynamic_replacements


def create_or_find_material(material_name, material_props):
    """
    Create or reuse target material with PBR shader properties.
    USD concepts: material creation, UsdShade.Shader inputs, MDL integration
    """
    stage = omni.usd.get_context().get_stage()
    
    # USD: Build material path following Looks organization convention
    default_prim = stage.GetDefaultPrim()
    if default_prim and default_prim.IsValid():
        default_prim_path = str(default_prim.GetPath())
    else:
        root_layer = stage.GetRootLayer()
        default_prim_name = root_layer.defaultPrim or "World"
        default_prim_path = f"/{default_prim_name}"
    
    material_path = f"{default_prim_path}/Looks/{material_name}"  # Standard Looks folder
    
    # USD: Check for existing material to avoid duplication
    existing_material = stage.GetPrimAtPath(material_path)
    if existing_material.IsValid():
        print(f"  Reusing existing material: {material_path}")
        return material_path
    
    # Create new material
    print(f"  Creating new material: {material_path}")
    
    # Omniverse: Create MDL-based PBR material
    omni.kit.commands.execute('CreateMdlMaterialPrim',
        mtl_url='OmniPBR.mdl',    # NVIDIA MDL shader library
        mtl_name='OmniPBR',       # Physically-based rendering shader
        mtl_path=material_path    # Target USD path
    )
    
    # UsdShade: Configure PBR shader properties
    material_prim = stage.GetPrimAtPath(material_path)
    if material_prim.IsValid():
        # USD: Find shader prim within material
        for child in material_prim.GetAllChildren():
            if child.GetTypeName() == "Shader":
                shader = UsdShade.Shader(child)
                
                # UsdShade: Set diffuse color (base albedo)
                diffuse_input = shader.GetInput("diffuse_color_constant") or shader.CreateInput("diffuse_color_constant", Sdf.ValueTypeNames.Color3f)
                diffuse_input.Set(material_props["diffuse_color"])
                
                # UsdShade: Set surface roughness (0=mirror, 1=matte)
                roughness_input = shader.GetInput("reflection_roughness_constant") or shader.CreateInput("reflection_roughness_constant", Sdf.ValueTypeNames.Float)
                roughness_input.Set(material_props["roughness"])
                
                # UsdShade: Set metallic factor (0=dielectric, 1=metallic)
                metallic_input = shader.GetInput("metallic_constant") or shader.CreateInput("metallic_constant", Sdf.ValueTypeNames.Float)
                metallic_input.Set(material_props["metallic"])
                
                # UsdShade: Set specular reflection intensity
                specular_input = shader.GetInput("specular_level") or shader.CreateInput("specular_level", Sdf.ValueTypeNames.Float)
                specular_input.Set(material_props["specular_level"])
                
                break
    
    return material_path


def replace_material_bindings(old_material_path, new_material_path):
    """
    Replace material bindings across all geometry using MaterialBindingAPI.
    USD concepts: material binding relationships, direct vs collection bindings
    """
    stage = omni.usd.get_context().get_stage()
    
    # UsdShade: Find all prims with material bindings to old material
    bindings_found = []
    for prim in stage.Traverse():
        if prim.HasAPI(UsdShade.MaterialBindingAPI):  # Check for binding API
            binding_api = UsdShade.MaterialBindingAPI(prim)
            
            # UsdShade: Check direct material binding
            direct_binding = binding_api.GetDirectBinding()
            if direct_binding.GetMaterial() and str(direct_binding.GetMaterialPath()) == old_material_path:
                bindings_found.append(prim)
            
            # UsdShade: Check collection-based bindings
            for collection_binding in binding_api.GetCollectionBindings():
                if collection_binding.GetMaterial() and str(collection_binding.GetMaterialPath()) == old_material_path:
                    bindings_found.append(prim)
    
    if not bindings_found:
        print(f"    No bindings found for: {old_material_path}")
        return 0
    
    print(f"    Found {len(bindings_found)} bindings to replace")
    
    # Omniverse: Update bindings with proper inheritance strength
    updated_count = 0
    for prim in bindings_found:
        try:
            omni.kit.commands.execute('BindMaterial',
                prim_path=str(prim.GetPath()),
                material_path=new_material_path,
                strength='weakerThanDescendants'  # Allow child overrides
            )
            updated_count += 1
        except Exception as e:
            print(f"    Warning: Failed to rebind {prim.GetPath()}: {e}")
    
    return updated_count


def assign_fallback_to_unbound_meshes():
    """
    Assign base material to meshes that have no material binding.
    USD concepts: UsdGeom.Mesh, MaterialBindingAPI existence check, binding creation
    """
    print("\n=== Assigning Fallback Material to Unbound Meshes ===")
    stage = omni.usd.get_context().get_stage()
    
    if not stage:
        print("Error: No active stage found")
        return 0
    
    # Find or create the base material
    fallback_material_path = create_or_find_material("base", TARGET_MATERIALS["base"])
    
    # Find all meshes without material bindings
    unbound_meshes = []
    for prim in stage.Traverse():
        # Check if it's a mesh
        if prim.IsA(UsdGeom.Mesh):
            # Check if it has NO material binding
            has_binding = False
            if prim.HasAPI(UsdShade.MaterialBindingAPI):
                binding_api = UsdShade.MaterialBindingAPI(prim)
                direct_binding = binding_api.GetDirectBinding()
                if direct_binding.GetMaterial():
                    has_binding = True
            
            if not has_binding:
                unbound_meshes.append(prim)
    
    print(f"Found {len(unbound_meshes)} meshes without material assignments")
    
    # Assign fallback material to unbound meshes
    assigned_count = 0
    for prim in unbound_meshes:
        try:
            omni.kit.commands.execute('BindMaterial',
                prim_path=str(prim.GetPath()),
                material_path=fallback_material_path,
                strength='weakerThanDescendants'
            )
            assigned_count += 1
            print(f"  Assigned base to: {prim.GetPath()}")
        except Exception as e:
            print(f"  Warning: Failed to bind {prim.GetPath()}: {e}")
    
    print(f"Assigned base to {assigned_count} unbound meshes")
    return assigned_count


def apply_prim_path_overrides():
    """
    Apply material overrides to specific prim paths.
    If the prim is an Xform, assigns the material to all meshes in its hierarchy.
    If the prim is a GeomSubset, clears the parent mesh binding to allow subset override.
    
    USD concepts: Usd.PrimRange for hierarchy traversal, UsdGeom.Mesh/Xform type checking,
    UsdGeom.Subset for face-level material assignment, MaterialBindingAPI for binding materials
    """
    if not PRIM_PATH_MATERIAL_OVERRIDES:
        print("\n=== No Prim Path Overrides Configured ===")
        return 0
    
    print("\n=== Applying Prim Path Material Overrides ===")
    stage = omni.usd.get_context().get_stage()
    
    if not stage:
        print("Error: No active stage found")
        return 0
    
    total_overrides = 0
    cleared_mesh_bindings = set()  # Track meshes we've cleared bindings from
    
    for prim_path, target_material_name in PRIM_PATH_MATERIAL_OVERRIDES.items():
        print(f"\nProcessing override: {prim_path} -> {target_material_name}")
        
        # USD: Validate target material exists in config
        if target_material_name not in TARGET_MATERIALS:
            print(f"  Error: Unknown target material '{target_material_name}'")
            continue
        
        # USD: Get the prim at the specified path
        prim = stage.GetPrimAtPath(prim_path)
        if not prim.IsValid():
            print(f"  Warning: Prim not found at path: {prim_path}")
            continue
        
        # USD: Create or find the target material
        material_path = create_or_find_material(target_material_name, TARGET_MATERIALS[target_material_name])
        
        # USD: Check if prim is a GeomSubset (child of a Mesh for face-level materials)
        if prim.IsA(UsdGeom.Subset):
            print(f"  Prim is a GeomSubset, handling parent mesh binding...")
            
            # USD: Get the parent mesh prim
            parent_prim = prim.GetParent()
            if parent_prim and parent_prim.IsA(UsdGeom.Mesh):
                parent_path = str(parent_prim.GetPath())
                
                # Clear parent mesh binding only once to allow GeomSubset bindings to take effect
                # USD: strongerThanDescendants on parent would override GeomSubset bindings
                if parent_path not in cleared_mesh_bindings:
                    try:
                        # Unbind material from parent mesh (set to None)
                        omni.kit.commands.execute('BindMaterial',
                            prim_path=parent_path,
                            material_path=None,  # Clear the binding
                            strength='weakerThanDescendants'
                        )
                        cleared_mesh_bindings.add(parent_path)
                        print(f"    Cleared material binding on parent mesh: {parent_path}")
                    except Exception as e:
                        print(f"    Warning: Failed to clear parent mesh binding: {e}")
            
            # Bind material to the GeomSubset
            try:
                omni.kit.commands.execute('BindMaterial',
                    prim_path=str(prim.GetPath()),
                    material_path=material_path,
                    strength='weakerThanDescendants'  # Standard strength for subsets
                )
                total_overrides += 1
                print(f"    Assigned {target_material_name} to GeomSubset: {prim.GetPath()}")
            except Exception as e:
                print(f"    Warning: Failed to bind material to GeomSubset {prim.GetPath()}: {e}")
            continue
        
        # Collect prims to assign material to
        prims_to_assign = []
        
        # USD: Check if prim is a mesh directly
        if prim.IsA(UsdGeom.Mesh):
            prims_to_assign.append(prim)
            print(f"  Prim is a Mesh, assigning directly")
        
        # USD: Check if prim is an Xform (or any transformable) - traverse hierarchy for meshes
        elif prim.IsA(UsdGeom.Xformable):
            print(f"  Prim is an Xform, finding all meshes in hierarchy...")
            # USD: Use PrimRange to traverse all descendants
            for descendant in Usd.PrimRange(prim):
                if descendant.IsA(UsdGeom.Mesh):
                    prims_to_assign.append(descendant)
            print(f"  Found {len(prims_to_assign)} meshes under {prim_path}")
        
        else:
            print(f"  Warning: Prim at {prim_path} is neither a Mesh, Xform, nor GeomSubset (type: {prim.GetTypeName()})")
            continue
        
        # USD: Apply material binding to each prim using MaterialBindingAPI
        for target_prim in prims_to_assign:
            try:
                # Omniverse: Use BindMaterial command for proper undo support and binding
                omni.kit.commands.execute('BindMaterial',
                    prim_path=str(target_prim.GetPath()),
                    material_path=material_path,
                    strength='strongerThanDescendants'  # Override any inherited bindings
                )
                total_overrides += 1
                print(f"    Assigned {target_material_name} to: {target_prim.GetPath()}")
            except Exception as e:
                print(f"    Warning: Failed to bind material to {target_prim.GetPath()}: {e}")
    
    print(f"\nApplied {total_overrides} prim path material overrides")
    if cleared_mesh_bindings:
        print(f"Cleared bindings on {len(cleared_mesh_bindings)} parent meshes for GeomSubset overrides")
    return total_overrides


def replace_materials():
    """
    Execute complete material replacement workflow with template mapping and fallbacks.
    USD concepts: material organization, batch processing, binding validation
    """
    print("=== Material Replacement Process ===")
    stage = omni.usd.get_context().get_stage()
    
    if not stage:
        print("Error: No active stage found")
        return
    
    # USD: Build material replacement mapping
    material_replacements = get_dynamic_material_replacements()
    if not material_replacements:
        print("No material replacements to process")
        return
    
    # Optimization: Group replacements by target material to minimize creation
    target_groups = {}
    for old_path, target_name in material_replacements.items():
        if target_name not in target_groups:
            target_groups[target_name] = []
        target_groups[target_name].append(old_path)
    
    print(f"Processing {len(material_replacements)} replacements grouped into {len(target_groups)} targets")
    
    total_replacements = 0
    created_materials = {}
    
    # Process each target material group
    for target_name, old_material_paths in target_groups.items():
        print(f"\n=== Target Material: {target_name} ===")
        
        # Validate target material exists in config
        if target_name not in TARGET_MATERIALS:
            print(f"  Error: Unknown target material '{target_name}'")
            continue
        
        # USD: Create target material once per type for efficiency
        if target_name not in created_materials:
            new_material_path = create_or_find_material(target_name, TARGET_MATERIALS[target_name])
            created_materials[target_name] = new_material_path
        else:
            new_material_path = created_materials[target_name]
        
        # Replace all materials that map to this target
        group_replacements = 0
        for old_material_path in old_material_paths:
            # USD: Validate old material exists before replacement
            old_material_prim = stage.GetPrimAtPath(old_material_path)
            if not old_material_prim.IsValid():
                print(f"  Skipping missing material: {old_material_path}")
                continue
            
            # Replace bindings
            updated_count = replace_material_bindings(old_material_path, new_material_path)
            group_replacements += updated_count
            total_replacements += updated_count
        
        print(f"  {target_name}: {group_replacements} bindings updated")
    
    print(f"\n=== Complete ===")
    print(f"Created {len(created_materials)} target materials")
    print(f"Updated {total_replacements} total bindings")
    
    # Assign fallback material to meshes with no material binding
    unbound_assigned = assign_fallback_to_unbound_meshes()
    
    # Apply specific prim path overrides (runs last to take priority)
    overrides_applied = apply_prim_path_overrides()
    
    print(f"\n=== Final Summary ===")
    print(f"Total material bindings replaced: {total_replacements}")
    print(f"Total unbound meshes assigned fallback: {unbound_assigned}")
    print(f"Total prim path overrides applied: {overrides_applied}")

replace_materials()
# # Material standardization workflow: Replace CAD materials with production-ready PBR materials
# if __name__ == "__main__":
#     print("=== Dynamic Material Replacement ===")
#     replace_materials()