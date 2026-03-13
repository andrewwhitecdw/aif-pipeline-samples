# USD Metadata Attributes Tool - Enhanced Version

## Overview

`usd_add_metadata_attributes_usdex.py` is an forked version of the USD metadata attributes tool with added features:

- ✅ **Uses usd exchange python libraries instead of `usd-core`**
- ✅ **Asset Validator integration** with granular control over validation rules
- ✅ **Optional USD Exchange SDK support** for joint creation (experimental)
- ✅ **All features** from the original script (sensors, Wikidata, captions, physics, collisions, joints)


---

## Quick Start

### Installation

```bash
# Create virtual environment (recommended)
python -m venv usdex-env

# Activate virtual environment
# Windows:
usdex-env\Scripts\activate
# Linux/Mac:
source usdex-env/bin/activate

# Install USD Exchange SDK (optional but recommended for validation)
pip install usd-exchange[test]
```

**Note**: The `[test]` extra includes the Asset Validator.

### Basic Usage

```bash
# Add physics from JSON config
python usd_add_metadata_attributes_usdex.py scene.usda --config physics.json

# Add physics and validate
python usd_add_metadata_attributes_usdex.py scene.usda --config physics.json --validate

# Validate only specific categories
python usd_add_metadata_attributes_usdex.py scene.usda --config physics.json \
  --validate --validate-categories Basic Physics
```

---

## Key Features

### 1. Wildcard Pattern Matching 🎯

Match multiple prims with patterns:

```json
{
  "/World/Geometry/lock_??_mesh_01": {
    "collision": { "approximation": "convexHull" },
    "physics": { "mass": 0.5 }
  },
  "/World/Props/*/Handle": {
    "collision": { "approximation": "boundingCube" }
  },
  "/World/**/Sensors/*": {
    "sensor": { "type": "radar" }
  }
}
```

**Supported wildcards:**
- `*` - Matches any characters (except `/`)
- `?` - Matches single character
- `**` - Matches any path segments (including `/`)

**Examples:**
- `"/World/lock_??_mesh_01"` → Matches `lock_01_mesh_01`, `lock_02_mesh_01`, and others.
- `"/World/Geometry/lock_*"` → Matches all prims starting with `lock_`
- `"/World/**/Handles"` → Matches `Handles` at any depth

**Output:**
```
[INFO] Pattern '/World/Geometry/lock_??_obj_01/lock_??_mesh_01' matched 2 prim(s)
[OK] Added collision mesh to /World/Geometry/lock_01_obj_01/lock_01_mesh_01: convexHull
[OK] Added collision mesh to /World/Geometry/lock_02_obj_01/lock_02_mesh_01: convexHull
```

### 2. Asset Validator Integration 🔍

Run comprehensive validation on your USD files:

```bash
# Validate with all rules
python usd_add_metadata_attributes_usdex.py scene.usda --config physics.json --validate

# Validate specific categories
python usd_add_metadata_attributes_usdex.py scene.usda --config physics.json \
  --validate --validate-categories Basic Physics

# Verbose validation
python usd_add_metadata_attributes_usdex.py scene.usda --config physics.json \
  --validate --validate-verbose

# Disable specific rules
python usd_add_metadata_attributes_usdex.py scene.usda --config physics.json \
  --validate --validate-disable ManifoldChecker WeldChecker
```

**Available Categories:**
- **Basic** - Default USD checks (extents, references, metadata)
- **Physics** - Physics joints, rigid bodies, articulations, colliders
- **Geometry** - Mesh topology (manifolds, subdivision, primvars)
- **Material** - Material bindings, UsdPreviewSurface
- **Layer** - Layer specs, ASCII performance
- **Layout** - Hierarchy (default prim, over prims)
- **Other** - Skeleton, subset, light schemas
- **AtomicAsset** - Atomic asset requirements

**Example Output:**
```
================================================================================
RUNNING OMNIVERSE ASSET VALIDATOR
================================================================================

Validating: scene.usda

================================================================================
VALIDATION RESULTS
================================================================================

Asset: scene.usda
Total Issues: 0
  Errors: 0
  Failures: 0
  Warnings: 0

================================================================================
[OK] VALIDATION PASSED - No errors found!
================================================================================
```

### 3. Full Physics Support ⚙️

