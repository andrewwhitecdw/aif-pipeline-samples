# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Apply Metadata to USD
=====================

Reads a metadata JSON file, validates it, and creates a USD properties layer.
The layer is written to the specified output location as a .usda file.
Properties are namespaced as aif:<type>:property_name (e.g., aif:core:Manufacturer).

Usage:
    python apply_metadata.py --input <metadata.json> --output <properties.usda> --default_prim <prim_name>
    python apply_metadata.py --input core.json --output core_props.usda --default_prim Root
    python apply_metadata.py --input electrical.json --output elec_props.usda --default_prim Root --namespace electrical
"""

import json
import argparse
import os
from pxr import Usd, Sdf, Vt, Gf
from typing import Optional


def validate_metadata_json(json_data):
    """
    Validate the metadata JSON structure.
    Returns (is_valid, error_message)
    """
    if not isinstance(json_data, dict):
        return False, "Root JSON must be an object/dictionary"
    
    if "properties" not in json_data:
        return False, "Missing required 'properties' key"
    
    properties = json_data["properties"]
    if not isinstance(properties, dict):
        return False, "'properties' must be an object/dictionary"
    
    # Validate each property
    for prop_name, prop_config in properties.items():
        if not isinstance(prop_config, dict):
            return False, f"Property '{prop_name}' must be an object/dictionary"
        
        if "type" not in prop_config:
            return False, f"Property '{prop_name}' missing required 'type' field"
        
        if "value" not in prop_config:
            return False, f"Property '{prop_name}' missing required 'value' field"
    
    return True, None


def get_usd_type_from_string(type_str, value):
    """
    Convert JSON type specs to USD's strongly-typed attribute system.
    """
    # Basic type mapping
    basic_type_mapping = {
        "string": Sdf.ValueTypeNames.String,
        "float": Sdf.ValueTypeNames.Float,
        "double": Sdf.ValueTypeNames.Double,
        "int": Sdf.ValueTypeNames.Int,
        "bool": Sdf.ValueTypeNames.Bool,
        "float3": Sdf.ValueTypeNames.Float3,
        "double3": Sdf.ValueTypeNames.Double3,
        "color3f": Sdf.ValueTypeNames.Color3f,
        "token": Sdf.ValueTypeNames.Token,
        "asset": Sdf.ValueTypeNames.Asset,
        # Legacy aliases (vector3f/vector3d carried a "Vector" role
        # that is not needed for metadata; float3/double3 are roleless)
        "vector3f": Sdf.ValueTypeNames.Float3,
        "vector3d": Sdf.ValueTypeNames.Double3,
    }
    
    # Array type mapping
    # Canonical names (use these in new code):
    #   float2_array  -> USD float2[]  (array of 2-component float pairs)
    #   float3_array  -> USD float3[]  (array of 3-component float tuples)
    #   float_array   -> USD float[]   (flat array of floats)
    # Legacy aliases (*2d_array, vector3f*) kept for backward compatibility.
    array_type_mapping = {
        # Canonical names
        "float2_array": Sdf.ValueTypeNames.Float2Array,
        "double2_array": Sdf.ValueTypeNames.Double2Array,
        "int2_array": Sdf.ValueTypeNames.Int2Array,
        "float3_array": Sdf.ValueTypeNames.Float3Array,
        "double3_array": Sdf.ValueTypeNames.Double3Array,
        "color3f_array": Sdf.ValueTypeNames.Color3fArray,
        "color3d_array": Sdf.ValueTypeNames.Color3dArray,
        "string_array": Sdf.ValueTypeNames.StringArray,
        "bool_array": Sdf.ValueTypeNames.BoolArray,
        "token_array": Sdf.ValueTypeNames.TokenArray,
        "asset_array": Sdf.ValueTypeNames.AssetArray,
        "float_array": Sdf.ValueTypeNames.FloatArray,
        "double_array": Sdf.ValueTypeNames.DoubleArray,
        "int_array": Sdf.ValueTypeNames.IntArray,
        # Legacy aliases (backward compat with existing JSON/CSV files)
        "vector3f_array": Sdf.ValueTypeNames.Float3Array,
        "vector3d_array": Sdf.ValueTypeNames.Double3Array,
        "float2d_array": Sdf.ValueTypeNames.Float2Array,
        "double2d_array": Sdf.ValueTypeNames.Double2Array,
        "int2d_array": Sdf.ValueTypeNames.Int2Array,
        "string2d_array": Sdf.ValueTypeNames.StringArray,
        "bool2d_array": Sdf.ValueTypeNames.BoolArray,
        "vector3f2d_array": Sdf.ValueTypeNames.Float3Array,
        "vector3d2d_array": Sdf.ValueTypeNames.Double3Array,
        "color3f2d_array": Sdf.ValueTypeNames.Color3fArray,
        "color3d2d_array": Sdf.ValueTypeNames.Color3dArray,
        "token2d_array": Sdf.ValueTypeNames.TokenArray,
        "asset2d_array": Sdf.ValueTypeNames.AssetArray,
    }
    
    # Check basic types first
    if type_str.lower() in basic_type_mapping:
        return basic_type_mapping[type_str.lower()]
    
    # Check array types
    if type_str.lower() in array_type_mapping:
        return array_type_mapping[type_str.lower()]
    
    print(f"Warning: Unknown type '{type_str}', defaulting to String")
    return Sdf.ValueTypeNames.String


def make_valid_usd_attr_name(prop_name):
    """
    Convert human-readable names to USD-compliant attribute identifiers.
    """
    return prop_name.replace(" ", "_").replace("-", "_").replace("(", "").replace(")", "")


def convert_value_for_usd(value, usd_type):
    """
    Transform Python data types into USD's native representation.
    """
    # 2-component vector arrays
    if usd_type == Sdf.ValueTypeNames.Float2Array:
        if isinstance(value, list) and all(isinstance(row, (list, tuple)) and len(row) == 2 for row in value):
            return Vt.Vec2fArray([(float(row[0]), float(row[1])) for row in value])
    elif usd_type == Sdf.ValueTypeNames.Double2Array:
        if isinstance(value, list) and all(isinstance(row, (list, tuple)) and len(row) == 2 for row in value):
            return Vt.Vec2dArray([(float(row[0]), float(row[1])) for row in value])
    elif usd_type == Sdf.ValueTypeNames.Int2Array:
        if isinstance(value, list) and all(isinstance(row, (list, tuple)) and len(row) == 2 for row in value):
            return Vt.Vec2iArray([(int(row[0]), int(row[1])) for row in value])

    # 3-component vector arrays (float3, color3f, and legacy vector3f aliases)
    elif usd_type in (Sdf.ValueTypeNames.Float3Array, Sdf.ValueTypeNames.Vector3fArray, Sdf.ValueTypeNames.Color3fArray):
        if isinstance(value, list) and all(isinstance(row, (list, tuple)) and len(row) == 3 for row in value):
            return Vt.Vec3fArray([Gf.Vec3f(float(row[0]), float(row[1]), float(row[2])) for row in value])
    elif usd_type in (Sdf.ValueTypeNames.Double3Array, Sdf.ValueTypeNames.Vector3dArray, Sdf.ValueTypeNames.Color3dArray):
        if isinstance(value, list) and all(isinstance(row, (list, tuple)) and len(row) == 3 for row in value):
            return Vt.Vec3dArray([Gf.Vec3d(float(row[0]), float(row[1]), float(row[2])) for row in value])

    # Flat scalar arrays
    elif usd_type == Sdf.ValueTypeNames.FloatArray:
        if isinstance(value, list) and value and isinstance(value[0], (list, tuple)):
            return Vt.FloatArray([float(x) for row in value for x in row])
        elif isinstance(value, list):
            return Vt.FloatArray([float(x) for x in value])
    elif usd_type == Sdf.ValueTypeNames.DoubleArray:
        if isinstance(value, list) and value and isinstance(value[0], (list, tuple)):
            return Vt.DoubleArray([float(x) for row in value for x in row])
        elif isinstance(value, list):
            return Vt.DoubleArray([float(x) for x in value])
    elif usd_type == Sdf.ValueTypeNames.IntArray:
        if isinstance(value, list) and value and isinstance(value[0], (list, tuple)):
            return Vt.IntArray([int(x) for row in value for x in row])
        elif isinstance(value, list):
            return Vt.IntArray([int(x) for x in value])

    # String/token/bool arrays
    elif usd_type == Sdf.ValueTypeNames.StringArray:
        if isinstance(value, list):
            return Vt.StringArray([str(x) for x in value])
    elif usd_type == Sdf.ValueTypeNames.TokenArray:
        if isinstance(value, list):
            return Vt.TokenArray([str(x) for x in value])
    elif usd_type == Sdf.ValueTypeNames.BoolArray:
        if isinstance(value, list):
            return Vt.BoolArray([bool(x) for x in value])

    # Asset arrays (each element must be an AssetPath)
    elif usd_type == Sdf.ValueTypeNames.AssetArray:
        if isinstance(value, list):
            return Sdf.AssetPathArray([Sdf.AssetPath(str(x)) for x in value])

    # Single 3-component vectors
    elif usd_type in (Sdf.ValueTypeNames.Float3, Sdf.ValueTypeNames.Vector3f, Sdf.ValueTypeNames.Color3f):
        if isinstance(value, (list, tuple)) and len(value) == 3:
            return Gf.Vec3f(float(value[0]), float(value[1]), float(value[2]))
    elif usd_type in (Sdf.ValueTypeNames.Double3, Sdf.ValueTypeNames.Vector3d, Sdf.ValueTypeNames.Color3d):
        if isinstance(value, (list, tuple)) and len(value) == 3:
            return Gf.Vec3d(float(value[0]), float(value[1]), float(value[2]))

    # Single asset
    elif usd_type == Sdf.ValueTypeNames.Asset:
        return Sdf.AssetPath(str(value))

    return value


def create_properties_layer(metadata_config, output_path, default_prim_name):
    """
    Create isolated USD layer containing only custom properties.
    """
    print(f"Creating properties layer: {output_path}")
    
    # Create new USD layer
    layer = Sdf.Layer.CreateNew(output_path)
    if not layer:
        raise RuntimeError(f"Failed to create layer at: {output_path}")
    
    # Create stage from layer
    stage = Usd.Stage.Open(layer)
    
    # Create default prim - handle both with and without leading slash
    if default_prim_name.startswith('/'):
        default_prim_path = default_prim_name
    else:
        default_prim_path = f"/{default_prim_name}"
    
    default_prim = stage.OverridePrim(default_prim_path)
    print(f"  Created default prim: {default_prim_path}")
    
    stage.SetDefaultPrim(default_prim)
    
    # Set edit target
    properties_layer = stage.GetRootLayer()
    stage.SetEditTarget(properties_layer)
    print(f"  Set authoring layer to: {properties_layer.identifier}")
    print(f"  Adding properties to: {default_prim_path}")
    
    # Get namespace from metadata or override
    metadata = metadata_config.get("metadata", {})
    base_namespace = metadata.get("namespace", "aif")
    template_type = metadata.get("template_type", "custom")
    print(f"  Base namespace: {base_namespace}")
    
    # Add custom properties
    properties = metadata_config.get("properties", {})
    
    for prop_name, prop_config in properties.items():
        prop_type = prop_config.get("type", "string")
        prop_value = prop_config.get("value")
        prop_description = prop_config.get("description", "")
        
        # Get USD type
        usd_type = get_usd_type_from_string(prop_type, prop_value)
        
        # Convert value if needed
        converted_value = convert_value_for_usd(prop_value, usd_type)
        
        # If property name already contains namespace (has colons), use it as-is
        # Otherwise, construct namespace using template_type
        if ":" in prop_name:
            # Property already has namespace (e.g., "aif:core:manufacturer")
            attr_name = make_valid_usd_attr_name(prop_name)
            valid_prop_name = prop_name
        else:
            # Property needs namespace prefix (e.g., "manufacturer" -> "aif:custom:manufacturer")
            valid_prop_name = make_valid_usd_attr_name(prop_name)
            attr_name = f"{base_namespace}:{template_type}:{valid_prop_name}"
        
        if prop_name != valid_prop_name:
            print(f"    Converted property name: '{prop_name}' -> '{valid_prop_name}'")
        
        # Create typed attribute
        attr = default_prim.CreateAttribute(attr_name, usd_type)
        attr.Set(converted_value)
        print(f"    Created: {attr_name} = {converted_value} ({prop_type})")
        
        # Add documentation
        managed_doc = f"{prop_description} [AIF-MANAGED]" if prop_description else "[AIF-MANAGED]"
        attr.SetDocumentation(managed_doc)
        
        # Lock property in UI using customData
        custom_data = {
            'omni': {
                'kit': {
                    'locked': True
                }
            }
        }
        attr.SetCustomData(custom_data)
        print(f"    Locked property: {attr_name}")
    
    # Add layer metadata
    metadata = metadata_config.get("metadata", {})
    if metadata:
        root_layer = stage.GetRootLayer()
        for key, value in metadata.items():
            root_layer.customLayerData[key] = value
    
    # Save the layer
    stage.Save()
    print(f"  Created and saved properties layer: {output_path}")
    
    return output_path


def main():
    """Apply metadata from JSON to create USD properties layer."""
    parser = argparse.ArgumentParser(
        description="Apply metadata from JSON to create a USD properties layer",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Input metadata.json file path"
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Output .usda properties layer file path"
    )
    parser.add_argument(
        "--default_prim",
        required=True,
        help="Name of the default prim to create (e.g., 'Root', 'Asset')"
    )
    parser.add_argument(
        "--namespace",
        required=False,
        help="Optional namespace override (e.g., 'core', 'electrical'). If not specified, uses template_type from metadata."
    )
    
    args = parser.parse_args()
    
    print("=== Applying Metadata to USD ===")
    print(f"Input JSON: {args.input}")
    print(f"Output USDA: {args.output}")
    print(f"Default Prim: {args.default_prim}")
    if args.namespace:
        print(f"Namespace Override: {args.namespace}")
    
    # Validate input file exists
    if not os.path.exists(args.input):
        print(f"X Error: Input file does not exist: {args.input}")
        return 1
    
    # Load and validate JSON
    print("\nLoading metadata JSON...")
    try:
        with open(args.input, 'r') as f:
            metadata_config = json.load(f)
    except json.JSONDecodeError as e:
        print(f"X Error: Invalid JSON in input file: {e}")
        return 1
    
    print("Validating metadata structure...")
    is_valid, error_msg = validate_metadata_json(metadata_config)
    if not is_valid:
        print(f"X Error: Invalid metadata structure: {error_msg}")
        return 1
    
    print("OK Metadata validated successfully")
    print(f"  Properties: {len(metadata_config['properties'])}")
    
    # Apply namespace override if provided
    if args.namespace:
        if "metadata" not in metadata_config:
            metadata_config["metadata"] = {}
        metadata_config["metadata"]["template_type"] = args.namespace
        print(f"  Namespace overridden to: {args.namespace}")
    
    # Create output directory if needed
    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"Created output directory: {output_dir}")
    
    # Create properties layer
    print("\nCreating USD properties layer...")
    try:
        create_properties_layer(metadata_config, args.output, args.default_prim)
        print(f"\nOK Successfully created properties layer: {args.output}")
        return 0
    except Exception as e:
        print(f"\nX Error creating properties layer: {e}")
        return 1


if __name__ == "__main__":
    exit(main())

