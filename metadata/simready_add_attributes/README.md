# USD Metadata Attributes Tool

## Overview

This tool adds custom metadata attributes to USD prims, including:
- **Non-visual sensors** (radar, lidar, ultrasonic, camera, IMU, GPS)
- **Wikidata semantics** (semantic classification using Wikidata entity IDs)
- **Dense captions** (AI-generated or manual descriptions)
- **🆕 Automatic HOOPS migration** (migrates Omniverse HOOPS metadata to USD semantic schema)
- **Physics collision meshes** (convex hull, bounding box, sphere, mesh approximations)
- **Physics joints** (revolute, prismatic, fixed, spherical, distance, D6)

This is the USD equivalent of the Blender CORE_ArtistTools metadata system.

---

## Quick Start


### Installation

```bash
# Create virtual environment (optional)
python -m venv usdcore-env

# Activate virtual environment
# Windows:
usdcore-env\Scripts\activate
# Linux/Mac:
source usdcore-env/bin/activate

# Install USD Core
pip install usd-core
```

### Command Line Usage

```bash
# Add a radar sensor to a prim
python usd_add_metadata_attributes.py scene.usda \
    --add-sensor /World/Sensors/Radar radar

# Add Wikidata semantic classification (auto-migrates HOOPS if found on that prim)
python usd_add_metadata_attributes.py scene.usda \
    --add-wikidata /World/Car Q1420 "Automobile"

# Bulk: Migrate ALL HOOPS metadata in entire file (no need to specify each prim)
python usd_add_metadata_attributes.py scene.usda --migrate-hoops

# Add a caption
python usd_add_metadata_attributes.py scene.usda \
    --add-caption /World/Building "Modern office building with glass facade"

# Apply batch metadata from JSON config
python usd_add_metadata_attributes.py scene.usda \
    --config metadata_config_example.json

# Export metadata report
python usd_add_metadata_attributes.py scene.usda \
    --export-report metadata_report.json
```

### Test data

Included in the `/simready_example_files` have a before and after USD example with added attributes defined by `toolbox_attributes.json`.

```bash
python ./scripts/usd_add_metadata_attributes.py ./toolbox_test.usd --config ./configs/toolbox_attributes.json --migrate-hoops
```

### Python API Usage

```python
from pxr import Usd
from usd_add_metadata_attributes import (
    SensorAttributeManager,
    WikidataSemanticManager,
    DenseCaptionManager,
    PhysicsCollisionManager,
    PhysicsJointManager,
    PhysicsAttributeManager
)

# Open USD stage
stage = Usd.Stage.Open("scene.usda")

# Add sensor attributes
prim = stage.GetPrimAtPath("/World/Sensors/Radar")
SensorAttributeManager.add_sensor_attributes(
    prim,
    sensor_type="radar",
    sensor_config={
        'range': 200.0,
        'fov': 120.0,
        'frequency': 77.0
    }
)

# Add Wikidata semantics
prim = stage.GetPrimAtPath("/World/Car")
WikidataSemanticManager.add_wikidata_attributes(
    prim,
    wikidata_id="Q1420",
    label="Automobile",
    description="Wheeled motor vehicle for transportation"
)

# Add caption
prim = stage.GetPrimAtPath("/World/Building")
DenseCaptionManager.add_caption(
    prim,
    caption="Modern office building with glass facade",
    caption_type="manual",
    language="en"
)

# Add collision mesh
prim = stage.GetPrimAtPath("/World/Props/Box")
PhysicsCollisionManager.add_collision_mesh(
    prim,
    collision_config={
        'approximation': 'convexHull',
        'enabled': True,
        'contact_offset': 0.02
    }
)

# Add physics joint
PhysicsJointManager.add_joint(
    stage,
    joint_config={
        'path': '/World/Joints/Hinge',
        'type': 'revolute',
        'body0': '/World/Props/Door',
        'body1': '/World/Props/DoorFrame',
        'axis': 'Y',
        'lower_limit': 0,
        'upper_limit': 90
    }
)

# Save stage
stage.GetRootLayer().Save()
```

---

## Features

### 1. Non-Visual Sensors

Add sensor attributes to prims representing sensor hardware.

#### Supported Sensor Types

| Sensor Type | Description | Attributes |
|-------------|-------------|------------|
| **radar** | Radio Detection and Ranging | range, fov, frequency, threshold |
| **lidar** | Light Detection and Ranging | range, fov, channels, rotation_rate, points_per_second |
| **ultrasonic** | Ultrasonic proximity sensor | range, fov, frequency |
| **camera** | Visual camera sensor | resolution, fov, fps |
| **imu** | Inertial Measurement Unit | rate, axes |
| **gps** | Global Positioning System | rate, accuracy |

#### Example: Add Radar Sensor

