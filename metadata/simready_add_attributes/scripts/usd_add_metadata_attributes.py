# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
USD Metadata Attribute Manager

This tool adds custom metadata attributes to USD prims, including:
- Non-visual sensors (radar, lidar, ultrasonic, etc.)
- Wikidata semantics (semantic classification via Wikidata IDs)
- Dense captions (AI-generated or manual descriptions)

Based on Blender CORE_ArtistTools structure, adapted for USD.

Usage:
    python usd_add_metadata_attributes.py scene.usda

    # Or in Python:
    from usd_add_metadata_attributes import add_sensor_attributes
    stage = Usd.Stage.Open("scene.usda")
    add_sensor_attributes(stage, "/World/Sensors/Radar", sensor_type="radar")

Author: SimReady Team (USD Migration)
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Union
from pxr import Usd, UsdGeom, UsdPhysics, Sdf, Gf

# Try to import PhysX schema (optional, for SDF collision support)
try:
    from pxr import PhysxSchema
    PHYSX_AVAILABLE = True
except ImportError:
    PHYSX_AVAILABLE = False


# ============================================================================
# SENSOR DEFINITIONS (from SimReady standards)
# ============================================================================

SENSOR_TYPES = {
    'radar': {
        'display_name': 'Radar Sensor',
        'description': 'Radio Detection and Ranging sensor',
        'default_range': 200.0,  # meters
        'default_fov': 120.0,     # degrees
        'default_frequency': 77.0  # GHz
    },
    'lidar': {
        'display_name': 'LiDAR Sensor',
        'description': 'Light Detection and Ranging sensor',
        'default_range': 100.0,   # meters
        'default_fov': 360.0,     # degrees
        'default_channels': 64    # vertical channels
    },
    'ultrasonic': {
        'display_name': 'Ultrasonic Sensor',
        'description': 'Ultrasonic proximity sensor',
        'default_range': 5.0,     # meters
        'default_fov': 60.0,      # degrees
        'default_frequency': 40.0  # kHz
    },
    'camera': {
        'display_name': 'Camera Sensor',
        'description': 'Visual camera sensor',
        'default_resolution': [1920, 1080],
        'default_fov': 90.0,      # degrees
        'default_fps': 30
    },
    'imu': {
        'display_name': 'IMU Sensor',
        'description': 'Inertial Measurement Unit',
        'default_rate': 100.0,    # Hz
        'default_axes': 6         # 3-axis accel + 3-axis gyro
    },
    'gps': {
        'display_name': 'GPS Sensor',
        'description': 'Global Positioning System sensor',
        'default_rate': 10.0,     # Hz
        'default_accuracy': 2.5   # meters
    }
}


# ============================================================================
# SENSOR ATTRIBUTE MANAGEMENT
# ============================================================================

class SensorAttributeManager:
    """Manage non-visual sensor attributes on USD prims"""

    # Custom attribute namespace for sensors
    SENSOR_NAMESPACE = "simready:sensor"

    @staticmethod
    def add_sensor_attributes(prim: Usd.Prim, sensor_type: str,
                             sensor_config: Optional[Dict] = None) -> bool:
        """
        Add sensor attributes to a USD prim.

        Args:
            prim: USD prim to add sensor attributes to
            sensor_type: Type of sensor (radar, lidar, ultrasonic, etc.)
            sensor_config: Optional configuration dictionary

        Returns:
            True if successful, False otherwise
        """
        if sensor_type not in SENSOR_TYPES:
            print(f"Error: Unknown sensor type '{sensor_type}'")
            print(f"Available types: {list(SENSOR_TYPES.keys())}")
            return False

        sensor_info = SENSOR_TYPES[sensor_type]

        # Use provided config or defaults
        config = sensor_config or {}

        # Add sensor type attribute (Token for better performance)
        type_attr = prim.CreateAttribute(
            f"{SensorAttributeManager.SENSOR_NAMESPACE}:type",
            Sdf.ValueTypeNames.Token
        )
        type_attr.Set(sensor_type)
        type_attr.SetDocumentation("Type of non-visual sensor")
        type_attr.SetDisplayName("Sensor Type")
        type_attr.SetMetadata("allowedTokens", list(SENSOR_TYPES.keys()))

        # Add display name
        name_attr = prim.CreateAttribute(
            f"{SensorAttributeManager.SENSOR_NAMESPACE}:displayName",
            Sdf.ValueTypeNames.String
        )
        name_attr.Set(sensor_info['display_name'])

        # Add description
        desc_attr = prim.CreateAttribute(
            f"{SensorAttributeManager.SENSOR_NAMESPACE}:description",
            Sdf.ValueTypeNames.String
        )
        desc_attr.Set(sensor_info['description'])

        # Add sensor-specific attributes
        if sensor_type == 'radar':
            SensorAttributeManager._add_radar_attributes(prim, config, sensor_info)
        elif sensor_type == 'lidar':
            SensorAttributeManager._add_lidar_attributes(prim, config, sensor_info)
        elif sensor_type == 'ultrasonic':
            SensorAttributeManager._add_ultrasonic_attributes(prim, config, sensor_info)
        elif sensor_type == 'camera':
            SensorAttributeManager._add_camera_attributes(prim, config, sensor_info)
        elif sensor_type == 'imu':
            SensorAttributeManager._add_imu_attributes(prim, config, sensor_info)
        elif sensor_type == 'gps':
            SensorAttributeManager._add_gps_attributes(prim, config, sensor_info)

        # Add enabled state
        enabled_attr = prim.CreateAttribute(
            f"{SensorAttributeManager.SENSOR_NAMESPACE}:enabled",
            Sdf.ValueTypeNames.Bool
        )
        enabled_attr.Set(config.get('enabled', True))

        print(f"[OK] Added {sensor_type} sensor attributes to {prim.GetPath()}")
        return True

    @staticmethod
    def _add_radar_attributes(prim: Usd.Prim, config: Dict, defaults: Dict):
        """Add radar-specific attributes"""
        ns = SensorAttributeManager.SENSOR_NAMESPACE

        # Range
        range_attr = prim.CreateAttribute(f"{ns}:range", Sdf.ValueTypeNames.Float)
        range_attr.Set(config.get('range', defaults['default_range']))

        # Field of view
        fov_attr = prim.CreateAttribute(f"{ns}:fieldOfView", Sdf.ValueTypeNames.Float)
        fov_attr.Set(config.get('fov', defaults['default_fov']))

        # Frequency
        freq_attr = prim.CreateAttribute(f"{ns}:frequency", Sdf.ValueTypeNames.Float)
        freq_attr.Set(config.get('frequency', defaults['default_frequency']))

        # Detection threshold
        threshold_attr = prim.CreateAttribute(f"{ns}:detectionThreshold", Sdf.ValueTypeNames.Float)
        threshold_attr.Set(config.get('threshold', 0.5))

    @staticmethod
    def _add_lidar_attributes(prim: Usd.Prim, config: Dict, defaults: Dict):
        """Add LiDAR-specific attributes"""
        ns = SensorAttributeManager.SENSOR_NAMESPACE

        # Range
        range_attr = prim.CreateAttribute(f"{ns}:range", Sdf.ValueTypeNames.Float)
        range_attr.Set(config.get('range', defaults['default_range']))

        # Field of view
        fov_attr = prim.CreateAttribute(f"{ns}:fieldOfView", Sdf.ValueTypeNames.Float)
        fov_attr.Set(config.get('fov', defaults['default_fov']))

        # Channels
        channels_attr = prim.CreateAttribute(f"{ns}:channels", Sdf.ValueTypeNames.Int)
        channels_attr.Set(config.get('channels', defaults['default_channels']))

        # Rotation rate
        rotation_attr = prim.CreateAttribute(f"{ns}:rotationRate", Sdf.ValueTypeNames.Float)
        rotation_attr.Set(config.get('rotation_rate', 10.0))  # Hz

        # Points per second
        pps_attr = prim.CreateAttribute(f"{ns}:pointsPerSecond", Sdf.ValueTypeNames.Int)
        pps_attr.Set(config.get('points_per_second', 100000))

    @staticmethod
    def _add_ultrasonic_attributes(prim: Usd.Prim, config: Dict, defaults: Dict):
        """Add ultrasonic-specific attributes"""
        ns = SensorAttributeManager.SENSOR_NAMESPACE

        # Range
        range_attr = prim.CreateAttribute(f"{ns}:range", Sdf.ValueTypeNames.Float)
        range_attr.Set(config.get('range', defaults['default_range']))

        # Field of view
        fov_attr = prim.CreateAttribute(f"{ns}:fieldOfView", Sdf.ValueTypeNames.Float)
        fov_attr.Set(config.get('fov', defaults['default_fov']))

        # Frequency
        freq_attr = prim.CreateAttribute(f"{ns}:frequency", Sdf.ValueTypeNames.Float)
        freq_attr.Set(config.get('frequency', defaults['default_frequency']))

    @staticmethod
    def _add_camera_attributes(prim: Usd.Prim, config: Dict, defaults: Dict):
        """Add camera-specific attributes"""
        ns = SensorAttributeManager.SENSOR_NAMESPACE

        # Resolution
        res_attr = prim.CreateAttribute(f"{ns}:resolution", Sdf.ValueTypeNames.Int2)
        resolution = config.get('resolution', defaults['default_resolution'])
        res_attr.Set(Gf.Vec2i(resolution[0], resolution[1]))

        # Field of view
        fov_attr = prim.CreateAttribute(f"{ns}:fieldOfView", Sdf.ValueTypeNames.Float)
        fov_attr.Set(config.get('fov', defaults['default_fov']))

        # FPS
        fps_attr = prim.CreateAttribute(f"{ns}:fps", Sdf.ValueTypeNames.Int)
        fps_attr.Set(config.get('fps', defaults['default_fps']))

    @staticmethod
    def _add_imu_attributes(prim: Usd.Prim, config: Dict, defaults: Dict):
        """Add IMU-specific attributes"""
        ns = SensorAttributeManager.SENSOR_NAMESPACE

        # Update rate
        rate_attr = prim.CreateAttribute(f"{ns}:updateRate", Sdf.ValueTypeNames.Float)
        rate_attr.Set(config.get('rate', defaults['default_rate']))

        # Axes
        axes_attr = prim.CreateAttribute(f"{ns}:axes", Sdf.ValueTypeNames.Int)
        axes_attr.Set(config.get('axes', defaults['default_axes']))

    @staticmethod
    def _add_gps_attributes(prim: Usd.Prim, config: Dict, defaults: Dict):
        """Add GPS-specific attributes"""
        ns = SensorAttributeManager.SENSOR_NAMESPACE

        # Update rate
        rate_attr = prim.CreateAttribute(f"{ns}:updateRate", Sdf.ValueTypeNames.Float)
        rate_attr.Set(config.get('rate', defaults['default_rate']))

        # Accuracy
        accuracy_attr = prim.CreateAttribute(f"{ns}:accuracy", Sdf.ValueTypeNames.Float)
        accuracy_attr.Set(config.get('accuracy', defaults['default_accuracy']))

    @staticmethod
    def get_sensor_attributes(prim: Usd.Prim) -> Optional[Dict]:
        """
        Get sensor attributes from a prim.

        Returns:
            Dictionary of sensor attributes or None if not a sensor
        """
        ns = SensorAttributeManager.SENSOR_NAMESPACE
        type_attr = prim.GetAttribute(f"{ns}:type")

        if not type_attr:
            return None

        sensor_type = type_attr.Get()
        if not sensor_type:
            return None

        # Collect all sensor attributes
        attributes = {'type': sensor_type}

        for attr in prim.GetAttributes():
            attr_name = attr.GetName()
            if attr_name.startswith(f"{ns}:"):
                # Remove namespace prefix
                key = attr_name.replace(f"{ns}:", "")
                attributes[key] = attr.Get()

        return attributes


# ============================================================================
# PHYSICS COLLISION MESHES
# ============================================================================

