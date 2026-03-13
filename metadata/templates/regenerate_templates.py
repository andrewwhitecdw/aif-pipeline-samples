# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Regenerate Equipment Templates from CSV
========================================

This utility regenerates Python template files from CSV files in source/.
The CSV format includes USD data types directly in the CSV.

Usage:
    python regenerate_templates.py
    python regenerate_templates.py --equipment cdu
    python regenerate_templates.py --equipment crah,gb300_rack

CSV Structure (from source/):
    Column 0: Parameter (property name)
    Column 1: Value (for specific equipment like GB300_Rack)
    Column 2: USD Attribute Namespace (e.g., "aif:core:manufacturer")
    Column 3: Attribute Type (e.g., "string", "float", "float2_array", "float3_array")
    Column 4: Description
    Column 5: SI Unit Values (optional)
    Column 6: Needed (Required/Optional) (optional)

The script will:
1. Read source/Common.csv for common properties
2. Read source/{EQUIPMENT}.csv for equipment-specific properties
3. Use the USD namespace and type directly from the CSV
4. Generate Python template files
"""

import csv
import re
import argparse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from datetime import date


def extract_property_name_from_namespace(namespace: str) -> str:
    """
    Extract the property name from the full namespace.
    
    Examples:
        "aif:core:manufacturer" -> "manufacturer"
        "aif:spec:coolingType" -> "coolingType"
    """
    parts = namespace.split(':')
    if len(parts) >= 3:
        return parts[2]
    return namespace


def get_default_value_for_type(usd_type: str, value: str = "") -> str:
    """
    Get default Python value representation for a USD type.
    
    Args:
        usd_type: USD type (string, float, int, etc.)
        value: Actual value from CSV (for specific equipment like GB300_Rack)
    """
    # If a value is provided and not empty, use it
    if value and value.strip():
        value = value.strip()
        # Handle numeric types
        if usd_type in ['float', 'double']:
            try:
                float(value)
                return value
            except ValueError:
                pass
        elif usd_type == 'int':
            try:
                int(value)
                return value
            except ValueError:
                pass
        # For strings, wrap in quotes
        elif usd_type == 'string':
            # Escape quotes in the value
            value = value.replace('"', '\\"')
            return f'"{value}"'
    
    # For array/curve types, try to use the raw value if it looks like a list
    if value and value.strip() and ('array' in usd_type.lower() or 'curve' in usd_type.lower()):
        stripped = value.strip()
        if stripped.startswith('['):
            # Normalise whitespace: collapse newlines and extra spaces into single spaces
            normalised = ' '.join(stripped.split())
            return normalised
    
    # Default values based on type
    if usd_type == 'string':
        return '""'
    elif usd_type == 'int':
        return '0'
    elif usd_type in ['float', 'double']:
        return '0.0'
    elif usd_type == 'bool':
        return 'False'
    elif 'array' in usd_type.lower() or 'curve' in usd_type.lower():
        return '[]'
    elif usd_type in ['float3', 'double3', 'color3f']:
        return '[0.0, 0.0, 0.0]'
    
    return '""'


def parse_new_csv_format(csv_path: Path) -> List[Dict[str, str]]:
    """
    Parse the new CSV format with explicit USD types and namespaces.
    
    Returns:
        List of property dictionaries with keys:
        - namespace: Full namespace (e.g., "aif:core:manufacturer")
        - property_name: Property name only (e.g., "manufacturer")
        - type: USD type
        - value: Actual value (for specific equipment)
        - description: Property description
    """
    properties = []
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        header = next(reader)  # Skip header
        
        for row in reader:
            if not row or len(row) < 5:  # Need at least 5 columns
                continue
            
            param_name = row[0].strip()
            value = row[1].strip() if len(row) > 1 else ""
            namespace = row[2].strip() if len(row) > 2 else ""
            usd_type = row[3].strip() if len(row) > 3 else "string"
            description = row[4].strip() if len(row) > 4 else ""
            
            # Skip empty rows, special markers, or incomplete rows
            if not param_name or param_name.startswith('--') or param_name.startswith('---'):
                continue
            
            if not namespace or namespace.startswith('aif:') and '*' in namespace:
                # Incomplete namespace (marked with *), skip or handle specially
                continue
            
            # Extract property name from namespace
            prop_name = extract_property_name_from_namespace(namespace)
            
            properties.append({
                'namespace': namespace,
                'property_name': prop_name,
                'type': usd_type,
                'value': value,
                'description': description
            })
    
    return properties


def generate_python_property_v2(prop: Dict[str, str]) -> str:
    """
    Generate Python dictionary entry for a property (v2 format).
    
    Args:
        prop: Property dictionary with namespace, type, value, description
    """
    namespace = prop['namespace']
    usd_type = prop['type']
    value = prop['value']
    description = prop['description'].replace('"', '\\"')  # Escape quotes
    
    default_value = get_default_value_for_type(usd_type, value)
    
    return f'''        "{namespace}": {{
            "type": "{usd_type}",
            "value": {default_value},
            "description": "{description}"
        }}'''


def generate_common_template_v2(common_properties: List[Dict[str, str]]) -> str:
    """Generate the common_properties.py file from new CSV format."""
    
    properties_code = ',\n'.join([
        generate_python_property_v2(prop)
        for prop in common_properties
    ])
    
    today = date.today().isoformat()
    
    template = f'''# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Common Properties Template
==========================

Shared properties across all AI Factory equipment types.
These properties are included in all equipment metadata templates.

Properties follow USD naming conventions with 'aif:core:' namespace prefix.

Auto-generated from source/Common.csv on {today}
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
    return {{
{properties_code}
    }}


def get_common_metadata() -> Dict[str, Any]:
    """
    Get common metadata section for all AI Factory equipment.
    
    Returns:
        Dictionary containing template metadata
    """
    return {{
        "description": "AI Factory equipment metadata",
        "version": "0.1.0",
        "namespace": "aif",
        "created": "{today}",
        "updated": "{today}"
    }}
'''
    
    return template


def generate_equipment_template_v2(
    equipment_name: str,
    specific_properties: List[Dict[str, str]],
    is_specific: bool = False,
    common_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
) -> str:
    """
    Generate equipment-specific template file from new CSV format.
    
    Args:
        equipment_name: Name of equipment (e.g., "cdu", "gb300_rack")
        specific_properties: List of property dictionaries
        is_specific: If True, this is a specific asset (not generic template)
        common_overrides: Optional dict of common property overrides for specific assets
    """
    
    equipment_display = {
        'cdu': 'CDU (Coolant Distribution Unit)',
        'crah': 'CRAH (Computer Room Air Handler)',
        'ups': 'UPS (Uninterruptible Power Supply)',
        'gb300_rack': 'GB300 Rack (NVIDIA DGX GB300)'
    }
    
    properties_code = ',\n'.join([
        generate_python_property_v2(prop)
        for prop in specific_properties
    ])
    
    today = date.today().isoformat()
    
    title = equipment_display.get(equipment_name, equipment_name.upper())
    specific_note = "\n\nNote: This is a specific asset template with pre-filled values." if is_specific else ""
    
    # Build common overrides function if provided
    overrides_section = ""
    if common_overrides:
        override_entries = []
        for ns, info in common_overrides.items():
            val = info['value']
            desc = info.get('description', '').replace('"', '\\"')
            usd_type = info.get('type', 'string')
            if isinstance(val, str):
                val_repr = f'"{val}"'
            elif isinstance(val, list):
                val_repr = repr(val)
            else:
                val_repr = repr(val)
            override_entries.append(
                f'        "{ns}": {{\n'
                f'            "type": "{usd_type}",\n'
                f'            "value": {val_repr},\n'
                f'            "description": "{desc}"\n'
                f'        }}'
            )
        overrides_code = ',\n'.join(override_entries)
        overrides_section = f'''

def get_{equipment_name}_common_overrides() -> Dict[str, Dict[str, Any]]:
    """
    Get {equipment_name.upper()}-specific overrides for common properties.
    
    These values override the defaults in common_properties.py so that
    new {equipment_name.upper()} assets are pre-populated with the correct
    manufacturer, dimensions, and metadata.
    
    Returns:
        Dictionary of common property overrides with type, value, and description
    """
    return {{
{overrides_code}
    }}
'''
    
    template = f'''# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
{title} Template
{'=' * len(title + ' Template')}

Equipment-specific properties for {equipment_name.upper()} assets.{specific_note}

Auto-generated from source/{equipment_name.upper()}.csv on {today}
"""

