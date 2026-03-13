# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Update Metadata in USDA
========================

Updates an existing USDA properties layer by comparing it against the current
template for a given equipment type.

Behaviour:
  - Adds any properties present in the template but missing from the USDA
  - Never removes existing properties (even if they are no longer in the template)
  - Updates ``aif:core:assetVersion`` if the template defines a non-empty value
    that differs from what is already in the USDA

Usage:
    python update_metadata.py <usda_file> --type <equipment_type>
    python update_metadata.py <usda_file> --type cdu --dry-run
    python update_metadata.py props.usda --type gb300_rack
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pxr import Gf, Sdf, Usd, Vt

# ---------------------------------------------------------------------------
# Template helpers (reuse the same template loading as create)
# ---------------------------------------------------------------------------

# Add templates directory to path so we can import the template modules
_templates_dir = Path(__file__).parent / "templates"
sys.path.insert(0, str(_templates_dir))

from common_properties import get_common_properties  # noqa: E402

# Equipment-specific imports
from cdu_template import get_cdu_properties  # noqa: E402
from crah_template import get_crah_properties  # noqa: E402
from ups_template import get_ups_properties  # noqa: E402
from gb300_rack_template import get_gb300_rack_properties  # noqa: E402

# Type/value conversion helpers from the apply script
_metadata_dir = Path(__file__).parent
sys.path.insert(0, str(_metadata_dir))
from apply_metadata import (  # noqa: E402
    convert_value_for_usd,
    get_usd_type_from_string,
)

# Mapping of equipment type -> specific properties function
_EQUIPMENT_FUNCTIONS = {
    "cdu": get_cdu_properties,
    "crah": get_crah_properties,
    "ups": get_ups_properties,
    "gb300_rack": get_gb300_rack_properties,
}

# Mapping from aif:core:assetClass values (upper-cased) to template type names.
# Used for auto-detection when --type is not supplied.
_ASSET_CLASS_TO_TYPE = {
    "CDU": "cdu",
    "CRAH": "crah",
    "UPS": "ups",
    "GB300_RACK": "gb300_rack",
    "GB300 RACK": "gb300_rack",
    "GB300": "gb300_rack",
    "RACK": "gb300_rack",
    "COMPUTE RACK": "gb300_rack",
}

# The property that is eligible for value update (not just addition)
_ASSET_VERSION_KEY = "aif:core:assetVersion"
_ASSET_CLASS_KEY = "aif:core:assetClass"


def get_template_properties(equipment_type: str) -> Dict[str, Dict[str, Any]]:
    """
    Build the full set of template properties for *equipment_type*.

    Returns a merged dict of common + (optional common overrides) + specific.
    """
    if equipment_type not in _EQUIPMENT_FUNCTIONS:
        raise ValueError(
            f"Unknown equipment type '{equipment_type}'. "
            f"Valid types: {', '.join(sorted(_EQUIPMENT_FUNCTIONS))}"
        )

    properties = get_common_properties()

    # Apply equipment-specific common-property overrides if the template
    # exposes a ``get_<type>_common_overrides`` function.
    override_fn_name = f"get_{equipment_type}_common_overrides"
    try:
        module = __import__(f"{equipment_type}_template")
        override_fn = getattr(module, override_fn_name, None)
        if override_fn is not None:
            properties.update(override_fn())
    except (ImportError, AttributeError):
        pass

    # Equipment-specific properties (aif:spec:*)
    properties.update(_EQUIPMENT_FUNCTIONS[equipment_type]())

    return properties


# ------------------------------------------------------------------
# Core update logic
# ------------------------------------------------------------------

def _create_attribute_on_prim(
    prim: Usd.Prim,
    prop_name: str,
    prop_config: Dict[str, Any],
) -> None:
    """Create a single custom attribute on *prim* using template config."""
    prop_type = prop_config.get("type", "string")
    prop_value = prop_config.get("value")
    prop_description = prop_config.get("description", "")

    usd_type = get_usd_type_from_string(prop_type, prop_value)
    converted_value = convert_value_for_usd(prop_value, usd_type)

    attr = prim.CreateAttribute(prop_name, usd_type)
    attr.Set(converted_value)

    managed_doc = (
        f"{prop_description} [AIF-MANAGED]" if prop_description else "[AIF-MANAGED]"
    )
    attr.SetDocumentation(managed_doc)

    attr.SetCustomData({"omni": {"kit": {"locked": True}}})


def detect_equipment_type(prim: Usd.Prim) -> Optional[str]:
    """
    Try to determine the equipment type from ``aif:core:assetClass`` on *prim*.

    Returns the template type string (e.g. ``"cdu"``) or ``None`` if the
    attribute is missing or its value is not recognised.
    """
    attr = prim.GetAttribute(_ASSET_CLASS_KEY)
    if not attr or not attr.IsValid():
        return None

    raw_value = attr.Get()
    if not raw_value:
        return None

    return _ASSET_CLASS_TO_TYPE.get(str(raw_value).strip().upper())