class PhysicsCollisionManager:
    """
    Manage physics collision meshes on USD prims using UsdPhysics API.

    Supports various collision approximations:
    - convexHull: Convex hull approximation (good for most objects)
    - convexDecomposition: Multiple convex hulls (better accuracy)
    - meshSimplification: Simplified mesh
    - boundingCube: Axis-aligned bounding box
    - boundingSphere: Bounding sphere
    - convexMeshSimplification: Convex hull of simplified mesh
    - sdf: Signed Distance Field (PhysX, high quality, requires PhysxSchema)
    - none: Use the actual mesh geometry (most accurate, slowest)
    """

    @staticmethod
    def add_collision_mesh(prim: Usd.Prim, collision_config: Dict) -> bool:
        """
        Add collision mesh to a USD prim.

        Supported collision types:
        - convexHull: Convex hull approximation (default)
        - convexDecomposition: Decompose into multiple convex hulls
        - meshSimplification: Simplified mesh collision
        - boundingCube: Bounding box collision
        - boundingSphere: Sphere collision
        - convexMeshSimplification: Convex hull of simplified mesh
        - sdf: Signed Distance Field (PhysX-specific, high quality)
        - none: Use original mesh (exact collision, more expensive)

        Args:
            prim: USD prim to add collision to
            collision_config: Configuration dictionary with:
                - approximation: Type of collision approximation (str)
                - enabled: Whether collision is enabled (bool, default True)
                - contact_offset: Contact offset in meters (float, optional)
                - rest_offset: Rest offset in meters (float, optional)
                - collision_group: Collision group name (str, optional)

        Returns:
            True if successful, False otherwise
        """
        approximation = collision_config.get('approximation', 'convexHull')
        enabled = collision_config.get('enabled', True)

        # Valid approximation types
        valid_approximations = [
            'convexHull',
            'convexDecomposition',
            'meshSimplification',
            'boundingCube',
            'boundingSphere',
            'convexMeshSimplification',
            'sdf',
            'none'
        ]

        if approximation not in valid_approximations:
            print(f"  [WARNING]  Warning: Invalid collision approximation '{approximation}'. Valid types: {valid_approximations}")
            return False

        # Check if SDF is requested but PhysX schema is not available
        if approximation == 'sdf' and not PHYSX_AVAILABLE:
            print(f"  [ERROR] Error: SDF collision requires PhysxSchema (NVIDIA PhysX USD extensions)")
            print(f"  [ERROR] PhysxSchema is not available in this USD build")
            print(f"  [ERROR] Prim: {prim.GetPath()}")
            print(f"  [ERROR] Try using 'convexHull' or 'boundingCube' instead")
            return False

        try:
            # Apply PhysicsCollisionAPI to enable collision
            if not prim.HasAPI("PhysicsCollisionAPI"):
                prim.ApplyAPI("PhysicsCollisionAPI")

            # Set collision enabled/disabled
            collision_api = UsdPhysics.CollisionAPI(prim)
            collision_api.CreateCollisionEnabledAttr().Set(enabled)

            # Apply mesh-specific collision API if needed
            if approximation == 'sdf':
                # SDF uses PhysX-specific API
                if not prim.HasAPI("PhysxSDFMeshCollisionAPI"):
                    prim.ApplyAPI("PhysxSDFMeshCollisionAPI")

                # Also apply PhysicsMeshCollisionAPI for compatibility
                if not prim.HasAPI("PhysicsMeshCollisionAPI"):
                    prim.ApplyAPI("PhysicsMeshCollisionAPI")

                # Set up SDF collision
                sdf_collision_api = PhysxSchema.PhysxSDFMeshCollisionAPI(prim)

                # Set SDF-specific parameters if provided
                if 'sdf_resolution' in collision_config:
                    sdf_collision_api.CreateSdfResolutionAttr().Set(collision_config['sdf_resolution'])

                if 'sdf_narrow_band_thickness' in collision_config:
                    sdf_collision_api.CreateSdfNarrowBandThicknessAttr().Set(collision_config['sdf_narrow_band_thickness'])

                if 'sdf_margin' in collision_config:
                    sdf_collision_api.CreateSdfMarginAttr().Set(collision_config['sdf_margin'])

                # Also set approximation in MeshCollisionAPI for consistency
                mesh_collision_api = UsdPhysics.MeshCollisionAPI(prim)
                mesh_collision_api.CreateApproximationAttr().Set('none')  # SDF uses exact mesh

            elif approximation != 'none':
                if not prim.HasAPI("PhysicsMeshCollisionAPI"):
                    prim.ApplyAPI("PhysicsMeshCollisionAPI")

                mesh_collision_api = UsdPhysics.MeshCollisionAPI(prim)
                mesh_collision_api.CreateApproximationAttr().Set(approximation)

            # Set contact offset if provided (may not be available in all USD builds)
            if 'contact_offset' in collision_config:
                try:
                    contact_offset = float(collision_config['contact_offset'])
                    collision_api.CreateContactOffsetAttr().Set(contact_offset)
                except AttributeError:
                    # CreateContactOffsetAttr not available in this USD build
                    # Store as custom attribute instead
                    contact_attr = prim.CreateAttribute("physics:contactOffset", Sdf.ValueTypeNames.Float)
                    contact_attr.Set(float(collision_config['contact_offset']))

            # Set rest offset if provided (may not be available in all USD builds)
            if 'rest_offset' in collision_config:
                try:
                    rest_offset = float(collision_config['rest_offset'])
                    collision_api.CreateRestOffsetAttr().Set(rest_offset)
                except AttributeError:
                    # CreateRestOffsetAttr not available in this USD build
                    # Store as custom attribute instead
                    rest_attr = prim.CreateAttribute("physics:restOffset", Sdf.ValueTypeNames.Float)
                    rest_attr.Set(float(collision_config['rest_offset']))

            # Set collision group if provided
            if 'collision_group' in collision_config:
                # Collision groups are typically handled via PhysicsFilteredPairsAPI
                # Store as custom attribute for reference
                group_attr = prim.CreateAttribute(
                    "physics:collisionGroup",
                    Sdf.ValueTypeNames.String
                )
                group_attr.Set(collision_config['collision_group'])

            print(f"[OK] Added collision mesh to {prim.GetPath()}: {approximation} (enabled={enabled})")
            return True

        except Exception as e:
            print(f"  [ERROR] Error adding collision mesh to {prim.GetPath()}: {e}")
            return False

    @staticmethod
    def get_collision_mesh(prim: Usd.Prim) -> Optional[Dict]:
        """
        Get collision mesh configuration from a prim.

        Returns:
            Dictionary with collision configuration or None if no collision
        """
        if not prim.HasAPI("PhysicsCollisionAPI"):
            return None

        collision_api = UsdPhysics.CollisionAPI(prim)
        config = {}

        # Get collision enabled state
        enabled_attr = collision_api.GetCollisionEnabledAttr()
        if enabled_attr and enabled_attr.HasValue():
            config['enabled'] = enabled_attr.Get()

        # Check for SDF collision first
        if prim.HasAPI("PhysxSDFMeshCollisionAPI") and PHYSX_AVAILABLE:
            config['approximation'] = 'sdf'

            # Get SDF-specific parameters
            try:
                sdf_collision_api = PhysxSchema.PhysxSDFMeshCollisionAPI(prim)

                sdf_res_attr = sdf_collision_api.GetSdfResolutionAttr()
                if sdf_res_attr and sdf_res_attr.HasValue():
                    config['sdf_resolution'] = sdf_res_attr.Get()

                sdf_thickness_attr = sdf_collision_api.GetSdfNarrowBandThicknessAttr()
                if sdf_thickness_attr and sdf_thickness_attr.HasValue():
                    config['sdf_narrow_band_thickness'] = sdf_thickness_attr.Get()

                sdf_margin_attr = sdf_collision_api.GetSdfMarginAttr()
                if sdf_margin_attr and sdf_margin_attr.HasValue():
                    config['sdf_margin'] = sdf_margin_attr.Get()
            except Exception as e:
                print(f"  [WARNING]  Warning: Could not read SDF parameters: {e}")

        # Get mesh collision approximation if present
        elif prim.HasAPI("PhysicsMeshCollisionAPI"):
            mesh_collision_api = UsdPhysics.MeshCollisionAPI(prim)
            approx_attr = mesh_collision_api.GetApproximationAttr()
            if approx_attr and approx_attr.HasValue():
                config['approximation'] = approx_attr.Get()

        # Get contact offset (try official API first, then fallback to custom attribute)
        try:
            contact_offset_attr = collision_api.GetContactOffsetAttr()
            if contact_offset_attr and contact_offset_attr.HasValue():
                config['contact_offset'] = contact_offset_attr.Get()
        except AttributeError:
            # Try custom attribute fallback
            contact_attr = prim.GetAttribute("physics:contactOffset")
            if contact_attr and contact_attr.HasValue():
                config['contact_offset'] = contact_attr.Get()

        # Get rest offset (try official API first, then fallback to custom attribute)
        try:
            rest_offset_attr = collision_api.GetRestOffsetAttr()
            if rest_offset_attr and rest_offset_attr.HasValue():
                config['rest_offset'] = rest_offset_attr.Get()
        except AttributeError:
            # Try custom attribute fallback
            rest_attr = prim.GetAttribute("physics:restOffset")
            if rest_attr and rest_attr.HasValue():
                config['rest_offset'] = rest_attr.Get()

        # Get collision group if set
        group_attr = prim.GetAttribute("physics:collisionGroup")
        if group_attr and group_attr.HasValue():
            config['collision_group'] = group_attr.Get()

        return config if config else None


# ============================================================================
# PHYSICS JOINTS
# ============================================================================

