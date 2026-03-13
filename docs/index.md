---
description: "Sample scripts and presets for creating SimReady USD assets in NVIDIA Omniverse - CAD ingestion, optimization, validation, and metadata"
---

# AI Factory Digital Twin Pipeline Samples

Sample scripts and presets for creating SimReady USD assets in NVIDIA Omniverse, covering CAD ingestion, optimization, validation, and metadata workflows for digital twin and AI Factory applications.

## Get Started

::::{grid} 1 2 2 3
:gutter: 2

:::{grid-item-card} {octicon}`gear;1.5em;sd-mr-1` Setup
:link: get-started/setup
:link-type: doc

Install Kit, the CLI, and Asset Processor dependencies.
:::

:::{grid-item-card} {octicon}`rocket;1.5em;sd-mr-1` Quickstart **- Start Here**
:link: get-started/quickstart
:link-type: doc

Configure Kit paths, run the CLI pipeline, and launch the Asset Processor.
:::

:::{grid-item-card} {octicon}`book;1.5em;sd-mr-1` SimReady Concepts
:link: about/index
:link-type: doc

Understand SimReady, USD, and simulation asset terminology.
:::

:::{grid-item-card} {octicon}`tools;1.5em;sd-mr-1` CAD to USD Workflow
:link: get-started/cad-to-usd-workflow
:link-type: doc

Step-by-step guide for converting CAD data to optimized USD.
:::

::::

## Key Capabilities

::::{grid} 1 2 2 4
:gutter: 2

:::{grid-item-card} CAD Conversion
Convert CAD files to USD at scale.
:::

:::{grid-item-card} Scene Optimization
Apply multi-step optimization presets for performance, quality, and compliance.
:::

:::{grid-item-card} Asset Validation
Validate USD assets against performance, quality, and compliance standards.
:::

:::{grid-item-card} Metadata Tools
Add structured simulation and engineering properties to USD assets.
:::

::::

## Who Is This For?

- **Pipeline Engineers** building CAD-to-USD conversion workflows
- **Digital Twin Developers** creating simulation-ready assets
- **Technical Artists** optimizing USD assets for real-time applications
- **Automation Engineers** batch processing large asset libraries

:::{seealso}
**Related**

- [SimReady](https://docs.omniverse.nvidia.com/simready/latest/overview.html) - SimReady specification and asset creation
- [VFI Guide](https://docs.omniverse.nvidia.com/vfi/latest/index.html) - Virtual Facility Integration workflow

**Key extensions used by this sample**

- [CAD Converter](https://docs.omniverse.nvidia.com/kit/docs/omni.kit.converter.cad/latest/Overview.html)
- [Asset Validator](https://docs.omniverse.nvidia.com/kit/docs/asset-validator/latest/index.html)
- [Scene Optimizer](https://docs.omniverse.nvidia.com/extensions/latest/ext_scene-optimizer.html)
:::

```{toctree}
:hidden:

Home <self>
```

```{toctree}
:caption: About
:hidden:

about/index
about/what-is-usd
about/cad-vs-simulation-assets
about/terminology
about/what-is-simready
about/simready-maturity-phases
about/simready-asset-journey
about/asset-guide
```

```{toctree}
:caption: Get Started
:hidden:

Overview <get-started/index>
get-started/setup
get-started/quickstart
```

```{toctree}
:caption: Workflows
:hidden:

Overview <workflows/index>
get-started/cad-to-usd-workflow
workflows/connection-points
workflows/metadata
```

```{toctree}
:caption: Reference
:hidden:

Overview <reference/index>
reference/workflow-checklist
reference/asset-processor
reference/cli
reference/scene-optimizer-presets
reference/metadata-specs
reference/validators
reference/scripts
```
