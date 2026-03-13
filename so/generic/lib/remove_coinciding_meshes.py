# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Scene Optimizer Duplicate Mesh Removal
======================================

Removes coinciding/overlapping meshes using Scene Optimizer's geometry analysis.
Identifies duplicate geometry within tolerance and keeps only one copy,
reducing file size and improving performance.

USD Concepts: Scene Optimizer integration, prim removal, stage cache
Workflow: Analyze Geometry -> Identify Duplicates -> Remove Coinciding Meshes
"""

import omni.usd
from omni.scene.optimizer.core import ExecutionContext
from pxr import UsdUtils, Sdf
import json


def _get_context(stage, analysis=False, report=False, verbose=True):
    """
    Create Scene Optimizer execution context for geometry processing.
    USD concepts: stage cache, execution context, analysis modes
    """
    # Scene Optimizer: Create execution context with stage reference
    context = ExecutionContext()
    context.usdStageId = UsdUtils.StageCache().Get().Insert(stage).ToLongInt()  # USD stage cache ID

    if verbose:
        context.verbose = 1

    if analysis:
        context.analysisMode = 1

    if report:
        context.generateReport = 1

    return context

def remove_coinciding_meshes(debug=False):
    """
    Remove duplicate/overlapping meshes using Scene Optimizer analysis.
    USD concepts: prim removal, tolerance-based geometry comparison
    
    Args:
        debug: If True, print detailed information about each mesh. Default: False
    """
    # USD: Get active stage for mesh analysis
    stage = omni.usd.get_context().get_stage()
    OPERATION = "findCoincidingMeshes"

    # Scene Optimizer: Configure coinciding mesh detection
    context = _get_context(stage, report=True)
    args = {
    "meshPrimPaths": [],    # Empty = analyze all meshes in stage
    "tolerance": 0.001,      # Geometric tolerance for overlap detection
}
    #args["tolerance"] = 0.5  # Alternative tolerance setting
    args = json.dumps(args)
    # Scene Optimizer: Execute coinciding mesh analysis
    success, opResult = omni.kit.commands.execute(
                    "SceneOptimizerOperation", operation=OPERATION, context=context, args=args
                )
    if success:
        # Process analysis results: sets of coinciding meshes
        sets = opResult[2]
        if sets is None:
            print("No coincident geometry sets with one or more overlapping meshes has been identified")
            return

        # Calculate statistics
        total_kept = len(sets)
        total_removed = sum(len(set) - 1 for set in sets)
        
        print(f'Found {len(sets)} coincident geometry sets')
        print(f'Summary: Keeping {total_kept} meshes, removing {total_removed} duplicate meshes')
        
        # USD: Remove duplicate meshes, keeping first in each set
        for set in sets:
            keep = set[0]        # Keep first mesh as reference
            if debug:
                print(f'  Keeping {keep}')
            delete = set[1:]     # Remove all duplicates
            for prim_path in delete:
                if debug:
                    print(f'  Removing {prim_path}')
                stage.RemovePrim(Sdf.Path(prim_path))  # USD prim removal



# Note: When using exec(compile(...)) to load this script in Scene Optimizer Python processors,
# __name__ defaults to "__main__", so code in an "if __name__ == '__main__':" block would auto-execute.
# To avoid this, call the function explicitly from your processor after exec().
# See generic_preset.json for usage example.
#
# if __name__ == "__main__":
# # Note that tolerance setting is hardcoded in the script to be very small and only detect meshes that are ontop of eachother.
#     remove_coinciding_meshes()