Complete physics authoring for Omniverse:

**Collision Meshes:**
```json
{
  "/World/Props/Box": {
    "collision": {
      "approximation": "convexHull",
      "enabled": true,
      "contact_offset": 0.02,
      "rest_offset": 0.0
    }
  }
}
```

**Supported collision types:**
- `convexHull` - Convex hull (recommended for dynamic objects)
- `convexDecomposition` - Multiple convex hulls (complex shapes)
- `meshSimplification` - Simplified mesh
- `boundingCube` - Bounding box (fast, for static objects)
- `boundingSphere` - Bounding sphere
- `convexMeshSimplification` - Convex hull of simplified mesh
- `sdf` - Signed Distance Field (requires PhysxSchema)
- `none` - Exact mesh (accurate but expensive)

**Physics Attributes:**
```json
{
  "/World/Props/Box": {
    "physics": {
      "mass": 5.0,
      "density": 1000.0,
      "centerofmass": [0, 0, 0.5],
      "diagonalinertia": [1, 1, 1],
      "principalaxes": [1, 0, 0, 0],
      "static_friction": 0.5,
      "dynamic_friction": 0.4,
      "restitution": 0.3
    }
  }
}
```

**Physics Joints:**
```json
{
  "_joints": [
    {
      "path": "/World/Joints/DoorHinge",
      "type": "revolute",
      "body0": "/World/Props/Door",
      "body1": "/World/Props/DoorFrame",
      "axis": "Y",
      "localPos0": [0, 0, 0],
      "localPos1": [0.8, 0, 1.0],
      "lower_limit": 0,
      "upper_limit": 90,
      "enabled": true
    }
  ]
}
```

**NEW: Coordinate Space Configuration**

Joints now support configurable coordinate spaces for position values:

```json
{
  "_joints": [
    {
      "coordinate_space": "local",   // Default - position relative to body
      "localPos0": [0.5, 0, 0]       // Only ONE position needed!
      // SDK computes localPos1 automatically
    },
    {
      "coordinate_space": "world",   // Position in world coordinates
      "localPos0": [100, 50, 25]     // World position - SDK computes both local positions
    },
    {
      "coordinate_space": "local",
      "localPos1": [0, 0, -0.5]      // Can use localPos1 instead of localPos0!
      // SDK computes localPos0 automatically
    }
  ]
}
```

**Important: Only provide ONE position!**
- The SDK only needs `localPos0` OR `localPos1` (not both)
- It automatically computes the other position
- Choose whichever is more convenient for your workflow

**When to use each:**
- **`"local"` (default)**: Position relative to body origin
  - Use with `Space.Body0` or `Space.Body1`
  - Example: "0.5 units along body's X axis"

- **`"world"`**: Position in world coordinates
  - Use with `Space.World`
  - Example: "Joint at world position (100, 50, 25)"
  - SDK handles all transformations automatically

**Supported joint types:**
- `revolute` - Rotational joint (hinge, door, wheel)
- `prismatic` - Sliding joint (drawer, piston)
- `fixed` - Rigid connection (welded)
- `spherical` - Ball-and-socket joint
- `distance` - Maintains fixed distance
- `D6` - 6 degrees of freedom (fully customizable)

**Applied API Schemas:**
- `PhysicsCollisionAPI` - Collision detection
- `PhysicsMeshCollisionAPI` - Mesh collision approximation
- `PhysxSDFMeshCollisionAPI` - SDF collision (when using `sdf`)
- `PhysicsMassAPI` - Mass properties
- `PhysicsRigidBodyAPI` - Rigid body dynamics
- `PhysicsRevoluteJoint`, `PhysicsPrismaticJoint`, and others - Standard USD Physics joint types
- `CollectionAPI` - Joint collections (optional for certain workflows)

### 4. All Original Features ✨

This enhanced version includes **all features** from the original `usd_add_metadata_attributes.py`:

- **Non-visual sensors** (radar, lidar, ultrasonic, camera, IMU, GPS)
- **Wikidata semantics** (semantic classification using Wikidata entity IDs)
- **Dense captions** (AI-generated or manual descriptions)
- **HOOPS migration** (automatic migration from Omniverse HOOPS metadata)

Refer to the main [METADATA_ATTRIBUTES_README.md](METADATA_ATTRIBUTES_README.md) for full documentation on these features.

