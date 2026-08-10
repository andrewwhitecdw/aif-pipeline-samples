# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Normals Exist Checker - AIF Category Registration
=================================================

Registers an AIF-category version of the existing NormalsExistChecker from omni.asset_validator.
Subclassing avoids code duplication and keeps the original Geometry-category rule registered.

Validates that meshes have normals (unless subdivision scheme is set).
"""

from omni.asset_validator import NormalsExistChecker, register_rule


@register_rule("AIF")
class AIFNormalsExistChecker(NormalsExistChecker):
    """
    NormalsExistChecker variant registered under the AIF category.
    """
