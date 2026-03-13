# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Mesh Topology Checker - AIF Category Registration
=================================================

Re-registers the existing ValidateTopologyChecker from omni.asset_validator under the AIF category.
This avoids code duplication while making the rule available in AIF validation workflows.

Validates mesh topology on all time samples.
"""

from omni.asset_validator import ValidateTopologyChecker, CategoryRuleRegistry

# Re-register the existing ValidateTopologyChecker under the AIF category
# This uses the same implementation as the Geometry category version
_registry = CategoryRuleRegistry()
_registry.add("AIF", ValidateTopologyChecker)
