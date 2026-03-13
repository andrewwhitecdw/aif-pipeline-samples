# AIF Pipeline CLI

Unified command-line interface for CAD-to-USD asset processing.

## Overview

**AIF Pipeline** provides a single, consistent interface for the entire asset processing workflow:
- One command: `aif-pipeline`
- Config file eliminates hardcoded paths
- Run individual steps or complete pipeline
- Built-in help for all commands

## Installation

### Prerequisites

- **Python 3.10 - 3.12** — `uv` can download this automatically during setup
- **NVIDIA Omniverse USD Composer** — required for Scene Optimizer and validation

> See the [Setup Guide](../docs/get-started/setup.md) for detailed installation instructions.

### Install Steps

**1. Get the repository:**

```bash
git clone https://github.com/NVIDIA-Omniverse/aif-pipeline-samples.git
cd aif-pipeline-samples
```

**2. Run the setup script from the `aif-pipeline-samples` repo root** (not from a Kit app template directory):

Windows (PowerShell):
```powershell
cd aif-pipeline-samples
.\setup.ps1
```

Linux/macOS:
```bash
cd aif-pipeline-samples
./setup.sh
```

This installs `uv`, creates the `.venv` virtual environment, and installs all dependencies.

**3. Verify:**
```bash
uv run aif-pipeline --version
uv run aif-pipeline --help
```

> **Tip:** You can also activate the venv (`.venv/Scripts/Activate.ps1` on Windows, `source .venv/bin/activate` on Linux/macOS) and then run `aif-pipeline` directly without the `uv run` prefix.

### Configure Kit Paths

**Option 1: Auto-generate config (Recommended)**

Point `--from` at the **Kit project root** — the directory containing `repo.bat`/`repo.sh` (Kit App Template) or the top-level NGC extract directory. Do **not** pass `_build/` or a subdirectory. The CLI resolves those automatically.

```bash
# Windows -- Kit App Template (contains repo.bat)
aif-pipeline config add kat_109 --from "D:/build/kit-app-template"

# Windows -- NGC manual install
aif-pipeline config add ngc_109 --from "D:/build/ngc/USD_Composer_109.0.3"

# Linux -- Kit App Template (contains repo.sh)
aif-pipeline config add kat_109 --from ~/kit-app-template

# Linux -- NGC manual install
aif-pipeline config add ngc_109 --from ~/build/ngc/USD_Composer_109.0.3

# Project config variant (adds aif-pipeline.yaml in current directory)
aif-pipeline config add --project --from "D:/build/ngc/USD_Composer_109.0.3"
```

**Managing Multiple Kit Versions:**

Add named configurations for different Kit versions:

```bash
# Add named configs for different Kit versions
aif-pipeline config add kat_109 --from "D:/build/kit-app-template"      # Windows KAT
aif-pipeline config add ngc_110 --from "D:/build/ngc/USD_Composer_110.0.0"
aif-pipeline config add kat_109 --from ~/kit-app-template               # Linux KAT

# List all available configs
aif-pipeline config list

# Switch active config (copies named config into config.yaml)
aif-pipeline config use ngc_110

# Use specific config for one command (without modifying config.yaml)
aif-pipeline --config ngc_109 convert input/ output/ --spec spec.json
aif-pipeline --config fat_110 validate output/
```

Auto-detects and configures:
- Kit executable path
- Release directory
- App name
- CAD converter version
- Asset validator version
- Scene Optimizer validator version

**Option 2: Manual configuration**

```bash
# Windows -- Kit App Template:
aif-pipeline config set kit.path "D:/build/kit-app-template/_build/windows-x86_64/release/kit/kit.exe"
aif-pipeline config set kit.release_dir "D:/build/kit-app-template/_build/windows-x86_64/release"
# Linux -- Kit App Template:
# aif-pipeline config set kit.path ~/kit-app-template/_build/linux-x86_64/release/kit/kit
# aif-pipeline config set kit.release_dir ~/kit-app-template/_build/linux-x86_64/release
```

