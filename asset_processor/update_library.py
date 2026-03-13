# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""
AIF Asset Processor - Library Updater

Extracts processor definitions from a Kit installation by querying the
Scene Optimizer API directly.

Usage:
    python update_library.py [--config CONFIG_FILE] [--kit-path KIT_PATH]
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import yaml
from pathlib import Path


EXTRACTION_SCRIPT = """
# Scene Optimizer Operations Extractor - Runs inside Kit
# This script is designed to be called via Kit's --exec flag

import argparse
import json
import carb
import omni.kit.app
from omni.scene.optimizer.core import acquire_interface


def log_info(msg: str):
    '''Log to both Kit's logging system and stdout for visibility.'''
    carb.log_info(msg)
    print(msg)


def extract_operations(output_file: str) -> bool:
    '''
    Extract Scene Optimizer operations to a JSON file.

    Args:
        output_file: Path to save operations JSON

    Returns:
        True if successful, False otherwise
    '''
    try:
        log_info("Acquiring Scene Optimizer interface...")
        so = acquire_interface()

        log_info("Loading Scene Optimizer plugins...")
        so.load_plugins()

        operations = {}
        for op_name in so.get_operations():
            if so.get_operation_visible(op_name):
                # Get version - try to extract actual version string from object
                version_obj = so.get_operation_version(op_name)
                version_str = "1.0.0"  # Default

                if version_obj is not None:
                    # Try to get version components if they exist
                    try:
                        if hasattr(version_obj, 'major') and hasattr(version_obj, 'minor'):
                            # Build version string from components
                            major = getattr(version_obj, 'major', 1)
                            minor = getattr(version_obj, 'minor', 0)
                            patch = getattr(version_obj, 'patch', 0) if hasattr(version_obj, 'patch') else 0
                            version_str = f"{major}.{minor}.{patch}"
                        else:
                            # Fall back to string conversion
                            version_str = str(version_obj)
                            # If it looks like an object repr, use default
                            if '<' in version_str and 'object at' in version_str:
                                version_str = "1.0.0"
                    except:
                        version_str = "1.0.0"

                operations[op_name] = {
                    "displayName": so.get_operation_display_name(op_name),
                    "description": so.get_operation_description(op_name),
                    "arguments": so.get_operation_arguments(op_name),
                    "author": so.get_operation_author(op_name),
                    "version": version_str
                }

        log_info(f"Found {len(operations)} operations")

        # Save to file
        log_info(f"Writing operations to: {output_file}")
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(operations, f, indent=2)

        log_info(f"SUCCESS: Exported {len(operations)} operations")
        return True

    except Exception as e:
        carb.log_error(f"Error extracting operations: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Extract Scene Optimizer operations to JSON"
    )
    parser.add_argument("--output", required=True, help="Output JSON file path")

    args = parser.parse_args()

    success = extract_operations(args.output)

    # Properly shut down the Kit application
    omni.kit.app.get_app().post_quit(0 if success else 1)
"""


def find_kit_executable(config_file=None, kit_path=None):
    """Find Kit executable from config file or explicit path."""

    if kit_path:
        kit_exe = Path(kit_path)
        if kit_exe.exists():
            return kit_exe
        raise FileNotFoundError(f"Kit executable not found at: {kit_path}")

    # Try config file
    if config_file:
        config_path = Path(config_file)
    else:
        # Default aif-pipeline config location
        config_path = Path.home() / ".aif-pipeline" / "config.yaml"

    if not config_path.exists():
        raise FileNotFoundError(
            f"Config file not found: {config_path}\n"
            f"Please specify --config or --kit-path"
        )

    print(f"Reading config from: {config_path}")

    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    # Look for Kit path in config
    kit_section = config.get('kit', {}) or {}
    kit_exe = None

    for key in ('path', 'executable'):
        val = kit_section.get(key)
        if val:
            kit_exe = Path(val)
            break

    if not kit_exe and config.get('kit_exe'):
        kit_exe = Path(config['kit_exe'])

    # Fallback: derive from release_dir  (release_dir/kit/kit.exe)
    if (not kit_exe or not kit_exe.exists()) and kit_section.get('release_dir'):
        candidate = Path(kit_section['release_dir']) / 'kit' / 'kit.exe'
        if candidate.exists():
            print(f"kit.path not set — using: {candidate}")
            kit_exe = candidate

    if not kit_exe or not kit_exe.exists():
        raise FileNotFoundError(
            f"Kit executable not found in config or does not exist: {kit_exe}\n"
            f"Config file: {config_path}\n"
            f"Set it with: aif-pipeline config set kit.path <path-to-kit.exe>"
        )

    return kit_exe


