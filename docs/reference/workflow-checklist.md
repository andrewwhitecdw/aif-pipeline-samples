---
description: "Quick reference checklist for SimReady asset processing in AI Factory workflows"
---

# Workflow Checklist

Checkpoints that every asset should pass to be considered SimReady for AI Factory workflows.

:::{note}
Before starting this workflow, ensure you have USD Composer and the CLI tools installed. Refer to {doc}`/get-started/setup` for installation instructions.
:::

## Process Checklist

**Step 1: Source CAD to USD Conversion**

Refer to [CAD Conversion](/get-started/cad-to-usd-workflow.md#step-1-cad-conversion).

- [ ] Source CAD asset converts to USD successfully (through Connector, CAD Converter, or CLI) and can be opened and viewed in USDView or an Omniverse Kit app
  - [ ] If the pivot is not aligned at the mounting point and at world origin - address in the CAD file

**Step 2: Understand Required Fixes**

Refer to [USD Validation](/get-started/cad-to-usd-workflow.md#step-2-usd-validation).

- [ ] Run Asset Validator through GUI or CLI and save a report (CLI generates reports automatically)

**Step 3: Develop a Scene Optimizer Preset**

Refer to {doc}`scene-optimizer-presets`. Test individual processors on a temporary stage that is a copy of your converted file.

- [ ] Up-axis set to Z (generic)
- [ ] MPU set to 1.0 (generic)
- [ ] Coinciding meshes removal (generic)
- [ ] Remove unnecessary mesh density (generic)
- [ ] Mesh cleanup (generic)
- [ ] Generate normals (generic)
- [ ] Deduplicate hierarchies (generic)
- [ ] Deduplicate geometry (generic)
- [ ] Prune empty Xforms
- [ ] Optimize primvars (generic)
- [ ] Material binding API fixes (generic)
- [ ] Compute extents (generic)
- [ ] Set kind metadata (custom)
- [ ] Material replacement (custom)
- [ ] Internal/external file separation if applicable (custom)
- [ ] Aggregation (custom)
- [ ] Add layers (for dynamically sublayering properties and connection points)
- [ ] Save final preset

**Step 4: Add AI Factory Metadata**

Refer to {doc}`/workflows/metadata`.

- [ ] Create metadata template and apply to generate `{ModelName}_Properties.usda`

**Step 5: Add Connection Points**

Refer to {doc}`/workflows/connection-points`.

- [ ] Add connection point prims and save as `{ModelName}_ConnectionPoints.usd`

**Step 6: Optimize**

Refer to [USD Optimization](/get-started/cad-to-usd-workflow.md#step-3-usd-optimization).

- [ ] Run Scene Optimizer preset with `add_layers` processor to sublayer properties and connection points into the main asset

**Step 7: Validate**

Refer to [USD Validation](/get-started/cad-to-usd-workflow.md#step-2-usd-validation).

- [ ] Validated using OAV CLI: `uv run validate --category AIF /path/to/asset.usd`
- [ ] Visual inspection in Kit/USDView

## Deliverables Checklist

After completing the process, ensure the following artifacts are provided as part of your SimReady asset:

```text
<model_name>/
├── <model_name>.usd                          # Main asset interface file
├── layers/
│   ├── <model_name>_Properties.usda          # AIF metadata
│   └── <model_name>_ConnectionPoints.usd     # Connection point definitions
├── payloads/
│   ├── internal.usd                           # Internal geometry payload
│   └── external.usd                           # External geometry payload
└── data/                                      # Optional: Scene Optimizer presets
    ├── <model_name>.json                      # Optimization preset
    └── payload_processing.json                # Post-processing for generated payloads
```

- [ ] **Asset interface USD** - main geometry and materials USD file
  - [ ] Ensure all sub-folders are included for internal and external payload USDs
- [ ] **AIF Metadata** USDA file (sublayered into main USD asset interface file)
- [ ] **AIF Connection Points** USD file (sublayered into main USD asset interface file)
- [ ] Optional: **Scene Optimizer preset** - JSON file of the processes you ran (useful for debugging)

```{seealso}
- {doc}`/get-started/cad-to-usd-workflow` - Full workflow guide
- {doc}`validators` - Automated validation rules
- {doc}`scene-optimizer-presets` - Preset reference
```
