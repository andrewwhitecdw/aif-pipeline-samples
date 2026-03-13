# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
UsdGeom Extent Checker - AIF Category Registration
==================================================

Re-registers the existing ExtentsChecker from omni.asset_validator under the AIF category.
This avoids code duplication while making the rule available in AIF validation workflows.

Validates that boundable prims have the extent attribute with correct values.
"""

from omni.asset_validator import ExtentsChecker, CategoryRuleRegistry

# Re-register the existing ExtentsChecker under the AIF category
# This uses the same implementation as the Basic category version
_registry = CategoryRuleRegistry()
_registry.add("AIF", ExtentsChecker)
