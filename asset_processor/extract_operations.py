# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Scene Optimizer Operations Extractor

Run this script in USD Composer's Script Editor (Window > Script Editor)
to extract all available Scene Optimizer operations with their parameters.

Instructions:
1. Open USD Composer (or any Kit app with Scene Optimizer extension)
2. Go to Window > Script Editor
3. Copy and paste this entire script
4. Modify the output_file path if desired
5. Click "Run" or press Ctrl+Enter
6. The operations will be saved to the specified JSON file
"""

from omni.scene.optimizer.core import acquire_interface
import json
import os

# ============================================================================
# Configuration
# ============================================================================

# Output file path - change this to your desired location
output_file = r"D:\build\aif-pipeline-samples\asset_processor\so_operations.json"

# ============================================================================
# Extraction
# ============================================================================

try:
    print("Extracting Scene Optimizer operations...")

    # Acquire Scene Optimizer interface
    so = acquire_interface()

    # Load all plugins (including Python operations)
    so.load_plugins()

    operations = {}
    hidden_operations = []

    # Iterate through all operations
    for op_name in so.get_operations():
        # Check if operation should be visible in UI
        is_visible = so.get_operation_visible(op_name)

        # Extract operation details
        op_data = {
            "displayName": so.get_operation_display_name(op_name),
            "description": so.get_operation_description(op_name),
            "author": so.get_operation_author(op_name),
            "version": so.get_operation_version(op_name),
            "visible": is_visible,
            "arguments": []
        }

        # Extract arguments
        args = so.get_operation_arguments(op_name)
        for arg in args:
            arg_info = {
                "name": arg.name,
                "displayName": arg.display_name,
                "displayType": arg.display_type,
                "description": arg.description,
                "defaultValue": arg.default_value,
                "visible": arg.visible if hasattr(arg, 'visible') else True,
            }

            # Add enum values if present
            if arg.display_type == "enum" and hasattr(arg, 'enum_values'):
                arg_info["enumValues"] = arg.enum_values

            # Add min/max if present
            if hasattr(arg, 'min') and arg.min is not None:
                arg_info["min"] = arg.min
            if hasattr(arg, 'max') and arg.max is not None:
                arg_info["max"] = arg.max

            # Add precision if present
            if hasattr(arg, 'precision') and arg.precision is not None:
                arg_info["precision"] = arg.precision

            # Add placeholder if present
            if hasattr(arg, 'placeholder') and arg.placeholder:
                arg_info["placeholder"] = arg.placeholder

            op_data["arguments"].append(arg_info)

        if is_visible:
            operations[op_name] = op_data
        else:
            hidden_operations.append(op_name)

    # Save to file
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    with open(output_file, "w") as f:
        json.dump(operations, f, indent=2)

    # Print summary
    print("=" * 70)
    print(f"✓ Successfully extracted {len(operations)} visible operations")
    print(f"  Hidden operations: {len(hidden_operations)}")
    print(f"  Output file: {output_file}")
    print("=" * 70)

    print("\nExtracted operations:")
    for op_name in sorted(operations.keys()):
        arg_count = len(operations[op_name]["arguments"])
        print(f"  - {op_name} ({arg_count} arguments)")

    if hidden_operations:
        print("\nHidden operations (not included):")
        for op_name in sorted(hidden_operations):
            print(f"  - {op_name}")

    print("\n✓ Extraction complete!")
    print(f"\nNext steps:")
    print(f"1. Close this script editor")
    print(f"2. Run: python update_library.py --no-generate")
    print(f"3. Or manually update processors.js with the extracted data")

except Exception as e:
    print(f"✗ Error extracting operations: {e}")
    import traceback
    traceback.print_exc()
