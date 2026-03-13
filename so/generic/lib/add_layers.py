# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
USD Automatic Layer Composition
===============================

Automatically adds USD layers from a 'layers' subfolder as sublayers to the current stage.
This script looks for property files, connection points, and other layer files next to the
stage file and composes them into the final asset.

Additionally, it updates version properties in the properties layer if found:
- aif:core:sceneOptimizerVersion - Updated with current Scene Optimizer version
- aif:core:assetValidatorVersion - Updated with current Asset Validator version
- aif:core:assetCreationDate - Updated with current date (ISO 8601 format: YYYY-MM-DD)

USD Concepts: Layer composition, sublayers, relative paths, stage editing, property updates
Workflow: Detect layers folder -> Find USD files -> Update properties -> Add as sublayers
"""

import omni.usd
from pxr import Sdf, Usd
import os
from pathlib import Path
from typing import Optional
import omni.kit.app
from datetime import datetime


def get_scene_optimizer_version() -> Optional[str]:
    """
    Get the version of the Scene Optimizer extension.
    Returns version string like "110.0.0" or None if not available.
    
    Uses get_extensions() to query available extensions without requiring them to be enabled.
    This works in both GUI and CLI/headless modes.
    """
    try:
        manager = omni.kit.app.get_app().get_extension_manager()
        ext_name = "omni.scene.optimizer.core"
        
        # Search all available extensions (not just enabled ones)
        for ext in manager.get_extensions():
            if ext.get("name") == ext_name:
                return ext.get("version")
        
        print(f"  {ext_name} not found in available extensions")
    except Exception as e:
        print(f"Warning: Could not get Scene Optimizer version: {e}")
    return None


def get_asset_validator_version() -> Optional[str]:
    """
    Get the version of the Asset Validator extension.
    Returns version string like "1.10.4" or None if not available.
    
    Uses get_extensions() to query available extensions without enabling them.
    This works in both GUI and CLI/headless modes.
    """
    try:
        manager = omni.kit.app.get_app().get_extension_manager()
        ext_name = "omni.asset_validator.core"
        
        # Search all available extensions (not just enabled ones)
        for ext in manager.get_extensions():
            if ext.get("name") == ext_name:
                return ext.get("version")
        
        print(f"  {ext_name} not found in available extensions")
    except Exception as e:
        print(f"Warning: Could not get Asset Validator version: {e}")
    return None


def update_version_properties_in_layer(properties_layer_path: str, stage_dir: str):
    """
    Update version properties in the properties layer.
    Opens the layer independently, unlocks properties, updates them, and saves.
    
    Args:
        properties_layer_path: Relative path to properties layer (e.g., "./layers/properties.usda")
        stage_dir: Absolute directory path of the stage
    """
    print("\n=== Updating Version Properties ===")
    
    # Convert relative path to absolute
    abs_layer_path = os.path.normpath(os.path.join(stage_dir, properties_layer_path.lstrip('./')))
    
    if not os.path.exists(abs_layer_path):
        print(f"Properties layer not found at: {abs_layer_path}")
        return
    
    print(f"Opening properties layer: {abs_layer_path}")
    
    # USD: Open the layer independently
    properties_layer = Sdf.Layer.FindOrOpen(abs_layer_path)
    if not properties_layer:
        print(f"Error: Could not open layer: {abs_layer_path}")
        return
    
    # USD: Open as a stage to work with prims
    prop_stage = Usd.Stage.Open(properties_layer)
    if not prop_stage:
        print(f"Error: Could not open layer as stage: {abs_layer_path}")
        return
    
    # Get the default prim
    default_prim = prop_stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        print("Warning: No valid default prim found in properties layer")
        return
    
    print(f"Default prim: {default_prim.GetPath()}")
    
    # Get version information
    so_version = get_scene_optimizer_version()
    av_version = get_asset_validator_version()
    
    # Get current date in ISO 8601 format
    current_date = datetime.now().strftime("%Y-%m-%d")
    
    # Track updates
    updated_count = 0
    
    # Update Scene Optimizer version
    so_attr_name = "aif:core:sceneOptimizerVersion"
    so_attr = default_prim.GetAttribute(so_attr_name)
    if so_attr and so_attr.IsValid():
        if so_version:
            # Unlock by clearing custom data
            so_attr.ClearCustomData()
            # Set new value (explicit str() for cross-platform compatibility)
            so_attr.Set(str(so_version))
            print(f"  Updated: {so_attr_name} = {so_version}")
            # Re-lock property
            custom_data = {
                'omni': {
                    'kit': {
                        'locked': True
                    }
                }
            }
            so_attr.SetCustomData(custom_data)
            updated_count += 1
        else:
            print(f"  Skipped: {so_attr_name} (version not available)")
    else:
        print(f"  Skipped: {so_attr_name} (attribute not found)")
    
    # Update Asset Validator version
    av_attr_name = "aif:core:assetValidatorVersion"
    av_attr = default_prim.GetAttribute(av_attr_name)
    if av_attr and av_attr.IsValid():
        if av_version:
            # Unlock by clearing custom data
            av_attr.ClearCustomData()
            # Set new value (explicit str() for cross-platform compatibility)
            av_attr.Set(str(av_version))
            print(f"  Updated: {av_attr_name} = {av_version}")
            # Re-lock property
            custom_data = {
                'omni': {
                    'kit': {
                        'locked': True
                    }
                }
            }
            av_attr.SetCustomData(custom_data)
            updated_count += 1
        else:
            print(f"  Skipped: {av_attr_name} (version not available)")
    else:
        print(f"  Skipped: {av_attr_name} (attribute not found)")
    
    # Update Asset Creation Date
    date_attr_name = "aif:core:assetCreationDate"
    date_attr = default_prim.GetAttribute(date_attr_name)
    if date_attr and date_attr.IsValid():
        # Unlock by clearing custom data
        date_attr.ClearCustomData()
        # Set new value (explicit str() for consistency)
        date_attr.Set(str(current_date))
        print(f"  Updated: {date_attr_name} = {current_date}")
        # Re-lock property
        custom_data = {
            'omni': {
                'kit': {
                    'locked': True
                }
            }
        }
        date_attr.SetCustomData(custom_data)
        updated_count += 1
    else:
        print(f"  Skipped: {date_attr_name} (attribute not found)")
    
    # Save the properties layer
    if updated_count > 0:
        prop_stage.Save()
        print(f"\nSaved properties layer with {updated_count} version update(s)")
    else:
        print("\nNo version properties were updated")


def add_layers_from_folder():
    """
    Find and add all USD/USDA files from a 'layers' subfolder as sublayers.
    
    Expected Structure:
    /path/to/asset/
        |-- asset.usd            # Main stage file
        |-- layers/              # Layer folder
            |-- {model_name}_Properties.usda
            |-- {model_name}_ConnectionPoints.usda
            |-- other_layers.usd
    
    USD concepts: Stage root layer, sublayer composition, relative layer paths
    """
    print("=== Automatic Layer Composition ===")
    
    # USD: Get current stage
    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("Error: No active stage found")
        return
    
    # USD: Get the root layer (the file being edited)
    root_layer = stage.GetRootLayer()
    if not root_layer:
        print("Error: No root layer found")
        return
    
    # Get the stage file path
    stage_path = root_layer.realPath
    if not stage_path:
        print("Error: Stage has no file path (unsaved stage?)")
        return
    
    print(f"Stage path: {stage_path}")
    
    # USD: Get the directory containing the stage file
    stage_dir = os.path.dirname(stage_path)
    layers_dir = os.path.join(stage_dir, "layers")
    
    print(f"Looking for layers in: {layers_dir}")
    
    # Check if layers directory exists
    if not os.path.exists(layers_dir):
        print(f"No 'layers' folder found at: {layers_dir}")
        print("Skipping layer composition")
        return
    
    if not os.path.isdir(layers_dir):
        print(f"Error: 'layers' exists but is not a directory: {layers_dir}")
        return
    
    # USD: Find all .usd and .usda files in the layers directory
    layer_files = []
    for filename in os.listdir(layers_dir):
        if filename.endswith('.usd') or filename.endswith('.usda'):
            layer_files.append(filename)
    
    if not layer_files:
        print(f"No USD files found in: {layers_dir}")
        return
    
    print(f"Found {len(layer_files)} layer file(s) to add:")
    for layer_file in sorted(layer_files):
        print(f"  - {layer_file}")
    
    # USD: Get current sublayers list
    existing_sublayers = list(root_layer.subLayerPaths)
    print(f"\nCurrent sublayers: {len(existing_sublayers)}")
    for sublayer in existing_sublayers:
        print(f"  - {sublayer}")
    
    # STEP 1: Update version properties BEFORE adding layers to avoid Kit session conflicts
    # This ensures the properties layer is modified while it's independent
    for layer_file in layer_files:
        if "properties" in layer_file.lower() and (layer_file.endswith('.usd') or layer_file.endswith('.usda')):
            relative_path = f"./layers/{layer_file}"
            # Only update if not already in composition
            if relative_path not in existing_sublayers:
                update_version_properties_in_layer(relative_path, stage_dir)
            break  # Only update the first properties file found
    
    # STEP 2: Add each layer file as a sublayer using relative paths
    added_count = 0
    skipped_count = 0
    
    for layer_file in sorted(layer_files):  # Sort for consistent ordering
        # USD: Use relative path for portability
        # Format: ./layers/filename.usda
        relative_path = f"./layers/{layer_file}"
        
        # Check if already added
        if relative_path in existing_sublayers:
            print(f"\nSkipping (already exists): {layer_file}")
            skipped_count += 1
            continue
        
        # USD: Add as sublayer
        # Sublayers are composed in order (earlier = stronger)
        # We append to the end so existing sublayers take precedence
        try:
            root_layer.subLayerPaths.append(relative_path)
            added_count += 1
            print(f"\nAdded sublayer: {relative_path}")
        except Exception as e:
            print(f"\nError adding {layer_file}: {e}")
    
    print(f"\n=== Layer Composition Complete ===")
    print(f"Added: {added_count} new sublayer(s)")
    print(f"Skipped: {skipped_count} (already present)")
    print(f"Total sublayers: {len(root_layer.subLayerPaths)}")
    
    # USD: Display final sublayer composition
    if added_count > 0:
        print(f"\nFinal sublayer stack (strongest to weakest):")
        for i, sublayer in enumerate(root_layer.subLayerPaths):
            print(f"  {i+1}. {sublayer}")
    
    # USD: Save the main stage with the updated sublayer composition
    if added_count > 0:
        print(f"\nSaving main stage with layer composition changes...")
        stage.Save()
        print(f"Main stage saved: {stage_path}")



# Note: When using exec(compile(...)) to load this script in Scene Optimizer Python processors,
# __name__ defaults to "__main__", so code in an "if __name__ == '__main__':" block would auto-execute.
# To avoid this, call the function explicitly from your processor after exec().
# See generic_preset.json for usage example.
#
# if __name__ == "__main__":
#     add_layers_from_folder()