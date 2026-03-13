// SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: MIT
// ============================================================================
// Scene Optimizer Processor Definitions
// Auto-generated from Kit Scene Optimizer API
// ============================================================================

const PROCESSORS = {

  boxClip: {
    name: "Box Clip",
    operation: "boxClip",
    category: "Utilities",
    description: "Clip meshes by a provided bounding box.",
    color: "#90A4AE",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes To Process", description: "Optional list of prim paths to consider" },
      clipBoxDef: { type: "select", default: 0, label: "Clip Box Definition", options: [{ value: 0, label: "Corners of Box" }, { value: 1, label: "Prim" }], description: "How the clip box is defined" },
      minX: { type: "number", default: 0.0, label: "min x", description: "Min x value" },
      minY: { type: "number", default: 0.0, label: "min y", description: "Min y value" },
      minZ: { type: "number", default: 0.0, label: "min z", description: "Min z value" },
      maxX: { type: "number", default: 0.0, label: "max x", description: "Max x value" },
      maxY: { type: "number", default: 0.0, label: "max y", description: "Max y value" },
      maxZ: { type: "number", default: 0.0, label: "max z", description: "Max z value" },
      clipBoxPrimPath: { type: "string", default: "", label: "Clip Box Prim", description: "Prim whose extents defines the clip box" },
      ignoreClipBoxSide: { type: "select", default: 0, label: "Ignore Clip Box Side", options: [{ value: 0, label: "None" }, { value: 1, label: "-X" }, { value: 2, label: "+X" }, { value: 3, label: "-Y" }, { value: 4, label: "+Y" }, { value: 5, label: "-Z" }, { value: 6, label: "+Z" }], description: "Optionally ignore one side of the clip box (extending it to infinity)" },
      partialIntersections: { type: "select", default: 0, label: "Partial Intersections", options: [{ value: 0, label: "Keep" }, { value: 1, label: "Cut Mesh" }, { value: 2, label: "Discard" }], description: "Keep or discard prims that partially intersect the clip box" },
    }
  },

  computeExtents: {
    name: "Compute Extents",
    operation: "computeExtents",
    category: "Finalization",
    description: "Compute and author extents for meshes. Processes all prims if no paths specified.",
    color: "#90A4AE",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes To Process", description: "Optional list of prim paths to consider" },
    }
  },

  decimateMeshes: {
    name: "Decimate Meshes",
    operation: "decimateMeshes",
    category: "Geometry",
    description: "Reduce polygon count on meshes by a target percentage or error threshold.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes to Decimate", description: "Optional list of prim paths/expressions to decimate" },
      reductionFactor: { type: "number", default: 50.0, label: "Reduce to Percentage", description: "Reduce to end result percentage from original vertex count, 0.0-100.0 values accepted. Set to 0 if using Maximum Mean Error." },
      maxMeanError: { type: "number", default: 0.0, label: "Maximum Mean Error", description: "Maximum mean error for the decimation, 0.0-100.0 values accepted. Set 0 to disable this option." },
      guideDecimation: { type: "select", default: 0, label: "Guide Decimation", options: [{ value: 0, label: "By normals" }, { value: 1, label: "By colors" }, { value: 2, label: "Off" }], description: "Guide Decimation by using Normals or Colors (if available)" },
      pinBoundaries: { type: "boolean", default: false, label: "Pin mesh boundaries", description: "Preserve the mesh boundaries" },
      allowCutAndGlue: { type: "boolean", default: false, label: "Topology Simplification", description: "Allow changes to mesh topology when decimating. Note that this will take more time" },
      cpuVertexCountThreshold: { type: "number", default: 100000, label: "CPU Vertex Threshold", description: "Use CPU Parallel algorithm if vertex count is greater than this value" },
      gpuVertexCountThreshold: { type: "number", default: 500000, label: "GPU Vertex Threshold", description: "Use GPU algorithm if vertex count is greater than this value" },
    }
  },

  deduplicateGeometry: {
    name: "Deduplicate Geometry",
    operation: "deduplicateGeometry",
    category: "Geometry",
    description: "Replace duplicate meshes with references/instances to a single mesh, reducing memory and VRAM usage.",
    color: "#9B8AFF",
    parameters: {
      meshPrimPaths: { type: "array", default: [], label: "Geometry to De-duplicate", description: "Optional list of prim paths to consider" },
      tolerance: { type: "number", default: 0.0010000000474974513, label: "Tolerance", description: "Acceptable point position change during deduplication. The value is a stage unit in worldspace" },
      duplicateMethod: { type: "select", default: 0, label: "Method", options: [{ value: 0, label: "Copy Values" }, { value: 1, label: "Reference" }, { value: 2, label: "Instanceable Reference" }, { value: 3, label: "Set Attribute" }], description: "Method used to conform meshes that are duplicates" },
      ignoreAttributes: { type: "string", default: "", label: "Ignore Attributes", description: "Optional list of attributes to ignore. This list can be explicit attributes, or if ending with a ':' can ignore namespaces." },
      fuzzy: { type: "boolean", default: false, label: "Fuzzy mode", description: "When enabled, equality comparison will be done with a tolerance" },
      allowScaling: { type: "boolean", default: false, label: "Allow Scaling", description: "When enabled, fuzzy comparison will factor out uniform scaling" },
      considerDeepTransforms: { type: "boolean", default: true, label: "Consider Deep Transforms", description: "Look for duplicates where the points values have been uniformly transformed" },
      useGpu: { type: "boolean", default: false, label: "Use GPU", description: "When enabled, mesh comparison is performed on the GPU. The GPU mode is only available in fuzzy mode" },
    }
  },

  diceMeshes: {
    name: "Dice Meshes",
    operation: "diceMeshes",
    category: "Geometry",
    description: "Dice meshes into a regular or irregular grid.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes To Process", description: "Optional list of prim paths to consider" },
      splitDices: { type: "boolean", default: false, label: "Split Dices", description: "Split diced meshes into separate prims" },
      gridType: { type: "select", default: 0, label: "Grid Type", options: [{ value: 0, label: "Regular" }, { value: 1, label: "Irregular" }], description: "The type of grid" },
      cutHeightsX: { type: "string", default: "", label: "Cut Heights X", description: "Cut heights in the X direction" },
      cutHeightsY: { type: "string", default: "", label: "Cut Heights Y", description: "Cut heights in the Y direction" },
      cutHeightsZ: { type: "string", default: "", label: "Cut Heights Z", description: "Cut heights in the Z direction" },
      gridCellX: { type: "number", default: 0.0, label: "Grid Cell X", description: "Grid Cell Height X" },
      gridCellY: { type: "number", default: 0.0, label: "Grid Cell Y", description: "Grid Cell Height Y" },
      gridCellZ: { type: "number", default: 0.0, label: "Grid Cell Z", description: "Grid Cell Height Z" },
      gridOriginX: { type: "number", default: 0.0, label: "Grid Origin X", description: "Grid Origin X" },
      gridOriginY: { type: "number", default: 0.0, label: "Grid Origin Y", description: "Grid Origin Y" },
      gridOriginZ: { type: "number", default: 0.0, label: "Grid Origin Z", description: "Grid Origin Z" },
      advancedSettings: { type: "boolean", default: false, label: "Advanced Settings", description: "Toggle advanced settings" },
      upVectorAx: { type: "number", default: 1.0, label: "Up-vector A x", description: "Up-vector X" },
      upVectorAy: { type: "number", default: 0.0, label: "Up-vector A y", description: "Up-vector X" },
      upVectorAz: { type: "number", default: 0.0, label: "Up-vector A z", description: "Up-vector X" },
      upVectorBx: { type: "number", default: 0.0, label: "Up-vector B x", description: "Up-vector Y" },
      upVectorBy: { type: "number", default: 1.0, label: "Up-vector B y", description: "Up-vector Y" },
      upVectorBz: { type: "number", default: 0.0, label: "Up-vector B z", description: "Up-vector Y" },
      upVectorCx: { type: "number", default: 0.0, label: "Up-vector C x", description: "Up-vector Z" },
      upVectorCy: { type: "number", default: 0.0, label: "Up-vector C y", description: "Up-vector Z" },
      upVectorCz: { type: "number", default: 1.0, label: "Up-vector C z", description: "Up-vector Z" },
    }
  },

  editStageMetrics: {
    name: "Edit Stage Metrics",
    operation: "editStageMetrics",
    category: "Stage Setup",
    description: "Change metersPerUnit and/or upAxis of the active edit layer. Transforms world-space attributes accordingly. Only affects prims in the active edit layer (external references/sublayers are untouched).",
    color: "#5C9CE5",
    parameters: {
      metersPerUnit: { type: "number", default: 0.01, label: "Meters Per Unit", description: "The stage's new meters per unit, where a value of 0.0 represents no change to the stage's meters per units" },
      upAxis: { type: "select", default: 0, label: "Up Axis", options: [{ value: 0, label: "None" }, { value: 1, label: "Y" }, { value: 2, label: "Z" }], description: "The stage's new up axis" },
      collapseXforms: { type: "boolean", default: false, label: "Collapse Xforms", description: "Collapse prim's xformOps into a single matrix when changing up axis" },
      ignoreKitCameras: { type: "boolean", default: true, label: "Ignore Kit Cameras", description: "Whether to ignore the special Kit viewport cameras (such as persp, front, top, right) when changing stage metrics.  Note: in UI mode the viewport applies its own correction to the viewport cameras, but in batch mode this should be disabled to ensure the cameras are corrected." },
    }
  },

  findCoincidingMeshes: {
    name: "Find Coincident Geometry",
    operation: "findCoincidingMeshes",
    category: "Geometry",
    description: "Find meshes that occupy the same positional space in a scene.",
    color: "#9B8AFF",
    parameters: {
      meshPrimPaths: { type: "array", default: [], label: "Meshes To Consider", description: "Optional list of prim paths to consider" },
      tolerance: { type: "number", default: 0.0010000000474974513, label: "Tolerance", description: "Tolerance value when comparing points values in world space" },
    }
  },

  findFlatHierarchies: {
    name: "Find Flat Hierarchies",
    operation: "findFlatHierarchies",
    category: "Analysis",
    description: "Finds prims that have more than a specified number of children.",
    color: "#64B5F6",
    parameters: {
      paths: { type: "array", default: [], label: "Paths", description: "Optional list of prim paths to consider" },
      maxChildren: { type: "number", default: 500, label: "Max Children", description: "The maximum number of children a prim can have until it is considered a flat hierarchy." },
      considerAllChildren: { type: "boolean", default: true, label: "Consider All Children", description: "Whether to consider all children or only active, loaded, defined, non-abstract children." },
    }
  },

  findHiddenMeshes: {
    name: "Find Hidden Meshes",
    operation: "findHiddenMeshes",
    category: "Geometry",
    description: "Find globally invisible meshes (occluded or hidden) and optionally remove them.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes used for visibility testing", description: "Meshes that are tested for visibility as well as considered as occluders" },
      gridResolution: { type: "number", default: 100.0, label: "Grid Sampling", description: "The spacing of the grid corresponds to the maximal gap size that is considered closed for occlusion culling" },
      action: { type: "select", default: 1, label: "Action", options: [{ value: 1, label: "Delete" }, { value: 2, label: "Deactivate" }, { value: 3, label: "Hide" }], description: "What to do with hidden meshes" },
      useGpu: { type: "boolean", default: false, label: "Use GPU", description: "Choose whether to use GPU or CPU algorithm" },
    }
  },

  fitPrimitives: {
    name: "Fit Primitives",
    operation: "fitPrimitives",
    category: "Geometry",
    description: "Replace meshes with fitted geometric primitives (sphere, cylinder, cone, cube).",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes to fit", description: "Optional list of prim paths to consider" },
      gpuFaceCountThreshold: { type: "number", default: 0, label: "GPU face count threshold", description: "For meshes with at least this many faces, use GPU algorithm.  A value of zero forces CPU." },
      vertexTolerance: { type: "number", default: 0.009999999776482582, label: "Vertex error tolerance", description: "Relative tolerance of RMS distance from fit vertices to primitive surface." },
      volumeTolerance: { type: "number", default: 0.009999999776482582, label: "Volume error tolerance", description: "Relative tolerance of volume between faces and the fitting primitive." },
      ignoreNonConstPrimvars: { type: "boolean", default: true, label: "Ignore non-const primvars", description: "If set, a mesh with non-constant primvars is allowed to be fit.  If replaced by a primitive, any non-constant primvars will be lost." },
      ignoreSubsets: { type: "boolean", default: true, label: "Ignore subsets", description: "If set, a mesh with subsets is allowed to be fit.  If replaced by a primitive, any subsets will be lost." },
      allowNegativeVolume: { type: "boolean", default: true, label: "Allow negative volume", description: "If set, a mesh with negative volume (inward-pointing normals) is allowed to be fit." },
      allowMissingEndcaps: { type: "boolean", default: true, label: "Allow missing endcaps", description: "If set, a cylinder, cone, or box mesh without endcaps is allowed to be fit." },
      fitSphere: { type: "boolean", default: true, label: "Fit sphere", description: "Attempt to fit a transformed sphere to selected meshes" },
      fitCylinder: { type: "boolean", default: true, label: "Fit cylinder", description: "Attempt to fit a transformed cylinder to selected meshes" },
      fitCone: { type: "boolean", default: true, label: "Fit cone", description: "Attempt to fit a transformed cone to selected meshes" },
      fitCube: { type: "boolean", default: true, label: "Fit cube", description: "Attempt to fit a transformed cube to selected meshes" },
    }
  },

  flattenHierarchy: {
    name: "Flatten Hierarchy",
    operation: "flattenHierarchy",
    category: "Hierarchy",
    description: "Remove redundant Xforms from a stage, to reduce prim count.",
    color: "#26C6A0",
    parameters: {
      paths: { type: "array", default: [], label: "Paths To Process", description: "Optional list of prim paths to consider" },
      identity: { type: "boolean", default: false, label: "Identity Only", description: "Only remove Xforms that do not contribute any transformation values to the hierarchy" },
    }
  },

  generateAtlasUVs: {
    name: "Auto UV Unwrap",
    operation: "generateAtlasUVs",
    category: "UVs",
    description: "Generates texture (UV) coordinates using AutoUV unwrap.",
    color: "#B57EDC",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes to generate UVs for", description: "Optional list of prim paths to consider" },
      distortionThreshold: { type: "number", default: 3.0, label: "Distortion Threshold", description: "Lower values reduce distortion but increase number of UV islands. Should be > 1." },
      enableAtlasPacking: { type: "boolean", default: true, label: "Enable Atlas Packing", description: "Enable atlas packing for AutoUV unwrap" },
      useWorldSpaceScales: { type: "boolean", default: true, label: "Use World Space Scales", description: "Scales UV islands to world space dimensions of the source mesh" },
      scaleFactor: { type: "number", default: 0.01, label: "Scale Factor", description: "Uniform scale factor to apply to UV islands to change texel density" },
      scaleUnits: { type: "string", default: "", label: "Scale Units", description: "Real world unit in which the scale factor is described" },
      overwriteExisting: { type: "boolean", default: true, label: "Overwrite Existing", description: "Overwrite existing UVs on the meshes selected for processing" },
    }
  },

  generateNormals: {
    name: "Generate Normals",
    operation: "generateNormals",
    category: "Utilities",
    description: "Generate normals for meshes with configurable sharpness and binding.",
    color: "#90A4AE",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes To Process", description: "Optional list of prim paths to consider" },
      sharpnessAngle: { type: "number", default: 60.0, label: "Sharpness Angle", description: "The absolute value of the dihedral angle at an edge above which the edge is considered sharp. The dihedral angle is measured in the range ]-180, 180] degrees with 0 being flat." },
      replaceExisting: { type: "boolean", default: true, label: "Replace Existing", description: "When enabled, any existing normals will be replaced" },
      binding: { type: "select", default: 0, label: "Add Normals to", options: [{ value: 0, label: "Corners" }, { value: 1, label: "Faces" }, { value: 2, label: "Vertices" }], description: "Type of normals to generate" },
      weightmode: { type: "select", default: 0, label: "Weighting", options: [{ value: 0, label: "Angle" }, { value: 1, label: "Area" }], description: "Weight each contribution to the final normal by angle or face area" },
      gpuThreshold: { type: "number", default: 500000, label: "GPU Threshold", description: "Use GPU algorithm if number of normals to generate is greater than this value" },
    }
  },

  generateProjectionUVs: {
    name: "Generate Projection UVs",
    operation: "generateProjectionUVs",
    category: "UVs",
    description: "Generate projection UVs (planar, spherical, cylindrical, triplanar, cube).",
    color: "#B57EDC",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes to generate UVs for", description: "Optional list of prim paths to consider" },
      preprojectionXform: { type: "array", default: [], label: "Preprojection Xform", description: "Preprojection Xform" },
      projectionType: { type: "select", default: 0, label: "Projection Type", options: [{ value: 0, label: "Planar" }, { value: 1, label: "Spherical" }, { value: 2, label: "Cylindrical" }, { value: 3, label: "Triplanar" }, { value: 4, label: "Cube" }], description: "Projection method for generating UVs" },
      useWorldSpaceScales: { type: "boolean", default: true, label: "Use World Space Scales", description: "Scale to world space dimensions before projection" },
      scaleFactor: { type: "number", default: 0.009999999776482582, label: "Scale Factor", description: "Uniform scale factor to apply to change UV coordinates texel density" },
      scaleUnits: { type: "string", default: "", label: "Scale Units", description: "Real world unit in which the scale factor is described" },
      overwriteExisting: { type: "boolean", default: true, label: "Overwrite Existing", description: "Overwrite existing UVs on the meshes selected for processing" },
    }
  },

  manifoldMeshes: {
    name: "Manifold Meshes",
    operation: "manifoldMeshes",
    category: "Geometry",
    description: "Convert meshes into watertight manifold meshes.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes To Process", description: "Optional list of prim paths to consider" },
    }
  },

  merge: {
    name: "Merge Static Meshes",
    operation: "merge",
    category: "Geometry",
    description: "Merge multiple static meshes sharing common properties into a single mesh, reducing prim count.",
    color: "#9B8AFF",
    parameters: {
      meshPrimPaths: { type: "array", default: [], label: "Static Meshes to Merge", description: "Optional list of prim paths to consider for merging" },
      considerMaterials: { type: "boolean", default: false, label: "Keep Materials Separate", description: "Whether separate mesh prims will be created for each material that can be merged. When off, meshes with differing materials can be merged under a single mesh prim using GeomSubsets for each material." },
      materialAlbedoAsVertexColors: { type: "boolean", default: false, label: "Compute Display Colors", description: "Set display color and opacity to values computed from the bound material" },
      originalGeomOption: { type: "select", default: 0, label: "Original Mesh Handling", options: [{ value: 0, label: "Ignore" }, { value: 1, label: "Delete" }, { value: 2, label: "Deactivate" }, { value: 3, label: "Hide" }], description: "What to do with any meshes in the original scene that were split or merged" },
      mergePoint: { type: "select", default: 0, label: "Merge Boundary", options: [{ value: 0, label: "Stage" }, { value: 7, label: "Root Prim" }, { value: 8, label: "Parent Prim" }, { value: 1, label: "Parent Xform" }, { value: 9, label: "Original Prim" }, { value: 2, label: "Kind: Assembly" }, { value: 3, label: "Kind: Group" }, { value: 4, label: "Kind: Component" }, { value: 5, label: "Kind: Model" }, { value: 6, label: "Kind: Subcomponent" }], description: "The boundary of where to merge meshes, for example, only merge meshes within a model" },
      rootPath: { type: "string", default: "", label: "Output Name", description: "The output name to use for newly created merged meshes" },
      considerAllAttributes: { type: "boolean", default: false, label: "Strict Attribute Mode", description: "When enabled all additional attributes on prims must match for them to be merged" },
      allowSingleMeshes: { type: "boolean", default: false, label: "Allow Single Meshes", description: "When enabled means a single mesh will still be run through the merge process" },
      spatialMode: { type: "select", default: 0, label: "Spatial Clustering Mode", options: [{ value: 0, label: "None" }, { value: 1, label: "Bounding Box" }, { value: 2, label: "Vertex Count" }], description: "Enable spatial clustering of meshes by choosing a clustering method" },
      spatialThreshold: { type: "number", default: 10.0, label: "Spatial Threshold", description: "Maximum distance at which to consider meshes neighbors" },
      spatialMaxSize: { type: "number", default: 0.0, label: "Spatial Max Size", description: "Maximum size that clustered meshes can be grouped in" },
      spatialVertexCount: { type: "number", default: 10000, label: "Spatial Vertex Count", description: "Maximum number of vertices that to cluster together" },
      treatAsPrimvars: { type: "string", default: "", label: "Treat As Primvars", description: "List of attribute names that can be merged as if they were constant primvars" },
      spatialDebug: { type: "boolean", default: false, label: "Spatial Debug Mode", description: "Enable debug color mode" },
    }
  },

  meshCleanup: {
    name: "Mesh Cleanup",
    operation: "meshCleanup",
    category: "Geometry",
    description: "Clean up meshes: merge close vertices, remove degenerate faces, fix topology, and remove isolated vertices.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes To Process", description: "Optional list of prim paths to consider" },
      mergeVertices: { type: "boolean", default: true, label: "Merge Vertices", description: "Merge vertices" },
      tolerance: { type: "number", default: 0.0, label: "Tolerance", description: "The tolerance (distance) apart for vertices to be considered equal" },
      mergeBoundaries: { type: "boolean", default: true, label: "Merge Boundaries", description: "Merge coincident boundary vertices" },
      mergeNeighbors: { type: "boolean", default: true, label: "Merge Neighbors", description: "Merge coincident vertices that are neighbors around some face" },
      contractDegenerateEdges: { type: "boolean", default: true, label: "Contract degenerate edges", description: "Merge consecutively repeated vertex references around faces" },
      removeDegenerateFaces: { type: "boolean", default: true, label: "Remove degenerate faces", description: "Remove faces with fewer than 3 distinct vertex references" },
      removeIsolatedVertices: { type: "boolean", default: true, label: "Remove isolated vertices", description: "Remove isolated vertices" },
      removeDuplicateFaces: { type: "boolean", default: true, label: "Remove duplicate (lamina) faces", description: "Remove duplicate (lamina) faces" },
      makeManifold: { type: "boolean", default: false, label: "Make Manifold", description: "Ensure the final result is a manifold mesh" },
    }
  },

  optimizeMaterials: {
    name: "Optimize Materials",
    operation: "optimizeMaterials",
    category: "Materials",
    description: "Deduplicate materials, convert to vertex colors, or remove unbound materials to reduce memory usage.",
    color: "#FF8A80",
    parameters: {
      materialPrimPaths: { type: "array", default: [], label: "Materials to Optimize", description: "Optional list of prim paths to consider" },
      optimizeMaterialsMode: { type: "select", default: 0, label: "Method", options: [{ value: 0, label: "Deduplicate" }, { value: 1, label: "Convert to color" }, { value: 2, label: "Remove unbound" }, { value: 3, label: "Deduplicate with primvars" }], description: "The material optimization to perform" },
      materialsPath: { type: "string", default: "/World/Looks", label: "Materials Path", description: "Path to create new Materials at" },
      analysisCheckPrimvars: { type: "boolean", default: true, label: "Include Duplicates with Primvars", description: "Whether to check for materials that can be deduplicated with primvars during analysis mode" },
    }
  },

  optimizePrimvars: {
    name: "Optimize Primvars",
    operation: "optimizePrimvars",
    category: "Optimization",
    description: "Optimize primvars by simplifying interpolation, indexing, flattening, or removing.",
    color: "#76B900",
    parameters: {
      paths: { type: "array", default: [], label: "Prim Paths", description: "A list of prim paths to consider" },
      primvars: { type: "array", default: [], label: "Primvar Names", description: "Optional comma-separated list of primvars to consider" },
      mode: { type: "select", default: 0, label: "Mode", options: [{ value: 0, label: "Ignore" }, { value: 1, label: "Index" }, { value: 2, label: "Index (Forced)" }, { value: 3, label: "Flatten" }, { value: 4, label: "Remove" }], description: "What to do with any matching primvars" },
      simplify: { type: "boolean", default: false, label: "Simplify", description: "If possible, find a simpler representation of a primvar (e.g. convert uniform to constant if all values match)" },
      removeIfBound: { type: "boolean", default: false, label: "Only Remove If Bound", description: "Only remove primvars if their prim has a material bound" },
      primvarPaths: { type: "array", default: [], label: "Primvar Paths", description: "Explicit full primvar paths to target" },
    }
  },

  optimizeSkelRoots: {
    name: "Optimize Skeleton Roots",
    operation: "optimizeSkelRoots",
    category: "Optimization",
    description: "Merge skeleton-attached meshes for faster GPU skinning and character playback.",
    color: "#76B900",
    parameters: {
    }
  },

  optimizeTimeSamples: {
    name: "Optimize Time Samples",
    operation: "optimizeTimeSamples",
    category: "Optimization",
    description: "Remove redundant time samples from attributes, optionally including interpolated keys.",
    color: "#76B900",
    parameters: {
      paths: { type: "array", default: [], label: "Prim Paths", description: "Optional list of prim paths to consider" },
      attributes: { type: "array", default: [], label: "Attributes", description: "If specified, only these attributes will be processed." },
      removeInterpolated: { type: "boolean", default: false, label: "Remove Interpolated", description: "Remove intermediate samples that can be linearly interpolated" },
      epsilonD: { type: "number", default: 1e-12, label: "Epsilon (Double)", description: "Threshold for which to consider double numbers equal" },
      epsilonF: { type: "number", default: 1e-06, label: "Epsilon (Float)", description: "Threshold for which to consider floating point numbers equal" },
      attributePaths: { type: "array", default: [], label: "Attribute Paths", description: "Internal argument to target explicit attributes for optimization" },
    }
  },

  organizePrototypes: {
    name: "Organize Prototypes",
    operation: "organizePrototypes",
    category: "Hierarchy",
    description: "Reparent internal scene-graph instance prototypes under a user-specified namespace.",
    color: "#26C6A0",
    parameters: {
      prototypesNamespace: { type: "string", default: "Prototypes", label: "Prototypes Namespace", description: "Namespace where prototypes will be reparented" },
      hierarchyLevels: { type: "number", default: 0, label: "Preserve Hierarchy Levels", description: "The number of the prototype's immediate ancestors to retain when reparenting." },
    }
  },

  pivot: {
    name: "Compute Pivot",
    operation: "pivot",
    category: "Hierarchy",
    description: "Set the pivot to the bounding box center of target prims (like center pivot in DCC tools).",
    color: "#26C6A0",
    parameters: {
      meshPrimPaths: { type: "array", default: [], label: "Prims To Process", description: "Optional list of prim paths or expressions to consider" },
      overwrite: { type: "boolean", default: false, label: "Overwrite Authored Pivots", description: "If enabled, overwrite existing authored pivot attributes." },
      applyTo: { type: "select", default: 0, label: "Apply To", options: [{ value: 0, label: "Meshes" }, { value: 1, label: "Meshes and Xforms" }], description: "What type of prims to apply a pivot to" },
      method: { type: "select", default: 0, label: "Method", options: [{ value: 0, label: "Weighted" }, { value: 1, label: "Bounding Box Center" }], description: "Method of determining the new pivot" },
    }
  },

  primitivesToMeshes: {
    name: "Primitives to Meshes",
    operation: "primitivesToMeshes",
    category: "Geometry",
    description: "Convert geometric primitives (sphere, cylinder, cone, cube) to mesh representations.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Primitives to convert", description: "Optional list of prim paths to consider" },
      convertSpheres: { type: "boolean", default: true, label: "Convert sphere primitives", description: "Whether or not to generate meshes from sphere prims." },
      sphereLongitudeDivisions: { type: "number", default: 32, label: "Longitude divisions", description: "The number of longitudinal divisions in which to divide spheres.  Must be at least 3." },
      sphereLatitudeDivisions: { type: "number", default: 16, label: "Latitude divisions", description: "The number of latitudinal divisions in which to divide spheres.  Must be at least 2." },
      convertCylinders: { type: "boolean", default: true, label: "Convert cylinder primitives", description: "Whether or not to generate meshes from cylinder prims." },
      cylinderWallDivisions: { type: "number", default: 32, label: "Wall divisions", description: "The number of divisions to make around the cylinder wall.  Must be at least 3." },
      cylinderLatitudeDivisions: { type: "number", default: 1, label: "Length divisions", description: "The number of end-to-end divisions to make along the cylinder.  Must be positive." },
      cylinderEndcaps: { type: "boolean", default: true, label: "Generate endcaps", description: "Whether or not to add endcaps to generated cylinder meshes." },
      convertCones: { type: "boolean", default: true, label: "Convert cone primitives", description: "Whether or not to generate meshes from cone prims." },
      coneSideDivisions: { type: "number", default: 64, label: "Side divisions", description: "The number of divisions to make around the side of the cone.  Must be at least 3." },
      coneLengthDivisions: { type: "number", default: 3, label: "Length divisions", description: "The number of divisions to make along the length of the cone.  Must be positive." },
      coneBases: { type: "boolean", default: true, label: "Generate endcaps", description: "Whether or not to add a base to generated cone meshes." },
      convertCubes: { type: "boolean", default: true, label: "Convert cube primitives", description: "Whether or not to generate meshes from cube prims." },
    }
  },

  pruneLeaves: {
    name: "Prune Leaves",
    operation: "pruneLeaves",
    category: "Cleanup",
    description: "Find and prune empty leaf grouping prims (e.g. Xform, Scope) from the stage.",
    color: "#FFB74D",
    parameters: {
      paths: { type: "array", default: [], label: "Prim Paths to Search", description: "Optional list of prim paths to consider" },
      pruneMode: { type: "select", default: 1, label: "Method", options: [{ value: 1, label: "Delete" }, { value: 2, label: "Deactivate" }, { value: 3, label: "Hide" }], description: "How to prune any leaf prims that are found" },
      filterInactive: { type: "boolean", default: false, label: "Filter Inactive Prims", description: "Do not consider inactive prims empty" },
    }
  },

  pythonScript: {
    name: "Python Script",
    operation: "pythonScript",
    category: "Utilities",
    description: "Execute a custom Python script.",
    color: "#90A4AE",
    parameters: {
      python: { type: "textarea", default: "cHJpbnQoIkhlbGxvIHdvcmxkISIp", label: "Python Script", description: "The Python script to execute." },
    }
  },

  remeshMeshes: {
    name: "Remesh Meshes",
    operation: "remeshMeshes",
    category: "Geometry",
    description: "Remesh geometry with controlled gradation and error tolerance.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes to Remesh", description: "Optional list of prim paths/expressions to remesh" },
      gradation: { type: "number", default: 0.0, label: "Gradation", description: "The gradation for the remesh, affecting how many triangles are generated. [Note: this parameter will likely be replaced by something else]" },
      maxError: { type: "number", default: 0.1, label: "Maximum Error", description: "Maximum error for the remesh." },
      gpuVertexCountThreshold: { type: "number", default: 500000, label: "GPU Vertex Threshold", description: "Use GPU algorithm if vertex count is greater than this value" },
    }
  },

  removeAttributes: {
    name: "Remove Attributes",
    operation: "removeAttributes",
    category: "Cleanup",
    description: "Remove attributes from prims.",
    color: "#FFB74D",
    parameters: {
      paths: { type: "array", default: [], label: "Prim Paths", description: "A list of prim paths to consider" },
      mode: { type: "select", default: 0, label: "Mode", options: [{ value: 0, label: "Remove" }, { value: 1, label: "Block" }], description: "What to do with matching attributes" },
      attributes: { type: "string", default: "", label: "Attributes", description: "A list of attributes or namespaces to remove" },
    }
  },

  removeSmallGeometry: {
    name: "Remove Small Geometry",
    operation: "removeSmallGeometry",
    category: "Geometry",
    description: "Identifies and removes small and/or degenerate geometry from a USD stage.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Paths", description: "Optional list of prim paths to consider" },
      removeMethod: { type: "select", default: 1, label: "Remove Method", options: [{ value: 1, label: "Delete" }, { value: 2, label: "Deactivate" }, { value: 3, label: "Hide" }], description: "Method that will be used to remove small geometry." },
      detectionMethod: { type: "select", default: 0, label: "Detection Method", options: [{ value: 0, label: "World Space" }, { value: 1, label: "Percentage" }], description: "Method that will be used for detecting small geometry.  - World Space: Small geometry is determine by checking the maximum size side of extent bounds against an absolute world space value.   - Percentage: Small geometry is determine by checking the maximum size side of the extent bounds against a percentage threshold of the scene's median extent size." },
      threshold: { type: "number", default: 0.0, label: "Threshold", description: "Threshold that represents the size at which extents are considered small (how this is compared depends on the detection method). Note: regardless of the detection method, a threshold of 0.0 will mean only degenerate geometry is removed." },
    }
  },

  splitMeshes: {
    name: "Split Meshes",
    operation: "splitMeshes",
    category: "Geometry",
    description: "Split meshes containing disjoint parts into separate mesh prims or GeomSubsets.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes to split", description: "Optional list of prim paths to consider" },
      splitOn: { type: "select", default: 0, label: "Split On", options: [{ value: 0, label: "Vertices" }, { value: 1, label: "Geom Subsets" }], description: "The method by which to detect disjoint meshes" },
      method: { type: "select", default: 0, label: "Output Method", options: [{ value: 0, label: "Geom Subsets" }, { value: 1, label: "Meshes" }], description: "How to express mesh subsets in the stage" },
      splitCollocatedPoints: { type: "boolean", default: false, label: "Split Collocated Points", description: "Should points that are collocated be considered part of a disjoint mesh" },
      originalGeomOption: { type: "select", default: 0, label: "Original Mesh Handling", options: [{ value: 0, label: "Ignore" }, { value: 1, label: "Delete" }, { value: 2, label: "Deactivate" }, { value: 3, label: "Hide" }], description: "What to do with any meshes in the original scene that were split or merged" },
      spatialMode: { type: "select", default: 0, label: "Spatial Clustering Mode", options: [{ value: 0, label: "None" }, { value: 1, label: "Bounding Box" }, { value: 2, label: "Vertex Count" }], description: "Enable spatial clustering of meshes by choosing a clustering method" },
      considerMaterials: { type: "boolean", default: false, label: "Keep Materials Separate", description: "Whether separate mesh prims will be created for each material that can be merged. When off, meshes with differing materials can be merged under a single mesh prim using GeomSubsets for each material." },
      mergePoint: { type: "select", default: 0, label: "Merge Boundary", options: [{ value: 0, label: "Stage" }, { value: 7, label: "Root Prim" }, { value: 8, label: "Parent Prim" }, { value: 1, label: "Parent Xform" }, { value: 9, label: "Original Prim" }, { value: 2, label: "Kind: Assembly" }, { value: 3, label: "Kind: Group" }, { value: 4, label: "Kind: Component" }, { value: 5, label: "Kind: Model" }, { value: 6, label: "Kind: Subcomponent" }], description: "The boundary of where to merge meshes, for example, only merge meshes within a model" },
      rootPath: { type: "string", default: "", label: "Output Name", description: "The output name to use for newly created merged meshes" },
      considerAllAttributes: { type: "boolean", default: false, label: "Strict Attribute Mode", description: "When enabled all additional attributes on prims must match for them to be merged" },
      spatialThreshold: { type: "number", default: 10.0, label: "Spatial Threshold", description: "Maximum distance at which to consider meshes neighbors" },
      spatialMaxSize: { type: "number", default: 0.0, label: "Spatial Max Size", description: "Maximum size that clustered meshes can be grouped in" },
      spatialVertexCount: { type: "number", default: 10000, label: "Spatial Vertex Count", description: "Maximum number of vertices that to cluster together" },
      treatAsPrimvars: { type: "string", default: "", label: "Treat As Primvars", description: "List of attribute names that can be merged as if they were constant primvars" },
      spatialDebug: { type: "boolean", default: false, label: "Spatial Debug Mode", description: "Enable debug color mode" },
      multiCluster: { type: "string", default: "", label: "Multi Cluster", description: "Multiple cluster configuration settings" },
    }
  },

  subdivideMeshes: {
    name: "Subdivide Meshes",
    operation: "subdivideMeshes",
    category: "Geometry",
    description: "Subdivide meshes using Catmull-Clark or Loop subdivision.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes to subdivide", description: "Optional list of prim paths to consider" },
      gpuFaceCountThreshold: { type: "number", default: 4000, label: "GPU face count threshold", description: "When a mesh will more than this number of faces after subdivision, use GPU algorithm" },
      faceCountLimit: { type: "number", default: 2000000, label: "Maximum face count", description: "If the subdivided mesh would have more than this number of faces, it will not be generated" },
      method: { type: "select", default: 0, label: "Subdivision Method", options: [{ value: 0, label: "Catmull-Clark" }, { value: 1, label: "Loop" }], description: "Which subdivision method to use" },
      iterationCount: { type: "number", default: 1, label: "Subdivision Iteration Count", description: "The number of times to subdivide" },
    }
  },

  triangulateMeshes: {
    name: "Triangulate Meshes",
    operation: "triangulateMeshes",
    category: "Geometry",
    description: "Convert mesh faces to triangles.",
    color: "#9B8AFF",
    parameters: {
      paths: { type: "array", default: [], label: "Meshes to triangulate", description: "Optional list of prim paths to consider" },
      gpuVertexCountThreshold: { type: "number", default: 1000000, label: "GPU vertex count threshold", description: "When a mesh has more than this number of vertices, use GPU algorithm" },
    }
  },

  utilityFunction: {
    name: "Utility Function",
    operation: "utilityFunction",
    category: "Utilities",
    description: "Run simple utility functions: deinstance, unbind materials, set instanceable, or flatten instances.",
    color: "#90A4AE",
    parameters: {
      primPaths: { type: "array", default: [], label: "Prim Paths", description: "A list of prim paths to consider" },
      function: { type: "select", default: 0, label: "Function", options: [{ value: 0, label: "Deinstance" }, { value: 2, label: "Unbind Materials" }, { value: 3, label: "Set Instanceable" }, { value: 4, label: "Flatten Instances" }], description: "The type of function to run" },
    }
  },

  // ==========================================================================
  // PYTHON LIBRARY PROCESSORS (AIF Pipeline Samples)
  // ==========================================================================

  python_remove_coinciding: {
    "name": "Remove Coinciding Meshes (Python)",
    "operation": "pythonScript",
    "category": "Python Library",
    "description": "Remove overlapping meshes using Scene Optimizer analysis",
    "color": "#FF7043",
    "pythonFile": "remove_coinciding_meshes.py",
    "parameters": {
        "tolerance": {
            "type": "number",
            "default": 0.001,
            "label": "Tolerance"
        }
    }
},

  python_validate_materials: {
    "name": "Validate Material Bindings (Python)",
    "operation": "pythonScript",
    "category": "Python Library",
    "description": "Fix MaterialBindingAPI schemas and remove dangling bindings",
    "color": "#FF7043",
    "pythonFile": "validate_fix_material_binding_api.py",
    "parameters": {}
},

  python_deduplicate_hierarchies: {
    "name": "Deduplicate Hierarchies (Python)",
    "operation": "pythonScript",
    "category": "Python Library",
    "description": "Deduplicate entire prim subtrees by display name",
    "color": "#FF7043",
    "pythonFile": "deduplicate_hierarchies_by_display_name.py",
    "parameters": {
        "use_payloads": {
            "type": "boolean",
            "default": false,
            "label": "Use Payloads"
        },
        "verbose": {
            "type": "boolean",
            "default": true,
            "label": "Verbose"
        },
        "debug_output": {
            "type": "string",
            "default": "",
            "label": "Debug Output"
        }
    }
},

  python_split_by_geom_subsets: {
    "name": "Split by Geom Subsets (Python)",
    "operation": "pythonScript",
    "category": "Python Library",
    "description": "Split non-composed meshes by Geom Subsets",
    "color": "#FF7043",
    "pythonFile": "split_non_composed_by_geom_subsets.py",
    "parameters": {}
},

  python_material_replacement: {
    "name": "Material Replacement (Python)",
    "operation": "pythonScript",
    "category": "Python Library",
    "description": "Replace CAD materials with standardized UsdPreviewSurface materials",
    "color": "#FF7043",
    "pythonFile": "material_replacement.py",
    "parameters": {
        "target_materials": {
            "type": "array",
            "default": [
                "slate_gray",
                "plastic"
            ],
            "label": "Target Materials"
        }
    }
},

  python_transform_stage: {
    "name": "Transform Stage (Python)",
    "operation": "pythonScript",
    "category": "Python Library",
    "description": "Apply transforms to asset root",
    "color": "#FF7043",
    "pythonFile": "transform_stage.py",
    "parameters": {
        "translate_x": {
            "type": "number",
            "default": 0,
            "label": "Translate X"
        },
        "translate_y": {
            "type": "number",
            "default": 0,
            "label": "Translate Y"
        },
        "translate_z": {
            "type": "number",
            "default": 0,
            "label": "Translate Z"
        },
        "rotate_x": {
            "type": "number",
            "default": 0,
            "label": "Rotate X"
        },
        "rotate_y": {
            "type": "number",
            "default": 0,
            "label": "Rotate Y"
        },
        "rotate_z": {
            "type": "number",
            "default": 0,
            "label": "Rotate Z"
        }
    }
},

  python_set_forward: {
    "name": "Set Forward Axis (Python)",
    "operation": "pythonScript",
    "category": "Python Library",
    "description": "Convert Y-forward to X-forward",
    "color": "#FF7043",
    "pythonFile": "set_forward.py",
    "parameters": {}
},

  python_add_layers: {
    "name": "Add Layers (Python)",
    "operation": "pythonScript",
    "category": "Python Library",
    "description": "Compose USD layers from 'layers/' subfolder",
    "color": "#FF7043",
    "pythonFile": "add_layers.py",
    "parameters": {}
},

  python_custom: {
    "name": "Custom Python Script",
    "operation": "pythonScript",
    "category": "Python Library",
    "description": "Write custom Python code to execute",
    "color": "#FF7043",
    "pythonCode": "",
    "parameters": {
        "code": {
            "type": "textarea",
            "default": "",
            "label": "Python Code"
        }
    }
},

};

// Category definitions
const CATEGORIES = [
  { id: "Stage Setup", color: "#5C9CE5", icon: "⚙️" },
  { id: "Geometry", color: "#9B8AFF", icon: "🔷" },
  { id: "UVs", color: "#B57EDC", icon: "🗺️" },
  { id: "Materials", color: "#FF8A80", icon: "🎨" },
  { id: "Optimization", color: "#76B900", icon: "⚡" },
  { id: "Hierarchy", color: "#26C6A0", icon: "🌳" },
  { id: "Cleanup", color: "#FFB74D", icon: "🧹" },
  { id: "Analysis", color: "#64B5F6", icon: "🔍" },
  { id: "Finalization", color: "#90A4AE", icon: "✅" },
  { id: "Utilities", color: "#90A4AE", icon: "🔧" },
  { id: "Python Library", color: "#FF7043", icon: "🐍" }
];

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { PROCESSORS, CATEGORIES };
}