class PhysicsJointManager:
    """
    Manage physics joints on USD prims using UsdPhysics API.

    Supports various joint types:
    - revolute: Rotational joint (like a hinge)
    - prismatic: Sliding joint (linear motion)
    - fixed: Fixed/rigid joint (no motion)
    - spherical: Ball-and-socket joint
    - distance: Distance constraint
    - D6: 6-DOF joint with customizable constraints
    """

    @staticmethod
    def _ensure_parent_prims(stage: Usd.Stage, prim_path: str) -> bool:
        """
        Ensure all parent prims exist in the hierarchy, creating them as Scope prims if needed.

        Args:
            stage: USD stage
            prim_path: Full path to the prim (e.g., "/World/Joints/MyJoint")

        Returns:
            True if successful, False otherwise
        """
        from pxr import UsdGeom

        # Split path into components
        path_parts = prim_path.strip('/').split('/')

        # Build path incrementally, ensuring each parent exists
        current_path = ""
        for i, part in enumerate(path_parts[:-1]):  # Exclude the last component (the joint itself)
            current_path += "/" + part

            # Check if prim exists
            prim = stage.GetPrimAtPath(current_path)
            if not prim or not prim.IsValid():
                # Create as Scope prim
                UsdGeom.Scope.Define(stage, current_path)
                print(f"  [INFO]  Created Scope prim: {current_path}")

        return True

    @staticmethod
    def add_joint(stage: Usd.Stage, joint_config: Dict, use_usd_physics_schema: bool = True) -> bool:
        """
        Add a physics joint to the stage.

        Creates a joint prim with CollectionAPI and includes the body1 (second body) in the collection.
        This matches the pattern used in Omniverse physics scenes.

        Args:
            stage: USD stage
            joint_config: Configuration dictionary with:
                - path: Prim path for the joint (str, required)
                - type: Joint type (str, required): revolute, prismatic, fixed, spherical, distance, D6
                - body0: Path to first body (str, required)
                - body1: Path to second body (str, optional, None = world)
                - localPos0: Local position on body0 (tuple of 3 floats, optional)
                - localRot0: Local rotation on body0 in degrees (tuple of 3 floats, optional)
                - localPos1: Local position on body1 (tuple of 3 floats, optional)
                - localRot1: Local rotation on body1 in degrees (tuple of 3 floats, optional)
                - axis: Joint axis for revolute/prismatic (str, optional): "X", "Y", "Z" (default "X")
                - lower_limit: Lower joint limit (float, optional)
                - upper_limit: Upper joint limit (float, optional)
                - break_force: Force threshold to break joint (float, optional)
                - break_torque: Torque threshold to break joint (float, optional)
                - enabled: Whether joint is enabled (bool, default True)
                - use_usd_physics_schema: Apply USD Physics schemas in addition to custom attributes (bool, optional)
            use_usd_physics_schema: If True, applies USD Physics typed schemas (RevoluteJoint, etc.)
                                    in addition to custom attributes. This provides maximum compatibility.
                                    Can also be specified per-joint in joint_config. (default: True)

        Returns:
            True if successful, False otherwise
        """
        joint_path = joint_config.get('path')
        joint_type = joint_config.get('type')
        body0_path = joint_config.get('body0')

        if not joint_path or not joint_type or not body0_path:
            print(f"  [ERROR] Error: Joint requires 'path', 'type', and 'body0' fields")
            return False

        # Valid joint types
        valid_types = ['revolute', 'prismatic', 'fixed', 'spherical', 'distance', 'D6']
        if joint_type not in valid_types:
            print(f"  [WARNING]  Warning: Invalid joint type '{joint_type}'. Valid types: {valid_types}")
            return False

        # Check if schema should be applied (per-joint config overrides parameter)
        apply_schema = joint_config.get('use_usd_physics_schema', use_usd_physics_schema)

        try:
            from pxr import UsdGeom

            # Ensure parent prims exist as Scope prims
            PhysicsJointManager._ensure_parent_prims(stage, joint_path)

            # Create the base prim and optionally apply USD Physics schema
            if apply_schema:
                # Create with USD Physics typed schema
                if joint_type == 'revolute':
                    joint_prim = UsdPhysics.RevoluteJoint.Define(stage, joint_path)
                elif joint_type == 'prismatic':
                    joint_prim = UsdPhysics.PrismaticJoint.Define(stage, joint_path)
                elif joint_type == 'fixed':
                    joint_prim = UsdPhysics.FixedJoint.Define(stage, joint_path)
                elif joint_type == 'spherical':
                    joint_prim = UsdPhysics.SphericalJoint.Define(stage, joint_path)
                elif joint_type == 'distance':
                    joint_prim = UsdPhysics.DistanceJoint.Define(stage, joint_path)
                elif joint_type == 'D6':
                    joint_prim = UsdPhysics.Joint.Define(stage, joint_path)

                prim = joint_prim.GetPrim()
            else:
                # Create as Xform (Omniverse pattern with custom attributes only)
                xform = UsdGeom.Xform.Define(stage, joint_path)
                prim = xform.GetPrim()

            # Get joint name for collection
            joint_name = prim.GetName()

            # Apply CollectionAPI with instance name matching the joint name
            prim.ApplyAPI("CollectionAPI", joint_name)

            # Create collection relationship and add body1 to it (if body1 exists)
            body1_path = joint_config.get('body1')
            if body1_path:
                # Create the collection relationship
                collection_rel = prim.CreateRelationship(
                    f"collection:{joint_name}:includes",
                    custom=False
                )
                # Add body1 to the collection
                collection_rel.SetTargets([Sdf.Path(body1_path)])

            # Store joint type as custom attribute
            type_attr = prim.CreateAttribute(
                "pxr:usd:physics:joint:type",
                Sdf.ValueTypeNames.String
            )
            type_attr.Set(joint_type)

            # Store body0 as custom attribute (string, just the name)
            body0_attr = prim.CreateAttribute(
                "pxr:usd:physics:joint:body0",
                Sdf.ValueTypeNames.String
            )
            # Extract just the prim name from the path
            body0_name = body0_path.split('/')[-1] if '/' in body0_path else body0_path
            body0_attr.Set(body0_name)

            # Store body1 as custom attribute (if provided)
            if body1_path:
                body1_attr = prim.CreateAttribute(
                    "pxr:usd:physics:joint:body1",
                    Sdf.ValueTypeNames.String
                )
                body1_name = body1_path.split('/')[-1] if '/' in body1_path else body1_path
                body1_attr.Set(body1_name)

            # If USD Physics schema is applied, also set body relationships
            if apply_schema:
                joint_schema = UsdPhysics.Joint(prim)
                body0_rel = joint_schema.CreateBody0Rel()
                body0_rel.SetTargets([Sdf.Path(body0_path)])

                if body1_path:
                    body1_rel = joint_schema.CreateBody1Rel()
                    body1_rel.SetTargets([Sdf.Path(body1_path)])

            # Set local positions (both custom attributes and USD Physics API if schema applied)
            if 'localPos0' in joint_config:
                pos0 = joint_config['localPos0']
                if isinstance(pos0, (list, tuple)) and len(pos0) == 3:
                    vec3d = Gf.Vec3d(pos0[0], pos0[1], pos0[2])
                    # Always create custom attribute
                    pos_attr = prim.CreateAttribute(
                        "pxr:usd:physics:localPos0",
                        Sdf.ValueTypeNames.Double3
                    )
                    pos_attr.Set(vec3d)
                    # Also use USD Physics API if schema applied
                    if apply_schema:
                        joint_schema.CreateLocalPos0Attr().Set(Gf.Vec3f(vec3d))

            if 'localPos1' in joint_config:
                pos1 = joint_config['localPos1']
                if isinstance(pos1, (list, tuple)) and len(pos1) == 3:
                    vec3d = Gf.Vec3d(pos1[0], pos1[1], pos1[2])
                    # Always create custom attribute
                    pos_attr = prim.CreateAttribute(
                        "pxr:usd:physics:localPos1",
                        Sdf.ValueTypeNames.Double3
                    )
                    pos_attr.Set(vec3d)
                    # Also use USD Physics API if schema applied
                    if apply_schema:
                        joint_schema.CreateLocalPos1Attr().Set(Gf.Vec3f(vec3d))

            # Set local rotations (convert degrees to quaternions)
            if 'localRot0' in joint_config:
                rot0 = joint_config['localRot0']
                if isinstance(rot0, (list, tuple)) and len(rot0) == 3:
                    # Convert Euler angles (degrees) to quaternion
                    quat = Gf.Rotation(Gf.Vec3d(1, 0, 0), rot0[0]) * \
                           Gf.Rotation(Gf.Vec3d(0, 1, 0), rot0[1]) * \
                           Gf.Rotation(Gf.Vec3d(0, 0, 1), rot0[2])
                    quatf = Gf.Quatf(quat.GetQuat())
                    # Always create custom attribute
                    rot_attr = prim.CreateAttribute(
                        "pxr:usd:physics:localRot0",
                        Sdf.ValueTypeNames.Quatf
                    )
                    rot_attr.Set(quatf)
                    # Also use USD Physics API if schema applied
                    if apply_schema:
                        joint_schema.CreateLocalRot0Attr().Set(quatf)

            if 'localRot1' in joint_config:
                rot1 = joint_config['localRot1']
                if isinstance(rot1, (list, tuple)) and len(rot1) == 3:
                    # Convert Euler angles (degrees) to quaternion
                    quat = Gf.Rotation(Gf.Vec3d(1, 0, 0), rot1[0]) * \
                           Gf.Rotation(Gf.Vec3d(0, 1, 0), rot1[1]) * \
                           Gf.Rotation(Gf.Vec3d(0, 0, 1), rot1[2])
                    quatf = Gf.Quatf(quat.GetQuat())
                    # Always create custom attribute
                    rot_attr = prim.CreateAttribute(
                        "pxr:usd:physics:localRot1",
                        Sdf.ValueTypeNames.Quatf
                    )
                    rot_attr.Set(quatf)
                    # Also use USD Physics API if schema applied
                    if apply_schema:
                        joint_schema.CreateLocalRot1Attr().Set(quatf)

            # Set axis for revolute/prismatic joints
            if joint_type in ['revolute', 'prismatic']:
                axis_str = joint_config.get('axis', 'X').upper()
                if axis_str in ['X', 'Y', 'Z']:
                    # Always create custom attribute
                    axis_attr = prim.CreateAttribute(
                        "pxr:usd:physics:joint:axis",
                        Sdf.ValueTypeNames.String
                    )
                    axis_attr.Set(axis_str)
                    # Also use USD Physics API if schema applied
                    if apply_schema:
                        if joint_type == 'revolute':
                            UsdPhysics.RevoluteJoint(prim).CreateAxisAttr().Set(axis_str)
                        elif joint_type == 'prismatic':
                            UsdPhysics.PrismaticJoint(prim).CreateAxisAttr().Set(axis_str)

            # Set joint limits
            if 'lower_limit' in joint_config:
                lower = float(joint_config['lower_limit'])
                # Always create custom attribute
                lower_attr = prim.CreateAttribute(
                    "pxr:usd:physics:joint:lowerLimit",
                    Sdf.ValueTypeNames.Double
                )
                lower_attr.Set(lower)
                # Also use USD Physics API if schema applied
                if apply_schema:
                    if joint_type in ['revolute', 'prismatic']:
                        if joint_type == 'revolute':
                            UsdPhysics.RevoluteJoint(prim).CreateLowerLimitAttr().Set(lower)
                        elif joint_type == 'prismatic':
                            UsdPhysics.PrismaticJoint(prim).CreateLowerLimitAttr().Set(lower)

            if 'upper_limit' in joint_config:
                upper = float(joint_config['upper_limit'])
                # Always create custom attribute
                upper_attr = prim.CreateAttribute(
                    "pxr:usd:physics:joint:upperLimit",
                    Sdf.ValueTypeNames.Double
                )
                upper_attr.Set(upper)
                # Also use USD Physics API if schema applied
                if apply_schema:
                    if joint_type in ['revolute', 'prismatic']:
                        if joint_type == 'revolute':
                            UsdPhysics.RevoluteJoint(prim).CreateUpperLimitAttr().Set(upper)
                        elif joint_type == 'prismatic':
                            UsdPhysics.PrismaticJoint(prim).CreateUpperLimitAttr().Set(upper)

            # Set break force/torque
            if 'break_force' in joint_config:
                break_force = float(joint_config['break_force'])
                # Always create custom attribute
                break_force_attr = prim.CreateAttribute(
                    "pxr:usd:physics:breakForce",
                    Sdf.ValueTypeNames.Double
                )
                break_force_attr.Set(break_force)
                # Also use USD Physics API if schema applied
                if apply_schema:
                    joint_schema.CreateBreakForceAttr().Set(break_force)

            if 'break_torque' in joint_config:
                break_torque = float(joint_config['break_torque'])
                # Always create custom attribute
                break_torque_attr = prim.CreateAttribute(
                    "pxr:usd:physics:breakTorque",
                    Sdf.ValueTypeNames.Double
                )
                break_torque_attr.Set(break_torque)
                # Also use USD Physics API if schema applied
                if apply_schema:
                    joint_schema.CreateBreakTorqueAttr().Set(break_torque)

            # Set enabled state
            enabled = joint_config.get('enabled', True)
            if not enabled:
                # Always create custom attribute
                enabled_attr = prim.CreateAttribute(
                    "pxr:usd:physics:joint:enabled",
                    Sdf.ValueTypeNames.Bool
                )
                enabled_attr.Set(enabled)
                # Also use USD Physics API if schema applied
                if apply_schema:
                    joint_schema.CreateJointEnabledAttr().Set(enabled)

            joint_info = f"{joint_type} joint"
            if body1_path:
                joint_info += f" between {body0_path} and {body1_path}"
            else:
                joint_info += f" on {body0_path}"

            print(f"[OK] Added {joint_info} at {joint_path}")
            return True

        except Exception as e:
            print(f"  [ERROR] Error adding joint at {joint_path}: {e}")
            return False

    @staticmethod
    def get_joint(stage: Usd.Stage, joint_path: str) -> Optional[Dict]:
        """
        Get joint configuration from a prim.

        Reads from custom pxr:usd:physics:* attributes that match the Omniverse pattern.

        Returns:
            Dictionary with joint configuration or None if no joint
        """
        prim = stage.GetPrimAtPath(joint_path)
        if not prim or not prim.IsValid():
            return None

        # Check if it has the joint type attribute (custom format)
        type_attr = prim.GetAttribute("pxr:usd:physics:joint:type")
        if not type_attr or not type_attr.HasValue():
            # Try old UsdPhysics schema format for backward compatibility
            joint_schema = UsdPhysics.Joint(prim)
            if not joint_schema:
                return None
            # Fall back to old method (kept for backward compatibility)
            return PhysicsJointManager._get_joint_from_schema(stage, prim, joint_schema)

        config = {}

        # Get joint type
        config['type'] = type_attr.Get()

        # Get body0 (string name, not full path)
        body0_attr = prim.GetAttribute("pxr:usd:physics:joint:body0")
        if body0_attr and body0_attr.HasValue():
            config['body0'] = body0_attr.Get()

        # Get body1 (string name, not full path)
        body1_attr = prim.GetAttribute("pxr:usd:physics:joint:body1")
        if body1_attr and body1_attr.HasValue():
            config['body1'] = body1_attr.Get()

        # Get body1 from collection (if available)
        joint_name = prim.GetName()
        collection_rel = prim.GetRelationship(f"collection:{joint_name}:includes")
        if collection_rel:
            targets = collection_rel.GetTargets()
            if targets:
                config['body1_path'] = str(targets[0])

        # Get local positions
        local_pos0_attr = prim.GetAttribute("pxr:usd:physics:localPos0")
        if local_pos0_attr and local_pos0_attr.HasValue():
            pos = local_pos0_attr.Get()
            config['localPos0'] = [pos[0], pos[1], pos[2]]

        local_pos1_attr = prim.GetAttribute("pxr:usd:physics:localPos1")
        if local_pos1_attr and local_pos1_attr.HasValue():
            pos = local_pos1_attr.Get()
            config['localPos1'] = [pos[0], pos[1], pos[2]]

        # Get axis for revolute/prismatic
        axis_attr = prim.GetAttribute("pxr:usd:physics:joint:axis")
        if axis_attr and axis_attr.HasValue():
            config['axis'] = axis_attr.Get()

        # Get limits
        lower_limit_attr = prim.GetAttribute("pxr:usd:physics:joint:lowerLimit")
        if lower_limit_attr and lower_limit_attr.HasValue():
            config['lower_limit'] = lower_limit_attr.Get()

        upper_limit_attr = prim.GetAttribute("pxr:usd:physics:joint:upperLimit")
        if upper_limit_attr and upper_limit_attr.HasValue():
            config['upper_limit'] = upper_limit_attr.Get()

        # Get break force/torque
        break_force_attr = prim.GetAttribute("pxr:usd:physics:breakForce")
        if break_force_attr and break_force_attr.HasValue():
            config['break_force'] = break_force_attr.Get()

        break_torque_attr = prim.GetAttribute("pxr:usd:physics:breakTorque")
        if break_torque_attr and break_torque_attr.HasValue():
            config['break_torque'] = break_torque_attr.Get()

        # Get enabled state
        enabled_attr = prim.GetAttribute("pxr:usd:physics:joint:enabled")
        if enabled_attr and enabled_attr.HasValue():
            config['enabled'] = enabled_attr.Get()

        return config if config else None

    @staticmethod
    def _get_joint_from_schema(stage: Usd.Stage, prim: Usd.Prim, joint_schema) -> Optional[Dict]:
        """
        Backward compatibility: Get joint configuration from UsdPhysics schema.

        This is kept for reading joints created with the old UsdPhysics.RevoluteJoint format.
        """
        config = {}

        # Determine joint type
        if prim.IsA(UsdPhysics.RevoluteJoint):
            config['type'] = 'revolute'
        elif prim.IsA(UsdPhysics.PrismaticJoint):
            config['type'] = 'prismatic'
        elif prim.IsA(UsdPhysics.FixedJoint):
            config['type'] = 'fixed'
        elif prim.IsA(UsdPhysics.SphericalJoint):
            config['type'] = 'spherical'
        elif prim.IsA(UsdPhysics.DistanceJoint):
            config['type'] = 'distance'
        else:
            config['type'] = 'D6'

        # Get body relationships
        body0_rel = joint_schema.GetBody0Rel()
        if body0_rel:
            targets = body0_rel.GetTargets()
            if targets:
                config['body0'] = str(targets[0])

        body1_rel = joint_schema.GetBody1Rel()
        if body1_rel:
            targets = body1_rel.GetTargets()
            if targets:
                config['body1'] = str(targets[0])

        # Get local positions
        local_pos0_attr = joint_schema.GetLocalPos0Attr()
        if local_pos0_attr and local_pos0_attr.HasValue():
            pos = local_pos0_attr.Get()
            config['localPos0'] = [pos[0], pos[1], pos[2]]

        local_pos1_attr = joint_schema.GetLocalPos1Attr()
        if local_pos1_attr and local_pos1_attr.HasValue():
            pos = local_pos1_attr.Get()
            config['localPos1'] = [pos[0], pos[1], pos[2]]

        # Get axis for revolute/prismatic
        if config['type'] in ['revolute', 'prismatic']:
            try:
                axis_attr = joint_schema.GetAxisAttr()
                if axis_attr and axis_attr.HasValue():
                    config['axis'] = axis_attr.Get()
            except AttributeError:
                # Base Joint class doesn't have GetAxisAttr, only specific joint types
                axis_attr = prim.GetAttribute("physics:axis")
                if axis_attr and axis_attr.HasValue():
                    config['axis'] = axis_attr.Get()

        # Get limits
        try:
            lower_limit_attr = joint_schema.GetLowerLimitAttr()
            if lower_limit_attr and lower_limit_attr.HasValue():
                config['lower_limit'] = lower_limit_attr.Get()
        except AttributeError:
            # Base Joint class doesn't have limit methods
            lower_limit_attr = prim.GetAttribute("physics:lowerLimit")
            if lower_limit_attr and lower_limit_attr.HasValue():
                config['lower_limit'] = lower_limit_attr.Get()

        try:
            upper_limit_attr = joint_schema.GetUpperLimitAttr()
            if upper_limit_attr and upper_limit_attr.HasValue():
                config['upper_limit'] = upper_limit_attr.Get()
        except AttributeError:
            # Base Joint class doesn't have limit methods
            upper_limit_attr = prim.GetAttribute("physics:upperLimit")
            if upper_limit_attr and upper_limit_attr.HasValue():
                config['upper_limit'] = upper_limit_attr.Get()

        # Get enabled state
        try:
            enabled_attr = joint_schema.GetJointEnabledAttr()
            if enabled_attr and enabled_attr.HasValue():
                config['enabled'] = enabled_attr.Get()
        except AttributeError:
            # Base Joint class might not have this method
            enabled_attr = prim.GetAttribute("physics:jointEnabled")
            if enabled_attr and enabled_attr.HasValue():
                config['enabled'] = enabled_attr.Get()

        return config if config else None


