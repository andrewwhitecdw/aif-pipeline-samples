# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
CDU (Coolant Distribution Unit) Template
========================================

Equipment-specific properties for CDU assets.

Auto-generated from source/CDU.csv on 2026-02-12
"""

from typing import Dict, Any


def get_cdu_properties() -> Dict[str, Dict[str, Any]]:
    """
    Get CDU-specific properties.
    
    Returns:
        Dictionary of CDU property definitions with type, value, and description
    """
    return {
        "aif:spec:coolingType": {
            "type": "string",
            "value": "",
            "description": "Primary Cooling type: Water/Glycol"
        },
        "aif:spec:mountStyle": {
            "type": "string",
            "value": "",
            "description": "Mount Style: In Row, In Rack"
        },
        "aif:spec:coolingCapacityCurve": {
            "type": "float2_array",
            "value": [],
            "description": "Cooling Capacity Curve Flow rate vs Cooling Capacity (5 points on curve required)"
        },
        "aif:spec:referenceFacilityCoolantTemperature": {
            "type": "float",
            "value": 0.0,
            "description": "Reference facility coolant temperature in Kelvin"
        },
        "aif:spec:referenceTechnologyCoolantFlowRate": {
            "type": "float",
            "value": 0.0,
            "description": "Reference technology coolant flow rate in LPM"
        },
        "aif:spec:referenceSecondaryCoolantTemperature": {
            "type": "float",
            "value": 0.0,
            "description": "Reference Secondary Coolant Temperature in Kelvin range"
        },
        "aif:spec:totalHeatDissipated": {
            "type": "float",
            "value": 0.0,
            "description": "Total heat dissipated [kW]"
        },
        "aif:spec:filterSizeCoolingCapacity": {
            "type": "float",
            "value": 0.0,
            "description": "Filter size [μ] for Cooling Capacity"
        },
        "aif:spec:pumpRedundancyStrategyCoolingCapacity": {
            "type": "float",
            "value": 0.0,
            "description": "Pump redundancy strategy for Cooling Capacity"
        },
        "aif:spec:workingFluidCoolingCapacity": {
            "type": "float",
            "value": 0.0,
            "description": "Working fluid for Cooling Capacity"
        },
        "aif:spec:nominalCoolingCapacity": {
            "type": "float",
            "value": 0.0,
            "description": "Nominal  Cooling Capacity"
        },
        "aif:spec:maximumCoolingCapacity": {
            "type": "float",
            "value": 0.0,
            "description": "Maximum  Cooling Capacity"
        },
        "aif:spec:nominalFlow": {
            "type": "float",
            "value": 0.0,
            "description": "Nominal Flow 2x Pump Running in cubic meter/second"
        },
        "aif:spec:maximumFlow": {
            "type": "float",
            "value": 0.0,
            "description": "Maximum Flow 3x Pump Running in cubic meter/second"
        },
        "aif:spec:pumpFlowCurve": {
            "type": "float2_array",
            "value": [],
            "description": "Pump flow curve: (CMS vs KPa) (5 points on curve required)"
        },
        "aif:spec:maxSpeed": {
            "type": "float",
            "value": 0.0,
            "description": "Max speed [Hz]"
        },
        "aif:spec:ratedSpeed": {
            "type": "float",
            "value": 0.0,
            "description": "Rated speed [Hz]"
        },
        "aif:spec:numberOfPumps": {
            "type": "int",
            "value": 0,
            "description": "Number of pumps"
        },
        "aif:spec:maximumPowerConsumption2XPumps": {
            "type": "float",
            "value": 0.0,
            "description": "Maximum Power Consumption (2x Pumps) at maximum flow and external pressure drop"
        },
        "aif:spec:maximumPowerConsumption3XPumps": {
            "type": "float",
            "value": 0.0,
            "description": "Maximum Power Consumption (3x Pumps) at maximum flow and external pressure drop"
        },
        "aif:spec:filterSizePumps": {
            "type": "string",
            "value": "",
            "description": "Filter size [μ] for pumps"
        },
        "aif:spec:pumpRedundancyStrategyPumps": {
            "type": "string",
            "value": "",
            "description": "Pump redundancy strategy for pumps"
        },
        "aif:spec:workingFluidPumps": {
            "type": "string",
            "value": "",
            "description": "Working fluid for pumps"
        },
        "aif:spec:wettedMaterialTcs": {
            "type": "string",
            "value": "",
            "description": "Wetted Material List for TCS"
        },
        "aif:spec:wettedMaterialFws": {
            "type": "string",
            "value": "",
            "description": "Wetted Material List for FWS"
        },
        "aif:spec:communication1": {
            "type": "float",
            "value": 0.0,
            "description": "Communication1"
        },
        "aif:spec:communication2": {
            "type": "float",
            "value": 0.0,
            "description": "Communication2"
        },
        "aif:spec:nominalVoltage": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Nominal Voltage (V)"
        },
        "aif:spec:current": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Current"
        },
        "aif:spec:frequency": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Frequency"
        },
        "aif:spec:powerRating": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Power Rating in kw"
        },
        "aif:spec:powerFactor": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Power Factor"
        },
        "aif:spec:efficiency": {
            "type": "float",
            "value": 0.0,
            "description": "Electrical Efficiency"
        },
        "aif:spec:wiringMethod": {
            "type": "string",
            "value": "",
            "description": "Wiring Method"
        },
        "aif:spec:fwsSupplyPipingConnection": {
            "type": "float",
            "value": 0.0,
            "description": "FWS Supply piping connection in mm hygienic flanges top or bottom with Unique Id"
        },
        "aif:spec:fwsReturnPipingConnection": {
            "type": "float",
            "value": 0.0,
            "description": "FWS Return piping connection in mm hygienic flanges top or bottom with Unique Id"
        },
        "aif:spec:tcsSupplyPipingConnection": {
            "type": "float",
            "value": 0.0,
            "description": "TCS Supply piping connection in mm hygienic flanges top or bottom with Unique Id"
        },
        "aif:spec:tcsReturnPipingConnection": {
            "type": "float",
            "value": 0.0,
            "description": "TCS Return piping connection in mm hygienic flanges top or bottom with Unique Id"
        },
        "aif:spec:primaryFiltration": {
            "type": "string",
            "value": "",
            "description": "Primary Filtration External with bypass to enable cleaning"
        },
        "aif:spec:primaryCircuitVolume": {
            "type": "float",
            "value": 0.0,
            "description": "Primary Circuit Volume in Liters"
        },
        "aif:spec:secondaryFiltration": {
            "type": "string",
            "value": "",
            "description": "Secondary Filtration External with bypass to enable cleaning"
        },
        "aif:spec:secondaryCircuitVolume": {
            "type": "float",
            "value": 0.0,
            "description": "Secondary Circuit Volume in Liters"
        },
        "aif:spec:ratedVoltageIncomingPower": {
            "type": "float",
            "value": 0.0,
            "description": "Rated Voltage Incoming Power"
        },
        "aif:spec:ratedCableSize": {
            "type": "string",
            "value": "",
            "description": "Rated Cable Size"
        },
        "aif:spec:ratedMaxPower": {
            "type": "float",
            "value": 0.0,
            "description": "Rated Max Power"
        },
        "aif:spec:incomingPowerFeeds": {
            "type": "float",
            "value": 0.0,
            "description": "Incoming power feeds"
        },
        "aif:spec:redundancyScheme": {
            "type": "string",
            "value": "",
            "description": "Redundancy Scheme"
        },
        "aif:spec:powerTransferDevice": {
            "type": "float",
            "value": 0.0,
            "description": "Power Transfer Device"
        },
        "aif:spec:powerTransferDesign": {
            "type": "float",
            "value": 0.0,
            "description": "Power Transfer Design"
        },
        "aif:spec:breaker": {
            "type": "string",
            "value": "",
            "description": "Breaker"
        },
        "aif:spec:fuse": {
            "type": "string",
            "value": "",
            "description": "Fuse"
        },
        "aif:spec:disconnect": {
            "type": "string",
            "value": "",
            "description": "Disconnect"
        },
        "aif:spec:motorSize": {
            "type": "string",
            "value": "",
            "description": "Motor/Pump Size"
        },
        "aif:spec:motorPowerInfo": {
            "type": "float",
            "value": 0.0,
            "description": "Motor/Pump Power Info"
        },
        "aif:spec:ratedVoltageRotatingEquipment": {
            "type": "float",
            "value": 0.0,
            "description": "Rated Voltage Rotating Equipment"
        },
        "aif:spec:ratedHp": {
            "type": "string",
            "value": "",
            "description": "Rated HP"
        },
        "aif:spec:powerFactorRotatingEquipment": {
            "type": "float",
            "value": 0.0,
            "description": "Power Factor Rotating Equipment"
        },
        "aif:spec:efficiencyRotatingEquipment": {
            "type": "float",
            "value": 0.0,
            "description": "Efficiency of Rotating Equipment"
        },
        "aif:spec:auxiliaryPowerSourceAndConnections": {
            "type": "float",
            "value": 0.0,
            "description": "Auxiliary Power Source & Connections"
        },
        "aif:spec:controlWiresForExternalComm": {
            "type": "float",
            "value": 0.0,
            "description": "Control Wires for external comm"
        },
        "aif:spec:controlHmi": {
            "type": "string",
            "value": "",
            "description": "Control HMI"
        }
    }
