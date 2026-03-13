---
description: "End-to-end SimReady asset journey for AI Factory digital twins - from CAD source to validated USD"
---

# SimReady Asset Journey

The SimReady Asset Journey describes the end-to-end workflow for creating, validating, and deploying simulation-ready assets that meet SimReady specifications.

For an AI Factory asset, the following diagram shows the journey from initial creation in a CAD source through the validation of a SimReady USD Asset.

```{image} /_static/images/AIFactory_AssetJourneyDiagram.png
:alt: AI Factory Asset Journey Diagram - from CAD source to SimReady USD asset
:align: center
:width: 100%
```

## Journey Overview

Creating a SimReady asset is a multi-stage process that transforms CAD or source models into optimized, validated simulation assets.

```
Source CAD Asset → Preparation → Conversion → Optimization → Validation → Deployment
```

SimReady features for AI Factory assets are currently applied and validated downstream from the source CAD asset. The long-term objective is to shift as much of this work as possible into the source CAD applications themselves. This shift enables earlier, higher-fidelity metadata generation and accelerates the overall asset workflow.

Follow the {doc}`/get-started/cad-to-usd-workflow` documentation for the complete process.

## Resources

- [Modularity and Content Reuse Best Practices](https://docs.omniverse.nvidia.com/usd/latest/learn-openusd/independent/modularity-guide.html)
- [Principles of Scalable Asset Structure in OpenUSD](https://docs.omniverse.nvidia.com/usd/latest/learn-openusd/independent/asset-structure-principles.html)

```{seealso}
- {doc}`what-is-simready` - SimReady and simulation assets
- {doc}`simready-maturity-phases` - Maturity levels your assets pass through
- {doc}`/get-started/cad-to-usd-workflow` - Hands-on workflow to start the journey
```
