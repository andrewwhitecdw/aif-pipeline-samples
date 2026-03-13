# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
AIF Validators - Custom USD asset validation rules for the AIF pipeline.

This package provides custom validation rules that extend omni-asset-validator.
Some rules are custom implementations, others re-register existing rules under the AIF category.
"""

from .up_axis_z import UpAxisZChecker
from .aif_metadata_checker import AIFMetadataChecker
from .hierarchy_has_root import AIFHierarchyHasRootChecker
from .root_is_xformable import AIFRootIsXformableChecker
from .meters_per_unit import AIFMetersPerUnitChecker
from .asset_at_origin import AIFAssetAtOriginChecker
# Re-registers existing rules under AIF category (importing triggers registration)
from . import stage_has_default_prim
from . import usdgeom_extent
from . import normals_valid
from . import normals_exist
from . import mesh_topology
from . import winding_order
from . import geom_shall_be_mesh

__all__ = [
    "UpAxisZChecker",
    "AIFMetadataChecker",
    "AIFHierarchyHasRootChecker",
    "AIFRootIsXformableChecker",
    "AIFMetersPerUnitChecker",
    "AIFAssetAtOriginChecker",
]