```python
from usd_add_metadata_attributes import SensorAttributeManager

# Add radar with custom config
SensorAttributeManager.add_sensor_attributes(
    prim,
    sensor_type="radar",
    sensor_config={
        'range': 200.0,        # meters
        'fov': 120.0,          # degrees
        'frequency': 77.0,     # GHz
        'threshold': 0.5,      # detection threshold
        'enabled': True
    }
)

# Retrieve sensor attributes
sensor_attrs = SensorAttributeManager.get_sensor_attributes(prim)
print(f"Sensor type: {sensor_attrs['type']}")
print(f"Range: {sensor_attrs['range']} meters")
```

#### Attribute Namespace

All sensor attributes use the `simready:sensor:` namespace:
- `simready:sensor:type` - Sensor type (string)
- `simready:sensor:range` - Detection range (float)
- `simready:sensor:fieldOfView` - Field of view (float)
- `simready:sensor:enabled` - Enabled state (bool)
- And others.

---

### 2. Wikidata Semantics

Add semantic classification using Wikidata entity IDs. **Automatically migrates existing Omniverse HOOPS metadata** to the standard USD semantic schema.

#### What is Wikidata?

[Wikidata](https://www.wikidata.org/) is a free, collaborative knowledge base that provides unique IDs for entities (people, places, things, concepts).

**Example Wikidata IDs:**
- Q1420 - Automobile
- Q41176 - Building
- Q39297 - Radar
- Q193306 - Lidar
- Q47473 - Traffic light
- Q10884 - Tree

#### 🆕 Automatic HOOPS Migration (Per-Prim)

**The tool automatically migrates existing Omniverse HOOPS metadata** (`omni:hoops:metadata:Qcode` or `omni:hoops:metadata:QCode` - both case variations supported) to the USD semantic schema when adding Wikidata attributes to a specific prim. This happens transparently without any extra steps.

**How it works (per-prim):**
```python
# If a prim has existing HOOPS metadata:
# omni:hoops:metadata:Qcode = "Q1420"  (lowercase 'c')
# OR
# omni:hoops:metadata:QCode = "Q1420"  (capital 'C')

# When you add Wikidata to THAT prim...
WikidataSemanticManager.add_wikidata_attributes(
    prim,
    wikidata_id="Q999",  # This will be IGNORED
    label="New Label"    # This will be IGNORED
)

# The HOOPS data (Q1420) is automatically migrated instead!
# Output: "ℹ️  Auto-migrating HOOPS metadata on /World/Vehicle"
```

**When to use:**
- ✅ When working with individual prims
- ✅ When adding/updating Wikidata attributes
- ✅ When you want migration to happen automatically

**For bulk migration of entire files**, see [Standalone Migration](#standalone-migration-bulk-processing) below.

**Benefits:**
- ✅ No manual migration needed per-prim
- ✅ Preserves original HOOPS attributes by default
- ✅ Uses standard USD semantic schema
- ✅ Works with all USD tools

**Disable auto-migration if needed:**
```python
WikidataSemanticManager.add_wikidata_attributes(
    prim,
    wikidata_id="Q1420",
    label="Automobile",
    auto_migrate_hoops=False  # Disable automatic migration
)
```

#### Example: Add Wikidata Semantics

```python
from usd_add_metadata_attributes import WikidataSemanticManager

# Add Wikidata classification
WikidataSemanticManager.add_wikidata_attributes(
    prim,
    wikidata_id="Q1420",
    label="Automobile",
    description="Wheeled motor vehicle for transportation",
    category="vehicle"
)

# Retrieve Wikidata attributes
wikidata_attrs = WikidataSemanticManager.get_wikidata_attributes(prim)
print(f"Wikidata ID: {wikidata_attrs['id']}")
print(f"Label: {wikidata_attrs['label']}")
print(f"URL: {wikidata_attrs['url']}")
```

#### Search Wikidata (requires `requests` library)

```python
# Automatically search and add Wikidata semantics
WikidataSemanticManager.add_wikidata_from_search(prim, "automobile")
```

#### Standalone Migration (Bulk Processing)

**When to use this:** When you have a USD file with many prims containing HOOPS metadata and you want to migrate them all at once **without** calling `add_wikidata_attributes()` on each prim individually.

**Difference from auto-migration:**
- **Auto-migration**: Happens automatically when you add/update Wikidata on a specific prim
- **Bulk migration (`--migrate-hoops`)**: Processes the entire file, migrating ALL prims with HOOPS metadata in one operation

```bash
# Migrate all HOOPS metadata in entire file (preserves originals)
python usd_add_metadata_attributes.py scene.usda --migrate-hoops

# Migrate and remove original HOOPS attributes
python usd_add_metadata_attributes.py scene.usda --migrate-hoops --remove-hoops
```

Or in Python:
```python
from usd_add_metadata_attributes import migrate_hoops_metadata_batch

stage = Usd.Stage.Open("scene.usda")
results = migrate_hoops_metadata_batch(stage, preserve_original=True)
print(f"Migrated {results['migrated']} prims")
stage.Save()
```

#### Attribute Namespace (USD Semantic Schema)

Wikidata semantics use the **standard USD semantic schema pattern** for maximum compatibility:

**Applied API Schemas (Automatic):**
- `SemanticsLabelsAPI:wikidata_qcode` - **Automatically applied** when adding Q-codes
- `SemanticsLabelsAPI:wikidata_class` - **Automatically applied** when adding class labels

> 🔄 **Auto-Apply Feature**: API schemas are **automatically applied** when reading or writing semantic labels. This ensures USD files are always spec-compliant without requiring manual intervention. For batch processing of legacy files, use `--apply-schemas`.

**Primary Labels:**
- `semantics:labels:wikidata_qcode` - Q-codes as TokenArray
- `semantics:labels:wikidata_class` - Labels as TokenArray

**Semantic Parameters:**
- `semantic:wikidata_qcode:params:semanticData` - Q-code data (TokenArray)
- `semantic:wikidata_qcode:params:semanticType` - Type identifier (String)
- `semantic:wikidata_class:params:semanticData` - Label data (TokenArray)
- `semantic:wikidata_class:params:semanticType` - Type identifier (String)
- `semantic:wikidata_class:params:query` - Search query used (String, optional)

**Additional Metadata:**
- `simready:wikidata:description` - Description (String)
- `simready:wikidata:category` - Category (TokenArray)
- `simready:wikidata:url` - Wikidata URL (StringArray)

**Legacy HOOPS Attributes (preserved during migration):**
- `omni:hoops:metadata:Qcode` or `omni:hoops:metadata:QCode` - Original HOOPS Q-code (String, both case variations supported)
- `omni:hoops:metadata:label` - Original HOOPS label (String)
- `omni:hoops:metadata:description` - Original description (String)
- `omni:hoops:metadata:category` - Original category (String)

---

### 3. Dense Captions

Add descriptive text captions to prims.

#### Caption Types

- **manual** - Manually written caption
- **auto** - Automatically generated from prim properties
- **ai_generated** - Generated by AI model (BLIP, GPT-4-Vision, and others)

#### Example: Add Caption

```python
from usd_add_metadata_attributes import DenseCaptionManager

# Add simple caption
DenseCaptionManager.add_caption(
    prim,
    caption="Modern office building with glass facade and steel frame",
    caption_type="manual",
    language="en"
)

# Add AI-generated caption with confidence
DenseCaptionManager.add_caption(
    prim,
    caption="Contemporary commercial structure featuring extensive glazing",
    caption_type="ai_generated",
    confidence=0.92,
    model="GPT-4-Vision",
    language="en"
)

# Retrieve caption
caption_text = DenseCaptionManager.get_caption(prim)
print(f"Caption: {caption_text}")
```

#### Multiple Captions (Multi-language)

```python
# Add multiple captions (for example, different languages)
captions = [
    {
        "text": "Modern office building with glass facade",
        "type": "manual",
        "confidence": 1.0,
        "language": "en"
    },
    {
        "text": "Edificio de oficinas moderno con fachada de vidrio",
        "type": "manual",
        "confidence": 1.0,
        "language": "es"
    },
    {
        "text": "Bâtiment de bureaux moderne avec façade en verre",
        "type": "manual",
        "confidence": 1.0,
        "language": "fr"
    }
]

DenseCaptionManager.add_multiple_captions(prim, captions)

# Retrieve all captions
all_captions = DenseCaptionManager.get_all_captions(prim)
for caption in all_captions:
    print(f"[{caption['language']}] {caption['text']}")
```

#### Auto-Generate Captions

```python
# Generate caption from prim properties
caption = DenseCaptionManager.generate_caption_from_prim(prim)
DenseCaptionManager.add_caption(prim, caption, caption_type="auto")
```

#### Attribute Namespace

All caption attributes use the `simready:caption:` namespace:
- `simready:caption:text` - Caption text (string)
- `simready:caption:type` - Caption type (string)
- `simready:caption:confidence` - Confidence score 0-1 (float)
- `simready:caption:language` - Language code (string)
- `simready:caption:model` - AI model name (string)
- `simready:caption:timestamp` - Creation timestamp (string)

---

### 4. Physics Collision Meshes

Add collision mesh approximations to prims for physics simulations.

#### Collision Types

- **convexHull** - Convex hull approximation (recommended for most objects)
- **convexDecomposition** - Multiple convex hulls (better accuracy, higher cost)
- **meshSimplification** - Simplified mesh collision
- **boundingCube** - Axis-aligned bounding box (fast, approximate)
- **boundingSphere** - Bounding sphere (fast, very approximate)
- **convexMeshSimplification** - Convex hull of simplified mesh
- **sdf** - Signed Distance Field (PhysX-specific, high quality, requires PhysxSchema)
- **none** - Use exact mesh geometry (accurate, expensive)

#### Example: Add Collision Mesh

```python
from usd_add_metadata_attributes import PhysicsCollisionManager

# Add convex hull collision (recommended for dynamic objects)
PhysicsCollisionManager.add_collision_mesh(
    prim,
    collision_config={
        'approximation': 'convexHull',
        'enabled': True,
        'contact_offset': 0.02,  # Contact detection distance in meters
        'rest_offset': 0.0       # Resting contact distance in meters
    }
)

# Add bounding box collision (good for static objects like walls/floors)
PhysicsCollisionManager.add_collision_mesh(
    prim,
    collision_config={
        'approximation': 'boundingCube',
        'enabled': True
    }
)

# Add collision with group (for filtering collisions)
PhysicsCollisionManager.add_collision_mesh(
    prim,
    collision_config={
        'approximation': 'convexHull',
        'enabled': True,
        'collision_group': 'vehicle'
    }
)

# Disable collision (object passes through other objects)
PhysicsCollisionManager.add_collision_mesh(
    prim,
    collision_config={
        'enabled': False
    }
)

# Add SDF collision (high-quality, requires PhysX extensions)
PhysicsCollisionManager.add_collision_mesh(
    prim,
    collision_config={
        'approximation': 'sdf',
        'enabled': True,
        'sdf_resolution': 256,            # SDF voxel resolution
        'sdf_narrow_band_thickness': 0.1, # Narrow band thickness
        'sdf_margin': 0.01                # Margin around mesh
    }
)

# Retrieve collision configuration
collision_config = PhysicsCollisionManager.get_collision_mesh(prim)
if collision_config:
    print(f"Approximation: {collision_config['approximation']}")
    print(f"Enabled: {collision_config['enabled']}")
```

#### Applied API Schemas

When collision meshes are added, these USD Physics API schemas are applied:
- `PhysicsCollisionAPI` - Enables collision on the prim
- `PhysicsMeshCollisionAPI` - Specifies collision mesh approximation
- `PhysxSDFMeshCollisionAPI` - Applied when using SDF collision (requires PhysX extensions)

#### Collision Mesh Guidelines

**Convex Hull** - Best for:
- Simple objects (boxes, barrels, furniture)
- Dynamic objects that need to move/rotate
- Good balance of performance and accuracy

**Bounding Cube** - Best for:
- Static environment geometry (walls, floors, ceilings)
- Objects where exact shape does not matter
- Maximum performance

**Convex Decomposition** - Best for:
- Complex concave objects (L-shaped, hollow objects)
- When accuracy is critical
- Objects with holes or indentations

**SDF (Signed Distance Field)** - Best for:
- Complex meshes requiring high-quality contact generation
- Smooth collision response and contact normals
- Objects with intricate geometry
- When using NVIDIA PhysX in Omniverse
- Note: Requires PhysxSchema (NVIDIA PhysX USD extensions)

**None (Exact Mesh)** - Best for:
- Small, simple objects where exact collision is needed
- Objects that do not move
- When performance is not a concern

---

### 5. Physics Joints

Add physics joints to connect prims with constraints for articulated assemblies.

#### Joint Types

- **revolute** - Rotational joint (hinge, door, wheel axle)
- **prismatic** - Sliding joint (drawer, piston)
- **fixed** - Rigid connection (welded, no motion)
- **spherical** - Ball-and-socket joint (shoulder, camera gimbal)
- **distance** - Maintains fixed distance (rod, cable)
- **D6** - 6 degrees of freedom (fully customizable constraints)

#### Joint Creation Modes

Joints can be created in three modes:

1. **Hybrid Mode (Default)** - Both USD Physics schemas AND custom attributes
   - Creates typed physics prim (`PhysicsRevoluteJoint`, and others)
   - Includes standard USD Physics attributes (`physics:axis`, `physics:body0`, and others)
   - PLUS custom `pxr:usd:physics:*` attributes for Omniverse compatibility
   - PLUS `CollectionAPI` with collection relationship
   - **Maximum interoperability** - works with all USD Physics tools AND Omniverse

2. **USD Physics Schema Only** - Standard USD approach
   - Creates typed physics prim (`PhysicsRevoluteJoint`, and others)
   - Uses only standard USD Physics attributes
   - Maximum compatibility with standard USD Physics tools

3. **Custom Attributes Only** - Omniverse pattern with `CollectionAPI`
   - Creates `Xform` prim with custom `pxr:usd:physics:*` attributes
   - Includes `CollectionAPI` with collection relationship
   - Lightweight and follows Omniverse conventions
   - Set `use_usd_physics_schema=False` to use this mode

#### Automatic Parent Scope Creation

When creating joints, if the parent prims in the joint path do not exist, they are automatically created as `Scope` prims. This follows USD best practices for organizational hierarchy.

For example, if you create a joint at `/World/Joints/Hinges/DoorHinge` and `/World/Joints/Hinges` does not exist:
- `/World/Joints` will be created as a `Scope`
- `/World/Joints/Hinges` will be created as a `Scope`
- `/World/Joints/Hinges/DoorHinge` will be created as the joint (Xform or typed physics prim)

#### Example: Add Revolute Joint (Hinge)

```python
from usd_add_metadata_attributes import PhysicsJointManager

# Default mode - Hybrid (USD Physics schemas + custom attributes)
PhysicsJointManager.add_joint(
    stage,
    joint_config={
        'path': '/World/Joints/DoorHinge',       # Prim path for joint
        'type': 'revolute',                       # Joint type
        'body0': '/World/Props/Door',             # First body (moves)
        'body1': '/World/Props/DoorFrame',        # Second body (fixed)
        'axis': 'Y',                              # Rotation axis (X, Y, or Z)
        'localPos0': [0, 0, 0],                   # Joint position on body0
        'localPos1': [0.8, 0, 1.0],               # Joint position on body1
        'lower_limit': 0,                         # Min rotation angle (degrees)
        'upper_limit': 90,                        # Max rotation angle (degrees)
        'enabled': True                           # Joint is active
    }
)
# Creates: PhysicsRevoluteJoint with physics:* attributes + custom attributes + CollectionAPI

# Custom attributes only mode (lightweight)
PhysicsJointManager.add_joint(
    stage,
    joint_config={
        'path': '/World/Joints/DoorHinge',
        'type': 'revolute',
        'body0': '/World/Props/Door',
        'body1': '/World/Props/DoorFrame',
        'axis': 'Y',
        'lower_limit': 0,
        'upper_limit': 90
    },
    use_usd_physics_schema=False  # Omniverse pattern only
)
# Creates: Xform with custom pxr:usd:physics:* attributes + CollectionAPI
```

#### Example: Add Prismatic Joint (Slider)

```python
# Add slider joint for a drawer
PhysicsJointManager.add_joint(
    stage,
    joint_config={
        'path': '/World/Joints/DrawerSlider',
        'type': 'prismatic',
        'body0': '/World/Furniture/Drawer',
        'body1': '/World/Furniture/Cabinet',
        'axis': 'X',                     # Slide axis
        'lower_limit': 0,                # Closed position
        'upper_limit': 0.5,              # Fully extended (meters)
        'enabled': True
    }
)
```

#### Example: Add Fixed Joint (Rigid Connection)

```python
# Add fixed joint to attach handle to door
PhysicsJointManager.add_joint(
    stage,
    joint_config={
        'path': '/World/Joints/HandleFixed',
        'type': 'fixed',
        'body0': '/World/Props/DoorHandle',
        'body1': '/World/Props/Door',
        'localPos0': [0, 0, 0],
        'localPos1': [0.05, 0, 1.2]
    }
)
```

#### Example: Add Spherical Joint (Ball-and-Socket)

```python
# Add ball-and-socket joint for robotic arm
PhysicsJointManager.add_joint(
    stage,
    joint_config={
        'path': '/World/Joints/ShoulderJoint',
        'type': 'spherical',
        'body0': '/World/Robot/UpperArm',
        'body1': '/World/Robot/Torso',
        'localPos0': [0, 0, 0.2],
        'localPos1': [0.3, 0, 1.5]
    }
)
```

#### Example: Add Breakable Joint

```python
# Add joint that breaks under excessive force
PhysicsJointManager.add_joint(
    stage,
    joint_config={
        'path': '/World/Joints/BreakableConnection',
        'type': 'fixed',
        'body0': '/World/Props/Attachment',
        'body1': '/World/Props/Base',
        'break_force': 1000.0,    # Breaks above 1000N
        'break_torque': 50.0      # Breaks above 50 Nm
    }
)
```

#### Retrieve Joint Configuration

```python
# Get joint configuration
joint_config = PhysicsJointManager.get_joint(stage, '/World/Joints/DoorHinge')
if joint_config:
    print(f"Type: {joint_config['type']}")
    print(f"Body0: {joint_config['body0']}")
    print(f"Body1: {joint_config['body1']}")
    print(f"Axis: {joint_config.get('axis', 'N/A')}")
    print(f"Limits: {joint_config.get('lower_limit')} to {joint_config.get('upper_limit')}")
```

#### Joint Coordinate Systems

Joints use local coordinate systems:
- **localPos0** - Joint position in body0's local space
- **localPos1** - Joint position in body1's local space
- **localRot0** - Joint rotation in body0's local space (Euler angles in degrees)
- **localRot1** - Joint rotation in body1's local space (Euler angles in degrees)

#### Applied API Schemas and Patterns

**All Joints (All Modes):**
- `CollectionAPI:{joint_name}` - Collection API with instance name matching joint
- `collection:{joint_name}:includes` - Relationship pointing to body1
- Custom `pxr:usd:physics:*` attributes - For Omniverse compatibility

**When `use_usd_physics_schema=True` (Hybrid Mode):**
- `PhysicsRevoluteJoint` - For revolute joints
- `PhysicsPrismaticJoint` - For prismatic joints
- `PhysicsFixedJoint` - For fixed joints
- `PhysicsSphericalJoint` - For spherical joints
- `PhysicsDistanceJoint` - For distance joints
- `PhysicsJoint` - For D6 joints
- Standard USD Physics attributes (`physics:body0`, `physics:axis`, and others)

#### When to Use USD Physics Schema

**Use Custom Attributes Only (Default) When:**
- Working exclusively with Omniverse tools
- Want lightweight joint definitions
- Following Omniverse asset standards
- Prefer simpler USD files

**Use Hybrid Mode (`use_usd_physics_schema=True`) When:**
- Need compatibility with non-Omniverse USD Physics tools
- Working with multiple physics engines
- Building assets for distribution to unknown platforms
- Want maximum interoperability

---

## Batch Operations

### Using JSON Configuration

Create a JSON configuration file (see `metadata_config_example.json`):

```json
{
  "/World/Sensors/FrontRadar": {
    "sensor": {
      "type": "radar",
      "config": {
        "range": 200.0,
        "fov": 120.0,
        "frequency": 77.0
      }
    },
    "caption": "Front-facing radar sensor",
    "wikidata": {
      "id": "Q39297",
      "label": "Radar"
    }
  },
  "/World/Vehicle/Sedan": {
    "wikidata": {
      "id": "Q1420",
      "label": "Automobile"
    },
    "caption": "Blue sedan with four doors",
    "collision": {
      "approximation": "convexHull",
      "enabled": true
    },
    "physics": {
      "mass": 1500.0,
      "centerofmass": [0, 0, 0.5]
    }
  },
  "/World/Environment/Floor": {
    "collision": {
      "approximation": "boundingCube",
      "enabled": true
    }
  },
  "_joints": [
    {
      "_comment": "Revolute joint for door",
      "path": "/World/Joints/DoorHinge",
      "type": "revolute",
      "body0": "/World/Props/Door",
      "body1": "/World/Props/DoorFrame",
      "axis": "Y",
      "lower_limit": 0,
      "upper_limit": 90
    }
  ]
}
```

Apply the configuration:

```bash
python usd_add_metadata_attributes.py scene.usda --config metadata_config.json
```

### Programmatic Batch Operations

```python
from usd_add_metadata_attributes import add_metadata_to_stage

metadata_config = {
    "/World/Sensors/Radar": {
        "sensor": {"type": "radar", "config": {"range": 200.0}},
        "caption": "Front radar sensor"
    },
    "/World/Car": {
        "wikidata": {"id": "Q1420", "label": "Automobile"},
        "caption": "Blue sedan",
        "collision": {"approximation": "convexHull", "enabled": True},
        "physics": {"mass": 1500.0}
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
print(f"Added {results['sensors_added']} sensors")
print(f"Added {results['wikidata_added']} Wikidata semantics")
print(f"Added {results['captions_added']} captions")
print(f"Added {results['physics_added']} physics attributes")
print(f"Added {results['collisions_added']} collision meshes")
print(f"Added {results['joints_added']} physics joints")
```

---

## Export Metadata Report

Generate a JSON report of all metadata in a USD file:

```bash
python usd_add_metadata_attributes.py scene.usda --export-report metadata_report.json
```

The report includes:
- All prims with sensor attributes
- All prims with Wikidata semantics
- All prims with captions
- All prims with physics attributes
- All prims with collision meshes
- All physics joints

---

## Integration with Omniverse

### In Omniverse Script Editor

```python
import omni.usd
from usd_add_metadata_attributes import (
    SensorAttributeManager,
    WikidataSemanticManager,
    DenseCaptionManager
)

# Get current stage
usd_context = omni.usd.get_context()
stage = usd_context.get_stage()

# Get selected prim
selection = usd_context.get_selection()
selected_paths = selection.get_selected_prim_paths()

if selected_paths:
    prim = stage.GetPrimAtPath(selected_paths[0])

    # Add metadata to selected prim
    SensorAttributeManager.add_sensor_attributes(prim, "radar")
    WikidataSemanticManager.add_wikidata_attributes(prim, "Q39297", "Radar")
    DenseCaptionManager.add_caption(prim, "Front-facing radar sensor")

    print(f"✓ Added metadata to {prim.GetPath()}")
```

---

## Use Cases

### Autonomous Vehicle Simulation

```python
# Add sensor suite to vehicle
vehicle_prim = stage.GetPrimAtPath("/World/Vehicles/EgoVehicle")

# Classify vehicle with Wikidata
WikidataSemanticManager.add_wikidata_attributes(
    vehicle_prim, "Q1420", "Automobile"
)

# Add sensors
sensors = [
    ("/World/Vehicles/EgoVehicle/Sensors/FrontRadar", "radar"),
    ("/World/Vehicles/EgoVehicle/Sensors/RoofLidar", "lidar"),
    ("/World/Vehicles/EgoVehicle/Sensors/FrontCamera", "camera"),
    ("/World/Vehicles/EgoVehicle/Sensors/IMU", "imu"),
    ("/World/Vehicles/EgoVehicle/Sensors/GPS", "gps")
]

for sensor_path, sensor_type in sensors:
    sensor_prim = stage.GetPrimAtPath(sensor_path)
    if sensor_prim and sensor_prim.IsValid():
        SensorAttributeManager.add_sensor_attributes(sensor_prim, sensor_type)
```

### Scene Understanding / Dataset Annotation

```python
# Add dense captions and semantics to scene objects
scene_objects = [
    ("/World/Buildings/Office_01", "Q41176", "Modern glass office building"),
    ("/World/Trees/Oak_01", "Q10884", "Mature oak tree with dense foliage"),
    ("/World/Infrastructure/TrafficLight_01", "Q47473", "Standard traffic signal"),
    ("/World/Characters/Pedestrian_01", "Q516", "Adult pedestrian walking")
]

for prim_path, wikidata_id, caption in scene_objects:
    prim = stage.GetPrimAtPath(prim_path)
    if prim and prim.IsValid():
        WikidataSemanticManager.add_wikidata_from_search(prim, wikidata_id)
        DenseCaptionManager.add_caption(prim, caption)
```

### AI Training Data Generation

```python
# Generate captions for all meshes in scene
for prim in stage.Traverse():
    if prim.IsA(UsdGeom.Mesh):
        # Auto-generate caption from properties
        caption = DenseCaptionManager.generate_caption_from_prim(prim)
        DenseCaptionManager.add_caption(
            prim,
            caption,
            caption_type="auto"
        )
```

### Migrating from Omniverse HOOPS

```python
# Open a USD file with existing HOOPS metadata
stage = Usd.Stage.Open("omniverse_scene.usda")

# ============================================================================
# Method 1: Per-Prim Auto-Migration (when adding/updating Wikidata)
# ============================================================================
# Use this when you are actively working with specific prims
prim = stage.GetPrimAtPath("/World/Vehicle")
# If prim has omni:hoops:metadata:Qcode or QCode, it will auto-migrate
# (both case variations are supported)
WikidataSemanticManager.add_wikidata_attributes(
    prim,
    wikidata_id="placeholder",  # Will be replaced with HOOPS data if found
    label="placeholder"          # Will be replaced with HOOPS label if found
)
# Output: "ℹ️  Auto-migrating HOOPS metadata on /World/Vehicle"

# ============================================================================
# Method 2: Bulk Migration (entire file at once)
# ============================================================================
# Use this when you want to migrate ALL HOOPS metadata in one operation
# without calling add_wikidata_attributes() on each prim
from usd_add_metadata_attributes import migrate_hoops_metadata_batch

results = migrate_hoops_metadata_batch(
    stage,
    preserve_original=True  # Keep original HOOPS attributes
)
print(f"✓ Migrated {results['migrated']} prims")
print(f"⊘ Skipped {results['skipped']} prims (already had semantic labels)")

stage.Save()

# ============================================================================
# After migration (either method), all prims will have standard USD schema:
# ============================================================================
# semantics:labels:wikidata_qcode = ["Q1420"]
# semantics:labels:wikidata_class = ["Automobile"]
# semantic:wikidata_qcode:params:semanticData = ["Q1420"]
# semantic:wikidata_qcode:params:semanticType = "wikidata_qcode"
# etc.
```

---

## Attribute Inspection

### View Attributes in USD

You can view the custom attributes in any USD viewer:

```bash
# View in usdview
usdview scene.usda

# Or inspect with usdcat
usdcat scene.usda | grep "simready:"
```

### Query in Python

```python
# Get all prims with sensors
sensors = []
for prim in stage.Traverse():
    sensor_attrs = SensorAttributeManager.get_sensor_attributes(prim)
    if sensor_attrs:
        sensors.append((prim.GetPath(), sensor_attrs))

# Get all prims with Wikidata semantics (using API schema)
semantics = []
for prim in stage.Traverse():
    # Check if prim has SemanticsLabelsAPI applied
    if prim.HasAPI("SemanticsLabelsAPI", "wikidata_qcode"):
        wikidata_attrs = WikidataSemanticManager.get_wikidata_attributes(prim)
        if wikidata_attrs:
            semantics.append((prim.GetPath(), wikidata_attrs))

# Alternative: Get all prims with Wikidata semantics (by checking attributes)
semantics_alt = []
for prim in stage.Traverse():
    wikidata_attrs = WikidataSemanticManager.get_wikidata_attributes(prim)
    if wikidata_attrs:
        semantics_alt.append((prim.GetPath(), wikidata_attrs))

# Get all prims with captions
captions = []
for prim in stage.Traverse():
    caption = DenseCaptionManager.get_caption(prim)
    if caption:
        captions.append((prim.GetPath(), caption))
```

---

## Blender Add-on Comparison

| Feature | Blender Add-on | USD Tool | Status |
|---------|---------------|----------|--------|
| Sensor attributes | ✅ Custom properties | ✅ USD attributes | ✅ Complete |
| Wikidata semantics | ✅ Wikidata search API | ✅ Wikidata search API | ✅ Complete |
| Dense captions | ✅ Text properties | ✅ USD attributes | ✅ Complete |
| Multi-language | ✅ Supported | ✅ Supported | ✅ Complete |
| AI integration | ✅ BLIP model | ✅ Extensible | ✅ Complete |
| Batch operations | ✅ Blender operators | ✅ JSON config | ✅ Complete |
| Export reports | ✅ JSON export | ✅ JSON export | ✅ Complete |

---

## Dependencies

### Required
- `pxr` (USD Python bindings)

### Optional
- `requests` - For Wikidata search functionality
  ```bash
  pip install requests
  ```

---

## Best Practices

### 1. Use Consistent Namespaces
All custom attributes use the `simready:` namespace to avoid conflicts with standard USD attributes.

### 2. Validate Wikidata IDs
Ensure Wikidata IDs are valid (start with 'Q' for entities or 'P' for properties):
```python
# Good
WikidataSemanticManager.add_wikidata_attributes(prim, "Q1420", "Automobile")

# Bad (invalid ID format)
WikidataSemanticManager.add_wikidata_attributes(prim, "1420", "Automobile")
```

### 3. Include Confidence Scores for AI Captions
When using AI-generated captions, always include confidence scores:
```python
DenseCaptionManager.add_caption(
    prim,
    caption="AI-generated description",
    caption_type="ai_generated",
    confidence=0.88,
    model="BLIP-2"
)
```

### 4. Use Batch Operations for Multiple Prims
When adding metadata to many prims, use JSON config or batch functions for efficiency.

### 5. Export Reports for Documentation
Generate metadata reports for documentation and validation:
```bash
python usd_add_metadata_attributes.py scene.usda --export-report metadata_report.json
```

---

## API Schema Auto-Application

### Overview

**API schemas are automatically applied** when reading or writing Wikidata semantic labels. This ensures your USD files are always spec-compliant according to USD requirements.

### How It Works

#### 1. Automatic on Write
```python
# Schemas automatically applied when adding Wikidata metadata
WikidataSemanticManager.add_wikidata_attributes(prim, "Q1420", "Motor vehicle")
# ✓ SemanticsLabelsAPI:wikidata_qcode applied
# ✓ SemanticsLabelsAPI:wikidata_class applied
```

#### 2. Automatic on Read
```python
# Schemas automatically applied when reading (if missing)
data = WikidataSemanticManager.get_wikidata_attributes(prim)
# ✓ Any missing schemas are silently applied
```

### Why This Matters

From the USD specification:
> "When properties from an API schema are present on a prim, the corresponding API schema must be explicitly applied to that prim."

This feature ensures your files are **always compliant** without manual intervention.

### Batch Processing Legacy Files

For files created **before API schema support** or by **other tools**, use the batch flag:

```bash
# Apply schemas to all prims in file
python usd_add_metadata_attributes.py old_file.usda --apply-schemas

# Verbose output to see what was fixed
python usd_add_metadata_attributes.py old_file.usda --apply-schemas -v
```

### Benefits

| Feature | Without Auto-Apply | With Auto-Apply |
|---------|-------------------|-----------------|
| **Spec Compliance** | Manual, error-prone | Automatic, guaranteed |
| **User Action** | Must remember flag | Transparent |
| **Legacy Files** | Break | Auto-fixed on access |
| **Performance** | Same | Same (negligible overhead) |

### Advanced: Disable Auto-Apply

If you need to disable this feature (rare):

```python
# Skip automatic schema application
data = WikidataSemanticManager.get_wikidata_attributes(
    prim,
    auto_apply_schemas=False  # Not recommended
)
```

---

## Troubleshooting

### Issue: Attributes not showing in USD viewer
**Solution:** Ensure you are using the correct namespace (`simready:sensor:` and others) and that the stage is saved.

### Issue: Wikidata search not working
**Solution:** Install `requests` library: `pip install requests`

### Issue: Attributes lost after stage reload
**Solution:** Make sure to save the stage after adding attributes:
```python
stage.GetRootLayer().Save()
```

### Issue: HOOPS metadata not migrating
**Solution:**
- Verify HOOPS attributes exist: `omni:hoops:metadata:Qcode` or `omni:hoops:metadata:QCode`
- **Note:** Both case variations are supported (lowercase 'c' and capital 'C')
- Check that `auto_migrate_hoops=True` (default)
- If semantic labels already exist, migration is skipped (does not overwrite)
- Use `--migrate-hoops` flag with `--verbose` for detailed diagnostics
- Try: `python usd_add_metadata_attributes.py file.usda --migrate-hoops --verbose`

### Issue: Want to use provided data instead of HOOPS
**Solution:** Disable auto-migration:
```python
WikidataSemanticManager.add_wikidata_attributes(
    prim,
    wikidata_id="Q1420",
    label="Automobile",
    auto_migrate_hoops=False  # Disable automatic HOOPS migration
)
```

---

## Future Enhancements

- [ ] Integration with AI vision models (BLIP, CLIP, GPT-4-Vision)
- [ ] Automatic Wikidata classification from geometry
- [ ] Multi-modal caption generation (geometry + texture + context)
- [ ] Sensor visualization in Omniverse viewport
- [ ] Validation rules for sensor placement
- [ ] Export to standard ML dataset formats

---

## Examples

See:
- `metadata_config_example.json` - Complete JSON configuration example
- Test the tool with provided examples

---

## License

SPDX-FileCopyrightText: Copyright (c) 2024 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
SPDX-License-Identifier: MIT
