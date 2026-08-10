# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Winding Order Checker - AIF Category Registration
=================================================

Registers an AIF-category version of the existing NormalsWindingsChecker from omni.asset_validator.
Subclassing avoids code duplication and keeps the original Geometry-category rule registered.

Validates that mesh normals are consistent with face windings, taking into account
the 'orientation' attribute.
"""

from omni.asset_validator import NormalsWindingsChecker, register_rule


@register_rule("AIF")
class AIFWindingOrderChecker(NormalsWindingsChecker):
    """
    NormalsWindingsChecker variant registered under the AIF category.
    """
