# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
UPS (Uninterruptible Power Supply) Template
===========================================

Equipment-specific properties for UPS assets.

Auto-generated from source/UPS.csv on 2026-02-12
"""

from typing import Dict, Any


def get_ups_properties() -> Dict[str, Dict[str, Any]]:
    """
    Get UPS-specific properties.
    
    Returns:
        Dictionary of UPS property definitions with type, value, and description
    """
    return {
        "aif:spec:upsRating": {
            "type": "float",
            "value": 0.0,
            "description": "UPS Rating in KW"
        },
        "aif:spec:outputActivePower": {
            "type": "float",
            "value": 0.0,
            "description": "Output Active Power at 104degF (kW)"
        },
        "aif:spec:electricalInputVoltage": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Nominal Voltage in V"
        },
        "aif:spec:electricalCurrent": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Current"
        },
        "aif:spec:inputCurrentDistortion": {
            "type": "float",
            "value": 0.0,
            "description": "Input Current Distortion (THDi) at Nominal Voltage at Full Load"
        },
        "aif:spec:electricalInputFrequency": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Input Frequency in HZ"
        },
        "aif:spec:electricalInputPhase": {
            "type": "int",
            "value": 0,
            "description": "Electrical Input Phase"
        },
        "aif:spec:inputPowerFactor": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Power Factor"
        },
        "aif:spec:electricalPowerWalkIn": {
            "type": "float",
            "value": 0.0,
            "description": "Power Walk-in (seconds)"
        },
        "aif:spec:batteryType": {
            "type": "string",
            "value": "",
            "description": "Battery Type"
        },
        "aif:spec:batteryFloatVoltage": {
            "type": "float",
            "value": 0.0,
            "description": "Battery Float Voltage"
        },
        "aif:spec:dcRippleVoltage": {
            "type": "float",
            "value": 0.0,
            "description": "DC Ripple at Float Voltage"
        },
        "aif:spec:nominalBatteryBus": {
            "type": "string",
            "value": "",
            "description": "Nominal Battery Bus"
        },
        "aif:spec:temperatureCompensatedBatteryCharging": {
            "type": "float",
            "value": 0.0,
            "description": "Temperature Compensated Battery Charging"
        },
        "aif:spec:loadPowerFactor": {
            "type": "float",
            "value": 0.0,
            "description": "Load Power Factor Supported (Without Derating)"
        },
        "aif:spec:outputVoltage": {
            "type": "float",
            "value": 0.0,
            "description": "Output Voltage"
        },
        "aif:spec:electricalOutputFrequency": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Output Frequency in HZ"
        },
        "aif:spec:electricalOutputPhase": {
            "type": "int",
            "value": 0,
            "description": "Electrical Output Phase"
        },
        "aif:spec:outputThdNominalVoltage": {
            "type": "float",
            "value": 0.0,
            "description": "Output THD at Nominal Voltage at RMS value"
        },
        "aif:spec:outputThdNominalVoltageWithNonLinearLoad": {
            "type": "float",
            "value": 0.0,
            "description": "Output THD at Nominal Voltage including a 100kVA Non Linear Load per IEC 6204 at RMS value"
        },
        "aif:spec:transientRecoveryLoad": {
            "type": "string",
            "value": "",
            "description": "Translent Recovery 100 Load Step"
        },
        "aif:spec:voltageDisplacement": {
            "type": "float",
            "value": 0.0,
            "description": "Voltage Displacement"
        },
        "aif:spec:overloadAtNominalVoltage": {
            "type": "float",
            "value": 0.0,
            "description": "Overload at Nominal Voltage and 77degF (25degC)"
        },
        "aif:spec:upsEnclosureClass": {
            "type": "string",
            "value": "",
            "description": "UPS Enclosure Class with and without front door open"
        },
        "aif:spec:color": {
            "type": "string",
            "value": "",
            "description": "Color"
        },
        "aif:spec:operatingTemperature": {
            "type": "float",
            "value": 0.0,
            "description": "Operating Temperature in degC"
        },
        "aif:spec:relativeHumidity": {
            "type": "float",
            "value": 0.0,
            "description": "Relative Humidity non-condensing"
        },
        "aif:spec:operatingAltitude": {
            "type": "float",
            "value": 0.0,
            "description": "Operating Altitude without derating"
        },
        "aif:spec:communicationOptions": {
            "type": "float",
            "value": 0.0,
            "description": "Communication Options"
        },
        "aif:spec:cardCompatibility": {
            "type": "string",
            "value": "",
            "description": "Card Compatibility"
        },
        "aif:spec:protocolsAvailable": {
            "type": "string",
            "value": "",
            "description": "Protocols Available"
        }
    }
