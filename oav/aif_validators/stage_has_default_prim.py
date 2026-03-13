# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Stage Has Default Prim Checker - AIF Category Registration
==========================================================

Re-registers the existing DefaultPrimChecker from omni.asset_validator under the AIF category.
This avoids code duplication while making the rule available in AIF validation workflows.

A default prim is required for proper asset composition and referencing.
"""

from omni.asset_validator import DefaultPrimChecker, CategoryRuleRegistry

# Re-register the existing DefaultPrimChecker under the AIF category
# This uses the same implementation as the Layout category version
_registry = CategoryRuleRegistry()
_registry.add("AIF", DefaultPrimChecker)

# Export for documentation purposes
AIFStageHasDefaultPrimChecker = DefaultPrimChecker