# ============================================================================
# PHYSICS ATTRIBUTES (Custom pxr:usd:physics_* namespace)
# ============================================================================

class PhysicsAttributeManager:
    """
    Manage custom physics attributes on USD prims using pxr:usd:physics_* namespace.

    This uses custom attributes (not UsdPhysics.MassAPI) to match the format:
    - pxr:usd:physics_mass
    - pxr:usd:physics_centerofmass
    - pxr:usd:physics_inertia
    """

    # Custom attribute namespace
    PHYSICS_NAMESPACE = "pxr:usd"

    @staticmethod
    def add_physics_attributes(prim: Usd.Prim, physics_config: Dict) -> bool:
        """
        Add custom physics attributes to a USD prim.

        Applies PhysicsMassAPI and PhysicsRigidBodyAPI schemas for proper USD Physics compliance.

        Supports physics properties with pxr:usd:physics_* naming:
        - mass: Mass in kg (double)
        - centerofmass: Center of mass offset (double3)
        - inertia: Inertia tensor diagonal (double3)
        - density: Density in kg/m³ (int or double)
        - dynamicFriction: Dynamic friction coefficient (double)
        - staticFriction: Static friction coefficient (double)
        - restitution: Restitution/bounciness (double)

        Args:
            prim: USD prim to add physics attributes to
            physics_config: Dictionary with physics properties

        Returns:
            True if successful, False otherwise
        """
        ns = PhysicsAttributeManager.PHYSICS_NAMESPACE
        attributes_added = []

        # Apply USD Physics API schemas if we have mass-related properties
        has_mass_props = any(key in physics_config for key in ['mass', 'density', 'centerofmass', 'inertia'])
        if has_mass_props:
            # Apply PhysicsMassAPI
            if not prim.HasAPI("PhysicsMassAPI"):
                try:
                    prim.ApplyAPI("PhysicsMassAPI")
                except Exception as e:
                    print(f"  [WARNING]  Could not apply PhysicsMassAPI: {e}")

            # Apply PhysicsRigidBodyAPI for dynamic bodies
            if not prim.HasAPI("PhysicsRigidBodyAPI"):
                try:
                    prim.ApplyAPI("PhysicsRigidBodyAPI")
                except Exception as e:
                    print(f"  [WARNING]  Could not apply PhysicsRigidBodyAPI: {e}")

        # Mass (double)
        if 'mass' in physics_config:
            mass_value = float(physics_config['mass'])
            # Custom attribute
            mass_attr = prim.CreateAttribute(f"{ns}:physics_mass", Sdf.ValueTypeNames.Double)
            mass_attr.Set(mass_value)
            # Also set standard USD Physics attribute if API is applied
            if prim.HasAPI("PhysicsMassAPI"):
                try:
                    mass_api = UsdPhysics.MassAPI(prim)
                    mass_api.CreateMassAttr().Set(mass_value)
                except Exception:
                    pass  # Fallback to custom attribute only
            attributes_added.append(f"mass={mass_value:.4f}")

        # Center of Mass (double3)
        if 'centerofmass' in physics_config:
            com_data = physics_config['centerofmass']
            if isinstance(com_data, (list, tuple)) and len(com_data) == 3:
                com_vec = Gf.Vec3d(float(com_data[0]), float(com_data[1]), float(com_data[2]))
                # Custom attribute
                com_attr = prim.CreateAttribute(f"{ns}:physics_centerofmass", Sdf.ValueTypeNames.Double3)
                com_attr.Set(com_vec)
                # Also set standard USD Physics attribute if API is applied
                if prim.HasAPI("PhysicsMassAPI"):
                    try:
                        mass_api = UsdPhysics.MassAPI(prim)
                        mass_api.CreateCenterOfMassAttr().Set(Gf.Vec3f(com_vec))
                    except Exception:
                        pass  # Fallback to custom attribute only
                attributes_added.append(f"centerofmass={com_vec}")
            else:
                print(f"  [WARNING]  Warning: centerofmass must be array of 3 floats, got: {com_data}")

        # Inertia (double3) - diagonal inertia tensor
        if 'inertia' in physics_config:
            inertia_data = physics_config['inertia']
            if isinstance(inertia_data, (list, tuple)) and len(inertia_data) == 3:
                inertia_vec = Gf.Vec3d(float(inertia_data[0]), float(inertia_data[1]), float(inertia_data[2]))
                # Custom attribute
                inertia_attr = prim.CreateAttribute(f"{ns}:physics_inertia", Sdf.ValueTypeNames.Double3)
                inertia_attr.Set(inertia_vec)
                # Also set standard USD Physics attribute if API is applied
                if prim.HasAPI("PhysicsMassAPI"):
                    try:
                        mass_api = UsdPhysics.MassAPI(prim)
                        mass_api.CreateDiagonalInertiaAttr().Set(Gf.Vec3f(inertia_vec))
                    except Exception:
                        pass  # Fallback to custom attribute only
                attributes_added.append(f"inertia={inertia_vec}")
            else:
                print(f"  [WARNING]  Warning: inertia must be array of 3 floats, got: {inertia_data}")

        # Density (int or double)
        if 'density' in physics_config:
            density_value = physics_config['density']
            # Support both int and double
            if isinstance(density_value, int) and not isinstance(density_value, bool):
                density_attr = prim.CreateAttribute(f"{ns}:physics_density", Sdf.ValueTypeNames.Int)
            else:
                density_attr = prim.CreateAttribute(f"{ns}:physics_density", Sdf.ValueTypeNames.Double)
                density_value = float(density_value)
            density_attr.Set(density_value)
            # Also set standard USD Physics attribute if API is applied
            if prim.HasAPI("PhysicsMassAPI"):
                try:
                    mass_api = UsdPhysics.MassAPI(prim)
                    mass_api.CreateDensityAttr().Set(float(density_value))
                except Exception:
                    pass  # Fallback to custom attribute only
            attributes_added.append(f"density={density_value}")

        # Dynamic Friction (double)
        if 'dynamicFriction' in physics_config:
            friction_value = float(physics_config['dynamicFriction'])
            friction_attr = prim.CreateAttribute(f"{ns}:physics_dynamicFriction", Sdf.ValueTypeNames.Double)
            friction_attr.Set(friction_value)
            attributes_added.append(f"dynamicFriction={friction_value:.4f}")

        # Static Friction (double)
        if 'staticFriction' in physics_config:
            friction_value = float(physics_config['staticFriction'])
            friction_attr = prim.CreateAttribute(f"{ns}:physics_staticFriction", Sdf.ValueTypeNames.Double)
            friction_attr.Set(friction_value)
            attributes_added.append(f"staticFriction={friction_value:.4f}")

        # Restitution (double)
        if 'restitution' in physics_config:
            restitution_value = float(physics_config['restitution'])
            restitution_attr = prim.CreateAttribute(f"{ns}:physics_restitution", Sdf.ValueTypeNames.Double)
            restitution_attr.Set(restitution_value)
            attributes_added.append(f"restitution={restitution_value:.4f}")

        if attributes_added:
            print(f"[OK] Added physics attributes to {prim.GetPath()}: {', '.join(attributes_added)}")
            return True
        else:
            print(f"[WARNING]  No valid physics attributes found in config for {prim.GetPath()}")
            return False

    @staticmethod
    def get_physics_attributes(prim: Usd.Prim) -> Optional[Dict]:
        """
        Get custom physics attributes from a prim.

        Returns:
            Dictionary with physics attributes or None if no physics data
        """
        ns = PhysicsAttributeManager.PHYSICS_NAMESPACE
        attributes = {}

        # Get mass
        mass_attr = prim.GetAttribute(f"{ns}:physics_mass")
        if mass_attr and mass_attr.HasValue():
            attributes['mass'] = mass_attr.Get()

        # Get center of mass
        com_attr = prim.GetAttribute(f"{ns}:physics_centerofmass")
        if com_attr and com_attr.HasValue():
            com_vec = com_attr.Get()
            attributes['centerofmass'] = [com_vec[0], com_vec[1], com_vec[2]]

        # Get inertia
        inertia_attr = prim.GetAttribute(f"{ns}:physics_inertia")
        if inertia_attr and inertia_attr.HasValue():
            inertia_vec = inertia_attr.Get()
            attributes['inertia'] = [inertia_vec[0], inertia_vec[1], inertia_vec[2]]

        # Get density
        density_attr = prim.GetAttribute(f"{ns}:physics_density")
        if density_attr and density_attr.HasValue():
            attributes['density'] = density_attr.Get()

        # Get dynamic friction
        dyn_friction_attr = prim.GetAttribute(f"{ns}:physics_dynamicFriction")
        if dyn_friction_attr and dyn_friction_attr.HasValue():
            attributes['dynamicFriction'] = dyn_friction_attr.Get()

        # Get static friction
        stat_friction_attr = prim.GetAttribute(f"{ns}:physics_staticFriction")
        if stat_friction_attr and stat_friction_attr.HasValue():
            attributes['staticFriction'] = stat_friction_attr.Get()

        # Get restitution
        restitution_attr = prim.GetAttribute(f"{ns}:physics_restitution")
        if restitution_attr and restitution_attr.HasValue():
            attributes['restitution'] = restitution_attr.Get()

        return attributes if attributes else None


