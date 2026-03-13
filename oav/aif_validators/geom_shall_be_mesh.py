# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Geometry Shall Be Mesh Checker - AIF Custom Rule
=================================================

Custom AIF validator rule that ensures at least one UsdGeom.Mesh prim
exists in the stage.

Reference: http://omniverse-docs.s3-website-us-east-1.amazonaws.com/content-capabilities/0.2.3/capabilities/geometry/requirements/geom-shall-be-mesh.html
"""

from pxr import Usd, UsdGeom
from omni.asset_validator import BaseRuleChecker, register_rule


@register_rule("AIF")
class AIFGeomShallBeMeshChecker(BaseRuleChecker):
    """
    Validates that at least one UsdGeom.Mesh prim exists in the stage.

    The stage passes as long as it contains one or more mesh prims.
    """

    def CheckStage(self, stage: Usd.Stage) -> None:
        """Verify that at least one UsdGeom.Mesh exists in the stage."""
        for prim in stage.Traverse():
            if UsdGeom.Mesh(prim):
                return  # Found a mesh, requirement satisfied
        self._AddFailedCheck(
            message="Stage contains no UsdGeom.Mesh prims. At least one mesh is required.",
            at=stage,
        )
