# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
# Scene Optimizer Preset Batch Processor
# 
# This script recursively finds all USD files (.usd, .usda, .usdc) in a directory and applies
# scene optimizer presets to them. It supports two modes:
#
# 1. Single preset mode: Apply one preset file to all USD files found
# 2. Matching preset mode: For each USD file, look for a matching .json file with the same name
#
# For each USD file processed, it will also look for internal.usd and external.usd files
# in a payloads/ subdirectory and apply the internal_external.json preset if found.
#
# The reason to call this via kit is to have the full Omniverse environment available,
# including all extensions you used when developing the preset..



import argparse
from typing import Optional
from pathlib import Path
import os

import omni.kit.app
import omni.usd
import omni.kit.commands
import omni.scene.optimizer.core
from pxr import UsdUtils

def get_scene_optimizer_id() -> Optional[str]:
    manager = omni.kit.app.get_app().get_extension_manager()
    return manager.get_enabled_extension_id("omni.scene.optimizer.core")


def apply_so_preset_to_stage(input_file: str, preset_file: str):
    """
    Apply a Scene Optimizer preset to a USD stage file.
    
    This function opens a USD stage, applies the specified Scene Optimizer preset
    containing various optimization operations (mesh cleanup, material assignment,
    Python processors, etc.), and saves the optimized stage back to disk.
    
    Args:
        input_file (str): Path to the input USD file (.usd, .usda, or .usdc) to process.
                         The file will be opened, processed, and saved in place.
        preset_file (str): Path to the Scene Optimizer preset JSON file containing
                          the optimization operations to apply. The preset may include
                          embedded Python scripts (base64 encoded) that will be executed
                          during processing.
    
    Returns:
        None: The function operates on the USD file in-place and saves changes automatically.
    
    Raises:
        Exception: If the USD stage cannot be opened or the Scene Optimizer operations fail.
                  Error details are printed to console but not re-raised to allow
                  batch processing to continue.
    
    Notes:
        - Requires Omniverse Kit environment with Scene Optimizer extension enabled
        - The input USD file is modified in-place - make backups if needed  
        - All Scene Optimizer operations defined in the preset are applied sequentially
        - The stage is automatically saved after successful processing
        - The stage context is closed after processing to free memory
    
    Example:
        >>> apply_so_preset_to_stage(
        ...     "model.usd", 
        ...     "optimization_preset.json"
        ... )
    """

    if not os.path.exists(preset_file):
        print(f"Preset file does not exist: {preset_file}")
        return

    if not omni.usd.get_context().open_stage(input_file):
        print(f"Failed to open stage: {input_file}")
        return
    

    usd_context = omni.usd.get_context()
    usd_stage = usd_context.get_stage()

    optimizer_context = omni.scene.optimizer.core.ExecutionContext()
    optimizer_context.usdStageId = UsdUtils.StageCache().Get().Insert(usd_stage).ToLongInt()
    optimizer_context.generateReport = 1
    optimizer_context.captureStats = 1
    myArgs = {"jsonFile": str(preset_file)}
    omni.kit.commands.execute("SceneOptimizerJsonParser", context=optimizer_context, args=myArgs)
    # Preset might have changed the stage, get the new stage and save it
    omni.usd.get_context().get_stage().Save()
    omni.usd.get_context().close_stage()


def apply_so_preset_to_stages(input_directory, preset_file: Optional[str] = None):
    """
    Recursively find all USD files and apply presets.
    If no preset_file is provided, look for matching .json files for each USD file.
    """
    input_dir_path = Path(input_directory)
    if not input_dir_path.exists():
        print(f"Input directory does not exist: {input_directory}")
        return
    
    print(f"Scanning directory recursively: {input_directory}")
    
    # Find all USD files recursively
    usd_extensions = ['*.usd', '*.usda', '*.usdc']
    usd_files = []
    
    for extension in usd_extensions:
        usd_files.extend(input_dir_path.rglob(extension))
    
    print(f"Found {len(usd_files)} USD files")
    
    if not usd_files:
        print("No USD files found in directory")
        return
    
    processed_count = 0
    skipped_count = 0
    
    # Process each USD file
    for usd_file in usd_files:
        print(f"\n--- Processing: {usd_file} ---")
        
        # Determine which preset file to use
        preset_to_use = None
        
        if preset_file is not None:
            # Use provided preset file for all USD files
            preset_to_use = Path(preset_file)
            if not preset_to_use.exists():
                print(f"Provided preset file does not exist: {preset_file}")
                continue
            print(f"Using provided preset: {preset_file}")
        else:
            # Look for matching .json file (same name, different extension)
            matching_json = usd_file.with_suffix('.json')
            if matching_json.exists():
                preset_to_use = matching_json
                print(f"Using matching preset: {matching_json}")
            else:
                print(f"No matching .json file found for {usd_file.name}, skipping")
                skipped_count += 1
                continue
        
        # Apply preset to main USD file
        try:
            apply_so_preset_to_stage(str(usd_file), str(preset_to_use))
            processed_count += 1

        except Exception as e:
            print(f"Error processing {usd_file}: {e}")
            skipped_count += 1
    
    print(f"\n=== Summary ===")
    print(f"Processed: {processed_count} files")
    print(f"Skipped: {skipped_count} files")

def run():
    usd_context = omni.usd.get_context()
    usd_stage = usd_context.get_stage()
    
    apply_so_preset_to_stages("D:/vfi/data_center/Vertiv/", "D:/build/vertiv-samples/vertiv/fs_1350_b/Cad_Connector_Step/fs1350-B-20231124.json")

run()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Recursively find USD files and apply scene optimizer presets.",
        epilog='''
Examples:
  # Use specific preset for all USD files:
  D:/build/108.0/kit-app-template/_build/windows-x86_64/release/kit/kit.exe D:/build/108.0/kit-app-template/_build/windows-x86_64/release/apps/my_company.my_usd_composer.kit --exec "D:/build/vertiv-samples/process_samples/apply_so_preset_to_stages.py --input_directory D:/vfi/data_center/Vertiv/ --preset_file D:/build/vertiv-samples/vertiv/fs_1350_b/Cad_Connector_Step/fs1350-B-20231124.json" --no-window --/log/file=D:/vfi/data_center/Vertiv/process.log
  
  # Use matching .json files for each USD file:
  D:/build/108.0/kit-app-template/_build/windows-x86_64/release/kit/kit.exe D:/build/108.0/kit-app-template/_build/windows-x86_64/release/apps/my_company.my_usd_composer.kit --exec "D:/build/vertiv-samples/process_samples/apply_so_preset_to_stages.py --input_directory D:/vfi/data_center/Vertiv/" --no-window --/log/file=D:/vfi/data_center/Vertiv/process.log
        ''',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--input_directory", required=True, 
                       help="Directory to scan recursively for USD files (.usd, .usda, .usdc)")
    parser.add_argument("--preset_file", required=False, default=None,
                       help="Optional preset file to apply to all USD files. If not provided, looks for matching .json files.")

    args = parser.parse_args()

    scene_optimizer_id = get_scene_optimizer_id()
    print(f"Scene Optimizer ID: {scene_optimizer_id}")
    apply_so_preset_to_stages(args.input_directory, args.preset_file)

    # Properly shut down the Kit application
    omni.kit.app.get_app().post_quit(0)