# ============================================================================
# WIKIDATA SEMANTICS
# ============================================================================

class WikidataSemanticManager:
    """Manage Wikidata semantic attributes on USD prims using USD semantic schema"""

    @staticmethod
    def _get_qcode_attribute_case_insensitive(prim: Usd.Prim, base_path: str) -> Optional[Usd.Attribute]:
        """
        Get a qcode attribute with case-insensitive matching for the 'qcode' part.

        Searches through all attributes on the prim and matches the suffix case-insensitively.
        This handles ANY case variation (Qcode, QCode, qcode, qCode, QCODE, etc.) without
        needing to enumerate them.

        Args:
            prim: USD prim to search
            base_path: Base path like "omni:hoops:metadata" (without the :qcode suffix)

        Returns:
            The attribute if found, None otherwise
        """
        # Iterate through all attributes on the prim
        for attr in prim.GetAttributes():
            attr_name = attr.GetName()

            # Check if attribute starts with the base path
            if attr_name.startswith(base_path + ":"):
                # Extract the suffix after the last ':'
                suffix = attr_name.split(":")[-1]

                # Check if suffix matches "qcode" case-insensitively
                if suffix.lower() == "qcode":
                    # Also verify it has a value
                    if attr.Get():
                        return attr

        return None

    @staticmethod
    def add_wikidata_attributes(prim: Usd.Prim,
                                wikidata_id: Union[str, List[str]],
                                label: Optional[Union[str, List[str]]] = None,
                                description: Optional[str] = None,
                                category: Optional[Union[str, List[str]]] = None,
                                query: Optional[str] = None,
                                auto_migrate_hoops: bool = True) -> bool:
        """
        Add Wikidata semantic attributes to a USD prim using USD semantic schema.

        Automatically migrates existing HOOPS metadata if present (unless disabled).

        Uses the standard USD semantic pattern:
        - semantics:labels:wikidata_qcode
        - semantics:labels:wikidata_class
        - semantic:wikidata_qcode:params:*
        - semantic:wikidata_class:params:*

        Args:
            prim: USD prim to add attributes to
            wikidata_id: Wikidata entity ID(s) (e.g., "Q1420" or ["Q1420", "Q3231690"])
            label: Human-readable label(s) (single string or list)
            description: Description of the entity (single string)
            category: Category classification(s) (single string or list)
            query: Optional query string used to find this semantic data
            auto_migrate_hoops: If True, automatically migrates existing HOOPS metadata (default: True)

        Returns:
            True if successful
        """
        # AUTO-MIGRATION: Check for existing HOOPS metadata and migrate if found
        if auto_migrate_hoops:
            # Case-insensitive check for HOOPS qcode (handles Qcode, QCode, qcode, etc.)
            hoops_attr = WikidataSemanticManager._get_qcode_attribute_case_insensitive(
                prim,
                "omni:hoops:metadata"
            )

            if hoops_attr:
                # Check if we already have semantic labels (avoid double migration)
                existing_semantic = prim.GetAttribute("semantics:labels:wikidata_qcode")
                if not existing_semantic or not existing_semantic.Get():
                    # Migrate HOOPS to semantic schema automatically
                    print(f"  [INFO]  Auto-migrating HOOPS metadata on {prim.GetPath()}")
                    WikidataSemanticManager.migrate_from_omniverse_hoops(
                        prim,
                        preserve_original=True
                    )
                    # Return early - migration already added all attributes
                    return True

        # Proceed with normal attribute addition
        # Convert single values to lists for consistent handling
        if isinstance(wikidata_id, str):
            wikidata_ids = [wikidata_id]
        else:
            wikidata_ids = wikidata_id

        # Clean and validate Wikidata IDs
        cleaned_ids = []
        for wid in wikidata_ids:
            wid = wid.strip().upper()
            if not (wid.startswith('Q') or wid.startswith('P')):
                print(f"Warning: Wikidata ID '{wid}' should start with Q or P")
            cleaned_ids.append(wid)

        # Process labels
        if label:
            if isinstance(label, str):
                labels = [label]
            else:
                labels = label
        else:
            labels = []

        # === APPLY USD API SCHEMAS ===
        # Apply SemanticsLabelsAPI schemas (required for proper USD semantic schema)
        # Both schemas are required when qcode attributes are present
        # Note: This schema may not exist in all USD builds (e.g., usd-core vs Omniverse USD)
        try:
            prim.ApplyAPI("SemanticsLabelsAPI", "wikidata_qcode")
            prim.ApplyAPI("SemanticsLabelsAPI", "wikidata_class")
        except Exception as e:
            # Schema not available in this USD build - continue without it
            # The semantic label attributes will still be created
            if "SemanticsLabelsAPI" in str(e):
                pass  # Expected for standard USD builds
            else:
                print(f"  [WARNING]  Warning: Could not apply API schemas: {e}")

        # === USD SEMANTIC LABELS ===
        # Add wikidata_qcode to semantic labels
        qcode_label_attr = prim.CreateAttribute(
            "semantics:labels:wikidata_qcode",
            Sdf.ValueTypeNames.TokenArray
        )
        qcode_label_attr.Set(cleaned_ids)

        # Add wikidata_class to semantic labels
        # Must include "wikidata_qcode" token plus any provided labels
        class_tokens = ["wikidata_qcode"]
        if labels:
            class_tokens.extend(labels)

        class_label_attr = prim.CreateAttribute(
            "semantics:labels:wikidata_class",
            Sdf.ValueTypeNames.TokenArray
        )
        class_label_attr.Set(class_tokens)

        # === SEMANTIC PARAMS FOR WIKIDATA_QCODE ===
        # Store the actual semantic data (the qcodes themselves)
        qcode_data_attr = prim.CreateAttribute(
            "semantic:wikidata_qcode:params:semanticData",
            Sdf.ValueTypeNames.TokenArray
        )
        qcode_data_attr.Set(cleaned_ids)

        # Store semantic type
        qcode_type_attr = prim.CreateAttribute(
            "semantic:wikidata_qcode:params:semanticType",
            Sdf.ValueTypeNames.String
        )
        qcode_type_attr.Set("wikidata_qcode")

        # === SEMANTIC PARAMS FOR WIKIDATA_CLASS ===
        # Store the class tokens (including "wikidata_qcode" and any labels) as semantic data
        class_data_attr = prim.CreateAttribute(
            "semantic:wikidata_class:params:semanticData",
            Sdf.ValueTypeNames.TokenArray
        )
        class_data_attr.Set(class_tokens)

        # Store semantic type
        class_type_attr = prim.CreateAttribute(
            "semantic:wikidata_class:params:semanticType",
            Sdf.ValueTypeNames.String
        )
        class_type_attr.Set("wikidata_class")

        # Store query if provided
        if query:
            class_query_attr = prim.CreateAttribute(
                "semantic:wikidata_class:params:query",
                Sdf.ValueTypeNames.String
            )
            class_query_attr.Set(query)

        # === ADDITIONAL METADATA (optional, for backward compatibility) ===
        # Add description
        if description:
            desc_attr = prim.CreateAttribute(
                "simready:wikidata:description",
                Sdf.ValueTypeNames.String
            )
            desc_attr.Set(description)

        # Add categories
        if category:
            if isinstance(category, str):
                categories = [category]
            else:
                categories = category
            cat_attr = prim.CreateAttribute(
                "simready:wikidata:category",
                Sdf.ValueTypeNames.TokenArray
            )
            cat_attr.Set(categories)

        # Add URLs for convenience
        urls = [f"https://www.wikidata.org/wiki/{wid}" for wid in cleaned_ids]
        url_attr = prim.CreateAttribute(
            "simready:wikidata:url",
            Sdf.ValueTypeNames.StringArray
        )
        url_attr.Set(urls)

        print(f"[OK] Added Wikidata semantic labels for {cleaned_ids} to {prim.GetPath()}")
        return True

    @staticmethod
    def add_wikidata_from_search(prim: Usd.Prim, search_term: str) -> bool:
        """
        Search Wikidata and add semantic attributes (requires requests library).

        Args:
            prim: USD prim to add attributes to
            search_term: Search term for Wikidata

        Returns:
            True if successful
        """
        try:
            import requests
            import time
        except ImportError:
            print("Error: 'requests' library required for Wikidata search")
            print("Install with: pip install requests")
            return False

        # Search Wikidata
        url = "https://www.wikidata.org/w/api.php"
        params = {
            "action": "wbsearchentities",
            "format": "json",
            "language": "en",
            "search": search_term,
            "limit": 1
        }

        try:
            response = requests.get(url, params=params, timeout=5)
            response.raise_for_status()
            data = response.json()

            results = data.get("search", [])
            if not results:
                print(f"No Wikidata results found for: {search_term}")
                return False

            # Use first result
            result = results[0]
            wikidata_id = result.get("id")
            label = result.get("label")
            description = result.get("description", "")

            # Add attributes
            return WikidataSemanticManager.add_wikidata_attributes(
                prim, wikidata_id, label, description
            )

        except Exception as e:
            print(f"Error searching Wikidata: {e}")
            return False

    @staticmethod
    def migrate_from_omniverse_hoops(prim: Usd.Prim,
                                     preserve_original: bool = True) -> bool:
        """
        Migrate existing Omniverse HOOPS metadata to USD semantic schema.

        Reads from: omni:hoops:metadata:* (qcode name is case-insensitive)
        Writes to: semantics:labels:wikidata_qcode (and related attributes)

        Args:
            prim: USD prim to migrate attributes from
            preserve_original: If True, keeps the original omni:hoops attributes

        Returns:
            True if migration was successful, False if no HOOPS data found
        """
        # Check for existing omni:hoops:metadata:Qcode attribute (case-insensitive)
        hoops_qcode_attr = WikidataSemanticManager._get_qcode_attribute_case_insensitive(
            prim,
            "omni:hoops:metadata"
        )

        if not hoops_qcode_attr:
            return False

        qcode_value = hoops_qcode_attr.Get()
        if not qcode_value:
            return False

        print(f"[OK] Found HOOPS Qcode '{qcode_value}' on {prim.GetPath()}")

        # Check if we already have semantic labels (avoid overwriting)
        existing_semantic = prim.GetAttribute("semantics:labels:wikidata_qcode")
        if existing_semantic and existing_semantic.Get():
            print(f"  [WARNING]  Semantic labels already exist on {prim.GetPath()}, skipping")
            return False

        # Try to get additional HOOPS metadata if available
        label = None
        description = None
        category = None

        # Check for common HOOPS metadata attributes
        label_attr = prim.GetAttribute("omni:hoops:metadata:label")
        if label_attr:
            label = label_attr.Get()

        desc_attr = prim.GetAttribute("omni:hoops:metadata:description")
        if desc_attr:
            description = desc_attr.Get()

        category_attr = prim.GetAttribute("omni:hoops:metadata:category")
        if category_attr:
            category = category_attr.Get()

        # Migrate to new USD semantic schema
        # IMPORTANT: Disable auto_migrate_hoops to prevent infinite recursion
        success = WikidataSemanticManager.add_wikidata_attributes(
            prim,
            wikidata_id=qcode_value,
            label=label,
            description=description,
            category=category,
            auto_migrate_hoops=False  # Prevent recursion!
        )

        if success:
            print(f"  [OK] Migrated to USD semantic schema")

            # Optionally remove original HOOPS attributes
            if not preserve_original:
                removed_count = 0

                # Iterate through all attributes and remove HOOPS ones
                for attr in prim.GetAttributes():
                    attr_name = attr.GetName()

                    # Check if it's a HOOPS metadata attribute
                    if attr_name.startswith("omni:hoops:metadata:"):
                        suffix = attr_name.split(":")[-1]

                        # Remove if it's a qcode (case-insensitive) or other known HOOPS attribute
                        if suffix.lower() == "qcode" or suffix in ["label", "description", "category"]:
                            prim.RemoveProperty(attr_name)
                            removed_count += 1

                if removed_count > 0:
                    print(f"  [OK] Removed {removed_count} original HOOPS attributes")

        return success

    @staticmethod
    def apply_missing_api_schemas(prim: Usd.Prim, verbose: bool = False) -> bool:
        """
        Apply SemanticsLabelsAPI schemas if semantic label attributes exist but schemas are missing.

        This fixes prims that have semantic label attributes but are missing the required API schemas.
        Useful for files created before API schema support or by other tools.

        When qcode attributes are present, BOTH schemas (wikidata_qcode and wikidata_class) are applied.

        Args:
            prim: USD prim to check and fix
            verbose: If True, print messages when schemas are applied

        Returns:
            True if any schemas were added, False otherwise
        """
        schemas_added = False

        # Check for wikidata_qcode attribute
        qcode_attr = prim.GetAttribute("semantics:labels:wikidata_qcode")
        if qcode_attr and qcode_attr.Get():
            # When qcode attributes exist, BOTH API schemas must be applied
            try:
                if not prim.HasAPI("SemanticsLabelsAPI", "wikidata_qcode"):
                    prim.ApplyAPI("SemanticsLabelsAPI", "wikidata_qcode")
                    if verbose:
                        print(f"  [OK] Applied missing SemanticsLabelsAPI:wikidata_qcode to {prim.GetPath()}")
                    schemas_added = True

                if not prim.HasAPI("SemanticsLabelsAPI", "wikidata_class"):
                    prim.ApplyAPI("SemanticsLabelsAPI", "wikidata_class")
                    if verbose:
                        print(f"  [OK] Applied missing SemanticsLabelsAPI:wikidata_class to {prim.GetPath()}")
                    schemas_added = True
            except Exception as e:
                # Schema not available in this USD build - skip it
                if "SemanticsLabelsAPI" in str(e):
                    if verbose:
                        print(f"  [INFO]  SemanticsLabelsAPI not available in this USD build (continuing anyway)")
                else:
                    if verbose:
                        print(f"  [WARNING]  Warning: Could not apply API schemas: {e}")
                return False  # Return early since we can't apply schemas

            # Ensure wikidata_class attribute has "wikidata_qcode" token
            class_attr = prim.GetAttribute("semantics:labels:wikidata_class")
            if class_attr:
                existing_tokens = class_attr.Get()
                if existing_tokens:
                    tokens_list = list(existing_tokens)
                    if "wikidata_qcode" not in tokens_list:
                        tokens_list.insert(0, "wikidata_qcode")
                        class_attr.Set(tokens_list)
                        if verbose:
                            print(f"  [OK] Added 'wikidata_qcode' token to semantics:labels:wikidata_class")
                else:
                    # No tokens, create with wikidata_qcode
                    class_attr.Set(["wikidata_qcode"])
                    if verbose:
                        print(f"  [OK] Created semantics:labels:wikidata_class with 'wikidata_qcode' token")
            else:
                # Attribute doesn't exist, create it
                class_attr = prim.CreateAttribute(
                    "semantics:labels:wikidata_class",
                    Sdf.ValueTypeNames.TokenArray
                )
                class_attr.Set(["wikidata_qcode"])
                if verbose:
                    print(f"  [OK] Created semantics:labels:wikidata_class attribute with 'wikidata_qcode' token")

        return schemas_added

    @staticmethod
    def get_wikidata_attributes(prim: Usd.Prim, auto_apply_schemas: bool = True) -> Optional[Dict]:
        """
        Get Wikidata semantic attributes from a prim.

        Reads from USD semantic schema:
        - semantics:labels:wikidata_qcode
        - semantics:labels:wikidata_class
        - semantic:*:params:*

        Args:
            prim: USD prim to read attributes from
            auto_apply_schemas: If True (default), automatically applies missing API schemas

        Returns:
            Dictionary with qcode, class, and other attributes
        """
        # AUTOMATIC FIX: Apply missing API schemas if attributes exist but schemas don't
        if auto_apply_schemas:
            WikidataSemanticManager.apply_missing_api_schemas(prim)

        # Try new USD semantic schema format first
        qcode_label_attr = prim.GetAttribute("semantics:labels:wikidata_qcode")

        if qcode_label_attr:
            # New semantic schema format
            qcodes = qcode_label_attr.Get()
            if not qcodes:
                return None

            attributes = {
                'qcode': list(qcodes) if qcodes else [],
                'id': qcodes[0] if qcodes else None  # First qcode for compatibility
            }

            # Get class labels
            class_label_attr = prim.GetAttribute("semantics:labels:wikidata_class")
            if class_label_attr:
                classes = class_label_attr.Get()
                if classes:
                    attributes['class'] = list(classes)

            # Get semantic params for qcode
            qcode_data_attr = prim.GetAttribute("semantic:wikidata_qcode:params:semanticData")
            if qcode_data_attr:
                data = qcode_data_attr.Get()
                if data:
                    attributes['qcode_semantic_data'] = list(data) if hasattr(data, '__iter__') else data

            qcode_type_attr = prim.GetAttribute("semantic:wikidata_qcode:params:semanticType")
            if qcode_type_attr:
                attributes['qcode_semantic_type'] = qcode_type_attr.Get()

            # Get semantic params for class
            class_data_attr = prim.GetAttribute("semantic:wikidata_class:params:semanticData")
            if class_data_attr:
                data = class_data_attr.Get()
                if data:
                    attributes['class_semantic_data'] = list(data) if hasattr(data, '__iter__') else data

            class_type_attr = prim.GetAttribute("semantic:wikidata_class:params:semanticType")
            if class_type_attr:
                attributes['class_semantic_type'] = class_type_attr.Get()

            class_query_attr = prim.GetAttribute("semantic:wikidata_class:params:query")
            if class_query_attr:
                attributes['query'] = class_query_attr.Get()

            # Get additional metadata
            desc_attr = prim.GetAttribute("simready:wikidata:description")
            if desc_attr:
                attributes['description'] = desc_attr.Get()

            cat_attr = prim.GetAttribute("simready:wikidata:category")
            if cat_attr:
                cats = cat_attr.Get()
                if cats:
                    attributes['category'] = list(cats)

            url_attr = prim.GetAttribute("simready:wikidata:url")
            if url_attr:
                urls = url_attr.Get()
                if urls:
                    attributes['url'] = list(urls)

            return attributes

        # Fall back to old format for backward compatibility
        old_qcode_attr = prim.GetAttribute("simready:wikidata:qcode")
        if old_qcode_attr:
            qcodes = old_qcode_attr.Get()
            if qcodes:
                attributes = {
                    'qcode': list(qcodes) if hasattr(qcodes, '__iter__') else [qcodes],
                    'id': qcodes[0] if hasattr(qcodes, '__iter__') and len(qcodes) > 0 else qcodes
                }

                # Collect all old format attributes
                for attr in prim.GetAttributes():
                    attr_name = attr.GetName()
                    if attr_name.startswith("simready:wikidata:") and attr_name != "simready:wikidata:qcode":
                        key = attr_name.replace("simready:wikidata:", "")
                        value = attr.Get()

                        if hasattr(value, '__iter__') and not isinstance(value, str):
                            value = list(value)

                        attributes[key] = value

                return attributes

        # Even older format
        old_id_attr = prim.GetAttribute("simready:wikidata:id")
        if old_id_attr:
            wikidata_id = old_id_attr.Get()
            if wikidata_id:
                return {'qcode': [wikidata_id], 'id': wikidata_id}

        return None