def extract_operations(kit_exe, output_file):
    """Launch Kit and extract Scene Optimizer operations."""

    print(f"\nLaunching Kit: {kit_exe}")
    print("This may take 30-60 seconds...")

    # Create temporary script file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write(EXTRACTION_SCRIPT)
        script_file = f.name

    try:
        # Convert output file path to forward slashes for consistency
        output_file_str = str(output_file).replace('\\', '/')

        # Launch Kit with the extraction script
        # Following the pattern from scripts/optimize.py
        cmd = [
            str(kit_exe),
            '--allow-root',  # CI/container compatibility
            '--no-window',  # Headless mode
            '--enable', 'omni.scene.optimizer.core',
            '--/app/fastShutdown=1',  # Clean batch shutdown
            '--/app/file/ignoreUnsavedOnExit=true',  # Don't prompt for unsaved files
            '--/crashreporter/gatherUserStory=0',  # Faster crash handling
            '--exec', f'"{script_file}" --output "{output_file_str}"'
        ]

        print(f"Running: {' '.join(cmd)}")

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )

        # Print output
        if result.stdout:
            print("\n--- Kit Output ---")
            print(result.stdout)

        if result.stderr:
            print("\n--- Kit Errors ---")
            print(result.stderr)

        if result.returncode != 0:
            raise RuntimeError(f"Kit exited with code {result.returncode}")

        # Check if output file was created
        if not output_file.exists():
            raise RuntimeError(f"Output file was not created: {output_file}")

        return output_file

    finally:
        # Clean up temporary script
        try:
            os.unlink(script_file)
        except:
            pass


