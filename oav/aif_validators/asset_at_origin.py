# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Asset At Origin Checker - AIF Category
======================================

Validates that the root prim (default prim) is positioned at the origin
with an identity transform (no translation, rotation, or scale).

This ensures assets can be properly placed in scenes without unexpected
offsets from their pivot point.

Based on requirement for asset-at-origin.
"""

from omni.asset_validator import BaseRuleChecker, register_rule
from pxr import Usd, UsdGeom, Gf


@register_rule("AIF")
class AIFAssetAtOriginChecker(BaseRuleChecker):
    """
    Validates that the root prim has an identity transform (at origin).
    
    This ensures:
    - Assets are centered at their natural pivot point
    - No unexpected offsets when referencing the asset
    - Consistent positioning behavior across scene compositions
    
    The root prim should have no xformOps, or xformOps that result in
    an identity transform.
    """

    def CheckStage(self, stage: Usd.Stage) -> None:
        default_prim = stage.GetDefaultPrim()
        
        if not default_prim or not default_prim.IsValid():
            # DefaultPrimChecker handles this case
            return
        
        # Check if the default prim is xformable
        xformable = UsdGeom.Xformable(default_prim)
        if not xformable:
            # AIFRootIsXformableChecker handles this case
            return
        
        # Get the local transformation matrix
        transform = xformable.GetLocalTransformation()
        
        # Check if it's an identity matrix
        identity = Gf.Matrix4d(1.0)
        
        # Compare matrices (with small tolerance for floating point)
        if not Gf.IsClose(transform, identity, 1e-6):
            # Get more specific info about the transform
            xform_ops = xformable.GetOrderedXformOps()
            if xform_ops:
                op_names = [op.GetOpName() for op in xform_ops]
                self._AddFailedCheck(
                    message=f"Root prim '{default_prim.GetPath()}' is not at origin. "
                            f"Found transform ops: {', '.join(op_names)}. "
                            f"The root prim should have an identity transform.",
                    at=default_prim
                )
            else:
                self._AddFailedCheck(
                    message=f"Root prim '{default_prim.GetPath()}' has a non-identity transform. "
                            f"The root prim should be positioned at the origin.",
                    at=default_prim
                )