# ============================================================================
# DENSE CAPTIONS
# ============================================================================

class DenseCaptionManager:
    """Manage dense caption attributes on USD prims"""

    # Custom attribute namespace for captions
    CAPTION_NAMESPACE = "simready:caption"

    @staticmethod
    def add_caption(prim: Usd.Prim, caption: str,
                   caption_type: str = "manual",
                   confidence: float = 1.0,
                   language: str = "en",
                   model: Optional[str] = None) -> bool:
        """
        Add dense caption to a USD prim.

        Args:
            prim: USD prim to add caption to
            caption: Caption text
            caption_type: Type of caption (manual, auto, ai_generated)
            confidence: Confidence score (0.0 to 1.0) for AI-generated captions
            language: Language code (ISO 639-1)
            model: Model name if AI-generated

        Returns:
            True if successful
        """
        ns = DenseCaptionManager.CAPTION_NAMESPACE

        # Add caption text
        text_attr = prim.CreateAttribute(f"{ns}:text", Sdf.ValueTypeNames.String)
        text_attr.Set(caption)

        # Add caption type (Token for better performance)
        type_attr = prim.CreateAttribute(f"{ns}:type", Sdf.ValueTypeNames.Token)
        type_attr.Set(caption_type)
        type_attr.SetDocumentation("Type of caption (manual, auto, ai_generated)")
        type_attr.SetDisplayName("Caption Type")
        type_attr.SetMetadata("allowedTokens", ["manual", "auto", "ai_generated"])

        # Add confidence
        conf_attr = prim.CreateAttribute(f"{ns}:confidence", Sdf.ValueTypeNames.Float)
        conf_attr.Set(max(0.0, min(1.0, confidence)))  # Clamp to [0, 1]
        conf_attr.SetDocumentation("Confidence score for AI-generated captions (0.0 to 1.0)")
        conf_attr.SetDisplayName("Confidence")

        # Add language (Token for better performance - ISO 639-1 codes)
        lang_attr = prim.CreateAttribute(f"{ns}:language", Sdf.ValueTypeNames.Token)
        lang_attr.Set(language)
        lang_attr.SetDocumentation("Language code (ISO 639-1)")
        lang_attr.SetDisplayName("Language")

        # Add model if specified
        if model:
            model_attr = prim.CreateAttribute(f"{ns}:model", Sdf.ValueTypeNames.String)
            model_attr.Set(model)

        # Add timestamp
        import datetime
        timestamp_attr = prim.CreateAttribute(f"{ns}:timestamp", Sdf.ValueTypeNames.String)
        timestamp_attr.Set(datetime.datetime.now().isoformat())

        print(f"[OK] Added caption to {prim.GetPath()}: '{caption[:50]}...'")
        return True

    @staticmethod
    def add_multiple_captions(prim: Usd.Prim, captions: List[Dict]) -> bool:
        """
        Add multiple captions to a prim (e.g., different languages or sources).

        Args:
            prim: USD prim to add captions to
            captions: List of caption dictionaries

        Returns:
            True if successful
        """
        ns = DenseCaptionManager.CAPTION_NAMESPACE

        # Store as JSON array for multiple captions
        captions_attr = prim.CreateAttribute(f"{ns}:captions", Sdf.ValueTypeNames.String)
        captions_attr.Set(json.dumps(captions))

        # Also set primary caption (first one)
        if captions:
            primary = captions[0]
            DenseCaptionManager.add_caption(
                prim,
                caption=primary.get('text', ''),
                caption_type=primary.get('type', 'manual'),
                confidence=primary.get('confidence', 1.0),
                language=primary.get('language', 'en'),
                model=primary.get('model')
            )

        print(f"[OK] Added {len(captions)} captions to {prim.GetPath()}")
        return True

    @staticmethod
    def generate_caption_from_prim(prim: Usd.Prim, use_ai: bool = False) -> str:
        """
        Generate a caption for a prim based on its properties.

        Args:
            prim: USD prim to generate caption for
            use_ai: Whether to use AI model (requires additional setup)

        Returns:
            Generated caption text
        """
        # Basic caption from prim properties
        prim_type = prim.GetTypeName()
        prim_name = prim.GetName()

        caption_parts = []

        # Add type and name
        caption_parts.append(f"A {prim_type}")
        if prim_name:
            caption_parts.append(f"named '{prim_name}'")

        # Add geometry info if mesh
        if prim.IsA(UsdGeom.Mesh):
            mesh = UsdGeom.Mesh(prim)
            face_counts = mesh.GetFaceVertexCountsAttr().Get()
            if face_counts:
                poly_count = len(face_counts)
                caption_parts.append(f"with {poly_count:,} polygons")

        # Add transform info
        if prim.IsA(UsdGeom.Xformable):
            xformable = UsdGeom.Xformable(prim)
            translation = xformable.ComputeLocalToWorldTransform(
                Usd.TimeCode.Default()
            ).ExtractTranslation()
            caption_parts.append(f"positioned at ({translation[0]:.2f}, {translation[1]:.2f}, {translation[2]:.2f})")

        caption = " ".join(caption_parts)

        if use_ai:
            caption += " [AI enhancement would go here]"

        return caption

    @staticmethod
    def get_caption(prim: Usd.Prim) -> Optional[str]:
        """Get primary caption from a prim"""
        ns = DenseCaptionManager.CAPTION_NAMESPACE
        text_attr = prim.GetAttribute(f"{ns}:text")

        if text_attr:
            return text_attr.Get()

        return None

    @staticmethod
    def get_all_captions(prim: Usd.Prim) -> List[Dict]:
        """Get all captions from a prim"""
        ns = DenseCaptionManager.CAPTION_NAMESPACE

        # Try to get multiple captions first
        captions_attr = prim.GetAttribute(f"{ns}:captions")
        if captions_attr:
            captions_json = captions_attr.Get()
            if captions_json:
                try:
                    return json.loads(captions_json)
                except json.JSONDecodeError:
                    pass

        # Fall back to single caption
        caption = DenseCaptionManager.get_caption(prim)
        if caption:
            return [{'text': caption, 'type': 'manual', 'language': 'en'}]

        return []