def load_operations(json_file):
    """Load operations from JSON file."""
    with open(json_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def generate_processors_js(operations, python_lib_processors, output_file):
    """Generate processors.js from extracted operations."""

    print(f"\nGenerating {output_file}...")

    # Custom short descriptions that override verbose Kit-generated ones.
    # When a library update pulls new descriptions from Kit, entries here take
    # precedence.  New processors not listed here keep their Kit description
    # until a concise override is added.
    DESCRIPTION_OVERRIDES = {
        "boxClip": "Clip meshes by a provided bounding box.",
        "computeExtents": "Compute and author extents for meshes. Processes all prims if no paths specified.",
        "decimateMeshes": "Reduce polygon count on meshes by a target percentage or error threshold.",
        "deduplicateGeometry": "Replace duplicate meshes with references/instances to a single mesh, reducing memory and VRAM usage.",
        "diceMeshes": "Dice meshes into a regular or irregular grid.",
        "editStageMetrics": "Change metersPerUnit and/or upAxis of the active edit layer. Transforms world-space attributes accordingly. Only affects prims in the active edit layer (external references/sublayers are untouched).",
        "findCoincidingMeshes": "Find meshes that occupy the same positional space in a scene.",
        "findFlatHierarchies": "Finds prims that have more than a specified number of children.",
        "findHiddenMeshes": "Find globally invisible meshes (occluded or hidden) and optionally remove them.",
        "fitPrimitives": "Replace meshes with fitted geometric primitives (sphere, cylinder, cone, cube).",
        "flattenHierarchy": "Remove redundant Xforms from a stage, to reduce prim count.",
        "generateAtlasUVs": "Generates texture (UV) coordinates using AutoUV unwrap.",
        "generateNormals": "Generate normals for meshes with configurable sharpness and binding.",
        "generateProjectionUVs": "Generate projection UVs (planar, spherical, cylindrical, triplanar, cube).",
        "manifoldMeshes": "Convert meshes into watertight manifold meshes.",
        "merge": "Merge multiple static meshes sharing common properties into a single mesh, reducing prim count.",
        "meshCleanup": "Clean up meshes: merge close vertices, remove degenerate faces, fix topology, and remove isolated vertices.",
        "optimizeMaterials": "Deduplicate materials, convert to vertex colors, or remove unbound materials to reduce memory usage.",
        "optimizePrimvars": "Optimize primvars by simplifying interpolation, indexing, flattening, or removing.",
        "optimizeSkelRoots": "Merge skeleton-attached meshes for faster GPU skinning and character playback.",
        "optimizeTimeSamples": "Remove redundant time samples from attributes, optionally including interpolated keys.",
        "organizePrototypes": "Reparent internal scene-graph instance prototypes under a user-specified namespace.",
        "pivot": "Set the pivot to the bounding box center of target prims (like center pivot in DCC tools).",
        "primitivesToMeshes": "Convert geometric primitives (sphere, cylinder, cone, cube) to mesh representations.",
        "pruneLeaves": "Find and prune empty leaf grouping prims (e.g. Xform, Scope) from the stage.",
        "pythonScript": "Execute a custom Python script.",
        "remeshMeshes": "Remesh geometry with controlled gradation and error tolerance.",
        "removeAttributes": "Remove attributes from prims.",
        "removeSmallGeometry": "Identifies and removes small and/or degenerate geometry from a USD stage.",
        "splitMeshes": "Split meshes containing disjoint parts into separate mesh prims or GeomSubsets.",
        "subdivideMeshes": "Subdivide meshes using Catmull-Clark or Loop subdivision.",
        "triangulateMeshes": "Convert mesh faces to triangles.",
        "utilityFunction": "Run simple utility functions: deinstance, unbind materials, set instanceable, or flatten instances.",
    }

    # Map argument display types to our input types
    type_mapping = {
        'bool': 'boolean',
        'int': 'int',
        'intSlider': 'int',
        'float': 'float',
        'floatSlider': 'float',
        'floatArray': 'array',
        'text': 'string',
        'textList': 'array',
        'primPath': 'string',
        'primPaths': 'array',
        'enum': 'select',
        'code': 'textarea'
    }

    # Parameter type overrides: correct cases where Kit reports the wrong
    # displayType.  Format:  "operationName.paramName": "correctType"
    # Kit occasionally reports numeric fields as 'text', which causes the
    # preset to save strings ("1.0") where numbers (1.0) are expected.
    PARAM_TYPE_OVERRIDES = {
        "editStageMetrics.metersPerUnit": "float",
    }

    # Category assignment based on operation name patterns
    def get_category(op_name, description):
        name_lower = op_name.lower()
        desc_lower = description.lower()

        if 'stage' in name_lower or 'metrics' in name_lower:
            return 'Stage Setup'
        elif any(x in name_lower for x in ['mesh', 'geometry', 'vertices', 'decimate', 'triangulate', 'subdivide', 'manifold', 'dice', 'merge', 'split', 'primitive']):
            return 'Geometry'
        elif 'uv' in name_lower or 'atlas' in name_lower or 'projection' in name_lower:
            return 'UVs'
        elif 'material' in name_lower:
            return 'Materials'
        elif any(x in name_lower for x in ['optimize', 'deduplicate']):
            return 'Optimization'
        elif any(x in name_lower for x in ['hierarchy', 'flatten', 'pivot', 'organize']):
            return 'Hierarchy'
        elif any(x in name_lower for x in ['prune', 'remove', 'delete', 'clean']):
            return 'Cleanup'
        elif any(x in name_lower for x in ['find', 'count', 'print', 'stats', 'rtx', 'sparse']):
            return 'Analysis'
        elif 'extent' in name_lower or 'compute' in name_lower:
            return 'Finalization'
        else:
            return 'Utilities'

    # Category colors
    category_colors = {
        'Stage Setup': '#4A90E2',
        'Geometry': '#7B68EE',
        'UVs': '#9B59B6',
        'Materials': '#FF6B6B',
        'Optimization': '#50C878',
        'Hierarchy': '#16A085',
        'Cleanup': '#FFA500',
        'Analysis': '#3498DB',
        'Finalization': '#95A5A6',
        'Utilities': '#95A5A6',
        'Python Library': '#E74C3C'
    }

    js_content = """// ============================================================================
// Scene Optimizer Processor Definitions
// Auto-generated from Kit Scene Optimizer API
// ============================================================================

const PROCESSORS = {
"""

    # Add built-in operations
    for op_name, op_data in sorted(operations.items()):
        category = get_category(op_name, op_data['description'])
        color = category_colors.get(category, '#95A5A6')

        # Clean up the operation name for JavaScript key
        js_key = op_name.replace('-', '_').replace('.', '_')

        # Escape special characters in strings for JavaScript
        escaped_name = op_data['displayName'].replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ').replace('\r', '')
        # Use concise override if available, otherwise fall back to Kit description
        raw_desc = DESCRIPTION_OVERRIDES.get(op_name, op_data['description'])
        escaped_desc = raw_desc.replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ').replace('\r', '').replace('`', '\\`')

        js_content += f"\n  {js_key}: {{\n"
        js_content += f"    name: \"{escaped_name}\",\n"
        js_content += f"    operation: \"{op_name}\",\n"
        js_content += f"    category: \"{category}\",\n"
        js_content += f"    description: \"{escaped_desc}\",\n"
        js_content += f"    color: \"{color}\",\n"
        js_content += f"    parameters: {{\n"

        # Add parameters
        for arg in op_data.get('arguments', []):
            # Skip arguments without displayType (e.g., group separators)
            if 'displayType' not in arg:
                continue

            arg_name = arg['name']
            arg_type = type_mapping.get(arg['displayType'], 'string')
            # Apply type override if Kit reports a wrong displayType
            override_key = f"{op_name}.{arg_name}"
            if override_key in PARAM_TYPE_OVERRIDES:
                arg_type = PARAM_TYPE_OVERRIDES[override_key]
            arg_label = arg.get('displayName', arg_name).replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ').replace('\r', '')
            arg_default = arg.get('defaultValue', '')

            # Convert default value to JS format
            if arg_type == 'boolean':
                arg_default = 'true' if arg_default else 'false'
            elif arg_type == 'float':
                arg_default = float(arg_default) if arg_default != '' else 0.0
            elif arg_type == 'int':
                arg_default = int(float(arg_default)) if arg_default != '' else 0
            elif arg_type == 'array':
                arg_default = '[]'
            elif arg_type in ('string', 'textarea'):
                # Escape special characters in string defaults
                if arg_default:
                    escaped_default = str(arg_default).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\r', '')
                    arg_default = f'"{escaped_default}"'
                else:
                    arg_default = '""'
            elif arg_type == 'select':
                # Handle enum options - 'enums' is an array of [label, value] pairs
                enums = arg.get('enums', [])
                if enums:
                    # Build options array with escaped labels
                    options = []
                    for enum_pair in enums:
                        if len(enum_pair) >= 2:
                            label = str(enum_pair[0]).replace('\\', '\\\\').replace('"', '\\"')
                            value = enum_pair[1]
                            options.append(f"{{ value: {value}, label: \"{label}\" }}")
                    arg_default = enums[0][1] if enums else 0
                else:
                    options = []
                    arg_default = 0

            # Ensure float defaults always have a decimal point in JS
            if arg_type == 'float' and isinstance(arg_default, (int, float)):
                formatted_default = f"{float(arg_default)}"
                if '.' not in formatted_default and 'e' not in formatted_default.lower():
                    formatted_default += '.0'
            else:
                formatted_default = arg_default

            js_content += f"      {arg_name}: {{ "
            js_content += f"type: \"{arg_type}\", "
            js_content += f"default: {formatted_default}, "
            js_content += f"label: \"{arg_label}\""

            if arg_type == 'select' and options:
                js_content += f", options: [{', '.join(options)}]"

            if arg.get('description'):
                desc = arg['description'].replace('\\', '\\\\').replace('"', '\\"').replace('\n', ' ').replace('\r', '').replace('`', '\\`')
                js_content += f", description: \"{desc}\""

            js_content += " },\n"

        js_content += "    }\n"
        js_content += "  },\n"

    # Add Python library processors
    js_content += "\n  // ==========================================================================\n"
    js_content += "  // PYTHON LIBRARY PROCESSORS (AIF Pipeline Samples)\n"
    js_content += "  // ==========================================================================\n\n"

    for proc_key, proc_data in python_lib_processors.items():
        js_content += f"  {proc_key}: {json.dumps(proc_data, indent=4).replace('null', 'false').replace('true', 'true')},\n\n"

    js_content += "};\n\n"

    # Add categories
    js_content += """// Category definitions
const CATEGORIES = [
  { id: "Stage Setup", color: "#4A90E2", icon: "⚙️" },
  { id: "Geometry", color: "#7B68EE", icon: "🔷" },
  { id: "UVs", color: "#9B59B6", icon: "🗺️" },
  { id: "Materials", color: "#FF6B6B", icon: "🎨" },
  { id: "Optimization", color: "#50C878", icon: "⚡" },
  { id: "Hierarchy", color: "#16A085", icon: "🌳" },
  { id: "Cleanup", color: "#FFA500", icon: "🧹" },
  { id: "Analysis", color: "#3498DB", icon: "🔍" },
  { id: "Finalization", color: "#95A5A6", icon: "✅" },
  { id: "Utilities", color: "#95A5A6", icon: "🔧" },
  { id: "Python Library", color: "#E74C3C", icon: "🐍" }
];

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { PROCESSORS, CATEGORIES };
}
"""

    # Write to file with UTF-8 encoding to handle Unicode characters
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(js_content)

    print(f"[OK] Generated {output_file}")
    print(f"  Total processors: {len(operations) + len(python_lib_processors)}")


def main():
    parser = argparse.ArgumentParser(
        description="Update AIF Asset Processor library from Kit"
    )
    parser.add_argument(
        '--config',
        help='Path to aif-pipeline config.yaml (default: ~/.aif-pipeline/config.yaml)'
    )
    parser.add_argument(
        '--kit-path',
        help='Direct path to Kit executable (overrides config)'
    )
    parser.add_argument(
        '--output',
        default='so_operations.json',
        help='Output JSON file (default: so_operations.json)'
    )
    parser.add_argument(
        '--no-generate',
        action='store_true',
        help='Extract only, do not generate processors.js'
    )

    args = parser.parse_args()

    try:
        print("=" * 70)
        print("AIF Asset Processor - Library Updater")
        print("=" * 70)

        # Find Kit executable
        kit_exe = find_kit_executable(args.config, args.kit_path)
        print(f"[OK] Found Kit: {kit_exe}")

        # Load old operations for comparison (if they exist)
        output_file = Path(args.output).resolve()
        old_operations = {}
        if output_file.exists():
            try:
                old_operations = load_operations(output_file)
                print(f"\nFound existing library with {len(old_operations)} operations")
            except:
                pass

        # Extract operations
        print(f"\nExtracting operations to: {output_file}")
        extract_operations(kit_exe, output_file)
        print(f"[OK] Extraction complete")

        # Load extracted operations
        operations = load_operations(output_file)
        print(f"\n[OK] Extracted {len(operations)} operations")

        # Compare with old operations
        if old_operations:
            print("\n" + "=" * 70)
            print("CHANGES DETECTED")
            print("=" * 70)

            old_ops = set(old_operations.keys())
            new_ops = set(operations.keys())

            added = new_ops - old_ops
            removed = old_ops - new_ops
            common = old_ops & new_ops

            # Check for truly modified operations (parameter changes only)
            modified = []
            unchanged = []
            for op in common:
                changes = []

                # Compare parameters
                old_args = {arg['name']: arg for arg in old_operations[op].get('arguments', []) if 'displayType' in arg}
                new_args = {arg['name']: arg for arg in operations[op].get('arguments', []) if 'displayType' in arg}

                old_param_names = set(old_args.keys())
                new_param_names = set(new_args.keys())

                added_params = new_param_names - old_param_names
                removed_params = old_param_names - new_param_names
                common_params = old_param_names & new_param_names

                if added_params:
                    changes.append(f"+{len(added_params)} param{'s' if len(added_params) > 1 else ''}: {', '.join(sorted(added_params))}")
                if removed_params:
                    changes.append(f"-{len(removed_params)} param{'s' if len(removed_params) > 1 else ''}: {', '.join(sorted(removed_params))}")

                # Check for type changes in common parameters
                type_changes = []
                for param in common_params:
                    old_type = old_args[param].get('displayType')
                    new_type = new_args[param].get('displayType')
                    if old_type != new_type:
                        type_changes.append(f"{param}: {old_type}->{new_type}")

                if type_changes:
                    changes.append(f"type changes: {', '.join(type_changes)}")

                if changes:
                    modified.append((op, '; '.join(changes)))
                else:
                    unchanged.append(op)

            # Truly removed are those NOT in new at all (not in common or added)
            truly_removed = removed

            if added:
                print(f"\n[+] Added operations ({len(added)}):")
                for op in sorted(added):
                    print(f"    + {op}")

            if truly_removed:
                print(f"\n[-] Removed operations ({len(truly_removed)}):")
                for op in sorted(truly_removed):
                    print(f"    - {op}")

            if modified:
                print(f"\n[~] Modified operations ({len(modified)}):")
                for op, changes_desc in sorted(modified):
                    print(f"    ~ {op}: {changes_desc}")

            if unchanged:
                print(f"\n[=] Unchanged operations ({len(unchanged)})")

            if not added and not removed and not modified:
                print("\nNo changes detected - operations are identical")

            print("=" * 70)

        # Print summary
        print("\nOperations extracted:")
        for op_name in sorted(operations.keys()):
            print(f"  - {op_name}")

        if not args.no_generate:
            # Load existing Python library processors
            python_lib_processors = {
                "python_remove_coinciding": {
                    "name": "Remove Coinciding Meshes (Python)",
                    "operation": "pythonScript",
                    "category": "Python Library",
                    "description": "Remove overlapping meshes using Scene Optimizer analysis",
                    "color": "#E74C3C",
                    "pythonFile": "remove_coinciding_meshes.py",
                    "parameters": {
                        "tolerance": {"type": "number", "default": 0.001, "label": "Tolerance"}
                    }
                },
                "python_validate_materials": {
                    "name": "Validate Material Bindings (Python)",
                    "operation": "pythonScript",
                    "category": "Python Library",
                    "description": "Fix MaterialBindingAPI schemas and remove dangling bindings",
                    "color": "#E74C3C",
                    "pythonFile": "validate_fix_material_binding_api.py",
                    "parameters": {}
                },
                "python_deduplicate_hierarchies": {
                    "name": "Deduplicate Hierarchies (Python)",
                    "operation": "pythonScript",
                    "category": "Python Library",
                    "description": "Deduplicate entire prim subtrees by display name",
                    "color": "#E74C3C",
                    "pythonFile": "deduplicate_hierarchies_by_display_name.py",
                    "parameters": {
                        "use_payloads": {"type": "boolean", "default": False, "label": "Use Payloads"},
                        "verbose": {"type": "boolean", "default": True, "label": "Verbose"},
                        "debug_output": {"type": "string", "default": "", "label": "Debug Output"}
                    }
                },
                "python_split_by_geom_subsets": {
                    "name": "Split by Geom Subsets (Python)",
                    "operation": "pythonScript",
                    "category": "Python Library",
                    "description": "Split non-composed meshes by Geom Subsets",
                    "color": "#E74C3C",
                    "pythonFile": "split_non_composed_by_geom_subsets.py",
                    "parameters": {}
                },
                "python_material_replacement": {
                    "name": "Material Replacement (Python)",
                    "operation": "pythonScript",
                    "category": "Python Library",
                    "description": "Replace CAD materials with standardized UsdPreviewSurface materials",
                    "color": "#E74C3C",
                    "pythonFile": "material_replacement.py",
                    "parameters": {
                        "target_materials": {"type": "array", "default": ["slate_gray", "plastic"], "label": "Target Materials"}
                    }
                },
                "python_transform_stage": {
                    "name": "Transform Stage (Python)",
                    "operation": "pythonScript",
                    "category": "Python Library",
                    "description": "Apply transforms to asset root",
                    "color": "#E74C3C",
                    "pythonFile": "transform_stage.py",
                    "parameters": {
                        "translate_x": {"type": "number", "default": 0, "label": "Translate X"},
                        "translate_y": {"type": "number", "default": 0, "label": "Translate Y"},
                        "translate_z": {"type": "number", "default": 0, "label": "Translate Z"},
                        "rotate_x": {"type": "number", "default": 0, "label": "Rotate X"},
                        "rotate_y": {"type": "number", "default": 0, "label": "Rotate Y"},
                        "rotate_z": {"type": "number", "default": 0, "label": "Rotate Z"}
                    }
                },
                "python_set_forward": {
                    "name": "Set Forward Axis (Python)",
                    "operation": "pythonScript",
                    "category": "Python Library",
                    "description": "Convert Y-forward to X-forward",
                    "color": "#E74C3C",
                    "pythonFile": "set_forward.py",
                    "parameters": {}
                },
                "python_add_layers": {
                    "name": "Add Layers (Python)",
                    "operation": "pythonScript",
                    "category": "Python Library",
                    "description": "Compose USD layers from 'layers/' subfolder",
                    "color": "#E74C3C",
                    "pythonFile": "add_layers.py",
                    "parameters": {}
                },
                "python_custom": {
                    "name": "Custom Python Script",
                    "operation": "pythonScript",
                    "category": "Python Library",
                    "description": "Write custom Python code to execute",
                    "color": "#E74C3C",
                    "pythonCode": "",
                    "parameters": {
                        "code": {"type": "textarea", "default": "", "label": "Python Code"}
                    }
                }
            }

            # Generate processors.js
            processors_js = Path(__file__).parent / "processors.js"
            generate_processors_js(operations, python_lib_processors, processors_js)

        print("\n" + "=" * 70)
        print("[OK] Library update complete!")
        print("=" * 70)
        print(f"\nJSON output: {output_file}")
        if not args.no_generate:
            print(f"JavaScript output: {processors_js}")
        print("\nRefresh your browser to see the updated library.")

    except Exception as e:
        print(f"\n[ERROR] Error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == '__main__':
    sys.exit(main())
