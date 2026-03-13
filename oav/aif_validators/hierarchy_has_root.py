# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Hierarchy Has Root Checker - AIF Category Registration
=======================================================

Validates that the stage has a single root prim (requirement HI.001).

This is an extended version that excludes Omniverse system prims like /Render
which are invisible prims used for render products.
"""

from omni.asset_validator import BaseRuleChecker, register_rule
from pxr import Usd


# Prims to exclude from the root prim check (Omniverse system prims)
# Invisible prim for Omniverse render products
EXCLUDED_ROOT_PRIMS = {
    "/Render",
    "/Viewport_Measure",  
}


@register_rule("AIF")
class AIFHierarchyHasRootChecker(BaseRuleChecker):
    """
    Validates that the stage hierarchy has a single root prim.
    
    This ensures:
    - A single, clear entry point for the entire prim hierarchy
    - No orphaned prims that won't inherit transformation or visibility
    - Proper traversal and manipulation of the entire prim hierarchy
    
    Excludes Omniverse system prims like /Render from the check.
    
    Based on requirement HI.001 (hierarchy-has-root).
    """

    def CheckStage(self, stage: Usd.Stage) -> None:
        # Get all root prims (direct children of the pseudo-root), excluding system prims
        root_prims = [
            prim for prim in stage.GetPseudoRoot().GetChildren() 
            if prim.IsActive() and str(prim.GetPath()) not in EXCLUDED_ROOT_PRIMS
        ]
        
        if len(root_prims) == 0:
            self._AddFailedCheck(
                message="Stage has no root prims.",
                at=stage
            )
        elif len(root_prims) > 1:
            prim_names = [str(prim.GetPath()) for prim in root_prims]
            self._AddFailedCheck(
                message=f"Stage has multiple root prims: {', '.join(prim_names)}. "
                        f"Assets should have a single root prim.",
                at=stage
            )
