# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Meters Per Unit Checker - AIF Category
======================================

Validates that the stage metersPerUnit is set to 1.0 (meters).

AIF assets must use meters as the base unit for consistent scale across
simulation environments and facility layouts.

Based on requirement for meters-per-unit-1.
"""

from omni.asset_validator import BaseRuleChecker, register_rule
from pxr import Usd, UsdGeom


@register_rule("AIF")
class AIFMetersPerUnitChecker(BaseRuleChecker):
    """
    Validates that the stage metersPerUnit is 1.0 (meters).
    
    This ensures:
    - Consistent scale across all AIF assets
    - Proper integration with facility layouts and simulations
    - No unexpected scaling when assets are composed together
    
    AIF requires meters (metersPerUnit=1.0) as the standard unit.
    """

    def CheckStage(self, stage: Usd.Stage) -> None:
        # Check if metersPerUnit is authored
        if not stage.HasAuthoredMetadata(UsdGeom.Tokens.metersPerUnit):
            self._AddFailedCheck(
                message="Stage does not specify metersPerUnit. "
                        "AIF assets must set metersPerUnit to 1.0 (meters).",
                at=stage
            )
            return
        
        # Get the metersPerUnit value
        meters_per_unit = UsdGeom.GetStageMetersPerUnit(stage)
        
        # Check if it equals 1.0 (meters)
        if abs(meters_per_unit - 1.0) > 1e-6:
            self._AddFailedCheck(
                message=f"Stage metersPerUnit is {meters_per_unit}, expected 1.0 (meters). "
                        f"AIF assets must use meters as the base unit.",
                at=stage
            )
