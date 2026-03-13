# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
from omni.asset_validator import BaseRuleChecker, register_rule
from pxr import Usd, UsdGeom


@register_rule("AIF")
class UpAxisZChecker(BaseRuleChecker):
    """
    Validates that stage upAxis is 'Z'.
    """

    def CheckStage(self, stage: Usd.Stage) -> None:
        # Get the stage upAxis
        up_axis = UsdGeom.GetStageUpAxis(stage)

        if not up_axis:
            self._AddFailedCheck(
                message="Stage has no upAxis specified.", at=stage
            )
        elif up_axis != UsdGeom.Tokens.z:
            self._AddFailedCheck(
                message=f"Stage has upAxis of '{up_axis}', not 'Z'.", at=stage
            )
