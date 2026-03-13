# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
USD Material Binding Cleanup and Validation
===========================================

Comprehensive material binding cleanup and validation:
1. Removes dangling material bindings (references to non-existent materials)
2. Validates and fixes MaterialBindingAPI schema applications

Addresses common pipeline issues:
- Dangling bindings from deleted materials (UsdDanglingMaterialBinding errors)
- Missing MaterialBindingAPI schemas on prims with material relationships

USD Concepts: Material relationships, MaterialBindingAPI, target validation, schema application
Workflow: Remove Dangling Bindings -> Validate APIs -> Apply Missing Schemas -> Report Results

Based on USD/USDRT API:
- UsdRelationship.RemoveTarget() for target removal
- UsdRelationship.HasAuthoredTargets() for validation
- UsdShade.MaterialBindingAPI.Apply() for schema application
"""

# Material binding cleanup and validation: Remove dangling bindings + validate API schemas

import omni.usd
from pxr import UsdGeom, Usd, UsdShade, Sdf
import omni.kit.commands
import os

def remove_dangling_material_bindings(stage, default_prim):
    """
    Remove material binding relationships that point to non-existent materials.
    
    USD Concepts: Material binding relationships, target path validation
    Common Issue: Material bindings reference deleted or missing material prims
    
    Args:
        stage: USD stage to clean
        default_prim: Root prim to scan from
    
    Returns:
        dict: Cleanup results with counts and details
    """
    print(f"\n=== Step 1: Removing Dangling Material Bindings ===")
    
    results = {
        "total_prims_checked": 0,
        "prims_with_bindings": 0,
        "dangling_bindings_found": 0,
        "bindings_removed": 0,
        "errors": [],
        "cleaned_prims": []
    }
    
    # UsdShade: Material binding relationship patterns to check
    binding_relationships = [
        "material:binding",            # Direct material binding
        "material:binding:collection", # Collection-based binding
        "material:binding:preview",    # Preview material binding
        "material:binding:full"        # Full material binding
    ]
    
    # USD: Traverse hierarchy starting from default prim
    for prim in Usd.PrimRange(default_prim):
        results["total_prims_checked"] += 1
        
        if not prim.IsValid():
            continue
        
        prim_path = str(prim.GetPath())
        has_bindings = False
        dangling_rels = []
        
        # Check each type of material binding relationship
        for rel_name in binding_relationships:
            rel = prim.GetRelationship(rel_name)
            
            if not rel or not rel.IsValid():
                continue
            
            if not rel.HasAuthoredTargets():
                continue
            
            has_bindings = True
            targets = rel.GetTargets()
            
            if not targets:
                print(f"  Warning: Relationship '{rel_name}' has authored targets but GetTargets() returned empty")
                print(f"    On prim: {prim_path}")
                dangling_rels.append((rel_name, None, rel))
                continue
            
            # Validate each target path
            for target_path in targets:
                target_prim = stage.GetPrimAtPath(target_path)
                
                if not target_prim or not target_prim.IsValid():
                    print(f"  Found dangling binding '{rel_name}' -> {target_path}")
                    print(f"    On prim: {prim_path}")
                    dangling_rels.append((rel_name, target_path, rel))
                    results["dangling_bindings_found"] += 1
        
        if has_bindings:
            results["prims_with_bindings"] += 1
        
        # Remove all dangling bindings found on this prim
        if dangling_rels:
            for rel_name, target_path, rel in dangling_rels:
                try:
                    if target_path is None:
                        rel.ClearTargets(removeSpec=False)
                        print(f"    [REMOVED] Cleared empty relationship '{rel_name}' from: {prim_path}")
                        results["bindings_removed"] += 1
                    else:
                        success = rel.RemoveTarget(target_path)
                        
                        if success:
                            print(f"    [REMOVED] Dangling target '{target_path}' from '{rel_name}' on: {prim_path}")
                            results["bindings_removed"] += 1
                            
                            remaining_targets = rel.GetTargets()
                            if not remaining_targets:
                                prim.RemoveProperty(rel_name)
                                print(f"    [REMOVED] Empty relationship '{rel_name}' (no targets remaining)")
                        else:
                            error_msg = f"Failed to remove target '{target_path}' from '{rel_name}' on {prim_path}"
                            results["errors"].append(error_msg)
                            print(f"    [ERROR] {error_msg}")
                    
                    results["cleaned_prims"].append({
                        "prim_path": prim_path,
                        "relationship": rel_name,
                        "dangling_target": str(target_path) if target_path else "empty"
                    })
                    
                except Exception as e:
                    error_msg = f"Error removing binding '{rel_name}' from {prim_path}: {str(e)}"
                    results["errors"].append(error_msg)
                    print(f"    [ERROR] {error_msg}")
    
    # Summary
    print(f"\n--- Dangling Binding Cleanup Summary ---")
    print(f"Prims checked: {results['total_prims_checked']}")
    print(f"Prims with bindings: {results['prims_with_bindings']}")
    print(f"Dangling bindings found: {results['dangling_bindings_found']}")
    print(f"Bindings removed: {results['bindings_removed']}")
    
    if results["bindings_removed"] > 0:
        print(f"[OK] Removed {results['bindings_removed']} dangling binding(s) from {len(results['cleaned_prims'])} prim(s)")
    elif results["dangling_bindings_found"] == 0:
        print("[OK] No dangling material bindings found")
    
    return results

def validate_and_fix_material_binding_apis(stage=None):
    """
    Complete material binding cleanup and validation workflow.
    
    Step 1: Remove dangling material bindings (broken references)
    Step 2: Validate and fix MaterialBindingAPI schemas on remaining bindings
    
    USD Concepts: MaterialBindingAPI schema, relationship discovery, API application
    Common Issues: 
    - Material relationships exist but MaterialBindingAPI schema is missing
    - Material bindings pointing to deleted/missing materials
    
    Returns:
        dict: Combined validation results with counts and error details
    """
    # USD: Get stage context for validation
    if stage is None:
        usd_context = omni.usd.get_context()
        stage = usd_context.get_stage()
    
    if not stage:
        print("[ERROR] No stage available")
        return {"error": "No stage available"}
    
    # USD: Get default prim as validation root
    default_prim = stage.GetDefaultPrim()
    if not default_prim or not default_prim.IsValid():
        print("[ERROR] No valid default prim found")
        return {"error": "No valid default prim"}
    
    print(f"\n{'='*80}")
    print(f"MATERIAL BINDING CLEANUP AND VALIDATION")
    print(f"{'='*80}")
    print(f"Root: {default_prim.GetPath()}")
    
    # Step 1: Remove dangling material bindings
    dangling_results = remove_dangling_material_bindings(stage, default_prim)
    
    # Step 2: Validate MaterialBindingAPI schemas on remaining valid bindings
    print(f"\n=== Step 2: Validating Material Binding API Schemas ===")
    
    api_results = {
        "total_prims_checked": 0,
        "prims_with_bindings": 0,
        "missing_api_count": 0,
        "fixed_count": 0,
        "errors": [],
        "fixed_prims": []
    }
    
    # UsdShade: Material binding relationship patterns to validate
    binding_relationships = [
        "material:binding",
        "material:binding:collection",
        "material:binding:preview",
        "material:binding:full"
    ]
    
    # USD: Traverse hierarchy starting from default prim
    for prim in Usd.PrimRange(default_prim):
        api_results["total_prims_checked"] += 1
        
        if not prim.IsValid():
            continue
            
        # USD: Check for material binding relationships (not attributes)
        has_material_binding = False
        binding_rels_found = []
        
        for rel_name in binding_relationships:
            if prim.HasRelationship(rel_name):
                rel = prim.GetRelationship(rel_name)
                # Only count relationships that have valid targets
                if rel and rel.IsValid() and rel.HasAuthoredTargets():
                    targets = rel.GetTargets()
                    if targets:  # Has at least one target
                        has_material_binding = True
                        binding_rels_found.append(rel_name)
        
        if has_material_binding:
            api_results["prims_with_bindings"] += 1
            prim_path = str(prim.GetPath())
            prim_type = prim.GetTypeName()
            
            # UsdShade: Check if MaterialBindingAPI schema is properly applied
            has_api = prim.HasAPI(UsdShade.MaterialBindingAPI)
            
            if not has_api:
                # UsdShade Issue: Relationships exist but API schema is missing
                api_results["missing_api_count"] += 1
                print(f"  Found {prim_type} without MaterialBindingAPI: {prim_path}")
                print(f"    Material relationships: {', '.join(binding_rels_found)}")
                
                try:
                    # UsdShade: Apply MaterialBindingAPI schema
                    binding_api = UsdShade.MaterialBindingAPI.Apply(prim)
                    if binding_api:
                        api_results["fixed_count"] += 1
                        api_results["fixed_prims"].append({
                            "path": prim_path,
                            "type": prim_type,
                            "relationships": binding_rels_found
                        })
                        print(f"    [OK] Applied MaterialBindingAPI to: {prim_path}")
                    else:
                        error_msg = f"Failed to apply MaterialBindingAPI to: {prim_path}"
                        api_results["errors"].append(error_msg)
                        print(f"    [ERROR] {error_msg}")
                        
                except Exception as e:
                    error_msg = f"Error applying MaterialBindingAPI to {prim_path}: {str(e)}"
                    api_results["errors"].append(error_msg)
                    print(f"    [ERROR] {error_msg}")
    
    # Step 2 Summary
    print(f"\n--- Material Binding API Validation Summary ---")
    print(f"Total prims checked: {api_results['total_prims_checked']}")
    print(f"Prims with material bindings: {api_results['prims_with_bindings']}")
    print(f"Missing MaterialBindingAPI: {api_results['missing_api_count']}")
    print(f"Successfully fixed: {api_results['fixed_count']}")
    
    if api_results["fixed_count"] > 0:
        print(f"[OK] Applied MaterialBindingAPI to {api_results['fixed_count']} prim(s)")
    elif api_results["missing_api_count"] == 0:
        print("[OK] All material bindings have proper MaterialBindingAPI")
    
    # Combined Final Summary
    print(f"\n{'='*80}")
    print(f"FINAL SUMMARY")
    print(f"{'='*80}")
    print(f"Dangling bindings removed:    {dangling_results.get('bindings_removed', 0)}")
    print(f"MaterialBindingAPI applied:   {api_results['fixed_count']}")
    
    total_errors = len(dangling_results.get('errors', [])) + len(api_results['errors'])
    if total_errors > 0:
        print(f"Total errors:                 {total_errors}")
    
    changes_made = dangling_results.get('bindings_removed', 0) + api_results['fixed_count']
    
    if changes_made > 0:
        print(f"\n[OK] Stage cleaned: {changes_made} total fix(es) applied")
        # USD: Save stage with all fixes applied
        stage.Save()
        print(f"[OK] Stage saved")
    else:
        print(f"\n[OK] No issues found - stage is clean")
    
    # Return combined results
    return {
        "dangling_cleanup": dangling_results,
        "api_validation": api_results,
        "total_changes": changes_made
    }


# Note: When using exec(compile(...)) to load this script in Scene Optimizer Python processors,
# __name__ defaults to "__main__", so code in an "if __name__ == '__main__':" block would auto-execute.
# To avoid this, call the function explicitly from your processor after exec().
# See generic_preset.json for usage example.
#
# if __name__ == "__main__":
#     validate_and_fix_material_binding_apis()