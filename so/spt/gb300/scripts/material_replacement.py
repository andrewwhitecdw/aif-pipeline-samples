# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
USD Dynamic Material Replacement
================================

Replaces CAD-imported materials with standardized target materials using template mapping
and fallback strategies.

USD Concepts: UsdShade.Material, UsdPreviewSurface shader, MaterialBindingAPI, Looks organization
Workflow: Analyze Materials -> Create Targets -> Replace Bindings -> Validate Results
"""

import omni.usd
from pxr import Usd, UsdShade, Sdf, UsdGeom, Gf

# Target material definitions using UsdPreviewSurface input names
# UsdPreviewSurface inputs: diffuseColor, roughness, metallic, specularColor, ior, opacity, emissiveColor
TARGET_MATERIALS = {
    "metal_case": {
        "diffuseColor": (0.04845, 0.05019, 0.04928),  # Dark gray metal
        "roughness": 0.4,
        "metallic": 1.0,
        "ior": 1.5
    },
    "painted_metal_dark_gray": {
        "diffuseColor": (0.0179, 0.0179, 0.018),  # Very dark gray
        "roughness": 0.42,
        "metallic": 0.14,
        "ior": 1.5
    },
    "green_led": {
        "diffuseColor": (0.0, 0.0, 0.0),  # Light gray
        "roughness": 0.52,
        "metallic": 0.0,  # Plastic is non-metallic
        "ior": 1.5,
        "emissiveColor": (0.08557, 0.13127, 0.00507),
    },
    "gold_frame": {
        "diffuseColor": (0.90734, 0.54447, 0.42039),  # Gold color frame
        "roughness": 0.55,
        "metallic": 1.0,
        "ior": 1.5
    },
    "gold_tray": {
        "diffuseColor": (0.625, 0.561, 0.371),  # Gold color
        "roughness": 0.41,
        "metallic": 1.0,
        "ior": 1.5
    },
    "silver": {
        "diffuseColor": (0.38962, 0.41699, 0.40906),  # Silver accents
        "roughness": 0.15,
        "metallic": 1.0,
        "ior": 1.5
    },
    "void": {
        "diffuseColor": (0.0, 0.0, 0.0),  # Silver accents
        "roughness": 1.0,
        "metallic": 0.0,
        "ior": 1.5
    },
}

# Material replacement templates (relative to default prim)
# Many times the materials are not assigned in a good way out of CAD software. If it is, you can do material replacement here. 
# Prim overrides happens after the material replacements.
MATERIAL_REPLACEMENT_TEMPLATES = {
    # Materials that become gray_plastic
    # "Looks/Diffuse": "gray_plastic",

    # Materials that become black_plastic
    # "Looks/Diffuse_9": "black_plastic",

    
    # Materials that become screen (light)
    # "Looks/Diffuse": "screen",
}

# Fallback material for any unspecified materials
FALLBACK_MATERIAL = "metal_case"

# Prim path overrides: Assign specific materials to specific prim paths
# If the path is an Xform, all meshes under it will receive the material
# Format: "prim_path": "target_material_name"
# Original
# PRIM_PATH_MATERIAL_OVERRIDES = {
#     # Example: Override specific components with materials
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/GB300_DGX_FULL_ASM_0412_1/GB300_DGX_FULL_ASM_0410_ASM_1/GB300_DGX_PSU/tn__00_ECD170200XX_ASM_16_/tn__00_DGX_CASE_ASSY_/T390XX_GRILL_COVER__LIGHT_PIPE/T325XX_LIGHT_PIPE_REV00_0715": "green_led",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYREARBEZELENDCAP_aS9FJ": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYHOSEEXITCOVER_dP9E": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYREARBEZELBASE_fX0FJ": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYPWREXITLOWERBTMFEEDV2_wa08DJNS": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCBLCARTSPPRTENDCAP_lW08DJN": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCASTREARSUPPORTV5_XV09EM": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__CASTREARSUPPORTV6_dP9H": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYENDCAPBOTTOMFEED_oT8CJ/tn__CASTENDCAPBOTTOMFEED_oT8CJ/Mesh_part_1": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCASTREARSUPPORTV8_XV09EM": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYHOSEEXITCOVERV2_aS9EK/tn__CASTHOSEEXITCOVER_NEWMNF_813_cf09E": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI": "gold_frame",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_TORBEZELKIT2U_DGX_qTCG": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__0000_NV_MSN2201TOR_08132024_Ze0": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/MA013400_081124_1": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__00_1UTOPASSY_DGX_vN9": "gold_tray",

#     # Single tray stage
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/GB300_DGX_FULL_ASM_0412_1/GB300_DGX_FULL_ASM_0410_ASM_1/GB300_DGX_PSU/tn__00_ECD170200XX_ASM_16_/tn__00_DGX_CASE_ASSY_/T390XX_GRILL_COVER__LIGHT_PIPE/T325XX_LIGHT_PIPE_REV00_0715": "green_led",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYREARBEZELENDCAP_aS9FJ": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYHOSEEXITCOVER_dP9E": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYREARBEZELBASE_fX0FJ": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYPWREXITLOWERBTMFEEDV2_wa08DJNS": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCBLCARTSPPRTENDCAP_lW08DJN": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCASTREARSUPPORTV5_XV09EM": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__CASTREARSUPPORTV6_dP9H": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYENDCAPBOTTOMFEED_oT8CJ/tn__CASTENDCAPBOTTOMFEED_oT8CJ/Mesh_part_1": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCASTREARSUPPORTV8_XV09EM": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYHOSEEXITCOVERV2_aS9EK/tn__CASTHOSEEXITCOVER_NEWMNF_813_cf09E": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI": "gold_frame",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_TORBEZELKIT2U_DGX_qTCG": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__0000_NV_MSN2201TOR_08132024_Ze0": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/MA013400_081124_1": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__00_1UTOPASSY_DGX_vN9": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/MA013400_081124/DGX_GB300_JNSO_SIMP": "gold_tray",
# }

# # Light Gold
# PRIM_PATH_MATERIAL_OVERRIDES = {
#     # Example: Override specific components with materials
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/GB300_DGX_FULL_ASM_0412_1/GB300_DGX_FULL_ASM_0410_ASM_1/GB300_DGX_PSU/tn__00_ECD170200XX_ASM_16_/tn__00_DGX_CASE_ASSY_/T390XX_GRILL_COVER__LIGHT_PIPE/T325XX_LIGHT_PIPE_REV00_0715": "green_led",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYREARBEZELENDCAP_aS9FJ": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYHOSEEXITCOVER_dP9E": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYREARBEZELBASE_fX0FJ": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYPWREXITLOWERBTMFEEDV2_wa08DJNS": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCBLCARTSPPRTENDCAP_lW08DJN": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCASTREARSUPPORTV5_XV09EM": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__CASTREARSUPPORTV6_dP9H": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYENDCAPBOTTOMFEED_oT8CJ/tn__CASTENDCAPBOTTOMFEED_oT8CJ/Mesh_part_1": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCASTREARSUPPORTV8_XV09EM": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYHOSEEXITCOVERV2_aS9EK/tn__CASTHOSEEXITCOVER_NEWMNF_813_cf09E": "painted_metal_dark_gray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_TORBEZELKIT2U_DGX_qTCG": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__0000_NV_MSN2201TOR_08132024_Ze0": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/MA013400_081124_1": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__00_1UTOPASSY_DGX_vN9": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/MA013400_081124/DGX_GB300_JNSO_SIMP": "gold_tray",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI/tn__01_GOLDBEZELLOGO_NVGB_aV0D/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh":"metal_case",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI/tn__01_GOLDBEZEL_NVGB_gP/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh": "metal_case",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_TORBEZELKIT2U_DGX_qTCG/tn__01_GOLDBEZEL_NVGB_gP/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh": "metal_case",
#     "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_TORBEZELKIT2U_DGX_qTCG/tn__01_GOLDBEZELLOGO_NVGB_aV0D/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh": "metal_case",
# }

# Dark Gold
PRIM_PATH_MATERIAL_OVERRIDES = {
    # Example: Override specific components with materials
    "/external/void_mesh": "void",
    "/external/silver_meshes": "silver",
    "/external/fan_lights/Mesh/Geometry": "green_led",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYREARBEZELENDCAP_aS9FJ": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYHOSEEXITCOVER_dP9E": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYREARBEZELBASE_fX0FJ": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYPWREXITLOWERBTMFEEDV2_wa08DJNS": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCBLCARTSPPRTENDCAP_lW08DJN": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCASTREARSUPPORTV5_XV09EM": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__CASTREARSUPPORTV6_dP9H": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYENDCAPBOTTOMFEED_oT8CJ/tn__CASTENDCAPBOTTOMFEED_oT8CJ/Mesh_part_1": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYCASTREARSUPPORTV8_XV09EM": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__ASSYDGXRACKREARBEZEL_V2_zX08DI/tn__ASSYHOSEEXITCOVERV2_aS9EK/tn__CASTHOSEEXITCOVER_NEWMNF_813_cf09E": "painted_metal_dark_gray",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI": "gold_frame",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_TORBEZELKIT2U_DGX_qTCG": "gold_frame",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__0000_NV_MSN2201TOR_08132024_Ze0": "gold_frame",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/MA013400_081124_1": "gold_frame",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__00_1UTOPASSY_DGX_vN9": "gold_frame",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/MA013400_081124/DGX_GB300_JNSO_SIMP": "gold_frame",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI/tn__01_GOLDBEZELLOGO_NVGB_aV0D/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh":"metal_case",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_GOLDBEZELTRAYFRAME_DGX_za0DI/tn__01_GOLDBEZEL_NVGB_gP/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh": "metal_case",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_TORBEZELKIT2U_DGX_qTCG/tn__01_GOLDBEZEL_NVGB_gP/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh": "metal_case",
    "/GB300/tn__000_CABINETASSY_DGXGB300_ASM_jf0K/tn__01_TORBEZELKIT2U_DGX_qTCG/tn__01_GOLDBEZELLOGO_NVGB_aV0D/tn__01_GOLDBEZELCOVER_NVGB_oW0D/tn__2_GOLDBEZELCOVER_NVGB_ZV0C/Mesh": "metal_case",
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
    Create or reuse target material with UsdPreviewSurface shader.
    USD concepts: material creation, UsdShade.Shader, UsdPreviewSurface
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
    
    # Create new UsdPreviewSurface material
    print(f"  Creating new UsdPreviewSurface material: {material_path}")
    
    # USD: Ensure parent Looks scope exists
    looks_path = f"{default_prim_path}/Looks"
    looks_prim = stage.GetPrimAtPath(looks_path)
    if not looks_prim.IsValid():
        UsdGeom.Scope.Define(stage, looks_path)
    
    # UsdShade: Create material prim
    material = UsdShade.Material.Define(stage, material_path)
    
    # UsdShade: Create UsdPreviewSurface shader
    shader_path = f"{material_path}/Shader"
    shader = UsdShade.Shader.Define(stage, shader_path)
    shader.CreateIdAttr("UsdPreviewSurface")
    
    # UsdShade: Connect shader output to material surface
    shader_output = shader.CreateOutput("surface", Sdf.ValueTypeNames.Token)
    material.CreateSurfaceOutput().ConnectToSource(shader_output)
    
    # UsdShade: Set all shader properties from material_props
    # UsdPreviewSurface standard inputs and their types
    input_types = {
        "diffuseColor": Sdf.ValueTypeNames.Color3f,
        "emissiveColor": Sdf.ValueTypeNames.Color3f,
        "specularColor": Sdf.ValueTypeNames.Color3f,
        "roughness": Sdf.ValueTypeNames.Float,
        "metallic": Sdf.ValueTypeNames.Float,
        "ior": Sdf.ValueTypeNames.Float,
        "opacity": Sdf.ValueTypeNames.Float,
        "clearcoat": Sdf.ValueTypeNames.Float,
        "clearcoatRoughness": Sdf.ValueTypeNames.Float,
        "displacement": Sdf.ValueTypeNames.Float,
        "occlusion": Sdf.ValueTypeNames.Float,
        "useSpecularWorkflow": Sdf.ValueTypeNames.Int,
    }
    
    for prop_name, prop_value in material_props.items():
        # Determine value type from known types or infer from value
        if prop_name in input_types:
            value_type = input_types[prop_name]
        elif isinstance(prop_value, (int, float)):
            value_type = Sdf.ValueTypeNames.Float
        elif isinstance(prop_value, tuple) and len(prop_value) == 3:
            value_type = Sdf.ValueTypeNames.Color3f
        else:
            continue  # Skip unknown types
        
        # Create and set the input
        shader_input = shader.CreateInput(prop_name, value_type)
        
        # Convert value to appropriate type
        if value_type == Sdf.ValueTypeNames.Color3f:
            shader_input.Set(Gf.Vec3f(*prop_value))
        elif value_type == Sdf.ValueTypeNames.Float:
            shader_input.Set(float(prop_value))
        elif value_type == Sdf.ValueTypeNames.Int:
            shader_input.Set(int(prop_value))
        else:
            shader_input.Set(prop_value)
    
    return material_path


def replace_material_bindings(old_material_path, new_material_path):
    """
    Replace material bindings across all geometry using MaterialBindingAPI.
    USD concepts: material binding relationships, direct vs collection bindings
    """
    stage = omni.usd.get_context().get_stage()
    
    # Validate that the new material exists
    new_material_prim = stage.GetPrimAtPath(new_material_path)
    if not new_material_prim.IsValid() or not new_material_prim.IsA(UsdShade.Material):
        print(f"    ERROR: Target material does not exist: {new_material_path}")
        return 0
    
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


def clear_invalid_material_bindings():
    """
    Clear material bindings that reference non-existent materials.
    
    This pre-pass ensures that all material bindings point to valid materials
    in the stage. Any binding to a material that doesn't exist will be cleared,
    allowing those prims to be treated as unbound and receive the fallback material.
    
    USD concepts: MaterialBindingAPI for checking/clearing bindings, UsdShade.Material validity
    """
    print("\n=== Clearing Invalid Material Bindings ===")
    stage = omni.usd.get_context().get_stage()
    
    if not stage:
        print("Error: No active stage found")
        return 0
    
    # Collect all valid material paths in the stage (including from payloads/references)
    valid_materials = set()
    for prim in stage.Traverse():
        if prim.IsA(UsdShade.Material):
            valid_materials.add(str(prim.GetPath()))
    
    print(f"Found {len(valid_materials)} valid materials in stage")
    if valid_materials:
        print(f"  Sample materials: {list(valid_materials)[:3]}")
    
    # Check all geometry prims for invalid material bindings
    # Use PrimRange with predicate to include both regular prims and prototypes (source prims for instances)
    cleared_count = 0
    invalid_materials_found = set()
    processed_prims = set()
    
    # Create a predicate that includes both active prims and prototypes (instance sources)
    predicate = Usd.PrimIsActive & Usd.PrimIsDefined
    
    # Traverse all prims including prototypes
    for prim in Usd.PrimRange.Stage(stage, predicate):
        # Check meshes and geom subsets
        if not (prim.IsA(UsdGeom.Gprim) or prim.IsA(UsdGeom.Subset)):
            continue
        
        # Skip instances - we only want to process the actual source prims
        if prim.IsInstance():
            continue
        
        # Skip if already processed
        prim_path_str = str(prim.GetPath())
        if prim_path_str in processed_prims:
            continue
        processed_prims.add(prim_path_str)
        
        if prim.HasAPI(UsdShade.MaterialBindingAPI):
            binding_api = UsdShade.MaterialBindingAPI(prim)
            
            # Check direct bindings
            direct_binding = binding_api.GetDirectBinding()
            if direct_binding:
                bound_material = direct_binding.GetMaterial()
                if bound_material:
                    material_path = str(bound_material.GetPath())
                    
                    # Check if the material actually exists
                    if material_path not in valid_materials:
                        invalid_materials_found.add(material_path)
                        print(f"  Clearing invalid binding on {prim.GetPath()}")
                        print(f"    References non-existent material: {material_path}")
                        
                        # Clear the binding using Kit command
                        try:
                            omni.kit.commands.execute('BindMaterial',
                                prim_path=str(prim.GetPath()),
                                material_path=None,  # Unbind
                                strength='weakerThanDescendants'
                            )
                            cleared_count += 1
                        except Exception as e:
                            print(f"    Warning: Failed to clear binding: {e}")
            
            # Check collection-based bindings
            for collection_binding in binding_api.GetCollectionBindings():
                bound_material = collection_binding.GetMaterial()
                if bound_material:
                    material_path = str(bound_material.GetMaterialPath())
                    
                    if material_path not in valid_materials:
                        invalid_materials_found.add(material_path)
                        print(f"  Found invalid collection binding on {prim.GetPath()}")
                        print(f"    References non-existent material: {material_path}")
                        print(f"    Note: Collection bindings may need manual cleanup")
    
    print(f"Cleared {cleared_count} invalid material bindings")
    if invalid_materials_found:
        print(f"Invalid material paths found ({len(invalid_materials_found)} unique):")
        for invalid_path in list(invalid_materials_found)[:5]:
            print(f"  - {invalid_path}")
        if len(invalid_materials_found) > 5:
            print(f"  ... and {len(invalid_materials_found) - 5} more")
    return cleared_count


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
    fallback_material_path = create_or_find_material("metal_case", TARGET_MATERIALS["metal_case"])
    
    # Validate that the fallback material exists
    material_prim = stage.GetPrimAtPath(fallback_material_path)
    if not material_prim.IsValid() or not material_prim.IsA(UsdShade.Material):
        print(f"ERROR: Fallback material does not exist in stage: {fallback_material_path}")
        print("Cannot assign fallback material to unbound meshes")
        return 0
    
    print(f"Using fallback material: {fallback_material_path}")
    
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
            print(f"  Assigned metal_case to: {prim.GetPath()}")
        except Exception as e:
            print(f"  Warning: Failed to bind {prim.GetPath()}: {e}")
    
    print(f"Assigned metal_case to {assigned_count} unbound meshes")
    return assigned_count


def apply_prim_path_overrides():
    """
    Apply material overrides to specific prim paths with flexible path matching.
    
    Path Matching Modes:
    1. Exact Match: If the full path exists in the stage, uses it directly
    2. Partial Match: If exact path not found, searches for prims whose path ends with the specified path
       Example: "/A/B/C" will match any prim ending with "/A/B/C" like "/Root/X/Y/A/B/C"
    
    Prim Type Handling:
    - If the prim is an Xform, assigns the material to all meshes in its hierarchy
    - If the prim is a GeomSubset, clears the parent mesh binding to allow subset override
    - If the prim is a Mesh, assigns directly
    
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
    
    # First pass: Filter out paths that don't exist in the stage
    print(f"Filtering {len(PRIM_PATH_MATERIAL_OVERRIDES)} configured overrides...")
    valid_overrides = {}
    skipped_overrides = []
    
    for prim_path, target_material_name in PRIM_PATH_MATERIAL_OVERRIDES.items():
        # Quick check: try exact path first
        prim = stage.GetPrimAtPath(prim_path)
        if prim.IsValid():
            valid_overrides[prim_path] = target_material_name
        else:
            # Check if progressive suffix matching would find anything
            path_segments = [seg for seg in prim_path.split('/') if seg]
            found_match = False
            
            for start_idx in range(min(3, len(path_segments))):  # Only try first 3 levels for filtering
                suffix_segments = path_segments[start_idx:]
                suffix_path = '/' + '/'.join(suffix_segments)
                
                # Quick check: see if ANY prim ends with this suffix
                for stage_prim in stage.Traverse():
                    if str(stage_prim.GetPath()).endswith(suffix_path):
                        found_match = True
                        break
                
                if found_match:
                    valid_overrides[prim_path] = target_material_name
                    break
            
            if not found_match:
                skipped_overrides.append(prim_path)
    
    if skipped_overrides:
        print(f"Skipping {len(skipped_overrides)} overrides with no matching prims in stage:")
        for skipped_path in skipped_overrides[:5]:  # Show first 5
            print(f"  - {skipped_path}")
        if len(skipped_overrides) > 5:
            print(f"  ... and {len(skipped_overrides) - 5} more")
    
    print(f"Processing {len(valid_overrides)} valid overrides")
    
    if not valid_overrides:
        print("No valid prim path overrides found in stage")
        return 0
    
    total_overrides = 0
    cleared_mesh_bindings = set()  # Track meshes we've cleared bindings from
    
    def find_prims_by_partial_path(partial_path):
        """
        Find all prims whose path matches a progressive suffix of the specified partial path.
        
        Strategy:
        1. Try exact suffix match: prim_path.endswith(partial_path)
        2. If no match, try progressive suffixes starting from each "/" in the configured path
        
        Example: If partial_path is "/Root/A/B/C", will try to match:
        - "/Root/A/B/C" (exact)
        - "/A/B/C" (skip first segment)
        - "/B/C" (skip first two segments)
        - "/C" (skip first three segments)
        
        This handles cases where the stage has been deduplicated and top-level prims removed.
        """
        matching_prims = []
        
        # Split the path into segments
        path_segments = [seg for seg in partial_path.split('/') if seg]
        
        print(f"  Trying to match path with {len(path_segments)} segments: {partial_path}")
        
        # Try progressively shorter suffixes (from most specific to least specific)
        for start_idx in range(len(path_segments)):
            # Build the suffix path
            suffix_segments = path_segments[start_idx:]
            suffix_path = '/' + '/'.join(suffix_segments)
            
            if start_idx > 0:
                print(f"  Trying suffix (skipping {start_idx} segment(s)): {suffix_path}")
            
            # Check all prims for this suffix
            for prim in stage.Traverse():
                prim_path_str = str(prim.GetPath())
                if prim_path_str.endswith(suffix_path):
                    # Avoid duplicates
                    if prim not in matching_prims:
                        matching_prims.append(prim)
                        print(f"    MATCH: {prim_path_str}")
            
            # If we found matches, stop trying shorter suffixes
            if matching_prims:
                print(f"  Found {len(matching_prims)} match(es) with suffix: {suffix_path}")
                break
        
        if not matching_prims:
            print(f"  No matches found for any suffix of: {partial_path}")
            print(f"  DEBUG: First 5 prim paths in stage:")
            for i, prim in enumerate(stage.Traverse()):
                if i >= 5:
                    break
                print(f"    {prim.GetPath()}")
        
        return matching_prims
    
    for prim_path, target_material_name in valid_overrides.items():
        print(f"\nProcessing override: {prim_path} -> {target_material_name}")
        
        # USD: Validate target material exists in config
        if target_material_name not in TARGET_MATERIALS:
            print(f"  Error: Unknown target material '{target_material_name}'")
            continue
        
        # USD: Try exact path match first
        prim = stage.GetPrimAtPath(prim_path)
        matching_prims = []
        
        if prim.IsValid():
            # Exact match found
            matching_prims = [prim]
            print(f"  Found exact match: {prim_path}")
        else:
            # Try partial path matching
            print(f"  Exact path not found, searching for partial matches...")
            matching_prims = find_prims_by_partial_path(prim_path)
            
            if matching_prims:
                print(f"  Found {len(matching_prims)} partial match(es):")
                for match in matching_prims:
                    print(f"    - {match.GetPath()}")
            else:
                print(f"  Warning: No prims found matching path: {prim_path}")
                continue
        
        # Process each matching prim
        for prim in matching_prims:
            # USD: Create or find the target material
            material_path = create_or_find_material(target_material_name, TARGET_MATERIALS[target_material_name])
            
            # Validate that the material actually exists in the stage
            material_prim = stage.GetPrimAtPath(material_path)
            if not material_prim.IsValid() or not material_prim.IsA(UsdShade.Material):
                print(f"  ERROR: Material does not exist in stage: {material_path}")
                print(f"    Skipping material assignment for: {prim.GetPath()}")
                continue
            
            print(f"  Using material: {material_path}")
            
            # USD: Check if prim is a GeomSubset (child of a Mesh for face-level materials)
            if prim.IsA(UsdGeom.Subset):
                print(f"  Prim is a GeomSubset at {prim.GetPath()}, handling parent mesh binding...")
                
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
                print(f"  Found {len(prims_to_assign)} meshes under {prim.GetPath()}")
            
            else:
                print(f"  Warning: Prim at {prim.GetPath()} is neither a Mesh, Xform, nor GeomSubset (type: {prim.GetTypeName()})")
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
    
    # PRE-PASS: Clear any invalid material bindings (references to non-existent materials)
    cleared_invalid = clear_invalid_material_bindings()
    
    # USD: Pre-create all target materials if they don't exist
    print("\n=== Ensuring Target Materials Exist ===")
    for material_name, material_props in TARGET_MATERIALS.items():
        material_path = create_or_find_material(material_name, material_props)
        print(f"  {material_name}: {material_path}")
    
    # USD: Build material replacement mapping
    material_replacements = get_dynamic_material_replacements()
    if not material_replacements:
        print("No material replacements to process")
        # Still continue to process prim path overrides even if no replacements
    else:
        # Optimization: Group replacements by target material to minimize creation
        target_groups = {}
        for old_path, target_name in material_replacements.items():
            if target_name not in target_groups:
                target_groups[target_name] = []
            target_groups[target_name].append(old_path)
        
        print(f"\nProcessing {len(material_replacements)} replacements grouped into {len(target_groups)} targets")
        
        total_replacements = 0
        created_materials = {}
        
        # Process each target material group
        for target_name, old_material_paths in target_groups.items():
            print(f"\n=== Target Material: {target_name} ===")
            
            # Validate target material exists in config
            if target_name not in TARGET_MATERIALS:
                print(f"  Error: Unknown target material '{target_name}'")
                continue
            
            # USD: Get material path (already created above)
            default_prim = stage.GetDefaultPrim()
            if default_prim and default_prim.IsValid():
                default_prim_path = str(default_prim.GetPath())
            else:
                root_layer = stage.GetRootLayer()
                default_prim_name = root_layer.defaultPrim or "World"
                default_prim_path = f"/{default_prim_name}"
            
            new_material_path = f"{default_prim_path}/Looks/{target_name}"
            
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
        print(f"Updated {total_replacements} total bindings")
    
    # Assign fallback material to meshes with no material binding
    unbound_assigned = assign_fallback_to_unbound_meshes()
    
    # Apply specific prim path overrides (runs last to take priority)
    overrides_applied = apply_prim_path_overrides()
    
    # Clean up unused materials
    removed_count = remove_unused_materials()
    
    print(f"\n=== Final Summary ===")
    print(f"Invalid material bindings cleared: {cleared_invalid}")
    print(f"Total material bindings replaced: {total_replacements}")
    print(f"Total unbound meshes assigned fallback: {unbound_assigned}")
    print(f"Total prim path overrides applied: {overrides_applied}")
    print(f"Total unused materials removed: {removed_count}")


