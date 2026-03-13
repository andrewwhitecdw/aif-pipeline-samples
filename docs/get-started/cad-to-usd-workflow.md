---
description: "Step-by-step guide for converting CAD data to optimized, validated USD assets for digital twins"
---

# CAD to USD

A step-by-step guide for converting CAD data to USD format for digital twin and virtual facility applications.

## Overview

This workflow transforms CAD data into optimized, validated USD assets suitable for digital twin and virtual facility applications. The process consists of five main stages:

1. **CAD Conversion** - Transform CAD files to USD format
2. **Validation** - Ensure asset quality and standards compliance
3. **Optimization** - Enhance performance, quality, and compliance
4. **Metadata Application** - Add semantic information and properties
5. **Connection Definition** - Define facility connection points for simulation

In this sample, each step can be performed through **GUI tools** in NVIDIA Omniverse or **CLI tools** that use the same underlying SDKs and APIs for automation and batch processing.

The CLI tools include individual Python scripts (`cad_convert.py`, `validate.py`, `optimize.py`) for direct execution. A unified command-line interface (`aif-pipeline`) wraps these scripts with consistent commands and config-driven settings.

## Prerequisites

Before starting the workflow, complete {doc}`setup`:

1. **USD Composer** - Install using Setup Option 1 or Option 2
2. **aif-pipeline CLI** - Install and configure per the setup guide (Python 3.10-3.12 is handled automatically by `uv sync`)

Verify your setup:

```bash
aif-pipeline --help
aif-pipeline config show
```

:::{note}
The CLI wraps Python scripts in `scripts/` (`cad_convert.py`, `validate.py`, `optimize.py`). Refer to {doc}`/reference/scripts` for direct usage if needed.
:::

:::{tip}
Several steps below offer an **Asset Processor** tab. To use it, start the server from the repo root (`python asset_processor/server.py`) and open http://127.0.0.1:8080. The server stays running across all steps.
:::

## Workflow Visualization

```{image} /_static/images/AIF_Asset_Workflow_Diagram.png
:alt: CAD to USD Asset Workflow - from CAD conversion through optimization, validation, metadata, and connection points to final asset package
:align: center
```

## Step 1: CAD Conversion

**Objective:** Convert CAD files to USD format while preserving hierarchy, materials, and geometry.

:::::{tab-set}

::::{tab-item} GUI: CAD Converter Extension
:sync: gui

**Tool:** USD Composer with CAD Converter Extension

1. **Launch USD Composer** or your custom Kit-based application.

2. **Import CAD File** (CAD Converter extension is enabled by default in USD Composer):
   - **Option A:** Go to **File** > **Import** and select your CAD file
   - **Option B:** Right-click on the CAD file in the **Content Browser** and select **Convert to USD**

3. **Configure import settings:**

   | Setting | Recommended Value | Notes |
   |---------|------------------|-------|
   | Convert Visible Only | Enable | Converts only visible geometry |
   | Generate Projection UVs | Disable (unless needed) | Enable only if texturing is required |
   | Enable Instancing | Disable | Allows easier restructuring. Add later using Scene Optimizer. |
   | Convert Metadata | Enable | If CAD file metadata is needed |
   | Override Up-Axis | File Default | Can be normalized later using Scene Optimizer |
   | Unit | Model units | Can be normalized later using Scene Optimizer |
   | Material Type | Preview Surface | Recommended default |
   | Reference in Current Stage | Disable | Unless needed |

4. Click **Import**.

:::{dropdown} Discovering All Spec File Parameters
:icon: gear

Spec files contain many more import settings than the GUI exposes. To discover all available CLI spec file parameters:

1. Enable info-level logging in the console
2. Perform an import using the GUI CAD Converter
3. The console displays the spec file location used during conversion:
   - Windows: `C:/Users/<user>/AppData/Local/Temp/<session_id>/<asset_name>.json`
   - Linux: `/tmp/carb.<session_id>/<hash>.json`
4. Browse to this file to find all available parameters