from typing import Dict, Any


def get_{equipment_name}_properties() -> Dict[str, Dict[str, Any]]:
    """
    Get {equipment_name.upper()}-specific properties.
    
    Returns:
        Dictionary of {equipment_name.upper()} property definitions with type, value, and description
    """
    return {{
{properties_code}
    }}
{overrides_section}'''
    
    return template


def main():
    """Main regeneration function."""
    parser = argparse.ArgumentParser(
        description='Regenerate equipment templates from CSV source files'
    )
    parser.add_argument(
        '--equipment',
        help='Comma-separated list of equipment to regenerate (cdu,crah,ups,gb300_rack). If not specified, regenerates all.'
    )
    
    args = parser.parse_args()
    
    # Determine which equipment to process
    available_equipment = ['cdu', 'crah', 'ups', 'gb300_rack']
    if args.equipment:
        equipment_to_process = [e.strip().lower() for e in args.equipment.split(',')]
        # Validate
        for eq in equipment_to_process:
            if eq not in available_equipment:
                print(f"Warning: Unknown equipment '{eq}'. Available: {', '.join(available_equipment)}")
        equipment_to_process = [e for e in equipment_to_process if e in available_equipment]
    else:
        equipment_to_process = available_equipment
    
    if not equipment_to_process:
        print("No valid equipment specified. Exiting.")
        return
    
    print("=" * 80)
    print("Regenerating Equipment Templates from CSV")
    print("=" * 80)
    print(f"Source directory: source/")
    
    # Parse CSV files
    source_dir = Path(__file__).parent / 'source'
    
    if not source_dir.exists():
        print(f"\nError: Source directory not found: {source_dir}")
        print("Please create source/ directory with the CSV files.")
        return
    
    equipment_properties = {}
    
    for equipment in equipment_to_process:
        # Map equipment name to CSV filename
        csv_filename_map = {
            'cdu': 'CDU.csv',
            'crah': 'CRAH.csv',
            'ups': 'UPS.csv',
            'gb300_rack': 'GB300_Rack.csv'
        }
        
        csv_filename = csv_filename_map.get(equipment)
        if not csv_filename:
            print(f"Warning: No CSV filename mapping for {equipment}")
            continue
        
        csv_file = source_dir / csv_filename
        
        if not csv_file.exists():
            print(f"Warning: CSV file not found: {csv_file}")
            continue
        
        print(f"\nParsing {csv_file.name}...")
        properties = parse_new_csv_format(csv_file)
        equipment_properties[equipment] = properties
        print(f"  Found {len(properties)} properties")
        
        # Show property type breakdown
        type_counts = {}
        for prop in properties:
            ptype = prop['type']
            type_counts[ptype] = type_counts.get(ptype, 0) + 1
        print(f"  Types: {', '.join(f'{t}({c})' for t, c in sorted(type_counts.items()))}")
    
    if not equipment_properties:
        print("\nNo CSV files found. Exiting.")
        return
    
    # Load common properties
    print(f"\nLoading common properties...")
    common_csv = source_dir / 'Common.csv'
    if not common_csv.exists():
        print(f"Warning: Common.csv not found at {common_csv}")
        common_properties = []
    else:
        common_properties = parse_new_csv_format(common_csv)
        print(f"  Loaded {len(common_properties)} common properties")
    
    # Generate common_properties.py
    if common_properties:
        print(f"\nGenerating common_properties.py...")
        common_template = generate_common_template_v2(common_properties)
        output_path = Path(__file__).parent / 'common_properties.py'
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(common_template)
        print(f"  Written: {output_path}")
    
    # -----------------------------------------------------------------
    # Common-property overrides for specific assets.
    # When a particular equipment type always ships with known values for
    # the common (aif:core:*) properties, list them here.  These are
    # emitted as a separate get_<equipment>_common_overrides() function.
    # -----------------------------------------------------------------
    COMMON_OVERRIDES = {
        'gb300_rack': {
            "aif:core:manufacturer": {
                "type": "string",
                "value": "NVIDIA, CORPORATION",
                "description": "Equipment manufacturer name",
            },
            "aif:core:modelNumber": {
                "type": "string",
                "value": "Grace Blackwell 300 NVL72",
                "description": "Equipment model number",
            },
            "aif:core:overallGeometryDimensions": {
                "type": "float3",
                "value": [600.0, 1200.0, 2300.0],
                "description": "Overall Geometry (WxDxH) (mm)",
            },
            "aif:core:weight": {
                "type": "float",
                "value": 1500.0,
                "description": "Equipment weight in kilograms",
            },
            "aif:core:height": {
                "type": "float",
                "value": 2300.0,
                "description": "Equipment height in mm",
            },
            "aif:core:width": {
                "type": "float",
                "value": 600.0,
                "description": "Equipment width in mm",
            },
            "aif:core:depth": {
                "type": "float",
                "value": 1200.0,
                "description": "Equipment depth in mm",
            },
            "aif:core:installationClearance": {
                "type": "float",
                "value": 1200.0,
                "description": "Installation Clearance in mm",
            },
            "aif:core:accessibilityRequirement": {
                "type": "float",
                "value": 900.0,
                "description": "Service clearance in mm",
            },
            "aif:core:assetClass": {
                "type": "string",
                "value": "Compute Rack",
                "description": "Class of AI Factory Equipment",
            },
            "aif:core:assetDescription": {
                "type": "string",
                "value": "NVIDIA GB300 NVL72 SuperCluster - 72 Blackwell B300 GPUs, 144 Grace CPUs, liquid-cooled AI compute rack",
                "description": "Human Readable Description of Asset",
            },
            "aif:core:connectsToModelDocumentation": {
                "type": "string",
                "value": "https://nvidia.com/en-us/data-center/gb300-nvl72/",
                "description": "Url to online documentation",
            },
        },
    }

    # Generate equipment-specific templates
    common_namespaces = {prop['namespace'] for prop in common_properties}
    
    for equipment, all_properties in equipment_properties.items():
        print(f"\nGenerating {equipment}_template.py...")
        
        # Filter out common properties (already in common_properties.py)
        specific_properties = [
            prop for prop in all_properties
            if prop['namespace'] not in common_namespaces
        ]
        
        # Check if this is a specific asset (has pre-filled values)
        has_values = any(prop['value'] for prop in specific_properties)
        is_specific = has_values and equipment == 'gb300_rack'
        
        # Retrieve common overrides for this equipment (if any)
        overrides = COMMON_OVERRIDES.get(equipment)
        
        print(f"  Equipment-specific properties: {len(specific_properties)}")
        if is_specific:
            print(f"  Note: Specific asset with pre-filled values")
        if overrides:
            print(f"  Common property overrides: {len(overrides)}")
        
        equipment_template = generate_equipment_template_v2(
            equipment, specific_properties, is_specific, common_overrides=overrides
        )
        output_path = Path(__file__).parent / f'{equipment}_template.py'
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(equipment_template)
        print(f"  Written: {output_path}")
    
    print("\n" + "=" * 80)
    print("Regeneration Complete!")
    print("=" * 80)
    print(f"\nSummary:")
    print(f"  Common properties:    {len(common_properties)}")
    for equipment in equipment_properties.keys():
        specific_count = len([p for p in equipment_properties[equipment] if p['namespace'] not in common_namespaces])
        total_count = len(equipment_properties[equipment])
        print(f"  {equipment.upper()} properties:        {total_count} ({specific_count} specific)")
    
    print(f"\nAll templates use:")
    print(f"  - Full USD namespaces from CSV (e.g., 'aif:core:manufacturer')")
    print(f"  - USD types directly from CSV")
    print(f"  - Values from CSV (for specific assets like GB300_Rack)")


if __name__ == '__main__':
    main()
