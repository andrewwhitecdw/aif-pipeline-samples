# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Winding Order Checker - AIF Category Registration
==================================================

Re-registers the existing NormalsWindingsChecker from omni.asset_validator under the AIF category.
This avoids code duplication while making the rule available in AIF validation workflows.

Validates that mesh normals are consistent with face windings, taking into account
the 'orientation' attribute.
"""

from omni.asset_validator import NormalsWindingsChecker, CategoryRuleRegistry

# Re-register the existing NormalsWindingsChecker under the AIF category
# This uses the same implementation as the Geometry category version
_registry = CategoryRuleRegistry()
_registry.add("AIF", NormalsWindingsChecker)
