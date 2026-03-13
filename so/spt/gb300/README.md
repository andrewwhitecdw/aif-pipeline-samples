# GB300 Scene Optimizer Presets

Presets for large CAD assemblies with repeated hierarchies: monolithic single-file and payload-based multi-stage. Extend the generic preset with hierarchy deduplication and instancing.

**Full reference:** [Scene Optimizer Presets](../../../docs/reference/scene-optimizer-presets.md).

## Files

| File | Description |
|------|-------------|
| `gb300.json` | Main preset — runs the full pipeline from CAD cleanup through interior/exterior separation and payload processing |
| `gb300_Kit110.json` | Kit 110 variant of the main preset. In Kit 110, `findHiddenMeshes` was renamed to `findOccludedMeshes`. The old name will be backwards compatible in Kit 110.1 |
| `gb300_process_ext_int.json` | Companion preset — applied automatically to each payload file (internal.usd, external.usd) by step 13 of the main preset |

## Pipeline Overview

The main preset processes a CAD-converted GB300 asset through 14 steps. It cleans up the geometry, identifies interior and exterior meshes using GPU ray casting, splits them into separate USD payload files, then applies a companion preset to optimize each payload independently. The final output is a main USD file that references both payloads with composed metadata layers.

```
CAD Converted USD
  │
  ├─ Coordinate conversion & stage metrics
  ├─ Duplicate mesh removal & mesh cleanup
  ├─ Decimation & normal generation
  ├─ Remove small geometry
  │
  ├─ Create occluder → findHiddenMeshes (GPU ray casting)
  ├─ Split into external.usd + internal.usd payloads
  │     │
  │     └─ Each payload (gb300_process_ext_int.json):
  │           ├─ Split meshes, group prims, deduplicate & merge hierarchies
  │           ├─ Deduplicate geometry, replace & optimize materials
  │           └─ Prune, cleanup bindings, compute extents
  │
  ├─ Main file references both payloads
  └─ Compose layers (properties, connection points, version metadata)
```

## Main Preset Steps (`gb300.json`)

| Step | Operation | Description |
|------|-----------|-------------|
| 1 | `pythonScript` | **Set Preset Directory** — Stores the preset folder path in stage metadata (`customLayerData`) so later steps can find companion presets like `gb300_process_ext_int.json` |
| 2 | `pythonScript` | **CAD Coordinate System Conversion** — Converts from CAD Y-forward coordinates to USD Z-up/X-forward using XformOps |
| 3 | `editStageMetrics` | **Set Stage Metrics** — Sets metersPerUnit=1.0, upAxis=Z, collapses transforms |
| 4 | `pythonScript` | **Duplicate Mesh Removal** — Uses Scene Optimizer's geometry analysis to find and remove coinciding/overlapping meshes within tolerance |
| 5 | `meshCleanup` | **Mesh Cleanup** — Merges vertices, contracts degenerate edges, removes degenerate faces, duplicate faces, and isolated vertices |
| 6 | `decimateMeshes` | **Mesh Decimation** — Error-bounded decimation (maxMeanError=0.0001) with pinned boundaries |
| 7 | `generateNormals` | **Generate Normals** — Regenerates normals with 60-degree sharpness angle |
| 8 | `computeExtents` | **Compute Extents** — Recomputes bounding box extents for all geometry |
| 9 | `removeSmallGeometry` | **Remove Small Geometry** — Removes geometry below a size threshold |
| 10 | `pythonScript` | **Create Occluder** — Creates reference bounding geometry used by the next step to determine which meshes are hidden inside the enclosure |
| 11 | `findHiddenMeshes` | **Find Hidden Meshes** — GPU-accelerated ray casting (10K grid resolution) that marks interior meshes as invisible using the occluder from step 10 |
| 12 | `pythonScript` | **Split Into Payloads** — Separates visible (external) and invisible (internal) meshes into `external.usd` and `internal.usd` payload files based on visibility state, then creates a main file that references both through USD payloads |
| 13 | `pythonScript` | **Process Payloads** — Discovers the generated payload files and applies `gb300_process_ext_int.json` to each one automatically |
| 14 | `pythonScript` | **Layer Composition** — Adds USD layers from a `layers/` subfolder (properties, connection points) as sublayers, and stamps version metadata (Scene Optimizer version, Asset Validator version, creation date) |

## Payload Processing Steps (`gb300_process_ext_int.json`)

Applied to each payload file (internal.usd and external.usd) by step 13 of the main preset:

| Step | Operation | Description |
|------|-----------|-------------|
| 1 | `splitMeshes` | **Split Meshes** — Splits meshes by GeomSubsets so they can be deduplicated (geom subsets are not currently supported by deduplication) |
| 2 | `removeSmallGeometry` | **Remove Small Geometry** — Removes geometry fragments below a size threshold |
| 3 | `pythonScript` | **Group Fan Lights** — Groups fan light prims under a new Xform for material assignment after mesh merging in step 5 |
| 4 | `pythonScript` | **Group Bezel Back Plates** — Groups bezel back plate prims under a new Xform for material assignment after mesh merging in step 5 |
| 5 | `pythonScript` | **Deduplicate & Merge Hierarchies** — Finds duplicate prim hierarchies by display name and merges their meshes into prototypes with instanceable references, reducing mesh count from ~27,300 to ~3,400. Includes mesh cleanup and normal regeneration as part of the merge. |
| 6 | `deduplicateGeometry` | **Deduplicate Geometry** — Mesh-level deduplication with 0.001 tolerance, considers deep transforms |
| 7 | `pythonScript` | **Material Replacement** — Replaces CAD-imported materials with standardized UsdPreviewSurface materials using template mapping and fallback strategies |
| 8 | `optimizeMaterials` | **Remove Unbound Materials** — Removes materials that are not bound to any geometry |
| 9 | `pruneLeaves` | **Prune Empty Leaves** — Removes empty leaf nodes from the hierarchy |
| 10 | `optimizePrimvars` | **Optimize Primvars** — Simplifies and removes unnecessary primvars |
| 11 | `pythonScript` | **Material Binding Cleanup** — Removes dangling material bindings and ensures MaterialBindingAPI schemas are correctly applied |
| 12 | `removeSmallGeometry` | **Final Small Geometry Removal** — Final pass to catch any remaining small fragments |
| 13 | `pruneLeaves` | **Final Prune** — Final cleanup of empty leaf nodes |
| 14 | `computeExtents` | **Compute Extents** — Final bounding box recomputation |
