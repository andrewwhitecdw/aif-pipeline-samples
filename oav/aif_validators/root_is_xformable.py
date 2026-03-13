# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Root Is Xformable Checker - AIF Category
========================================

Validates that the root prim (default prim) is a UsdGeom.Xformable type.

This ensures the asset can be properly transformed (translated, rotated, scaled)
when composed into scenes. Common xformable types include Xform, Mesh, Scope with
xformOps, etc.

Based on requirement HI.003 (root-is-xformable).
"""

from omni.asset_validator import BaseRuleChecker, register_rule
from pxr import Usd, UsdGeom


@register_rule("AIF")
class AIFRootIsXformableChecker(BaseRuleChecker):
    """
    Validates that the root prim (default prim) is xformable.
    
    This ensures:
    - The asset can be positioned, rotated, and scaled when referenced
    - Transform operations can be applied at the root level
    - The asset integrates properly into scene hierarchies
    
    Valid root prim types include Xform, and any geometric primitive
    that inherits from UsdGeom.Xformable.
    
    Based on requirement HI.003 (root-is-xformable).
    """

    def CheckStage(self, stage: Usd.Stage) -> None:
        default_prim = stage.GetDefaultPrim()
        
        if not default_prim or not default_prim.IsValid():
            # DefaultPrimChecker handles this case
            return
        
        # Check if the default prim is xformable
        xformable = UsdGeom.Xformable(default_prim)
        
        if not xformable:
            prim_type = default_prim.GetTypeName() or "untyped"
            self._AddFailedCheck(
                message=f"Root prim '{default_prim.GetPath()}' (type: {prim_type}) is not xformable. "
                        f"The default prim should be a UsdGeom.Xformable type (e.g., Xform) "
                        f"to allow transforms when the asset is referenced.",
                at=default_prim
            )