---

## Installation Options

### Option 1: Minimal (Physics Only)

```bash
pip install usd-core
python usd_add_metadata_attributes_usdex.py scene.usda --config physics.json
```

**Includes:**
- ✅ Full physics support (collisions, joints, attributes)
- ✅ Wildcard pattern matching
- ✅ All sensor/metadata features
- ❌ No Asset Validator

### Option 2: Full (With Validation)

```bash
pip install usd-exchange[test]
python usd_add_metadata_attributes_usdex.py scene.usda --config physics.json --validate
```

**Includes:**
- ✅ Full physics support
- ✅ Wildcard pattern matching
- ✅ All sensor/metadata features
- ✅ Asset Validator integration

### Option 3: Using Omniverse Python

```bash
# Find Omniverse installation
# Windows: C:\Users\<user>\AppData\Local\ov\pkg\composer-VERSION\

# Use Omniverse Python
"<COMPOSER_PATH>/kit/python/python.exe" usd_add_metadata_attributes_usdex.py \
  scene.usda --config physics.json --validate
```

**Includes:**
- ✅ Everything (full Omniverse integration)

---

## Command-Line Reference

### Basic Commands

```bash
# Help
python usd_add_metadata_attributes_usdex.py --help

# Add from config
python usd_add_metadata_attributes_usdex.py <file.usd> --config <config.json>

# Save to different file
python usd_add_metadata_attributes_usdex.py <input.usd> --config <config.json> --output <output.usd>
```

### Validation Commands

```bash
# Validate with all rules
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json --validate

# Specific categories
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json \
  --validate --validate-categories Basic Physics

# Specific rules
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json \
  --validate --validate-rules ExtentsChecker PhysicsJointChecker

# Disable rules
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json \
  --validate --validate-disable ManifoldChecker WeldChecker

# Verbose output
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json \
  --validate --validate-verbose
```

### USD Exchange SDK Joints (Hybrid Approach)

```bash
# Use USD Exchange SDK for joints (with Omniverse patterns)
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json \
  --force-usdex-joints
```

**How it works**: The `--force-usdex-joints` flag uses USD Exchange SDK properly:
- ✅ Uses JointFrame with Space parameter (World, Body0, or Body1)
- ✅ Provides only ONE position - SDK computes the other
- ✅ No manual coordinate transformations needed
- ✅ Creates parent prims as `Scope` (not untyped)
- ✅ Applies `CollectionAPI` for certain workflows
- ✅ SDK validates bodies and emits errors if invalid

**Result**: Joints created with this flag now work correctly in Omniverse!

**Note**: The default behavior (without the flag) is still recommended as it is simpler and does not require the USD Exchange SDK dependency.

---

## Python API Usage

### Basic Example

```python
from pxr import Usd
from usd_add_metadata_attributes_usdex import (
    PhysicsCollisionManager,
    PhysicsJointManager,
    PhysicsAttributeManager,
    add_metadata_to_stage
)

# Open stage
stage = Usd.Stage.Open("scene.usda")

# Add collision
prim = stage.GetPrimAtPath("/World/Props/Box")
PhysicsCollisionManager.add_collision_mesh(prim, {
    'approximation': 'convexHull',
    'enabled': True
})

# Add physics attributes
PhysicsAttributeManager.add_physics_attributes(prim, {
    'mass': 5.0,
    'centerofmass': [0, 0, 0]
})

# Add joint
PhysicsJointManager.add_joint(stage, {
    'path': '/World/Joints/Hinge',
    'type': 'revolute',
    'body0': '/World/Props/Door',
    'body1': '/World/Props/Frame',
    'axis': 'Y',
    'lower_limit': 0,
    'upper_limit': 90
})

# Save
stage.Save()
```

### Batch Operations with Wildcards

```python
metadata_config = {
    "/World/Geometry/lock_??_mesh_01": {
        "collision": {"approximation": "convexHull"},
        "physics": {"mass": 0.5}
    },
    "_joints": [
        {
            "path": "/World/Joints/Hinge",
            "type": "revolute",
            "body0": "/World/Props/Door",
            "body1": "/World/Props/Frame",
            "axis": "Y",
            "lower_limit": 0,
            "upper_limit": 90
        }
    ]
}

results = add_metadata_to_stage(stage, metadata_config)
print(f"Patterns matched: {results['patterns_matched']}")
print(f"Physics added: {results['physics_added']}")
print(f"Collisions added: {results['collisions_added']}")
print(f"Joints added: {results['joints_added']}")

stage.Save()
```

