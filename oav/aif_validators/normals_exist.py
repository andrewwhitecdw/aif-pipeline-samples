# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Normals Exist Checker - AIF Category Registration
=================================================

Re-registers the existing NormalsExistChecker from omni.asset_validator under the AIF category.
This avoids code duplication while making the rule available in AIF validation workflows.

Validates that meshes have normals (unless subdivision scheme is set).
"""

from omni.asset_validator import NormalsExistChecker, CategoryRuleRegistry

# Re-register the existing NormalsExistChecker under the AIF category
# This uses the same implementation as the Geometry category version
_registry = CategoryRuleRegistry()
_registry.add("AIF", NormalsExistChecker)
