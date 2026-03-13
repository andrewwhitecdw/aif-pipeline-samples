# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
CRAH (Computer Room Air Handler) Template
=========================================

Equipment-specific properties for CRAH assets.

Auto-generated from source/CRAH.csv on 2026-02-12
"""

from typing import Dict, Any


def get_crah_properties() -> Dict[str, Dict[str, Any]]:
    """
    Get CRAH-specific properties.
    
    Returns:
        Dictionary of CRAH property definitions with type, value, and description
    """
    return {
        "aif:spec:faceArea": {
            "type": "float",
            "value": 0.0,
            "description": "Face Area in sq. m"
        },
        "aif:spec:nominalCoolingCapacity": {
            "type": "float",
            "value": 0.0,
            "description": "Nominal Cooling Capacity in KW"
        },
        "aif:spec:totalCapacity": {
            "type": "float",
            "value": 0.0,
            "description": "Total Capacity in KW"
        },
        "aif:spec:sensibleCapacity": {
            "type": "float",
            "value": 0.0,
            "description": "Sensible Capacity in KW"
        },
        "aif:spec:flowRate": {
            "type": "float",
            "value": 0.0,
            "description": "Flow rate in GPM"
        },
        "aif:spec:returnAirVolume": {
            "type": "float",
            "value": 0.0,
            "description": "Return Air Volume in ACFM"
        },
        "aif:spec:fanMotorPowerMax": {
            "type": "float",
            "value": 0.0,
            "description": "Fan Motor Power Max in KW"
        },
        "aif:spec:unitPressureDrop": {
            "type": "float",
            "value": 0.0,
            "description": "Unit Pressure Drop, ft of Water"
        },
        "aif:spec:externalStaticUnitPressure": {
            "type": "float",
            "value": 0.0,
            "description": "External_Static_Unit_Pressure in .w.g(Pa)"
        },
        "aif:spec:electricalPanelAccess": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Panel Access in mm"
        },
        "aif:spec:nominalAirVolume": {
            "type": "float",
            "value": 0.0,
            "description": "Nominal Air Volume in CFM"
        },
        "aif:spec:maximumHp": {
            "type": "float",
            "value": 0.0,
            "description": "Fan Motor Maximum horse power"
        },
        "aif:spec:numberOfFans": {
            "type": "int",
            "value": 0,
            "description": "Number Of Fans of EC Fans"
        },
        "aif:spec:numberOfRows": {
            "type": "int",
            "value": 0,
            "description": "Number Of Rows of Chilled Water Coil"
        },
        "aif:spec:faceVelocity": {
            "type": "float",
            "value": 0.0,
            "description": "Face Velocity in FPM of Chilled Water Coil"
        },
        "aif:spec:primaryPipeDiameter": {
            "type": "float",
            "value": 0.0,
            "description": "Primary Pipe Diameter"
        },
        "aif:spec:secondaryPipeDiameter": {
            "type": "float",
            "value": 0.0,
            "description": "Secondary Pipe Diameter"
        },
        "aif:spec:pipingConnection": {
            "type": "string",
            "value": "",
            "description": "Piping Connection, Top and Bottom"
        },
        "aif:spec:primaryControl": {
            "type": "string",
            "value": "",
            "description": "Primary Control"
        },
        "aif:spec:powerSupply": {
            "type": "float",
            "value": 0.0,
            "description": "Power Supply"
        },
        "aif:spec:electricalNominalVoltage": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Nominal Voltage"
        },
        "aif:spec:electricalCurrent": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Current"
        },
        "aif:spec:electricalFrequency": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Frequency in Hz"
        },
        "aif:spec:electricalPowerRating": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Power Rating"
        },
        "aif:spec:electricalPhase": {
            "type": "int",
            "value": 0,
            "description": "Electrical Phase"
        },
        "aif:spec:electricalPanelOptions": {
            "type": "string",
            "value": "",
            "description": "Electrical Panel Options"
        },
        "aif:spec:humidification": {
            "type": "string",
            "value": "",
            "description": "Humidification"
        },
        "aif:spec:airFilter": {
            "type": "string",
            "value": "",
            "description": "Air_Filter"
        },
        "aif:spec:coil": {
            "type": "string",
            "value": "",
            "description": "Coil Name"
        },
        "aif:spec:highVoltageOptions": {
            "type": "float",
            "value": 0.0,
            "description": "High Voltage Options"
        },
        "aif:spec:monitoring": {
            "type": "string",
            "value": "",
            "description": "Monitoring Type"
        }
    }
