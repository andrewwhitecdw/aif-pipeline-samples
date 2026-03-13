# AIF Pipeline Samples

Sample scripts and presets for creating SimReady USD assets in NVIDIA Omniverse, covering CAD ingestion, optimization, validation, and metadata workflows for digital twin and AI Factory applications.

## Who Is This For?

- **Pipeline Engineers** building CAD-to-USD conversion workflows
- **Digital Twin Developers** creating simulation-ready assets
- **Technical Artists** optimizing USD assets for real-time applications
- **Automation Engineers** batch processing large asset libraries

## Key Capabilities

- **CAD Conversion** - Convert CAD files (STEP, JT, Creo, and others) to USD at scale
- **Scene Optimization** - Apply multi-step optimization presets for performance and quality
- **Asset Validation** - Validate USD assets against performance, quality, and compliance standards
- **Metadata Tools** - Add structured properties for simulation and data management

## Getting Started

Use the **built documentation** (Sphinx/MyST — grids and cross-references render correctly there):

1. **Understand SimReady** - [SimReady Overview](https://nvidia-omniverse.github.io/aif-pipeline-samples/about/index.html)
2. **Set up your environment** - [Setup Guide](https://nvidia-omniverse.github.io/aif-pipeline-samples/get-started/setup.html)
3. **Learn the workflow** - [CAD to USD Workflow](https://nvidia-omniverse.github.io/aif-pipeline-samples/get-started/cad-to-usd-workflow.html)
4. **Follow the checklist** - [Workflow Checklist](https://nvidia-omniverse.github.io/aif-pipeline-samples/reference/workflow-checklist.html)

## Documentation

**[View the built documentation](https://nvidia-omniverse.github.io/aif-pipeline-samples/)** — built from the `docs/` folder and published to GitHub Pages.

### Component Documentation

The following table lists reference documentation for each component:

| Component | Description |
|-----------|-------------|
| [CLI Reference](cli/README.md) | Unified `aif-pipeline` command-line interface |
| [Scripts Reference](scripts/README.md) | Pipeline scripts for batch processing |
| [Scene Optimizer Presets](so/README.md) | Scene Optimizer presets for asset optimization |
| [Metadata Tools](metadata/README.md) | Metadata templates and property layer tools |
| [Connection Points](connections/README.md) | Workflow for defining equipment connection points |
| [Custom Validators](oav/README.md) | Sample custom validation rules using the standalone asset validator |
| [Asset Processor](https://nvidia-omniverse.github.io/aif-pipeline-samples/get-started/quickstart.html) | Sample browser-based preset builder for Scene Optimizer. Outputs JSON for the CLI |

## Repository Structure

```
aif-pipeline-samples/
├── docs/                    # Documentation (Sphinx source; build with sphinx-build)
│   ├── index.md            # Doc landing page
│   ├── get-started/        # Setup, CAD-to-USD workflow
│   ├── about/              # SimReady concepts, asset guide
│   ├── workflows/          # Connection points, metadata
│   └── reference/          # CLI, scripts, presets, validators, checklist
├── cli/                    # aif-pipeline CLI tool
├── scripts/                # Pipeline scripts (convert, optimize, validate)
├── so/                     # Scene Optimizer presets
│   ├── generic/           # Generic preset for CAD assets
│   └── <vendor>/          # Vendor-specific presets
├── metadata/               # Metadata templates and tools
├── connections/            # Connection points workflow and examples
├── oav/                    # Custom validator rules (standalone asset validator)
├── asset_processor/        # Web-based visual preset builder for Scene Optimizer
└── assets/                 # Sample assets
```

### About Connection Points

Connection points are geometry prims (planes or disks) positioned at equipment openings. They indicate where assets connect to facility infrastructure: thermal cooling piping, electrical power, and airflow vents. These enable simulation runtimes to accurately model facility connections. Refer to [Connection Points](connections/README.md) for the workflow and naming conventions.

### About Asset Validation

The `oav/` folder demonstrates how to create custom validation rules using the [omniverse-asset-validator](https://pypi.org/project/omniverse-asset-validator/). This standalone validator runs outside of Kit and is useful for CI/CD pipelines or environments without GPU access.

When running asset validation inside a Kit application (such as USD Composer), Scene Optimizer provides faster versions of some validation rules. When both Scene Optimizer validators and asset validator are enabled, certain rules are automatically replaced by the faster Scene Optimizer implementations.

## Requirements

- NVIDIA Omniverse Kit App (USD Composer or custom Kit application)
- Python 3.10 - 3.12

Refer to the [Setup Guide](https://nvidia-omniverse.github.io/aif-pipeline-samples/get-started/setup.html) for detailed installation instructions.

## Customization

These samples serve as reference implementations. You can adapt them and the Scene Optimizer presets to specific pipeline needs. Scene Optimizer presets and their embedded Python processors can be customized by modifying the JSON preset files.