# ============================================================================
# BATCH OPERATIONS
# ============================================================================

def _match_prim_pattern(prim_path: str, pattern: str) -> bool:
    """
    Check if a prim path matches a pattern.

    Supports wildcards:
    - * matches any characters
    - ? matches single character
    - ** matches any number of path segments

    Examples:
        "/World/Props/lock_*" matches "/World/Props/lock_01", "/World/Props/lock_handle"
        "/World/**/Handles" matches "/World/Props/Door/Handles", "/World/Vehicle/Handles"
        "lock_?" matches "lock_1", "lock_A"

    Args:
        prim_path: Actual prim path to test
        pattern: Pattern with wildcards

    Returns:
        True if path matches pattern
    """
    import re

    # Convert glob pattern to regex
    # Escape special regex characters except * and ?
    regex_pattern = pattern
    regex_pattern = regex_pattern.replace('\\', '\\\\')
    regex_pattern = regex_pattern.replace('.', '\\.')
    regex_pattern = regex_pattern.replace('+', '\\+')
    regex_pattern = regex_pattern.replace('^', '\\^')
    regex_pattern = regex_pattern.replace('$', '\\$')
    regex_pattern = regex_pattern.replace('(', '\\(')
    regex_pattern = regex_pattern.replace(')', '\\)')
    regex_pattern = regex_pattern.replace('[', '\\[')
    regex_pattern = regex_pattern.replace(']', '\\]')
    regex_pattern = regex_pattern.replace('{', '\\{')
    regex_pattern = regex_pattern.replace('}', '\\}')

    # Handle ? (match single character) - DO THIS FIRST before we add regex (?:...)
    regex_pattern = regex_pattern.replace('?', '__QUESTION__')

    # Handle ** (match any path segments, including none)
    regex_pattern = regex_pattern.replace('**', '__DOUBLESTAR__')

    # Handle * (match any characters except /)
    regex_pattern = regex_pattern.replace('*', '[^/]*')

    # Handle ** (restore and make it match across /, including empty)
    # Pattern /**/ should match nothing, /X/, /X/Y/, etc. (zero or more segments)
    # /World/**/Handles should match /World/Handles, /World/X/Handles, /World/X/Y/Handles
    # Use (?:[^/]+/)* which means "zero or more occurrences of (non-slash chars + slash)"
    regex_pattern = regex_pattern.replace('/__DOUBLESTAR__/', '/(?:[^/]+/)*')
    # If ** is at the end or start without surrounding /, match everything
    regex_pattern = regex_pattern.replace('__DOUBLESTAR__', '.*')

    # Restore ? wildcard as . (single char match)
    regex_pattern = regex_pattern.replace('__QUESTION__', '.')

    # Anchor the pattern
    regex_pattern = '^' + regex_pattern + '$'

    return re.match(regex_pattern, prim_path) is not None


def _find_matching_prims(stage: Usd.Stage, pattern: str) -> List[Usd.Prim]:
    """
    Find all prims matching a pattern.

    Args:
        stage: USD stage to search
        pattern: Pattern with wildcards (e.g., "/World/Props/lock_*")

    Returns:
        List of matching prims
    """
    matching_prims = []

    for prim in stage.Traverse():
        prim_path = str(prim.GetPath())
        if _match_prim_pattern(prim_path, pattern):
            matching_prims.append(prim)

    return matching_prims


def add_metadata_to_stage(stage: Usd.Stage, metadata_config: Dict,
                         auto_migrate_hoops: bool = True) -> Dict:
    """
    Add metadata attributes to multiple prims in a stage based on configuration.

    Automatically migrates existing HOOPS metadata when adding Wikidata attributes.

    Supports wildcard patterns in prim paths:
    - * matches any characters (except /)
    - ** matches any path segments
    - ? matches single character

    Examples:
        "/World/Props/lock_*" - matches all prims starting with "lock_"
        "/World/**/Handles" - matches all "Handles" prims at any depth
        "toolbox_??_obj_*" - matches "toolbox_01_obj_00", "toolbox_02_obj_01", etc.

    Args:
        stage: USD stage
        metadata_config: Configuration dictionary with paths (or patterns) and metadata
        auto_migrate_hoops: If True, automatically migrates HOOPS metadata (default: True)

    Returns:
        Results dictionary with success/failure counts
    """
    results = {
        'sensors_added': 0,
        'wikidata_added': 0,
        'captions_added': 0,
        'physics_added': 0,
        'collisions_added': 0,
        'joints_added': 0,
        'hoops_migrated': 0,
        'patterns_matched': 0,
        'errors': []
    }

    for prim_path_or_pattern, metadata in metadata_config.items():
        # Skip comment keys
        if prim_path_or_pattern.startswith('_'):
            continue

        # Check if this is a pattern (contains wildcards)
        is_pattern = '*' in prim_path_or_pattern or '?' in prim_path_or_pattern

        if is_pattern:
            # Find all matching prims
            matching_prims = _find_matching_prims(stage, prim_path_or_pattern)

            if not matching_prims:
                results['errors'].append(f"No prims found matching pattern: {prim_path_or_pattern}")
                continue

            print(f"\n[OK] Pattern '{prim_path_or_pattern}' matched {len(matching_prims)} prim(s)")
            results['patterns_matched'] += len(matching_prims)

            prims_to_process = matching_prims
        else:
            # Exact path - single prim
            prim = stage.GetPrimAtPath(prim_path_or_pattern)

            if not prim or not prim.IsValid():
                results['errors'].append(f"Invalid prim path: {prim_path_or_pattern}")
                continue

            prims_to_process = [prim]

        # Apply metadata to all matched prims
        for prim in prims_to_process:
            # Add collision mesh
            if 'collision' in metadata:
                collision_data = metadata['collision']
                success = PhysicsCollisionManager.add_collision_mesh(
                    prim,
                    collision_data
                )
                if success:
                    results['collisions_added'] += 1

            # Add physics attributes
            if 'physics' in metadata:
                physics_data = metadata['physics']
                success = PhysicsAttributeManager.add_physics_attributes(
                    prim,
                    physics_data
                )
                if success:
                    results['physics_added'] += 1

            # Add sensor attributes
            if 'sensor' in metadata:
                sensor_data = metadata['sensor']
                success = SensorAttributeManager.add_sensor_attributes(
                    prim,
                    sensor_data.get('type'),
                    sensor_data.get('config')
                )
                if success:
                    results['sensors_added'] += 1

            # Add Wikidata semantics (with auto-migration of HOOPS)
            if 'wikidata' in metadata:
                wikidata_data = metadata['wikidata']
                # Support both old and new formats (string or array)
                wikidata_id = wikidata_data.get('id')
                if wikidata_id:
                    # Check if this was an auto-migration before adding (case-insensitive)
                    was_hoops = WikidataSemanticManager._get_qcode_attribute_case_insensitive(
                        prim,
                        "omni:hoops:metadata"
                    ) is not None

                    success = WikidataSemanticManager.add_wikidata_attributes(
                        prim,
                        wikidata_id,  # Can be string or list
                        wikidata_data.get('label'),  # Can be string or list
                        wikidata_data.get('description'),
                        wikidata_data.get('category'),  # Can be string or list
                        auto_migrate_hoops=auto_migrate_hoops
                    )
                    if success:
                        results['wikidata_added'] += 1
                        # Track if this was a HOOPS migration
                        if was_hoops and auto_migrate_hoops:
                            results['hoops_migrated'] += 1

            # Add captions
            if 'caption' in metadata:
                caption_data = metadata['caption']
                if isinstance(caption_data, str):
                    # Simple string caption
                    success = DenseCaptionManager.add_caption(prim, caption_data)
                elif isinstance(caption_data, dict):
                    # Detailed caption
                    success = DenseCaptionManager.add_caption(
                        prim,
                        caption_data.get('text', ''),
                        caption_data.get('type', 'manual'),
                        caption_data.get('confidence', 1.0),
                        caption_data.get('language', 'en'),
                        caption_data.get('model')
                    )
                elif isinstance(caption_data, list):
                    # Multiple captions
                    success = DenseCaptionManager.add_multiple_captions(prim, caption_data)

                if success:
                    results['captions_added'] += 1

    # Handle joints (joints are specified separately at top level, not per-prim)
    if '_joints' in metadata_config:
        joints_list = metadata_config['_joints']
        if isinstance(joints_list, list):
            for joint_config in joints_list:
                success = PhysicsJointManager.add_joint(stage, joint_config)
                if success:
                    results['joints_added'] += 1
        else:
            print(f"  [WARNING]  Warning: '_joints' should be a list of joint configurations")

    return results


def export_metadata_report(stage: Usd.Stage, output_path: str):
    """Export a report of all metadata in the stage"""
    report = {
        'physics': [],
        'collisions': [],
        'joints': [],
        'sensors': [],
        'wikidata': [],
        'captions': []
    }

    for prim in stage.Traverse():
        # Check for physics attributes
        physics_attrs = PhysicsAttributeManager.get_physics_attributes(prim)
        if physics_attrs:
            report['physics'].append({
                'prim_path': str(prim.GetPath()),
                'attributes': physics_attrs
            })

        # Check for collision meshes
        collision_config = PhysicsCollisionManager.get_collision_mesh(prim)
        if collision_config:
            report['collisions'].append({
                'prim_path': str(prim.GetPath()),
                'config': collision_config
            })

        # Check for physics joints
        joint_config = PhysicsJointManager.get_joint(stage, str(prim.GetPath()))
        if joint_config:
            report['joints'].append({
                'prim_path': str(prim.GetPath()),
                'config': joint_config
            })

        # Check for sensor attributes
        sensor_attrs = SensorAttributeManager.get_sensor_attributes(prim)
        if sensor_attrs:
            report['sensors'].append({
                'prim_path': str(prim.GetPath()),
                'attributes': sensor_attrs
            })

        # Check for Wikidata attributes
        wikidata_attrs = WikidataSemanticManager.get_wikidata_attributes(prim)
        if wikidata_attrs:
            report['wikidata'].append({
                'prim_path': str(prim.GetPath()),
                'attributes': wikidata_attrs
            })

        # Check for captions
        captions = DenseCaptionManager.get_all_captions(prim)
        if captions:
            report['captions'].append({
                'prim_path': str(prim.GetPath()),
                'captions': captions
            })

    # Write report
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)

    print(f"\n[OK] Metadata report exported to: {output_path}")
    print(f"  Physics: {len(report['physics'])}")
    print(f"  Collisions: {len(report['collisions'])}")
    print(f"  Joints: {len(report['joints'])}")
    print(f"  Sensors: {len(report['sensors'])}")
    print(f"  Wikidata: {len(report['wikidata'])}")
    print(f"  Captions: {len(report['captions'])}")