**Configuration Priority:**

1. **Project config** (`./aif-pipeline.yaml`) - Highest priority, overrides everything
2. **Active user config** (`~/.aif-pipeline/config.yaml`) - Global default
3. **Named configs** (`--config <name>`) - One-time override

View current config and priority:
```bash
aif-pipeline config show
```

## Quick Start

```bash
# Convert CAD files
aif-pipeline convert input_cad/ output_usd/ --spec ../scripts/data/creo_spec.json

# Optimize USD files
aif-pipeline optimize output_usd/ optimized_usd/ --preset ../so/generic/generic_preset.json

# Validate assets
aif-pipeline validate optimized_usd/ validation_results/

# Or run complete pipeline (convert -> optimize -> validate)
aif-pipeline run input_cad/ output/ --spec ../scripts/data/creo_spec.json --preset ../so/generic/generic_preset.json
```

## Commands

### `convert`
Convert CAD files to USD.

```bash
aif-pipeline convert INPUT OUTPUT [options]

Options:
  --spec PATH           Converter spec JSON (uses config/repo default if not provided)
  --concurrent N        Number of concurrent processes (default: from config)
  --timeout SECONDS     Timeout per file (default: from config)
  --skip-existing       Skip already converted files
```

### `optimize`
Apply Scene Optimizer presets.

```bash
# Non-destructive (copies to output directory first)
aif-pipeline optimize INPUT_DIR OUTPUT_DIR [options]

# In-place (modifies original files)
aif-pipeline optimize INPUT_DIR [options]

Options:
  --preset PATH         Scene Optimizer preset JSON (uses config if not provided)
  --concurrent N        Number of concurrent processes (default: 4)
  --kit-path PATH       Override Kit executable path
  --app APP             Override Kit app file
```

### `validate`
Validate USD assets.

```bash
aif-pipeline validate INPUT_DIR OUTPUT_DIR [options]

Options:
  --stage pre|post              Validation stage (default: pre)
  --concurrent N                Number of concurrent processes (default: 10)
  --skip-existing               Skip already validated files
  --fix                         Apply fixes for validation errors
  --output-assets PATH          Output directory for fixed assets (only used with --fix)
  --kit-path PATH               Override Kit executable path
  --feature NAME                Feature to validate against (for example, minimal_placeable_visual)
  --feature-version VERSION     Feature version (default: 1.0.0)
  --predicate FILTER            Severity filter: Any, IsError, IsWarning, IsFailure (default: Any)
  --fine-grained                Run each validation rule as separate process (per-rule timing)
  --no-native-geometry-filter   Always run geometry checks regardless of native geometry
```

**Validation Modes:**
- **Standard mode**: Category-based validation (Basic, Usd, Omni categories)
- **Feature mode** (`--feature`): Validate against a specific feature like `minimal_placeable_visual`
- **Fine-grained mode** (`--fine-grained`): Per-rule timing for diagnostics (standard mode only)

**Geometry Filter:**
By default, geometry validation rules (Omni:Geometry) only run on files containing native geometry. Use `--no-native-geometry-filter` to always run geometry checks.

### `metadata`
Create and apply metadata for AI Factory equipment.

```bash
# Create template for equipment type
aif-pipeline metadata create --type {cdu|crah|ups|gb300_rack} --output FILE

# Apply metadata to USD
aif-pipeline metadata apply INPUT --output OUTPUT --prim PRIM_NAME

# Convert electrical CSV to USDC
aif-pipeline metadata electrical INPUT_CSV OUTPUT_USDC --prim PRIM_NAME [--property PROPERTY_NAME]
```

**Equipment Types:**
- `cdu` - Coolant Distribution Unit (81 properties: 20 common + 61 specific)
- `crah` - Computer Room Air Handler (51 properties: 20 common + 31 specific)
- `ups` - Uninterruptible Power Supply (51 properties: 20 common + 31 specific)
- `gb300_rack` - GB300 Rack / NVIDIA DGX GB300 (28 properties: 20 common + 8 specific, pre-filled values)

