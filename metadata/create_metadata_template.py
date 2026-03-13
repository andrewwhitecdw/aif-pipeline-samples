# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Create Metadata Template
========================

Generates metadata.json template files for different AI Factory equipment types.
Choose from CDU, CRAH, UPS, or GB300_Rack metadata templates.

The templates use USD naming conventions with namespace prefixes:
- 'aif:core:' for common properties shared across all equipment
- 'aif:spec:' for equipment-specific properties

Usage:
    python create_metadata_template.py --output <path_to_output.json> --type cdu
    python create_metadata_template.py --output <path_to_output.json> --type crah
    python create_metadata_template.py --output <path_to_output.json> --type ups
    python create_metadata_template.py --output <path_to_output.json> --type gb300_rack
"""

import json
import argparse
import os
import sys
from pathlib import Path
from typing import Dict, Any

# Add templates directory to path
templates_dir = Path(__file__).parent / "templates"
sys.path.insert(0, str(templates_dir))

from common_properties import get_common_properties, get_common_metadata
from cdu_template import get_cdu_properties
from crah_template import get_crah_properties
from ups_template import get_ups_properties
from gb300_rack_template import get_gb300_rack_properties, get_gb300_rack_common_overrides


def create_equipment_metadata_template(equipment_type: str) -> Dict[str, Any]:
    """
    Create a metadata template for specified AI Factory equipment type.
    
    Args:
        equipment_type: Type of equipment (cdu, crah, ups, gb300_rack)
        
    Returns:
        Dictionary containing complete metadata template
    """
    # Start with common properties
    properties = get_common_properties()
    
    # Apply equipment-specific overrides for common properties (if any).
    # These pre-populate manufacturer, dimensions, etc. for known assets.
    common_override_functions = {
        "gb300_rack": get_gb300_rack_common_overrides,
    }
    if equipment_type in common_override_functions:
        overrides = common_override_functions[equipment_type]()
        properties.update(overrides)
    
    # Add equipment-specific properties
    equipment_functions = {
        "cdu": get_cdu_properties,
        "crah": get_crah_properties,
        "ups": get_ups_properties,
        "gb300_rack": get_gb300_rack_properties
    }
    
    if equipment_type in equipment_functions:
        equipment_properties = equipment_functions[equipment_type]()
        properties.update(equipment_properties)
    else:
        raise ValueError(f"Unknown equipment type: {equipment_type}")
    
    # Auto-populate assetClass so OAV validation and update_metadata auto-detect work.
    # GB300 Rack already sets this via common overrides; the others need it explicitly.
    asset_class_map = {
        "cdu": "CDU",
        "crah": "CRAH",
        "ups": "UPS",
        "gb300_rack": "Compute Rack",
    }
    if equipment_type in asset_class_map and "aif:core:assetClass" in properties:
        if not properties["aif:core:assetClass"].get("value"):
            properties["aif:core:assetClass"]["value"] = asset_class_map[equipment_type]
    
    # Create metadata section
    metadata = get_common_metadata()
    metadata["equipment_type"] = equipment_type.upper()
    
    template = {
        "properties": properties,
        "metadata": metadata
    }
    
    return template


def main():
    """Create and save metadata template to specified output path."""
    parser = argparse.ArgumentParser(
        description="Create a metadata.json template file for AI Factory equipment",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Equipment Types:
  cdu         - Coolant Distribution Unit
                Includes thermal, electrical, piping, and pump properties
           
  crah        - Computer Room Air Handler
                Includes cooling capacity, airflow, fan, and electrical properties
           
  ups         - Uninterruptible Power Supply
                Includes input/output electrical, battery, and environmental properties
  
  gb300_rack  - GB300 Rack (NVIDIA DGX GB300)
                Includes pre-filled values for specific asset instance

All templates include common properties:
  - Manufacturer info, model number, serial number
  - Physical dimensions (height, width, depth, weight)
  - Asset metadata (version, class, description)
  - Installation clearances and accessibility requirements
  - SimReady, Scene Optimizer, and Asset Validator versions

Property Naming Convention:
  - Uses USD-compliant camelCase naming
  - Common properties: 'aif:core:propertyName'
  - Equipment-specific properties: 'aif:spec:propertyName'

Examples:
  python create_metadata_template.py --output cdu_metadata.json --type cdu
  python create_metadata_template.py --output crah_metadata.json --type crah
  python create_metadata_template.py --output ups_metadata.json --type ups
  python create_metadata_template.py --output gb300_rack_metadata.json --type gb300_rack
        """
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Output path for the metadata.json template file"
    )
    parser.add_argument(
        "--type",
        choices=["cdu", "crah", "ups", "gb300_rack"],
        required=True,
        help="Type of AI Factory equipment"
    )
    
    args = parser.parse_args()
    
    print("=" * 80)
    print("Creating AI Factory Equipment Metadata Template")
    print("=" * 80)
    print(f"Equipment type:  {args.type.upper()}")
    print(f"Output file:     {args.output}")
    print()
    
    # Create output directory if it doesn't exist
    output_path = Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
        print(f"Created output directory: {output_path.parent}")
    
    # Generate template
    try:
        template = create_equipment_metadata_template(args.type)
    except Exception as e:
        print(f"Error creating template: {e}")
        return 1
    
    # Write to file with nice formatting
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(template, f, indent=4, ensure_ascii=False)
    
    # Print summary
    print(f"OK Template created successfully")
    print()
    print("Template Summary:")
    print(f"  Equipment type:      {template['metadata']['equipment_type']}")
    print(f"  Total properties:    {len(template['properties'])}")
    print(f"  Common properties:   {len(get_common_properties())}")
    print(f"  Specific properties: {len(template['properties']) - len(get_common_properties())}")
    print(f"  Namespace:           {template['metadata']['namespace']}")
    print(f"  Template version:    {template['metadata']['version']}")
    print()
    print("Property Namespaces Used:")
    
    # Count properties by namespace
    namespaces = {'aif:core': 0, 'aif:spec': 0}
    for prop_name in template['properties'].keys():
        # Extract the namespace: aif:core: or aif:spec:
        if prop_name.startswith('aif:core:'):
            namespaces['aif:core'] += 1
        elif prop_name.startswith('aif:spec:'):
            namespaces['aif:spec'] += 1
    
    for ns, count in sorted(namespaces.items()):
        print(f"  {ns}:  {count} properties")
    
    print()
    print("Edit this file to customize metadata properties for your equipment.")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