def update_usda(
    usda_path: str,
    equipment_type: Optional[str] = None,
    dry_run: bool = False,
) -> int:
    """
    Update an existing USDA properties layer in-place.

    If *equipment_type* is ``None``, the type is auto-detected from the
    ``aif:core:assetClass`` attribute on the default prim.

    Returns:
        0 on success, 1 on error.
    """
    # ------------------------------------------------------------------
    # 1. Validate the file exists
    # ------------------------------------------------------------------
    if not os.path.isfile(usda_path):
        print(f"Error: File not found: {usda_path}")
        return 1

    # ------------------------------------------------------------------
    # 2. Open the existing USDA stage
    # ------------------------------------------------------------------
    stage = Usd.Stage.Open(usda_path)
    if stage is None:
        print(f"Error: Could not open USD stage: {usda_path}")
        return 1

    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        print(f"Error: Stage has no valid default prim: {usda_path}")
        return 1

    # ------------------------------------------------------------------
    # 3. Resolve equipment type (auto-detect if not supplied)
    # ------------------------------------------------------------------
    if equipment_type is None:
        equipment_type = detect_equipment_type(default_prim)
        if equipment_type is None:
            asset_class_attr = default_prim.GetAttribute(_ASSET_CLASS_KEY)
            raw = asset_class_attr.Get() if asset_class_attr else None
            print(
                f"Error: Could not auto-detect equipment type from "
                f"{_ASSET_CLASS_KEY} (value: {raw!r}).\n"
                f"Please specify --type explicitly."
            )
            return 1
        print(f"Auto-detected equipment type: {equipment_type} "
              f"(from {_ASSET_CLASS_KEY})")

    # ------------------------------------------------------------------
    # 4. Build template properties for this equipment type
    # ------------------------------------------------------------------
    try:
        template_props = get_template_properties(equipment_type)
    except ValueError as exc:
        print(f"Error: {exc}")
        return 1

    prim_path = default_prim.GetPath()
    print(f"Stage:          {usda_path}")
    print(f"Default prim:   {prim_path}")
    print(f"Equipment type: {equipment_type}")
    print()

    # ------------------------------------------------------------------
    # 4. Collect existing attribute names on the prim
    # ------------------------------------------------------------------
    existing_attrs = {attr.GetName() for attr in default_prim.GetAttributes()}

    # ------------------------------------------------------------------
    # 5. Determine what needs to change
    # ------------------------------------------------------------------
    added: List[str] = []
    version_update: Optional[Tuple[str, str]] = None  # (old, new)

    for prop_name, prop_config in template_props.items():
        if prop_name in existing_attrs:
            # Property exists – only check assetVersion for value update
            if prop_name == _ASSET_VERSION_KEY:
                template_version = prop_config.get("value", "")
                if template_version:  # only update if template has a value
                    attr = default_prim.GetAttribute(prop_name)
                    current_value = attr.Get() if attr else ""
                    if current_value != template_version:
                        version_update = (str(current_value), template_version)
        else:
            added.append(prop_name)

    # ------------------------------------------------------------------
    # 6. Report
    # ------------------------------------------------------------------
    if not added and version_update is None:
        print("No changes needed – USDA is up to date with the template.")
        return 0

    if version_update:
        old_ver, new_ver = version_update
        print(f"  Update {_ASSET_VERSION_KEY}: \"{old_ver}\" -> \"{new_ver}\"")

    if added:
        print(f"  Add {len(added)} missing properties:")
        for prop_name in sorted(added):
            cfg = template_props[prop_name]
            print(f"    + {prop_name} ({cfg.get('type', '?')}, default: {cfg.get('value', '')})")

    if dry_run:
        print()
        print("[dry-run] No changes written.")
        return 0

    # ------------------------------------------------------------------
    # 7. Apply changes
    # ------------------------------------------------------------------
    print()

    # Update asset version
    if version_update:
        _, new_ver = version_update
        attr = default_prim.GetAttribute(_ASSET_VERSION_KEY)
        if attr:
            attr.Set(new_ver)
            print(f"  Updated {_ASSET_VERSION_KEY}")

    # Add missing properties
    for prop_name in sorted(added):
        _create_attribute_on_prim(default_prim, prop_name, template_props[prop_name])
        print(f"  Added {prop_name}")

    # ------------------------------------------------------------------
    # 8. Save
    # ------------------------------------------------------------------
    stage.GetRootLayer().Save()
    print()
    print(f"Saved: {usda_path}")

    return 0


# ------------------------------------------------------------------
# CLI entry point
# ------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Update an existing USDA properties layer from the current template",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Behaviour:
  - Adds any properties defined in the template but missing from the USDA
  - Never removes existing properties
  - Updates aif:core:assetVersion when the template carries a newer value

Equipment type auto-detection:
  If --type is omitted the script reads aif:core:assetClass from the USDA
  and maps it to the corresponding template (CDU -> cdu, CRAH -> crah, etc.).

Examples:
  python update_metadata.py props.usda                          (auto-detect type)
  python update_metadata.py props.usda --type cdu
  python update_metadata.py props.usda --type gb300_rack --dry-run
        """,
    )
    parser.add_argument(
        "usda_file",
        help="Path to the existing .usda properties file",
    )
    parser.add_argument(
        "--type",
        "-t",
        dest="equipment_type",
        choices=sorted(_EQUIPMENT_FUNCTIONS),
        default=None,
        help="Equipment type to compare against (auto-detected from aif:core:assetClass if omitted)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Show what would change without writing to disk",
    )

    args = parser.parse_args()

    print("=" * 70)
    print("Updating AI Factory Metadata Properties")
    print("=" * 70)

    return update_usda(
        usda_path=args.usda_file,
        equipment_type=args.equipment_type,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    sys.exit(main())