### Asset Validation

```python
from usd_add_metadata_attributes_usdex import run_asset_validator

# All rules
run_asset_validator('scene.usda')

# Specific categories
run_asset_validator('scene.usda', categories=['Basic', 'Physics'])

# Specific rules
run_asset_validator('scene.usda', enable_rules=['ExtentsChecker'])

# Verbose
run_asset_validator('scene.usda', verbose=True)
```

---

## Configuration Examples

### Complete Example

```json
{
  "_comment": "Wildcard patterns for multiple prims",
  "/World/Geometry/lock_??_obj_01/lock_??_mesh_01": {
    "collision": {
      "approximation": "convexHull",
      "enabled": true,
      "contact_offset": 0.02
    },
    "physics": {
      "mass": 0.25,
      "centerofmass": [0, 0, 0],
      "static_friction": 0.5,
      "dynamic_friction": 0.4
    }
  },

  "_comment": "Specific prim paths",
  "/World/Geometry/toolbox_lid_01_obj_01/toolbox_lid_01_mesh_01": {
    "collision": {
      "approximation": "convexHull",
      "enabled": true
    },
    "physics": {
      "mass": 0.77,
      "centerofmass": [0, 0, 0]
    }
  },

  "/World/Environment/Floor": {
    "collision": {
      "approximation": "boundingCube",
      "enabled": true
    }
  },

  "_comment": "Physics joints",
  "_joints": [
    {
      "path": "/World/Joints/joint_toolbox_lid_00",
      "type": "revolute",
      "body0": "/World/Geometry/toolbox_lid_01_obj_01/toolbox_lid_01_mesh_01",
      "body1": "/World/Geometry/toolbox_box_00_obj_01/toolbox_box_00_mesh_01",
      "axis": "Y",
      "localPos0": [-0.25581986, 0.03833798, 0.026806],
      "localPos1": [0, 0, 0],
      "lower_limit": 0,
      "upper_limit": 120,
      "enabled": true
    },
    {
      "path": "/World/Joints/joint_toolbox_lock_00",
      "type": "revolute",
      "body0": "/World/Geometry/toolbox_lid_01_obj_01/toolbox_lid_01_mesh_01",
      "body1": "/World/Geometry/lock_01_obj_01/lock_01_mesh_01",
      "axis": "Y",
      "localPos0": [0.2257382, -0.124546014, 0.04442081],
      "localPos1": [0, 0, 0],
      "lower_limit": -80,
      "upper_limit": 0,
      "enabled": true
    }
  ]
}
```

### SDF Collision Example

```json
{
  "/World/Props/ComplexMesh": {
    "collision": {
      "approximation": "sdf",
      "enabled": true,
      "sdf_resolution": 256,
      "sdf_narrow_band_thickness": 0.1,
      "sdf_margin": 0.01
    },
    "physics": {
      "mass": 10.0
    }
  }
}
```

**Note**: SDF collision requires `PhysxSchema`. If not available, use `convexHull` instead.

---

## Validation Reference

### Common Validation Scenarios

**For Physics Assets:**
```bash
python usd_add_metadata_attributes_usdex.py toolbox.usd \
  --config toolbox_config.json \
  --validate --validate-categories Basic Physics
```

**For Visual Assets:**
```bash
python usd_add_metadata_attributes_usdex.py model.usd \
  --config model_config.json \
  --validate --validate-categories Basic Geometry Material
```

**Quick Check:**
```bash
python usd_add_metadata_attributes_usdex.py scene.usd \
  --config scene_config.json \
  --validate --validate-rules StageMetadataChecker DefaultPrimChecker ExtentsChecker
```

### Validation Categories

