# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Single File USD Optimizer - Runs inside Kit

This script is designed to be called via Kit's --exec flag to optimize a single USD file
using Scene Optimizer presets.

Usage (called from Kit):
    kit.exe --exec "optimize_single_file.py --input file.usd --output out.usd --preset preset.json"

Arguments:
    --input     Input USD file path
    --output    Output USD file path (can be same as input for in-place)
    --preset    Scene Optimizer preset JSON file path
"""

import argparse
import carb  # Kit's logging - goes to --/log/file
import omni.usd
import omni.kit.commands
import omni.scene.optimizer.core
from pxr import UsdUtils


def log_info(msg: str):
    """Log to both Kit's logging system and stdout for visibility."""
    carb.log_info(msg)
    print(msg)  # Also print for immediate visibility in console


def optimize_file(input_file: str, output_file: str, preset_file: str) -> bool:
    """
    Apply Scene Optimizer preset to a USD file.
    
    Args:
        input_file: Path to input USD file
        output_file: Path to output USD file (can be same as input)
        preset_file: Path to Scene Optimizer preset JSON
        
    Returns:
        True if successful, False otherwise
    """
    # Open the stage
    log_info(f"Opening stage: {input_file}")
    if not omni.usd.get_context().open_stage(input_file):
        carb.log_error(f"Failed to open stage: {input_file}")
        return False
    
    # Get stage and create optimizer context
    usd_context = omni.usd.get_context()
    usd_stage = usd_context.get_stage()
    
    if not usd_stage:
        carb.log_error("Failed to get stage")
        return False
    
    optimizer_context = omni.scene.optimizer.core.ExecutionContext()
    optimizer_context.usdStageId = UsdUtils.StageCache.Get().Insert(usd_stage).ToLongInt()
    # optimizer_context.generateReport = 0
    optimizer_context.verbose = 1  # Enable verbose output for debugging
    
    log_info(f"Applying preset: {preset_file}")
    
    # Apply preset — result is (command_ran, optimization_succeeded)
    myArgs = {"jsonFile": preset_file}
    result = omni.kit.commands.execute("SceneOptimizerJsonParser", context=optimizer_context, args=myArgs)
    log_info(f"SceneOptimizerJsonParser result: {result}")

    command_ran = result[0] if result else False
    optimization_ok = result[1] if result and len(result) > 1 else False

    if not command_ran:
        carb.log_error("Scene Optimizer command failed to execute")
        return False

    if not optimization_ok:
        carb.log_error("Scene Optimizer reported failure — one or more operations aborted")
        carb.log_error("Check the preset operations and input file compatibility")
        log_info(f"Saving partially-optimized stage to: {output_file}")
        omni.usd.get_context().get_stage().Save()
        log_info("PARTIAL: Stage saved but optimization did not fully complete")
        return False

    log_info(f"Saving stage to: {output_file}")
    omni.usd.get_context().get_stage().Save()
    log_info("SUCCESS: Optimization complete")
    
    # Clean up: erase stage from cache before closing to free resources properly
    stage_cache = UsdUtils.StageCache.Get()
    stage_cache.Erase(stage_cache.GetId(usd_stage))
    
    # Close the stage to free memory
    omni.usd.get_context().close_stage()
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Optimize a single USD file using Scene Optimizer preset"
    )
    parser.add_argument("--input", required=True, help="Input USD file path")
    parser.add_argument("--output", required=True, help="Output USD file path")
    parser.add_argument("--preset", required=True, help="Scene Optimizer preset JSON path")
    
    args = parser.parse_args()
    
    success = optimize_file(args.input, args.output, args.preset)
    
    # Properly shut down the Kit application
    import omni.kit.app
    omni.kit.app.get_app().post_quit(0 if success else 1)