Spec files cannot be directly provided to the GUI CAD Converter.
:::

**Reference:** [VFI Guide - CAD Conversion](https://docs.omniverse.nvidia.com/vfi/latest/guide/cad-conversion.html)

::::

::::{tab-item} GUI: Connectors

**Tool:** CAD Application Connectors (Creo, CATIA, SolidWorks, and others)

1. **Install Connector**
   - Download connector for your CAD application from NVIDIA Omniverse Exchange
   - Install and restart your CAD application

2. **Export from CAD**
   - Open your CAD assembly/part
   - Use the Omniverse connector menu
   - Select export options and destination
   - Export directly to USD format

::::

::::{tab-item} CLI
:sync: cli

**Tool:** `aif-pipeline convert` (wraps `cad_convert.py`)

```bash
aif-pipeline convert ./cad_source/ ./usd_converted/ --spec creo_spec.json
```

**Specification files:** The repository bundles three spec files tuned for headless batch conversion:

| Spec File | Converter | Typical Input Extensions |
|-----------|-----------|--------------------------|
| `scripts/data/creo_spec.json` | HOOPS Exchange | `.prt`, `.asm`, `.stp`, `.step`, `.sldprt`, `.sldasm`, `.catpart`, `.ifc` |
| `scripts/data/jt_spec.json` | JT Open Toolkit | `.jt` |
| `scripts/data/dgn_spec.json` | ODA DGN | `.dgn` |

:::{note}
Spec files are JSON objects with converter options that control tessellation, materials, instancing, and more. They are **additive** - any option you omit falls back to the converter's built-in default value, so you only need to include settings you want to override.

New Kit versions may introduce additional options. Legacy keys (Hungarian notation such as `bInstancing`) remain accepted for backward compatibility but are deprecated in favor of newer keys (for example, `instancing`). For the full list of available options per converter, see the extension docs:

- [HOOPS Core Converter options](https://docs.omniverse.nvidia.com/kit/docs/omni.kit.converter.hoops_core/latest/Overview.html#json-converter-settings)
- [JT Core Converter options](https://docs.omniverse.nvidia.com/kit/docs/omni.kit.converter.jt_core/latest/Overview.html#json-converter-settings)
- [DGN Core Converter options](https://docs.omniverse.nvidia.com/kit/docs/omni.kit.converter.dgn_core/latest/Overview.html#json-converter-settings)
:::

**Key Parameters:**

| Parameter | Description |
|-----------|-------------|
| `input` | Input CAD file or directory containing CAD files |
| `output` | Output USD file or directory for converted files |
| `--spec` | JSON file defining conversion parameters |
| `--concurrent` | Concurrent conversion processes (default: 64) |
| `--timeout` | Per-file timeout in seconds |
| `--skip_existing` | Skip files already converted (directory mode only) |

**Output Naming:** Preserves CAD extension (for example, `wheel.prt.usdc`, `assembly.asm.usdc`)

::::

::::{tab-item} Asset Processor
:sync: asset-processor

**Tool:** {doc}`Asset Processor </reference/asset-processor>` (browser-based)

1. Click **Convert** in the left sidebar
2. Select input CAD files and output directory
3. Choose a converter spec file
4. Click **Run Conversion**

Click the ⚙ icon next to **Convert** in the sidebar to adjust settings such as concurrency, timeout, and skip-existing behavior.

The Asset Processor calls `aif-pipeline convert` through subprocess with the same parameters as the CLI.

::::

:::::

## Step 2: USD Validation

**Objective:** Validate USD assets for quality, correctness, and standards compliance.

:::{tip}
This step offers two validation paths: **Kit validation** (GUI, CLI, Asset Processor tabs) runs inside a Kit application with C-accelerated rules from Scene Optimizer, while the **Omni Asset Validator** tab is a standalone Python library that requires no Kit or GPU. They share the same rule authoring API but currently run overlapping, separate rule sets. Refer to {doc}`/reference/validators` for a detailed comparison.
:::

:::::{tab-set}

::::{tab-item} GUI: Asset Validator
:sync: gui

**Tool:** Asset Validator Kit Extension (in USD Composer or custom Kit app)

1. **Open Asset Validator**
   - In USD Composer, navigate to **Window** > **Utilities** > **Asset Validator**

2. **Select Validation Target**
   - **Option A:** Validate the current open stage
   - **Option B:** Provide a URI to a USD file or directory

3. **Run Validation**
   - Select validation rules
   - Click **Validate**
   - Review results panel for:
     - **Errors**: Critical issues requiring fixes
     - **Warnings**: Non-critical issues
     - **Info**: Suggestions for improvement

4. **Fix Issues**
   - Use Asset Validator's auto-fix capabilities where available
   - Manually address issues in USD Composer
   - Scene Optimizer (**Window** > **Utilities** > **Scene Optimizer**) contains processors that can fix common validation issues
   - Re-validate until clean

**Reference:** [VFI Guide - USD Validation](https://docs.omniverse.nvidia.com/vfi/latest/guide/usd-validation.html)

::::

::::{tab-item} CLI
:sync: cli

**Tool:** `aif-pipeline validate` (wraps `validate.py`)

```bash
aif-pipeline validate ./usd_converted/ ./validation_reports/
```

**Key Parameters:**

| Parameter | Description |
|-----------|-------------|
| `input_path` | USD file or directory to validate |
| `output_path` | Output directory for validation logs and reports |
| `--stage` | Validation stage: `pre` or `post` |
| `--fix` | Apply automatic fixes for validation errors |
| `--output-assets` | Output path for fixed assets (used with `--fix`) |
| `--skip-existing` | Skip files with existing validation results |
| `--concurrent` | Number of concurrent processes |
| `--fine-grained` | Run each rule separately for per-rule timing diagnostics |
| `--feature` | Validate against a specific feature (such as `minimal_placeable_visual`) |
| `--feature-version` | Version of the feature (default: `1.0.0`) |
| `--predicate` | Severity filter: `Any`, `IsError`, `IsWarning`, `IsFailure` |

**Validation Modes:**

Standard (default)
: Category-based validation.

Feature
: Validate against a specific feature (use `--feature` flag or set `validation.mode: feature` in config).

Fine-grained
: Per-rule timing diagnostics (use `--fine-grained` flag).

:::{note}
Validation mode can be set through the config file (`validation.mode: feature` or `validation.mode: standard`). CLI flags override config settings.
:::

::::

::::{tab-item} Omni Asset Validator

**Tool:** Standalone OAV CLI (no Kit required)

For validation without a Kit application, use the Omni Asset Validator directly:

```bash
uv run validate --category AIF /path/to/asset.usd
```

This runs the same validation rules as the GUI and CLI tools but does not require a running Kit instance. Useful for CI/CD pipelines and lightweight local checks.

Refer to {doc}`/reference/validators` for the full list of validation rules and custom rule authoring.

::::

::::{tab-item} Asset Processor
:sync: asset-processor

**Tool:** {doc}`Asset Processor </reference/asset-processor>` (browser-based)

1. Click **Validate** in the left sidebar
2. Select input USD files and output directory for reports
3. Choose validation options (stage, mode, fix)
4. Click **Run Validation**

Click the ⚙ icon next to **Validate** in the sidebar to adjust settings such as validation mode, concurrency, and auto-fix behavior.

The Asset Processor calls `aif-pipeline validate` through subprocess with the same parameters as the CLI.

::::

:::::

## Step 3: USD Optimization

**Objective:** Optimize USD assets for performance and visual quality while preemptively fixing common data issues.

:::::{tab-set}

::::{tab-item} GUI: Scene Optimizer
:sync: gui

**Tool:** USD Composer Scene Optimizer Extension

1. **Open Scene Optimizer**
   - In USD Composer, navigate to **Window** > **Utilities** > **Scene Optimizer**

2. **Load Asset**
   - Open your validated USD asset in the stage

3. **Load Optimization Preset**
   - Click **Load Preset**
   - Browse to `so/generic/generic_preset.json` in the repository
   - The preset loads with a multi-step optimization pipeline

4. **Configure Settings** (optional)
   - Modify preset settings or add custom processors
   - Adjust **Decimate Meshes** maximum Mean Error to change output mesh density

5. **Run Optimization**
   - Click **Execute All** to run all processors sequentially
   - Alternatively: Click **Execute** on individual processors to step through and inspect results

6. **Save Optimized Asset**
   - **File** > **Save As** to the optimization output directory

**Reference:** [VFI Guide - USD Optimization](https://docs.omniverse.nvidia.com/vfi/latest/guide/usd-optimization.html)

::::

::::{tab-item} CLI
:sync: cli

**Tool:** `aif-pipeline optimize` (wraps `optimize.py`)

```bash
aif-pipeline optimize ./usd_validated/ ./usd_optimized/ --preset so/generic/generic_preset.json
```

**Multi-step optimization pipeline includes:**
- Stage metrics normalization (meters, Z-up)
- Duplicate mesh removal
- Mesh cleanup (topology fixing)
- Mesh decimation (normalizes mesh density based on maximum mean error tolerance)
- Normal generation
- Material optimization and deduplication
- Geometry and hierarchy deduplication
- Hierarchy pruning
- Primvar optimization
- Material consolidation
- MaterialBindingAPI validation/fixing
- Small geometry removal (configured to remove degenerate geometry)
- Extent computation

**Key Parameters:**

| Parameter | Description |
|-----------|-------------|
| `input_path` | Input USD file or directory |
| `output_path` | Output file or directory (defaults to in-place) |
| `--preset` | JSON preset file defining optimization steps (required) |
| `--concurrent` | Number of concurrent processes (default: 4) |
| `--skip-existing` | Skip files where output already exists |
| `--dynamic-preset` | Inject native mesh paths into preset dynamically |
| `--timeout` | Timeout per file in seconds (default: 3600) |

::::

::::{tab-item} Asset Processor
:sync: asset-processor

**Tool:** {doc}`Asset Processor </reference/asset-processor>` (browser-based)

1. Click **Optimize** in the left sidebar
2. Select input USD files, output directory, and preset
3. Click **Run Optimization**

Click the ⚙ icon next to **Optimize** in the sidebar to adjust settings such as concurrency, timeout, and dynamic preset behavior.

The Asset Processor calls `aif-pipeline optimize` through subprocess with the same parameters as the CLI.

::::

:::::

## Step 4: Metadata Creation

**Objective:** Add semantic information, properties, and domain-specific metadata to USD assets.

:::::{tab-set}

::::{tab-item} CLI
:sync: cli

**Tool:** `aif-pipeline metadata`

**Step 1: Generate Metadata Template**

```bash
aif-pipeline metadata create --type cdu --output ./metadata/cdu_metadata.json
```

**Step 2: Customize Template**

Open and edit the generated `cdu_metadata.json` file with your asset-specific values (manufacturer, model, dimensions, cooling capacity, and so on).

**Step 3: Generate USD Property Layer**

```bash
aif-pipeline metadata apply ./metadata/cdu_metadata.json --output ./layers/GenericCDU_Properties.usda --prim Root
```

::::

::::{tab-item} Asset Processor
:sync: asset-processor

**Tool:** {doc}`Asset Processor </reference/asset-processor>` (browser-based)

1. Click **Metadata** in the left sidebar
2. Create a new metadata template or load an existing one
3. Edit asset-specific values (manufacturer, model, dimensions, and so on)
4. Apply the metadata to generate a USD property layer

::::

:::::

:::{note}
**Naming Convention:** Use `<ModelName>_Properties.usda` format (for example, `CW375_Properties.usda`, `GB300_Properties.usda`) to match the pattern used for `<ModelName>_ConnectionPoints.usd` files.
:::

**Compose Metadata Layers into Asset**

Use the Scene Optimizer `add_layers` processor to compose sublayers (properties, connection points) into the main asset as part of your preset. It also updates version properties in the properties layer - `aif:core:sceneOptimizerVersion`, `aif:core:assetValidatorVersion`, and `aif:core:assetCreationDate` - with the current values from the active Kit installation.

Refer to {doc}`/reference/scene-optimizer-presets` for configuration examples using the `add_layers` processor.

For full metadata tools documentation, refer to {doc}`/workflows/metadata`.

## Step 5: Defining Connections

**Objective:** Add connection point prims to indicate where equipment connects to facility infrastructure (piping, electrical, airflow).

Connection Points are geometry prims (planes or disks) positioned at equipment openings for thermal cooling, electrical power, and airflow. These enable simulation runtimes to accurately model facility connections.

**Connection Point Naming Conventions:**

| Connection Type | Naming Convention | Example |
|----------------|-------------------|---------|
| Liquid Intake | `<vendor>_liq_supply_*` | `vertiv_liq_supply_primary_01` |
| Liquid Outflow | `<vendor>_liq_return_*` | `trane_liq_return_secondary` |
| FWS Supply | `<vendor>_fws_supply_piping_connection_*` | `vertiv_fws_supply_piping_connection_main` |
| FWS Return | `<vendor>_fws_return_piping_connection_*` | `vertiv_fws_return_piping_connection_main` |
| TCS Supply | `<vendor>_tcs_supply_piping_connection_*` | `vertiv_tcs_supply_piping_connection_main` |
| TCS Return | `<vendor>_tcs_return_piping_connection_*` | `vertiv_tcs_return_piping_connection_main` |
| Electrical | `<vendor>_electrical_nominal_voltage_*` | `trane_electrical_nominal_voltage_main` |
| Airflow Intake | `<vendor>_airvent_intake_*` | `trane_airvent_intake_frontplate` |
| Airflow Outflow | `<vendor>_airvent_outflow_*` | `trane_airvent_outflow_cabinet_top` |

**Tool:** USD Composer

1. **Open Main Geometry File** - Note the **defaultPrim** name (needed later).

2. **Create New Stage** - Reset to empty scene (no environment/lighting). Ensure **Z-Up** and **meters** settings.

3. **Reference Main Asset** - Drag main geometry file into stage (creates payload reference).

4. **Create Connection Points:**
   - Right-click Stage > Create **Scope** named `ConnectionPoints`
   - For each connection point:
     - **Create** > **Mesh** > **Plane** (rectangular) or **Disk** (circular)
     - Position and orient to match the opening
     - Name per convention table above
     - Drag into `ConnectionPoints` scope

5. **Finalize Connection Points:**
   - Delete the payload reference to main asset
   - Select all connection point prims
   - In Properties panel, set **Purpose** to `guide`
   - Rename **defaultPrim** to match main geometry file's `defaultPrim`

6. **Save** as `<AssetName>_ConnectionPoints.usd`

7. **Compose into Main Asset** - Open main geometry file, in **Layers** panel, drag connection points file as sublayer.

Refer to {doc}`/workflows/connection-points` for detailed workflows.

**Considerations:**

- **Airflow vents**: Simplify intricate patterns to aggregate area
- **Piping connections**: Match pipe diameter, align with opening top
- **Materials**: Not required (prims are not rendered)
- **Multiple connections**: Use numerical suffix for uniqueness (for example, `_01`, `_02`)

## Troubleshooting

### Conversion Timeouts on Large Assemblies

Increase per-file timeout:

```bash
aif-pipeline convert input/ output/ --timeout 14400  # 4 hours
```

### High Memory Usage During Batch Processing

Reduce concurrent processes using the config:

```bash
aif-pipeline config set optimization.concurrent 2
aif-pipeline config set validation.concurrent 2
```

## References

- [NVIDIA VFI Guide](https://docs.omniverse.nvidia.com/vfi/latest/index.html)
- [OpenUSD Documentation](https://openusd.org)
- {doc}`/reference/workflow-checklist` - Quick reference checklist
- {doc}`/reference/cli` - Full CLI reference