| Category | Rules | Use Case |
|----------|-------|----------|
| **Basic** | Extents, references, metadata, kind | Always include |
| **Physics** | Joints, rigid bodies, articulations | Physics-enabled assets |
| **Geometry** | Manifolds, subdivision, primvars | Visual meshes |
| **Material** | Material bindings, shaders | Materials/textures |
| **Layout** | Default prim, hierarchy | Scene organization |
| **Layer** | Layer specs, ASCII performance | USD file structure |
| **Other** | Skeleton, subsets, lights | Specialized checks |
| **AtomicAsset** | Paths, file types | Atomic assets |

### Important Physics Rules

- **JT.002** - Joint body0 and body1 targets must exist
- **JT.003** - Joint bodies must not have multiple targets
- **RB.003** - Rigid bodies must be UsdGeomXformable prims
- **RB.005** - Rigid bodies cannot be instanced
- **RB.006** - Rigid bodies cannot be nested (unless xformOp reset)
- **RB.009** - Rigid bodies must have no skew in transform
- **RB.COL.004** - Uniform scale required for certain colliders
- **JT.ART.002** - Articulation roots cannot be nested
- **JT.ART.003/004** - Articulation restrictions on kinematic/static bodies

---

## Comparison with Original Script

| Feature | Original (`usd_add_metadata_attributes.py`) | Enhanced (`usd_add_metadata_attributes_usdex.py`) |
|---------|---------------------------------------------|---------------------------------------------------|
| **Physics (collisions, joints, attributes)** | ✅ Full support | ✅ Full support (same implementation) |
| **Sensors (radar, lidar, and others)** | ✅ Yes | ✅ Yes |
| **Wikidata semantics** | ✅ Yes | ✅ Yes |
| **Dense captions** | ✅ Yes | ✅ Yes |
| **HOOPS migration** | ✅ Yes | ✅ Yes |
| **Wildcard pattern matching** | ❌ No | ✅ **NEW** |
| **Asset Validator integration** | ❌ No | ✅ **NEW** |
| **USD Exchange SDK joints (experimental)** | ❌ No | ✅ **NEW** (optional) |
| **Dependencies** | `usd-core` | `usd-core` (minimal)<br>`usd-exchange[test]` (full) |

**Recommendation**: Use the enhanced version for new projects to get wildcard matching and validation support.

---

## USD Exchange SDK Notes

### What Works

The USD Exchange SDK provides these functions for joint creation:
- `usdex.core.definePhysicsRevoluteJoint()` - Hinge joints
- `usdex.core.definePhysicsPrismaticJoint()` - Slider joints
- `usdex.core.definePhysicsSphericalJoint()` - Ball-and-socket joints
- `usdex.core.definePhysicsFixedJoint()` - Fixed connections

### What's Missing (Why We Don't Use It by Default)

The SDK's joint functions create **basic USD Physics** joints but omit **Omniverse-specific patterns**.

Here's a **real comparison** from the same toolbox joint:

#### ✅ Correct Output (Default Behavior)

```usda
def Scope "Joints"  // ✅ Properly typed as Scope
{
    def PhysicsRevoluteJoint "joint_toolbox_lock_00" (
        prepend apiSchemas = ["CollectionAPI:joint_toolbox_lock_00"]  // ✅ CollectionAPI
    )
    {
        rel collection:joint_toolbox_lock_00:includes = </World/.../lock_00_mesh_01>  // ✅ Collection
        uniform token physics:axis = "Y"
        rel physics:body0 = </World/.../lid_mesh_01>
        rel physics:body1 = </World/.../lock_00_mesh_01>
        point3f physics:localPos0 = (0.2257382, -0.124546014, 0.04442081)  // ✅ CORRECT PIVOT
        point3f physics:localPos1 = (0, 0, 0)
        float physics:lowerLimit = -80
        float physics:upperLimit = 0

    }
}
```

#### ✅ Correct Output with World-Space Approach (`--force-usdex-joints`)

```usda
def Scope "Joints"  // ✅ Properly typed as Scope (FIXED!)
{
    def PhysicsRevoluteJoint "joint_toolbox_lock_00" (
        prepend apiSchemas = ["CollectionAPI:joint_toolbox_lock_00"]  // ✅ CollectionAPI (FIXED!)
    )
    {
        rel collection:joint_toolbox_lock_00:includes = </World/.../lock_00_mesh_01>  // ✅ Collection (FIXED!)
        uniform token physics:axis = "Y"
        rel physics:body0 = </World/.../lid_mesh_01>
        rel physics:body1 = </World/.../lock_00_mesh_01>
        point3f physics:localPos0 = (0.2257382, -0.124546014, 0.04442081)  // ✅ CORRECT PIVOT (FIXED!)
        point3f physics:localPos1 = (0, 0, 0)  // ✅ CORRECT (FIXED!)
        float physics:lowerLimit = -80
        float physics:upperLimit = 0
    }
}
```

