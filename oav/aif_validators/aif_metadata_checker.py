# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
AIF Metadata Checker - Validates SimReady AIF metadata requirements.

This rule checks USD assets for:
1. Presence of properties.usda sublayer
2. Required common AIF metadata attributes (aif:core:*)
3. Required equipment-specific metadata (aif:spec:*) based on asset class

Note: All equipment-specific attributes use the aif:spec: namespace,
not separate namespaces like aif:cdu: or aif:crah:.
"""

from omni.asset_validator import BaseRuleChecker, register_rule
from pxr import Usd, Sdf
from typing import Optional, Dict
import sys
from pathlib import Path

# Try to import templates for validation
try:
    # Add templates directory to path
    templates_dir = Path(__file__).parent.parent.parent / "metadata" / "templates"
    if templates_dir.exists():
        sys.path.insert(0, str(templates_dir))
        from common_properties import get_common_properties
        from cdu_template import get_cdu_properties
        from crah_template import get_crah_properties
        from ups_template import get_ups_properties
        from gb300_rack_template import get_gb300_rack_properties
        TEMPLATES_AVAILABLE = True
    else:
        TEMPLATES_AVAILABLE = False
except Exception:
    TEMPLATES_AVAILABLE = False


@register_rule("AIF")
class AIFMetadataChecker(BaseRuleChecker):
    """
    Validates that USD assets meet SimReady AIF metadata requirements.
    
    Checks for:
    - Presence of a properties.usda sublayer
    - Required common AIF metadata attributes (aif:core:*)
    - Required equipment-specific attributes (aif:spec:*) based on templates
    
    Note: The actual AIF metadata structure uses:
    - aif:core:* for common properties across all asset types
    - aif:spec:* for equipment-specific properties
    """
    
    # Define required common attributes (minimum set)
    COMMON_ATTRIBUTES = [
        "aif:core:assetClass",
        "aif:core:assetDescription",
        "aif:core:assetVersion",
        "aif:core:depth",
        "aif:core:height",
        "aif:core:width",
        "aif:core:weight"
    ]

    # Attributes that are auto-populated by tooling and should NOT be
    # required during validation (they may not exist until the asset has
    # been processed by Scene Optimizer / Asset Validator).
    TOOL_MANAGED_ATTRIBUTES = {
        "aif:core:sceneOptimizerVersion",
        "aif:core:assetValidatorVersion",
    }

    def CheckStage(self, stage: Usd.Stage) -> None:
        """
        Validate the USD stage against AIF requirements.
        
        Args:
            stage: USD stage to validate
        """
        # Step 1: Check for properties.usda sublayer
        properties_layer = self._find_properties_sublayer(stage)
        
        if not properties_layer:
            self._AddFailedCheck(
                message="Asset does not meet SimReady AIF metadata requirements. Missing required sublayer: *properties*.usda. The stage must include a sublayer with 'properties' in its name containing AIF metadata attributes (e.g., properties.usda, AssetName_Properties.usda).",
                at=stage
            )
            return  # Cannot proceed without properties layer
        
        # Step 2: Validate metadata from properties.usda
        self._validate_metadata(properties_layer, stage)
    
    def _find_properties_sublayer(self, stage: Usd.Stage) -> Optional[Sdf.Layer]:
        """
        Find the properties sublayer in the stage.
        
        Searches for any .usda file containing "properties" (case-insensitive).
        
        Args:
            stage: USD stage to search
            
        Returns:
            Properties layer if found, None otherwise
        """
        root_layer = stage.GetRootLayer()
        sublayer_paths = root_layer.subLayerPaths
        
        # Look for any sublayer with "properties" in the name (case-insensitive)
        for sublayer_path in sublayer_paths:
            # Get just the filename for matching
            filename = sublayer_path.replace("\\", "/").split("/")[-1].lower()
            
            # Check if filename contains "properties" and ends with .usda
            if "properties" in filename and filename.endswith(".usda"):
                # Try to find layer in stage's layer stack (already loaded)
                for layer in stage.GetLayerStack():
                    layer_filename = layer.identifier.replace("\\", "/").split("/")[-1].lower()
                    if "properties" in layer_filename:
                        return layer
                
                # Try to resolve and open the layer
                resolved_path = Sdf.ComputeAssetPathRelativeToLayer(root_layer, sublayer_path)
                properties_layer = Sdf.Layer.FindOrOpen(resolved_path)
                if properties_layer:
                    return properties_layer
                
                # Try FindRelativeToLayer
                properties_layer = Sdf.Layer.FindRelativeToLayer(root_layer, sublayer_path)
                if properties_layer:
                    return properties_layer
        
        return None
    
    def _validate_metadata(self, properties_layer: Sdf.Layer, stage: Usd.Stage) -> None:
        """
        Validate metadata attributes in the properties.usda layer.
        
        Args:
            properties_layer: The properties.usda layer to validate
            stage: The USD stage (for error reporting)
        """
        # Get the default prim from the layer
        default_prim_name = properties_layer.defaultPrim
        if not default_prim_name:
            self._AddFailedCheck(
                message="properties.usda has no defaultPrim specified",
                at=stage
            )
            return
        
        prim_path = f"/{default_prim_name}"
        root_prim_spec = properties_layer.GetPrimAtPath(prim_path)
        
        if not root_prim_spec:
            self._AddFailedCheck(
                message=f"Could not find prim '{default_prim_name}' in properties.usda",
                at=stage
            )
            return
        
        # Read all attributes that start with "aif:"
        aif_metadata: Dict[str, any] = {}
        attribute_specs = root_prim_spec.attributes
        
        for attr_name, attr_spec in attribute_specs.items():
            if attr_name.startswith("aif:"):
                aif_metadata[attr_name] = attr_spec.default
        
        if not aif_metadata:
            self._AddFailedCheck(
                message="No AIF metadata attributes found in properties.usda. Add AIF metadata attributes (starting with 'aif:') to the default prim in properties.usda.",
                at=stage
            )
            return
        
        # Validate common metadata
        self._validate_common_attributes(aif_metadata, stage)
        
        # Check for presence and completeness of equipment-specific metadata (aif:spec:*)
        asset_class = aif_metadata.get("aif:core:assetClass", "")
        self._validate_spec_attributes(aif_metadata, asset_class, stage)
    
    def _validate_common_attributes(self, aif_metadata: Dict[str, any], stage: Usd.Stage) -> None:
        """
        Validate common AIF metadata attributes.
        
        Args:
            aif_metadata: Dictionary of AIF attributes
            stage: The USD stage (for error reporting)
        """
        missing_attrs = []
        
        for attr in self.COMMON_ATTRIBUTES:
            if attr not in aif_metadata:
                missing_attrs.append(attr)
        
        if missing_attrs:
            self._AddWarning(
                message=f"Missing required common AIF metadata attributes: {', '.join(missing_attrs)}. Add these attributes to the default prim in properties.usda.",
                at=stage
            )
    
    def _validate_spec_attributes(
        self, 
        aif_metadata: Dict[str, any], 
        asset_class: str,
        stage: Usd.Stage
    ) -> None:
        """
        Validate presence and completeness of equipment-specific metadata attributes.
        
        All equipment-specific attributes use the aif:spec: namespace.
        If templates are available, validates against the template for the asset class.
        
        Args:
            aif_metadata: Dictionary of AIF attributes
            asset_class: Asset class (CDU, CRAH, UPS, etc.)
            stage: The USD stage (for error reporting)
        """
        # Check if there are any aif:spec: attributes
        spec_attrs = [attr for attr in aif_metadata.keys() if attr.startswith("aif:spec:")]
        
        if not spec_attrs:
            self._AddWarning(
                message=f"No equipment-specific metadata found for asset class '{asset_class}'. Equipment-specific properties should use the aif:spec: namespace (e.g., aif:spec:nominalCoolingCapacity, aif:spec:powerRating, etc.).",
                at=stage
            )
            return
        
        # If templates are available, validate against them
        if TEMPLATES_AVAILABLE and asset_class:
            self._validate_against_template(aif_metadata, asset_class, stage)
    
    def _validate_against_template(
        self,
        aif_metadata: Dict[str, any],
        asset_class: str,
        stage: Usd.Stage
    ) -> None:
        """
        Validate that all required template properties are present.
        
        Args:
            aif_metadata: Dictionary of AIF attributes
            asset_class: Asset class (CDU, CRAH, UPS)
            stage: The USD stage (for error reporting)
        """
        # Get template properties for this asset class
        template_props = {}
        try:
            asset_class_lower = asset_class.lower()
            if asset_class_lower == "cdu":
                template_props = get_cdu_properties()
            elif asset_class_lower == "crah":
                template_props = get_crah_properties()
            elif asset_class_lower == "ups":
                template_props = get_ups_properties()
            elif asset_class_lower in ("compute rack", "gb300_rack", "gb300 rack", "gb300"):
                template_props = get_gb300_rack_properties()
            else:
                # Unknown asset class - skip template validation
                return
        except Exception as e:
            # Template loading failed - skip validation
            return
        
        # Get expected common properties from template
        try:
            common_props = get_common_properties()
        except Exception:
            common_props = {}
        
        # Combine all expected properties, excluding tool-managed ones
        all_expected = (set(common_props.keys()) | set(template_props.keys())) - self.TOOL_MANAGED_ATTRIBUTES
        
        # Find missing properties
        missing_props = []
        for expected_prop in all_expected:
            if expected_prop not in aif_metadata:
                missing_props.append(expected_prop)
        
        if missing_props:
            # Separate by namespace for clearer reporting
            missing_core = [p for p in missing_props if p.startswith("aif:core:")]
            missing_spec = [p for p in missing_props if p.startswith("aif:spec:")]
            
            messages = []
            if missing_core:
                messages.append(f"Missing {len(missing_core)} core attributes: {', '.join(missing_core[:5])}")
                if len(missing_core) > 5:
                    messages.append(f"... and {len(missing_core) - 5} more")
            
            if missing_spec:
                messages.append(f"Missing {len(missing_spec)} equipment-specific attributes: {', '.join(missing_spec[:5])}")
                if len(missing_spec) > 5:
                    messages.append(f"... and {len(missing_spec) - 5} more")
            
            self._AddWarning(
                message=f"Asset is missing {len(missing_props)} properties from the {asset_class} template. {' '.join(messages)}",
                at=stage
            )