**Template Properties:**
- Common properties use `aif:core:` namespace (shared across all equipment)
- Equipment-specific properties use `aif:spec:` namespace
- Property names follow camelCase USD convention
- Auto-generated from CSV sources in `metadata/templates/source/`

Examples:
```bash
# Create CDU metadata template
aif-pipeline metadata create --type cdu --output cdu_metadata.json

# Create CRAH metadata template
aif-pipeline metadata create --type crah --output crah_metadata.json

# Apply metadata to USD asset
aif-pipeline metadata apply cdu_metadata.json --output cdu_metadata.usda --prim CDU_01
```

**Electrical Metadata:**
Converts large CSV files with electrical time-series data (TIME, VALUE pairs) into efficient binary USDC files with Float2Array properties. Optimized for millions of data points.

Examples:
```bash
# Basic usage (property name derived from CSV Label field)
aif-pipeline metadata electrical phase1_data.csv phase1.usdc --prim Root

# Custom property name
aif-pipeline metadata electrical phase1_data.csv phase1.usdc --prim Root --property Phase1_AC_Current
```

### `run`
Run complete pipeline or custom sequence.

```bash
aif-pipeline run INPUT OUTPUT [options]

Workflow:
  1. convert  - CAD to USD conversion -> Converted/
  2. optimize - Scene optimization -> Optimized/
  3. validate - Validate optimized assets using OAV (AIF rules)

Options:
  --spec PATH              Converter spec
  --preset PATH            Scene Optimizer preset
  --metadata-types LIST    Comma-separated metadata types
  --steps LIST             Steps to run (e.g., convert,optimize,validate; default: all)
  --no-validate            Skip validation step (run only convert and optimize)
  --skip-existing          Skip existing outputs in all steps
```

### `config`
Manage configuration files.

```bash
# --from takes the Kit project root (repo.bat/repo.sh or NGC extract), not _build/
aif-pipeline config add kat_109 --from "D:/build/kit-app-template"           # Windows KAT
aif-pipeline config add kat_109 --from ~/kit-app-template                    # Linux KAT
aif-pipeline config add ngc_109 --from ~/build/ngc/USD_Composer_109.0.3      # Linux NGC

# Add named configurations for different Kit versions
aif-pipeline config add kat_109 --from ~/kit-app-template
aif-pipeline config add ngc_110 --from ~/build/ngc/USD_Composer_110.0.0

# List all configurations
aif-pipeline config list

# Switch active configuration (copies named config into config.yaml)
aif-pipeline config use ngc_110

# Show current configuration with priority
aif-pipeline config show

# Edit configuration
aif-pipeline config edit

# Set specific values
aif-pipeline config set KEY VALUE
```

## Configuration

### Config File Locations

- **Active user config**: `~/.aif-pipeline/config.yaml` (global default, always used)
- **Named configs**: `~/.aif-pipeline/<name>_config.yaml` (templates for different Kit versions)
- **Project config**: `./aif-pipeline.yaml` (project-specific, highest priority)
- **Custom**: `--config <name or path>` (one-time override)

> **How `config use` works:** Running `aif-pipeline config use <name>` copies the contents of the named config into `config.yaml`. The CLI always reads from `config.yaml`—named configs are templates, not separate active configurations.

### Configuration Priority

When you run commands, configs are resolved in this order (highest to lowest):

1. **Project config** (`./aif-pipeline.yaml` in current directory)
2. **Active user config** (`~/.aif-pipeline/config.yaml`)
3. **Named config** (via `--config <name>`)
4. **CLI flags** (`--preset`, `--concurrent`, and others override specific values)
5. **Defaults**

### Managing Multiple Kit Versions

Use named configurations to manage different Kit installations:

```bash
# Point --from at the Kit project root (not _build/ or a subdirectory)
aif-pipeline config add kat_109 --from ~/kit-app-template                  # Linux KAT
aif-pipeline config add ngc_109 --from "D:/build/ngc/USD_Composer_109.0.3" # Windows NGC
aif-pipeline config add ngc_110 --from ~/build/ngc/USD_Composer_110.0.0    # Linux NGC

# List all available configs
aif-pipeline config list

# Switch the active config (copies named config into config.yaml)
aif-pipeline config use ngc_110

# Or use a specific config for one command (without modifying config.yaml)
aif-pipeline --config ngc_109 convert input/ output/ --spec spec.json
```

### Project-Specific Configuration

Use project configs when you need different settings for different projects (for example, different presets, validation rules).

**Setup a new project:**

```bash
# 1. Go to your project directory
cd D:/projects/my_project

# 2. Create project config
aif-pipeline config add --project --from "D:/build/ngc/USD_Composer_109.0.3"
# Creates: ./aif-pipeline.yaml

# 3. Edit the config
aif-pipeline config edit
# Or manually edit: ./aif-pipeline.yaml

# 4. Run commands (stays in project directory)
aif-pipeline convert D:/input/cad D:/output/usd
aif-pipeline optimize D:/output/usd D:/output/optimized
aif-pipeline validate D:/output/optimized D:/output/validation
```

**Run from anywhere with explicit config:**

```bash
aif-pipeline -c D:/projects/my_project/aif-pipeline.yaml convert D:/input D:/output
```

**Example: Multiple projects with different configurations:**

```
D:/projects/
├── project_a/
│   └── aif-pipeline.yaml    # Kit 109.2, validator 1.8.0, custom preset
├── project_b/
│   └── aif-pipeline.yaml    # Kit 109.1, validator 1.7.1, generic preset
└── legacy/
    └── aif-pipeline.yaml    # Kit 109.0, older converters
```

Each project can have completely different Kit versions, validator versions, and Scene Optimizer presets!

### Example Config
```yaml
kit:
  path: "D:/build/109.0/kit/kit.exe"      # Windows example
  # path: "/home/user/build/109.0/kit/kit"  # Linux example
  release_dir: "D:/build/109.0/release"  # Optional: auto-derived from kit.path
  app: "my_company.my_usd_composer.kit"
  cad_version: "507.1.3+109.0.0.u81f"

conversion:
  spec: scripts/data/creo_spec.json
  concurrent: 64
  timeout: 7200
  skip_existing: false

optimization:
  preset: so/generic/generic_preset.json
  concurrent: 4
  timeout: 3600
  skip_existing: false
  dynamic_preset: false

validation:
  concurrent: 10
  timeout: 7200
  skip_existing: false
  fix: false
  csv_output: true
  report_format: text
  validator_version: null           # e.g., "1.7.1"
  so_validator_version: null        # e.g., "109.0.1"
  mode: standard                    # Options: standard, feature
  fine_grained: false               # Run each rule as separate process (standard mode only)
  native_geometry_filter: true      # Only run geometry checks if native geometry present

  # Feature validation (uncomment to use):
  # mode: feature
  # feature:
  #   name: minimal_placeable_visual
  #   version: "1.0.0"
  #   predicate: Any                 # Options: Any, IsError, IsWarning, IsFailure

metadata:
  types:
    - core
    - electrical
  default_prim: Root
```

### Environment Variables (Alternative)

```bash
# Windows
set AIF_KIT_PATH=D:/kit/kit.exe
set AIF_KIT_RELEASE_DIR=D:/kit/release

# Linux/macOS
export AIF_KIT_PATH=/path/to/kit
export AIF_KIT_RELEASE_DIR=/path/to/release
```

## Common Workflows

### Convert CAD to USD
```bash
aif-pipeline convert input_cad/ output_usd/ --spec ../scripts/data/creo_spec.json --concurrent 64 --skip-existing
```