**Note**: With the world-space approach, `--force-usdex-joints` lets the SDK auto-compute positions correctly, producing identical results to the default implementation!

#### Comparison Table (World-Space JointFrame Approach)

| Issue | Default Implementation | USD Exchange SDK (World-Space) | Status |
|-------|----------------------|-------------------------------|--------|
| **Parent prim type** | `def Scope "Joints"` | `def Scope "Joints"` ✅ | ✅ **FIXED** |
| **CollectionAPI** | ✅ Applied | ✅ Applied | ✅ **FIXED** |
| **Collection relationship** | ✅ Created | ✅ Created | ✅ **FIXED** |
| **localPos0** | `(0.226, -0.125, 0.044)` | SDK auto-computes ✅ | ✅ **FIXED** |
| **localPos1** | `(0, 0, 0)` | SDK auto-computes ✅ | ✅ **FIXED** |
| **Quaternions** | Not present (or valid) | Removed if invalid ✅ | ✅ **FIXED** |
| **SDK Dependency** | ❌ None | ✅ Requires USD Exchange | - |
| **Implementation** | Direct creation | World-space transform | - |

**Result**: With the hybrid approach, `--force-usdex-joints` now produces **correct Omniverse joints** with:
1. ✅ Correct pivot positions at actual hinge locations
2. ✅ Objects rotate around correct points
3. ✅ No invalid quaternions
4. ✅ CollectionAPI properly applied
5. ✅ All custom attributes present
6. ✅ Parent prims are proper `Scope` types

**Both approaches now work correctly!** The default is still recommended for simplicity (no SDK dependency).

### Current Approach (Updated)

The enhanced script offers **two working approaches**:

#### Default (Recommended) ✅
Uses the original proven implementation (no SDK dependency):
- ✅ Full Omniverse compatibility
- ✅ `CollectionAPI` properly applied
- ✅ Correct pivot positions
- ✅ Valid USD Physics attributes
- ✅ No USD Exchange SDK required

#### USD Exchange SDK with World-Space Transform (Optional) ✅
Uses `--force-usdex-joints` flag with proper SDK pattern:
- ✅ Transforms local positions to world space
- ✅ SDK auto-computes correct local positions
- ✅ Minimal manual override (only if SDK fails)
- ✅ Manual addition of Omniverse patterns (CollectionAPI and others)
- ✅ Creates parent `Scope` prims
- ✅ Full Omniverse compatibility
- ⚠️ Requires USD Exchange SDK

**Both approaches produce correct output!** The default is recommended for simplicity.

---

## Troubleshooting

### Issue: "No module named 'usdex'"

**Solution**: USD Exchange SDK not installed
```bash
pip install usd-exchange
```

### Issue: "Asset Validator not available"

**Solution**: Install with `[test]` extra
```bash
pip install usd-exchange[test]
```

Or skip validation:
```bash
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json
# (Don't use --validate flag)
```

### Issue: "SDF collision requires PhysxSchema"

**Solution**: PhysxSchema not available in your USD build. Use `convexHull` instead:
```json
{
  "collision": {
    "approximation": "convexHull"  // Instead of "sdf"
  }
}
```

### Issue: "No prims found matching pattern"

**Solution**: Check your wildcard pattern
```json
{
  // ✅ Correct
  "/World/lock_??_mesh_01": { ... }

  // ❌ Wrong (missing leading /)
  "World/lock_??_mesh_01": { ... }
}
```

### Issue: Validation shows "Unknown category: Physics"

**Solution**: Check spelling (case-sensitive)
```bash
# ✅ Correct
--validate-categories Physics

# ❌ Wrong
--validate-categories physics
```

### Issue: Joints not working in Omniverse

**Status**: ✅ **FIXED** (as of latest update)

The `--force-usdex-joints` flag now uses a **hybrid approach** that fixes all issues:
- ✅ Correct pivot positions
- ✅ Parent prims are `Scope` types
- ✅ CollectionAPI applied
- ✅ Custom attributes present
- ✅ No invalid quaternions

