# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Mesh Topology Checker - AIF Category Registration
=================================================

Registers an AIF-category version of the existing ValidateTopologyChecker from omni.asset_validator.
Subclassing avoids code duplication and keeps the original Geometry-category rule registered.

Validates mesh topology on all time samples.
"""

from omni.asset_validator import ValidateTopologyChecker, register_rule


@register_rule("AIF")
class AIFMeshTopologyChecker(ValidateTopologyChecker):
    """
    ValidateTopologyChecker variant registered under the AIF category.
    """