### Optimize Converted Assets
```bash
# Non-destructive (preserves originals)
aif-pipeline optimize output_usd/ optimized_usd/ --preset ../so/generic/generic_preset.json

# Or in-place (modifies originals)
aif-pipeline optimize output_usd/ --preset ../so/generic/generic_preset.json
```

### Validate Assets

**Kit Validation** (via `aif-pipeline validate`):
```bash
# Pre-metadata validation
aif-pipeline validate output_usd/ validation_pre/ --stage pre

# Post-metadata validation
aif-pipeline validate output_usd/ validation_post/ --stage post
```

**OAV Validation** (via `uv run validate` from the `oav/` project):
```bash
# Validate a single asset against AIF rules
uv run --directory oav validate --category AIF /path/to/asset.usd
```

> Note: The `run` command uses OAV validation automatically for the validate step.

### Complete Pipeline
```bash
aif-pipeline run input_cad/ output/ --spec ../scripts/data/creo_spec.json --preset ../so/generic/generic_preset.json
```

This runs: convert -> optimize -> validate (OAV/AIF rules on optimized assets).

### Resume Interrupted Job
```bash
aif-pipeline convert input/ output/ --skip-existing
```

### Custom Step Sequence
```bash
# Only convert and optimize (skip validation)
aif-pipeline run input/ output/ --no-validate --spec spec.json --preset preset.json

# Only optimize and validate
aif-pipeline run input/ output/ --steps optimize,validate --preset ../so/generic/generic_preset.json
```

## Getting Help

```bash
aif-pipeline --help              # List all commands
aif-pipeline convert --help      # Help for convert command
aif-pipeline run --help          # Help for run command
aif-pipeline config --help       # Help for config management
```

## Requirements

- Python 3.10 - 3.12
- NVIDIA Omniverse Kit installation (see [Setup Guide](../docs/get-started/setup.md))
- Dependencies: click, pyyaml, rich (auto-installed by `uv sync`)

## Troubleshooting

### Command not found / Import errors

Either prefix commands with `uv run` or activate the virtual environment:
- Windows: `.\.venv\Scripts\Activate.ps1`
- Linux/macOS: `source .venv/bin/activate`

If still having issues, re-sync:
```bash
uv sync
```

### Kit path not configured

```
Error: Kit path not configured
```

Set Kit path in config:
```bash
aif-pipeline config set kit.path "D:/build/kit-app-template/_build/windows-x86_64/release/kit/kit.exe"  # Windows
# aif-pipeline config set kit.path ~/kit-app-template/_build/linux-x86_64/release/kit/kit  # Linux
```

## Updating

```bash
git pull
uv sync
```

Note: Config file at `~/.aif-pipeline/config.yaml` is not removed. Delete manually if desired.

## CLI vs Direct Scripts

The CLI wraps the scripts in `scripts/` directory with a unified interface:

**Before (Direct Scripts):**
```bash
python ../scripts/cad_convert.py input/ output/ spec.json --num_concurrent 64
python ../scripts/optimize.py output/ --preset preset.json --kit_path D:/kit/kit.exe
python ../scripts/validate.py output/ validation/ --kit_path D:/kit/kit.exe
```

**After (CLI):**
```bash
aif-pipeline convert input/ output/ --concurrent 64
aif-pipeline optimize output/ optimized/
aif-pipeline validate optimized/ validation/

# Or run the full pipeline (convert -> optimize -> validate with OAV):
aif-pipeline run input/ output/
```

## Related Tools

- [Main AIF Pipeline Samples](../README.md) - Complete pipeline overview
- [Scripts](../scripts/README.md) - Direct Python scripts for batch processing
- [Scene Optimizer](../so/README.md) - Optimization preset documentation
- [Metadata](../metadata/README.md) - Metadata tools
- [examples/example_config.yaml](examples/example_config.yaml) - Full configuration reference
