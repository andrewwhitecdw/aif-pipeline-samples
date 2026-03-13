# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Set Preset Directory in Stage Metadata
=======================================

This processor stores the preset directory location in stage metadata
so that other Scene Optimizer processors can derive the preset path.

This enables multi-preset workflows where one preset needs to invoke another
(e.g., a main preset that calls a companion preprocessing or payload preset)
even when the preset and asset are in different directories.

USD Concepts:
- Stage customLayerData for storing metadata
- Preset directory discovery for multi-stage workflows

Usage:
Place this as the FIRST pythonScript operation in your preset.
Later operations can read stage.GetRootLayer().customLayerData["sceneOptimizerPresetDir"]

Implementation:
In GUI mode, reads the preset path from Scene Optimizer settings.
In CLI/batch mode, uses AIF_PIPELINE_SAMPLES_ROOT environment variable or auto-discovers repo root via LICENSE marker.
"""

import omni.usd
import carb.settings
import os
from pathlib import Path


def _find_repo_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "LICENSE").exists():
            return parent
    raise EnvironmentError(
        "Could not locate repo root. "
        "Run setup.sh (or setup.ps1) to set AIF_PIPELINE_SAMPLES_ROOT."
    )


aif_samples_root = os.environ.get('AIF_PIPELINE_SAMPLES_ROOT') or str(_find_repo_root())
PRESET_DIR = f"{aif_samples_root}/so/vertiv/XDU2300_Bottom"


def set_preset_directory_metadata():
    """
    Store the preset directory in stage customData for access by other processors.
    
    Attempts to auto-detect preset directory from Scene Optimizer settings (GUI mode),
    or via repo root auto-discovery (CLI/batch mode).
    """
    print("\n" + "="*70)
    print("CAPTURING PRESET DIRECTORY METADATA")
    print("="*70)
    
    # USD: Get current stage
    stage = omni.usd.get_context().get_stage()
    if not stage:
        print("[WARNING] No active stage - cannot set metadata")
        return
    
    root_layer = stage.GetRootLayer()
    
    # Check if already set in stage metadata (re-running preset)
    custom_data = root_layer.customLayerData
    if custom_data and "sceneOptimizerPresetDir" in custom_data:
        existing_dir = custom_data["sceneOptimizerPresetDir"]
        # Validate that the cached directory still exists
        if os.path.isdir(existing_dir):
            print(f"Preset directory already set in stage: {existing_dir}")
            print("[OK] Using existing metadata (validated)")
            print("="*70 + "\n")
            return
        else:
            print(f"[WARNING] Cached preset directory no longer exists: {existing_dir}")
            print("[INFO] Re-detecting preset directory...")
    
    preset_dir = None
    
    # Try to get preset directory from Scene Optimizer settings (GUI mode)
    try:
        settings = carb.settings.get_settings()
        window_enabled = settings.get("/app/window/enabled")
        if window_enabled:
            presets = settings.get("persistent/exts/sceneOptimizer/presets")
            if presets and len(presets) > 0:
                current_preset = presets[0]
                preset_dir = os.path.dirname(current_preset)
                print(f"[GUI Mode] Detected preset directory from settings: {preset_dir}")
    except Exception as e:
        print(f"[INFO] Could not read preset from settings: {e}")
    
    # Fallback to env var or repo root discovery (CLI/batch mode)
    if not preset_dir:
        preset_dir = PRESET_DIR
        print(f"[CLI/Batch Mode] Using discovered preset directory: {preset_dir}")
    
    # USD: Set customLayerData on root layer
    custom_data = dict(root_layer.customLayerData) if root_layer.customLayerData else {}
    custom_data["sceneOptimizerPresetDir"] = preset_dir
    root_layer.customLayerData = custom_data
    
    print(f"\n[OK] Stored preset directory in stage metadata:")
    print(f"     {preset_dir}")
    print(f"\n     Later operations can access this via:")
    print(f"     stage.GetRootLayer().customLayerData['sceneOptimizerPresetDir']")
    print("="*70 + "\n")


# Execute the metadata capture
set_preset_directory_metadata()