def remove_unused_materials():
    """
    Remove materials that don't contribute to any rendered geometry.
    Uses ComputeBoundMaterial() to resolve actual winning materials after
    considering binding strength, hierarchy, and material purpose.
    
    USD concepts: ComputeBoundMaterial resolution, binding strength, material purpose
    """
    print("\n=== Removing Non-Contributing Materials ===")
    stage = omni.usd.get_context().get_stage()
    
    if not stage:
        print("Error: No active stage found")
        return 0
    
    # Step 1: Collect all materials in the stage
    all_materials = set()
    for prim in stage.Traverse():
        if prim.IsA(UsdShade.Material):
            all_materials.add(str(prim.GetPath()))
    
    print(f"Found {len(all_materials)} total materials in stage")
    
    if not all_materials:
        return 0
    
    # Step 2: Collect all geometry prims (meshes, subsets, etc.)
    geometry_prims = []
    for prim in stage.Traverse():
        # Include meshes and geom subsets (face-level material assignments)
        if prim.IsA(UsdGeom.Gprim) or prim.IsA(UsdGeom.Subset):
            geometry_prims.append(prim)
    
    print(f"Found {len(geometry_prims)} geometry prims to check")
    
    if not geometry_prims:
        print("No geometry found - removing all materials")
        contributing_materials = set()
    else:
        # Step 3: Use ComputeBoundMaterial to find materials that ACTUALLY contribute
        # This resolves binding strength, hierarchy, and returns the winning material
        contributing_materials = set()
        
        for prim in geometry_prims:
            binding_api = UsdShade.MaterialBindingAPI(prim)
            
            # ComputeBoundMaterial returns the resolved/winning material
            # considering all binding strengths and hierarchy
            bound_material, binding_rel = binding_api.ComputeBoundMaterial()
            
            if bound_material:
                contributing_materials.add(str(bound_material.GetPath()))
    
    print(f"Found {len(contributing_materials)} materials that actually contribute to rendering")
    
    # Step 4: Find non-contributing materials
    non_contributing = all_materials - contributing_materials
    
    if not non_contributing:
        print("All materials contribute - nothing to remove")
        return 0
    
    print(f"Found {len(non_contributing)} non-contributing materials to remove:")
    
    # Step 5: Delete non-contributing materials
    removed_count = 0
    for material_path in sorted(non_contributing):  # Sort for consistent output
        prim = stage.GetPrimAtPath(material_path)
        if prim.IsValid():
            try:
                material_name = prim.GetName()
                omni.kit.commands.execute('DeletePrims', paths=[material_path])
                removed_count += 1
                print(f"  Removed: {material_name}")
            except Exception as e:
                print(f"  Warning: Failed to remove {material_path}: {e}")
    
    print(f"Removed {removed_count} non-contributing materials")
    return removed_count


replace_materials()
# # Material standardization workflow: Replace CAD materials with production-ready PBR materials
# if __name__ == "__main__":
#     print("=== Dynamic Material Replacement ===")
#     replace_materials()