**Both approaches now work correctly:**

```bash
# ✅ Default (no SDK dependency)
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json

# ✅ Hybrid SDK approach (requires USD Exchange SDK)
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json --force-usdex-joints
```

**Verification**: Check your output file. Correct joints will have:
- Parent `def Scope "Joints"` ✅
- `CollectionAPI` applied to each joint (optional) ✅
- Correct `localPos0` and `localPos1` values ✅
- Valid USD Physics relationships (body0, body1) ✅
- NO invalid quaternions ✅

**Previous Issue (now fixed)**: Earlier versions had wrong pivot positions when using `--force-usdex-joints`. This has been resolved with the hybrid approach that manually overrides SDK-calculated positions.

---

## Best Practices

### 1. Use Wildcards for Repeated Patterns

```json
{
  "/World/Geometry/lock_??_mesh_01": {
    "collision": { "approximation": "convexHull" }
  }
}
```

Instead of:
```json
{
  "/World/Geometry/lock_01_mesh_01": { ... },
  "/World/Geometry/lock_02_mesh_01": { ... },
  "/World/Geometry/lock_03_mesh_01": { ... }
}
```

### 2. Always Validate Physics Assets

```bash
python usd_add_metadata_attributes_usdex.py scene.usda --config config.json \
  --validate --validate-categories Basic Physics
```

### 3. Use Appropriate Collision Types

- **Dynamic objects** (falling, moving): `convexHull`
- **Static environment** (walls, floors): `boundingCube`
- **Complex concave objects**: `convexDecomposition`
- **High-quality contacts**: `sdf` (if PhysxSchema available)

### 4. Start with Basic Categories

```bash
--validate --validate-categories Basic
```

Then add domain-specific categories as needed.

### 5. Use Verbose Mode for Debugging

```bash
--validate --validate-verbose
```

---

## Performance Tips

1. **Batch operations** - Process multiple files in a script
2. **Use simple collision shapes** - `boundingCube` > `convexHull` > `convexDecomposition`
3. **Validate selectively** - Use specific categories instead of all rules
4. **Cache validation results** - Do not validate unchanged files

---

## Related Documentation

- [Main README (Original Features)](METADATA_ATTRIBUTES_README.md) - Sensors, Wikidata, captions, HOOPS migration
- [Setup Guide](SETUP_VENV_USDEX.md) - Virtual environment setup
- [Asset Validator Guide](ASSET_VALIDATOR_GUIDE.md) - Detailed validation documentation
- [USD Exchange SDK Limitations](USD_EXCHANGE_SDK_LIMITATIONS.md) - Why we do not use the SDK for joints
- [USD Exchange SDK Capabilities](USD_EXCHANGE_SDK_CAPABILITIES.md) - What the SDK does and does not provide
- [USD Exchange SDK Joint Issues](USD_EXCHANGE_SDK_JOINT_ISSUES.md) - Detailed explanation of joint problems

---

## References

- **USD Exchange SDK**: https://docs.nvidia.com/usd-exchange/
- **USD Exchange Samples**: https://github.com/NVIDIA-Omniverse/usd-exchange-samples
- **Asset Validator Rules**: https://docs.omniverse.nvidia.com/kit/docs/asset-validator/latest/source/python/docs/rules.html
- **Asset Validator API**: https://docs.omniverse.nvidia.com/kit/docs/asset-validator/latest/source/python/docs/api.html
- **OpenUSD Documentation**: https://openusd.org/

---

## Examples

Refer to the included example files:
- `metadata_config_example.json` - Complete configuration example with wildcards
- [Main README](METADATA_ATTRIBUTES_README.md) - Python API examples for all features

---

## License

SPDX-FileCopyrightText: Copyright (c) 2024 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: MIT

---

## Summary

✅ **Use this version for:**
- Wildcard pattern matching (batch operations on multiple prims)
- Asset Validator integration (automated validation)
- Production Omniverse workflows

✅ **Use the original version for:**
- Minimal dependencies (just `usd-core`)
- When you do not need wildcards or validation

**Both versions provide identical physics authoring** (joints, collisions, attributes) and are production-ready for Omniverse! 🎉
