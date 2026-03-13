# Config Generator Utility

This utility automatically generates AIF Pipeline configuration YAML files from NGC/Kit installation directories.

## Overview

The `generate_config.py` script scans a Kit installation directory and automatically extracts:

- Kit executable path (`kit.exe`)
- Kit release directory
- App name (`.kit` file)
- CAD converter version (from `omni.services.convert.cad-*` in extscache)
- Asset validator version (from `omni.asset_validator.core-*` in extscache)
- Scene Optimizer validator version (from `omni.scene.optimizer.validators-*` in extscache)

**Supports two types of Kit installations:**
1. **Standard NGC builds**: `_build/windows-x86_64/release/` structure (for example, kit-app-template)
2. **Fat-packaged builds**: Pre-built release directories (for example, NGC fat packages)

## Usage

```bash
python cli/utils/generate_config.py <install_dir> <config_name> [-o OUTPUT_DIR]
```

### Arguments

- `install_dir`: Path to Kit installation directory (for example, `D:\build\ngc\USD_Composer_109.0.3`)
- `config_name`: Name for the config (for example, `ngc_109.0.3`) - used to create `<config_name>_config.yaml`
- `-o, --output-dir`: (Optional) Output directory for config file (default: `~/.aif-pipeline/`)

### Examples

#### Generate config to default location (~/.aif-pipeline/)

```bash
python cli/utils/generate_config.py "D:\build\ngc\USD_Composer_109.0.3" ngc_109.0.3
```

Output: `~/.aif-pipeline/ngc_109.0.3_config.yaml`

**This is the recommended usage** - configs are automatically saved to the default AIF Pipeline config directory where the CLI can find them.

#### Generate multiple configs for different Kit versions

```bash
# Standard NGC build
python cli/utils/generate_config.py "D:\build\ngc\USD_Composer_109.0.3" ngc_109.0.3

# Fat-packaged build (provide the release directory directly)
python cli/utils/generate_config.py "D:\build\chk\usd_composer-fat\110.0.0-stage.5+feature.9671.gl.windows-x86_64.release" fat_110_stage5

# Another NGC build
python cli/utils/generate_config.py "D:\build\ngc\USD_Composer_110.0.0" ngc_110.0.0

# Custom Kit build
python cli/utils/generate_config.py "D:\custom\kit" custom_kit
```

All configs will be saved to `~/.aif-pipeline/` automatically.

**Note:** For fat-packaged builds, provide the release directory path (the one containing `kit/`, `apps/`, and `extscache/` folders).

#### Generate config to custom directory

```bash
python cli/utils/generate_config.py "D:\build\ngc\USD_Composer_110.0.0" ngc_110 -o ./configs
```

Output: `configs/ngc_110_config.yaml`

## Expected Directory Structure

The script supports two types of Kit installations:

### 1. Standard NGC Build

```
<install_dir>/
├── _build/
│   └── windows-x86_64/
│       └── release/
│           ├── kit/
│           │   └── kit.exe
│           ├── apps/
│           │   └── *.kit
│           └── extscache/
│               ├── omni.services.convert.cad-*
│               ├── omni.asset_validator.core-*
│               └── omni.scene.optimizer.validators-*
└── source/
    └── apps/
        └── *.kit (fallback if not built)
```

**Usage:**
```bash
python cli/utils/generate_config.py "D:\build\ngc\USD_Composer_109.0.3" ngc_109.0.3
```

### 2. Fat-Packaged Build

For fat-packaged builds, the provided path IS the release directory:

```
<release_dir>/
├── kit/
│   └── kit.exe
├── apps/
│   └── *.kit
└── extscache/
    ├── omni.services.convert.cad-*
    ├── omni.asset_validator.core-*
    └── omni.scene.optimizer.validators-*
```

**Usage:**
```bash
python cli/utils/generate_config.py "D:\build\chk\usd_composer-fat\110.0.0-stage.5+feature.9671.gl.windows-x86_64.release" usd_composer_110
```

The script automatically detects which type of build you have.

**App Selection Logic:**
- If only one `.kit` file exists, it will be selected
- If multiple `.kit` files exist, the script prioritizes one with "composer" in the name
- Template files (for example, `*.template.*.kit`) are excluded

