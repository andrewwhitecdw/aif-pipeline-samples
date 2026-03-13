# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Common Properties Template
==========================

Shared properties across all AI Factory equipment types.
These properties are included in all equipment metadata templates.

Properties follow USD naming conventions with 'aif:core:' namespace prefix.

Auto-generated from source/Common.csv on 2026-02-14
"""

from typing import Dict, Any


def get_common_properties() -> Dict[str, Dict[str, Any]]:
    """
    Get common properties shared across all AI Factory equipment types.
    
    These properties include manufacturer info, dimensions, asset metadata,
    and version information that applies to all equipment types.
    
    All properties use the 'aif:core:' namespace prefix.
    
    Returns:
        Dictionary of common property definitions with type, value, and description
    """
    return {
        "aif:core:manufacturer": {
            "type": "string",
            "value": "",
            "description": "Equipment manufacturer name"
        },
        "aif:core:modelNumber": {
            "type": "string",
            "value": "",
            "description": "Equipment model number"
        },
        "aif:core:overallGeometryDimensions": {
            "type": "float3",
            "value": [0.0, 0.0, 0.0],
            "description": "Overall Geometry (WxDxH) (mm)"
        },
        "aif:core:weight": {
            "type": "float",
            "value": 0.0,
            "description": "Equipment weight in kilograms"
        },
        "aif:core:height": {
            "type": "float",
            "value": 0.0,
            "description": "Equipment height in mm"
        },
        "aif:core:width": {
            "type": "float",
            "value": 0.0,
            "description": "Equipment width in mm"
        },
        "aif:core:depth": {
            "type": "float",
            "value": 0.0,
            "description": "Equipment depth in mm"
        },
        "aif:core:installationClearance": {
            "type": "float",
            "value": 0.0,
            "description": "Installation Clearance in mm"
        },
        "aif:core:accessibilityRequirement": {
            "type": "float",
            "value": 0.0,
            "description": "Service clearance in mm"
        },
        "aif:core:assetVersion": {
            "type": "string",
            "value": "",
            "description": "Design Revision of Digital Twin Asset"
        },
        "aif:core:assetClass": {
            "type": "string",
            "value": "",
            "description": "Class of AI Factory Equipment"
        },
        "aif:core:sceneOptimizerVersion": {
            "type": "string",
            "value": "",
            "description": "Scene Optimizer version"
        },
        "aif:core:assetValidatorVersion": {
            "type": "string",
            "value": "",
            "description": "Asset Validator version"
        },
        "aif:core:assetDescription": {
            "type": "string",
            "value": "",
            "description": "Human Readable Description of Asset"
        },
        "aif:core:connectsToModelDocumentation": {
            "type": "string",
            "value": "",
            "description": "Url to online documentation"
        },
        "aif:core:assetCreationDate": {
            "type": "string",
            "value": "",
            "description": "Creation Date of Revision of Asset ISO 8601 format (YYYY-MM-DD)"
        }
    }


def get_common_metadata() -> Dict[str, Any]:
    """
    Get common metadata section for all AI Factory equipment.
    
    Returns:
        Dictionary containing template metadata
    """
    return {
        "description": "AI Factory equipment metadata",
        "version": "0.1.0",
        "namespace": "aif",
        "created": "2026-02-14",
        "updated": "2026-02-14"
    }
