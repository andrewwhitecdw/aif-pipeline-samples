# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
GB300 Rack (NVIDIA DGX GB300) Template
======================================

Equipment-specific properties for GB300_RACK assets.

Note: This is a specific asset template with pre-filled values.

Auto-generated from source/GB300_RACK.csv on 2026-02-14
"""

from typing import Dict, Any


def get_gb300_rack_properties() -> Dict[str, Dict[str, Any]]:
    """
    Get GB300_RACK-specific properties.
    
    Returns:
        Dictionary of GB300_RACK property definitions with type, value, and description
    """
    return {
        "aif:spec:namePlatePower": {
            "type": "int",
            "value": 136000,
            "description": "UPS Rating in W"
        },
        "aif:spec:requiredAirFlowRate": {
            "type": "float3_array",
            "value": [ [20.0, 0.0053, 0.7315], [25.0, 0, 0.8495], [30.0, 115.0, 0.98165], [35.0, 139.0, 1.18175], ],
            "description": "Required air flow rate curve [Inlet Temp (C), Flow (m3/s)]"
        },
        "aif:spec:requiredLiquidFlowRate": {
            "type": "float3_array",
            "value": [ [25.0, 0.55, 65.1], [30.0, 0.64, 76.5], [35.0, 0.78, 92.6], [40.0, 1.00, 117.5], [45.0, 1.35, 160] ],
            "description": "Required liquid flow rate curve [Inlet Temp (C), Flow (L/s), Flow (LPM)]"
        },
        "aif:spec:heatCaptureRatio": {
            "type": "float",
            "value": 87,
            "description": "Percentage of total heat captured by liquid cooling (%)"
        },
        "aif:spec:liquidSidePqCurve": {
            "type": "string",
            "value": "y = 0.0048x2 + 0.0617x [x=0-160 LPM]",
            "description": "Liquid-side pressure drop curve: y = pressure drop (kPa) as a function of x = flow rate (LPM)"
        },
        "aif:spec:significantInternalStructure": {
            "type": "string",
            "value": "N/A",
            "description": ""
        },
        "aif:spec:doorsPerforations": {
            "type": "string",
            "value": "None",
            "description": ""
        },
        "aif:spec:numGPUs": {
            "type": "int",
            "value": 72,
            "description": "Number of discrete GPUs in rack"
        },
        "aif:spec:maxPowerDcEdpp2": {
            "type": "float",
            "value": 240,
            "description": "Max. Power DC EDDP2"
        },
        "aif:spec:maxPowerDcEdpp1": {
            "type": "float",
            "value": 204,
            "description": "Max. Power DC EDDP1"
        },
        "aif:spec:maxPowerDcTdp": {
            "type": "float",
            "value": 136,
            "description": "Max. Power DC Thermal Design Power"
        },
        "aif:spec:maxPowerAcEdpp1": {
            "type": "float",
            "value": 142,
            "description": "Max. Power AC EDDP2"
        },
        "aif:spec:idlePowerDefault30Pct": {
            "type": "float",
            "value": 40.8,
            "description": "Idle power at default 30% utilization (kW)"
        },
        "aif:spec:idlePowerSmoothing90Pct": {
            "type": "float",
            "value": 122.4,
            "description": "Idle power with power smoothing at 90% utilization (kW)"
        },
        "aif:spec:rampUpRateDefault": {
            "type": "float",
            "value": 20,
            "description": "Default Ramp Up Rate in W/sec/GPU"
        },
        "aif:spec:rampDownRateDefault": {
            "type": "float",
            "value": 20,
            "description": "Default Ramp Down Rate in W/sec/GPU"
        },
        "aif:spec:liquidCooling": {
            "type": "float",
            "value": 116,
            "description": "Liquid Cooling"
        },
        "aif:spec:airCooling": {
            "type": "float",
            "value": 19.3,
            "description": "Air Cooling"
        }
    }


def get_gb300_rack_common_overrides() -> Dict[str, Dict[str, Any]]:
    """
    Get GB300_RACK-specific overrides for common properties.
    
    These values override the defaults in common_properties.py so that
    new GB300_RACK assets are pre-populated with the correct
    manufacturer, dimensions, and metadata.
    
    Returns:
        Dictionary of common property overrides with type, value, and description
    """
    return {
        "aif:core:manufacturer": {
            "type": "string",
            "value": "NVIDIA, CORPORATION",
            "description": "Equipment manufacturer name"
        },
        "aif:core:modelNumber": {
            "type": "string",
            "value": "Grace Blackwell 300 NVL72",
            "description": "Equipment model number"
        },
        "aif:core:overallGeometryDimensions": {
            "type": "float3",
            "value": [600.0, 1200.0, 2300.0],
            "description": "Overall Geometry (WxDxH) (mm)"
        },
        "aif:core:weight": {
            "type": "float",
            "value": 1500.0,
            "description": "Equipment weight in kilograms"
        },
        "aif:core:height": {
            "type": "float",
            "value": 2300.0,
            "description": "Equipment height in mm"
        },
        "aif:core:width": {
            "type": "float",
            "value": 600.0,
            "description": "Equipment width in mm"
        },
        "aif:core:depth": {
            "type": "float",
            "value": 1200.0,
            "description": "Equipment depth in mm"
        },
        "aif:core:installationClearance": {
            "type": "float",
            "value": 1200.0,
            "description": "Installation Clearance in mm"
        },
        "aif:core:accessibilityRequirement": {
            "type": "float",
            "value": 900.0,
            "description": "Service clearance in mm"
        },
        "aif:core:assetClass": {
            "type": "string",
            "value": "Compute Rack",
            "description": "Class of AI Factory Equipment"
        },
        "aif:core:assetDescription": {
            "type": "string",
            "value": "NVIDIA GB300 NVL72 SuperCluster - 72 Blackwell B300 GPUs, 144 Grace CPUs, liquid-cooled AI compute rack",
            "description": "Human Readable Description of Asset"
        },
        "aif:core:connectsToModelDocumentation": {
            "type": "string",
            "value": "https://nvidia.com/en-us/data-center/gb300-nvl72/",
            "description": "Url to online documentation"
        }
    }
