# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Stage Has Default Prim Checker - AIF Category Registration
==========================================================

Registers an AIF-category version of the existing DefaultPrimChecker from omni.asset_validator.
Subclassing avoids code duplication and keeps the original Layout-category rule registered.

A default prim is required for proper asset composition and referencing.
"""

from omni.asset_validator import DefaultPrimChecker, register_rule


@register_rule("AIF")
class AIFStageHasDefaultPrimChecker(DefaultPrimChecker):
    """
    DefaultPrimChecker variant registered under the AIF category.
    """
