# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
UsdGeom Extent Checker - AIF Category Registration
==================================================

Registers an AIF-category version of the existing ExtentsChecker from omni.asset_validator.
Subclassing avoids code duplication and keeps the original Basic-category rule registered.

Validates that boundable prims have the extent attribute with correct values.
"""

from omni.asset_validator import ExtentsChecker, register_rule


@register_rule("AIF")
class AIFUsdGeomExtentChecker(ExtentsChecker):
    """
    ExtentsChecker variant registered under the AIF category.
    """