## Version Extraction

The script uses the following patterns to extract version information:

### CAD Version
- Pattern: `omni.services.convert.cad-<VERSION>`
- Example: `omni.services.convert.cad-507.2.2+109.0.0.wx64.r.cp312.u81f`
- Extracted: `507.2.2+109.0.0.wx64.r.cp312.u81f` (everything after the dash)

### Validator Version
- Pattern: `omni.asset_validator.core-<VERSION>`
- Example: `omni.asset_validator.core-1.9.2`
- Extracted: `1.9.2` (version after the dash)

### SO Validator Version
- Pattern: `omni.scene.optimizer.validators-<VERSION>+...`
- Example: `omni.scene.optimizer.validators-109.0.3+109.0.0`
- Extracted: `109.0.3` (version between dash and plus)

## Output Format

The generated YAML file contains:

```yaml
# AIF Pipeline Configuration
# Auto-generated from Kit installation

kit:
  path: "d:/build/ngc/USD_Composer_109.0.3/_build/windows-x86_64/release/kit/kit.exe"
  release_dir: "d:/build/ngc/USD_Composer_109.0.3/_build/windows-x86_64/release"
  app: my_company.my_usd_composer.kit
  cad_version: 507.2.2+109.0.0.wx64.r.cp312.u81f

conversion:
  spec: null
  concurrent: 64
  timeout: 7200
  skip_existing: false

optimization:
  preset: null
  concurrent: 4
  timeout: 3600
  skip_existing: false
  dynamic_preset: false

validation:
  mode: standard
  concurrent: 10
  timeout: 7200
  skip_existing: false
  fix: false
  csv_output: true
  report_format: text
  validator_version: 1.9.2
  so_validator_version: 109.0.3
  fine_grained: false
  timeout_per_rule: 600
  native_geometry_filter: true

metadata:
  types:
    - core
  default_prim: Root
```

## Path Normalization

All Windows paths are automatically converted to use forward slashes (`/`) for cross-platform compatibility.

## Warnings

The script will display warnings if any of the following components are not found:
- Kit executable (kit.exe)
- Release directory
- CAD converter version
- Asset validator version
- Scene Optimizer validator version

If you see warnings, you might need to:
1. Build the Kit installation first using `repo build`
2. Manually edit the generated config file

## Batch Generation

Use `generate_all_configs.py` to generate configs for multiple Kit installations:

```bash
# Edit the script to add your Kit installation paths
python cli/utils/generate_all_configs.py
```

This will generate configs for all installations in one run.

## Using the Generated Config

The configs are automatically saved to `~/.aif-pipeline/` where the AIF Pipeline CLI looks for them.

### Set as default config

If you generate a single config, you can make it the default by renaming it:

```bash
# Generate config
python scripts/util/generate_config.py "D:\build\ngc\USD_Composer_109.0.3" ngc_109.0.3

# The config is at: ~/.aif-pipeline/ngc_109.0.3_config.yaml
# Rename to config.yaml to make it the default
mv ~/.aif-pipeline/ngc_109.0.3_config.yaml ~/.aif-pipeline/config.yaml
```

### Use specific config with CLI

If you have multiple Kit versions, keep the generated configs with their version names and specify which one to use:

```bash
# List your configs
ls ~/.aif-pipeline/

# Use specific config
aif-pipeline --config ~/.aif-pipeline/ngc_109.0.3_config.yaml convert ...
aif-pipeline --config ~/.aif-pipeline/ngc_110.0.0_config.yaml convert ...
```

### Use as project config

Alternatively, copy a config to your project directory:

```bash
cp ~/.aif-pipeline/ngc_109.0.3_config.yaml ./aif-pipeline.yaml

# CLI will auto-detect project config
aif-pipeline convert ...
```

## Troubleshooting

### Kit executable not found

If `kit.exe` is not found, the installation might not be built yet. Run:

```bash
cd <install_dir>
repo build
```

### Extension versions not found

If CAD version or validator versions are not found, ensure the Kit SDK has been pulled:

```bash
cd <install_dir>
repo pull
```

### Manual editing

You can always manually edit the generated YAML file to adjust paths or settings as needed.