def apply_missing_api_schemas_batch(stage: Usd.Stage,
                                     prim_paths: Optional[List[str]] = None,
                                     verbose: bool = True) -> Dict:
    """
    Apply missing SemanticsLabelsAPI schemas to prims with semantic label attributes.

    Scans stage for prims with semantics:labels:* attributes but missing API schemas,
    and applies the required schemas.

    Args:
        stage: USD stage to scan
        prim_paths: Optional list of specific prim paths to check.
                   If None, scans entire stage.
        verbose: If True, print detailed progress messages

    Returns:
        Dictionary with results
    """
    results = {
        'schemas_added': 0,
        'prims_fixed': [],
        'already_correct': 0
    }

    print(f"\n{'='*80}")
    print("APPLYING MISSING USD API SCHEMAS TO SEMANTIC LABELS")
    print(f"{'='*80}\n")

    # Determine which prims to check
    if prim_paths:
        prims_to_check = []
        for path in prim_paths:
            prim = stage.GetPrimAtPath(path)
            if prim and prim.IsValid():
                prims_to_check.append(prim)
    else:
        prims_to_check = list(stage.Traverse())

    print(f"Scanning {len(prims_to_check)} prims for semantic labels...\n")

    # Check each prim
    for prim in prims_to_check:
        if WikidataSemanticManager.apply_missing_api_schemas(prim, verbose=verbose):
            results['schemas_added'] += 1
            results['prims_fixed'].append(str(prim.GetPath()))

    # Print summary
    print(f"\n{'='*80}")
    print("API SCHEMA APPLICATION SUMMARY")
    print(f"{'='*80}")
    print(f"  [OK] Prims fixed: {results['schemas_added']}")

    if results['prims_fixed']:
        print(f"\nPrims with schemas added:")
        for path in results['prims_fixed']:
            print(f"  - {path}")

    print()
    return results


def migrate_hoops_metadata_batch(stage: Usd.Stage,
                                  preserve_original: bool = True,
                                  prim_paths: Optional[List[str]] = None,
                                  verbose: bool = False) -> Dict:
    """
    Batch migrate Omniverse HOOPS metadata to USD semantic schema.

    Scans stage for prims with 'omni:hoops:metadata:*' (case-insensitive qcode)
    and migrates them to the standard USD semantic schema format.

    Args:
        stage: USD stage to scan
        preserve_original: If True, keeps original HOOPS attributes
        prim_paths: Optional list of specific prim paths to migrate.
                   If None, scans entire stage.
        verbose: If True, prints detailed information about each prim

    Returns:
        Dictionary with migration results
    """
    results = {
        'migrated': 0,
        'skipped': 0,
        'failed': 0,
        'no_hoops': 0,
        'migrated_prims': [],
        'skipped_prims': [],
        'failed_prims': [],
        'no_hoops_prims': []
    }

    print(f"\n{'='*80}")
    print("MIGRATING OMNIVERSE HOOPS METADATA TO USD SEMANTIC SCHEMA")
    print(f"{'='*80}\n")

    # Determine which prims to check
    if prim_paths:
        prims_to_check = []
        for path in prim_paths:
            prim = stage.GetPrimAtPath(path)
            if prim and prim.IsValid():
                prims_to_check.append(prim)
            else:
                print(f"[WARNING]  Invalid prim path: {path}")
                results['failed'] += 1
                results['failed_prims'].append(path)
    else:
        # Scan entire stage
        prims_to_check = list(stage.Traverse())

    print(f"Scanning {len(prims_to_check)} prims for HOOPS metadata...")
    if verbose:
        print()

    # First pass: identify all prims with HOOPS metadata
    hoops_prims = []
    for prim in prims_to_check:
        # Case-insensitive check for HOOPS qcode
        hoops_attr = WikidataSemanticManager._get_qcode_attribute_case_insensitive(
            prim,
            "omni:hoops:metadata"
        )

        if hoops_attr:
            hoops_prims.append(prim)
            if verbose:
                qcode = hoops_attr.Get()
                attr_name = hoops_attr.GetName()
                print(f"  [FOUND] Found HOOPS: {prim.GetPath()} ({attr_name}: {qcode})")

    print(f"Found {len(hoops_prims)} prims with HOOPS metadata\n")

    # Migrate each prim
    for prim in hoops_prims:
        prim_path = str(prim.GetPath())

        try:
            # Check if already has semantic labels BEFORE migration
            existing_semantic = prim.GetAttribute("semantics:labels:wikidata_qcode")
            has_semantic = existing_semantic and existing_semantic.Get()

            if verbose and has_semantic:
                print(f"  [WARNING]  {prim_path} already has semantic labels, will skip")

            success = WikidataSemanticManager.migrate_from_omniverse_hoops(
                prim,
                preserve_original=preserve_original
            )

            if success:
                results['migrated'] += 1
                results['migrated_prims'].append(prim_path)
            else:
                results['skipped'] += 1
                results['skipped_prims'].append(prim_path)
                if verbose and not has_semantic:
                    print(f"  [WARNING]  {prim_path} skipped for unknown reason")

        except Exception as e:
            print(f"[ERROR] Error migrating {prim_path}: {e}")
            results['failed'] += 1
            results['failed_prims'].append(prim_path)

    # Print summary
    print(f"\n{'='*80}")
    print("MIGRATION SUMMARY")
    print(f"{'='*80}")
    print(f"  [OK] Migrated: {results['migrated']} prims")
    print(f"  [WARNING]  Skipped: {results['skipped']} prims (already have semantic labels)")
    print(f"  [ERROR] Failed: {results['failed']} prims")

    if results['migrated'] > 0:
        print(f"\nMigrated prims:")
        for path in results['migrated_prims']:
            print(f"  - {path}")

    if results['skipped'] > 0:
        print(f"\nSkipped prims:")
        for path in results['skipped_prims']:
            print(f"  - {path}")

    if results['failed'] > 0:
        print(f"\nFailed prims:")
        for path in results['failed_prims']:
            print(f"  - {path}")

    print()
    return results


# ============================================================================
# COMMAND LINE INTERFACE
# ============================================================================

def main():
    """Main CLI function"""
    parser = argparse.ArgumentParser(
        description="Add metadata attributes to USD files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Add physics properties from JSON config
  python usd_add_metadata_attributes.py scene.usda --config physics_config.json

  # Add sensor to a prim
  python usd_add_metadata_attributes.py scene.usda --add-sensor /World/Sensors/Radar radar

  # Add Wikidata semantic (auto-migrates any existing HOOPS metadata)
  python usd_add_metadata_attributes.py scene.usda --add-wikidata /World/Car Q1420 "Motor vehicle"

  # Add caption
  python usd_add_metadata_attributes.py scene.usda --add-caption /World/Building "Modern office building"

  # Add from JSON config (physics, sensors, wikidata, captions, auto-migrates HOOPS where found)
  python usd_add_metadata_attributes.py scene.usda --config metadata.json

  # Standalone: Migrate all Omniverse HOOPS metadata to USD semantic schema
  python usd_add_metadata_attributes.py scene.usda --migrate-hoops

  # Standalone: Migrate and remove original HOOPS attributes
  python usd_add_metadata_attributes.py scene.usda --migrate-hoops --remove-hoops

  # Batch: Apply missing API schemas to all prims with existing semantic labels
  python usd_add_metadata_attributes.py scene.usda --apply-schemas

  # Export metadata report
  python usd_add_metadata_attributes.py scene.usda --export-report report.json

Note: API schemas are AUTOMATICALLY applied to semantic labels when reading or writing
      metadata. Use --apply-schemas for explicit batch processing of files created before
      API schema support or by other tools.

      HOOPS metadata (omni:hoops:metadata:*) is automatically migrated to USD semantic
      schema when adding Wikidata attributes. The qcode attribute name is matched
      case-insensitively (Qcode, QCode, qcode, qCode, QCODE all supported).
      Use --migrate-hoops for standalone bulk migration without adding new metadata.
        """
    )

    parser.add_argument('filepath', help='Path to USD file')
    parser.add_argument('--add-sensor', nargs=2, metavar=('PATH', 'TYPE'),
                       help='Add sensor to prim (path and sensor type)')
    parser.add_argument('--add-wikidata', nargs='+', metavar='ARGS',
                       help='Add Wikidata to prim (path, id, label)')
    parser.add_argument('--add-caption', nargs=2, metavar=('PATH', 'TEXT'),
                       help='Add caption to prim')
    parser.add_argument('--config', type=str,
                       help='JSON config file with metadata to add')
    parser.add_argument('--export-report', type=str,
                       help='Export metadata report to JSON file')
    parser.add_argument('--migrate-hoops', action='store_true',
                       help='Migrate Omniverse HOOPS metadata to USD semantic schema')
    parser.add_argument('--preserve-hoops', action='store_true', default=True,
                       help='Preserve original HOOPS attributes after migration (default: True)')
    parser.add_argument('--remove-hoops', action='store_true',
                       help='Remove original HOOPS attributes after migration')
    parser.add_argument('--apply-schemas', action='store_true',
                       help='Batch process: Apply missing SemanticsLabelsAPI schemas (normally auto-applied)')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Enable verbose logging for migration operations')
    parser.add_argument('--output', '-o', type=str,
                       help='Output USD file (default: modify in place)')

    args = parser.parse_args()

    # Open stage
    print(f"Opening USD file: {args.filepath}")
    stage = Usd.Stage.Open(args.filepath)

    if not stage:
        print(f"Error: Could not open USD file: {args.filepath}")
        sys.exit(1)

    modified = False

    # Add sensor
    if args.add_sensor:
        prim_path, sensor_type = args.add_sensor
        prim = stage.GetPrimAtPath(prim_path)
        if prim and prim.IsValid():
            SensorAttributeManager.add_sensor_attributes(prim, sensor_type)
            modified = True
        else:
            print(f"Error: Invalid prim path: {prim_path}")

    # Add Wikidata
    if args.add_wikidata:
        if len(args.add_wikidata) < 2:
            print("Error: --add-wikidata requires at least path and Wikidata ID")
        else:
            prim_path = args.add_wikidata[0]
            wikidata_id = args.add_wikidata[1]
            label = args.add_wikidata[2] if len(args.add_wikidata) > 2 else None

            prim = stage.GetPrimAtPath(prim_path)
            if prim and prim.IsValid():
                WikidataSemanticManager.add_wikidata_attributes(prim, wikidata_id, label)
                modified = True
            else:
                print(f"Error: Invalid prim path: {prim_path}")

    # Add caption
    if args.add_caption:
        prim_path, caption = args.add_caption
        prim = stage.GetPrimAtPath(prim_path)
        if prim and prim.IsValid():
            DenseCaptionManager.add_caption(prim, caption)
            modified = True
        else:
            print(f"Error: Invalid prim path: {prim_path}")

    # Add from config
    if args.config:
        with open(args.config, 'r', encoding='utf-8') as f:
            config = json.load(f)

        results = add_metadata_to_stage(stage, config)
        print(f"\n[OK] Metadata added from config:")
        if results['patterns_matched'] > 0:
            print(f"  Patterns matched: {results['patterns_matched']} prims")
        print(f"  Physics: {results['physics_added']}")
        print(f"  Collisions: {results['collisions_added']}")
        print(f"  Joints: {results['joints_added']}")
        print(f"  Sensors: {results['sensors_added']}")
        print(f"  Wikidata: {results['wikidata_added']}")
        if results['hoops_migrated'] > 0:
            print(f"  HOOPS auto-migrated: {results['hoops_migrated']}")
        print(f"  Captions: {results['captions_added']}")

        if results['errors']:
            print(f"  Errors: {len(results['errors'])}")
            for error in results['errors']:
                print(f"    - {error}")

        modified = True

    # Migrate HOOPS metadata
    if args.migrate_hoops:
        # Determine whether to preserve or remove original attributes
        preserve = not args.remove_hoops
        results = migrate_hoops_metadata_batch(
            stage,
            preserve_original=preserve,
            verbose=args.verbose
        )

        if results['migrated'] > 0:
            modified = True

    # Apply missing API schemas
    if args.apply_schemas:
        results = apply_missing_api_schemas_batch(stage)

        if results['schemas_added'] > 0:
            modified = True

    # Export report
    if args.export_report:
        export_metadata_report(stage, args.export_report)

    # Save if modified
    if modified:
        output_path = args.output or args.filepath
        stage.GetRootLayer().Save()
        print(f"\n[OK] Saved USD file: {output_path}")

    print("\nDone!")


if __name__ == "__main__":
    main()
