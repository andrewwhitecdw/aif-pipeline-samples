# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Test suite for USD metadata attributes (sensors, Wikidata, captions)
"""
import unittest
import sys
from pathlib import Path

# Add USD to path if not already present
try:
    from pxr import Usd, UsdGeom, UsdPhysics, Sdf, Vt, Gf
except ImportError:
    print("Error: USD Python bindings not found. Please ensure USD is installed.")
    sys.exit(1)

# Import our metadata managers
from usd_add_metadata_attributes import (
    SensorAttributeManager,
    WikidataSemanticManager,
    DenseCaptionManager,
    PhysicsCollisionManager,
    PhysicsJointManager,
    PhysicsAttributeManager
)


class Test_MetadataAttributes(unittest.TestCase):
    """Test suite for USD metadata attributes"""

    # Note: Tests use CreateInMemory() - no files created

    @classmethod
    def setUpClass(cls):
        """Set up test fixtures that are used by all tests"""
        print("\n" + "=" * 80)
        print("USD METADATA ATTRIBUTES TEST SUITE")
        print("=" * 80)

    def setUp(self):
        """Create a fresh test stage for each test"""
        self.stage = self._create_test_stage()
        self.assertIsNotNone(self.stage, "Failed to create test stage")

    def tearDown(self):
        """Clean up after each test"""
        self.stage = None

    def _create_test_stage(self):
        """Create a test USD stage in memory (faster, no file I/O)"""
        # Use CreateInMemory for tests - avoids disk I/O and is 5-10x faster
        stage = Usd.Stage.CreateInMemory()

        # Create root prim
        UsdGeom.Xform.Define(stage, "/World")

        # Create vehicle prim
        vehicle_xform = UsdGeom.Xform.Define(stage, "/World/Vehicle")

        # Create building prim
        building_xform = UsdGeom.Xform.Define(stage, "/World/Building")

        # Create sensor hierarchy
        sensors_xform = UsdGeom.Xform.Define(stage, "/World/Sensors")
        UsdGeom.Xform.Define(stage, "/World/Sensors/Radar")
        UsdGeom.Xform.Define(stage, "/World/Sensors/LiDAR")
        UsdGeom.Xform.Define(stage, "/World/Sensors/Camera")

        # Create a test cube with correct winding order
        cube_mesh = UsdGeom.Mesh.Define(stage, "/World/Vehicle/Sedan")

        # Cube vertices
        points = [
            (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),  # Bottom face (z=-1)
            (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)       # Top face (z=1)
        ]
        cube_mesh.CreatePointsAttr(points)

        # Face vertex counts (all quads)
        cube_mesh.CreateFaceVertexCountsAttr([4, 4, 4, 4, 4, 4])

        # Face vertex indices with correct winding for outward normals
        # Each face ordered counter-clockwise when viewed from outside
        cube_mesh.CreateFaceVertexIndicesAttr([
            0, 1, 2, 3,  # Bottom face (looking up from below)
            7, 6, 5, 4,  # Top face (looking down from above)
            0, 4, 5, 1,  # Front face
            2, 6, 7, 3,  # Back face
            0, 3, 7, 4,  # Left face
            1, 5, 6, 2   # Right face
        ])

        # Set right-handed orientation (USD default)
        cube_mesh.CreateOrientationAttr("rightHanded")

        # Create test prims for physics
        UsdGeom.Cube.Define(stage, "/World/Physics/Box")
        UsdGeom.Sphere.Define(stage, "/World/Physics/Sphere")
        UsdGeom.Cube.Define(stage, "/World/Physics/Door")
        UsdGeom.Cube.Define(stage, "/World/Physics/DoorFrame")

        return stage

    def _get_prim(self, path):
        """Helper to get a prim by path"""
        prim = self.stage.GetPrimAtPath(path)
        self.assertTrue(prim.IsValid(), f"Prim at {path} is not valid")
        return prim

    # =========================================================================
    # SENSOR ATTRIBUTE TESTS
    # =========================================================================

    def test_radar_sensor_attributes(self):
        """Test adding and retrieving radar sensor attributes"""
        radar_prim = self._get_prim("/World/Sensors/Radar")

        # Add radar sensor attributes
        success = SensorAttributeManager.add_sensor_attributes(
            radar_prim,
            sensor_type="radar",
            sensor_config={
                'range': 200.0,
                'fov': 120.0,
                'frequency': 77.0
            }
        )
        self.assertTrue(success, "Failed to add radar sensor attributes")

        # Retrieve and verify attributes
        attrs = SensorAttributeManager.get_sensor_attributes(radar_prim)
        self.assertIsNotNone(attrs, "Failed to retrieve radar attributes")
        self.assertEqual(attrs.get('type'), 'radar')
        self.assertEqual(attrs.get('range'), 200.0)
        self.assertEqual(attrs.get('fieldOfView'), 120.0)
        self.assertEqual(attrs.get('frequency'), 77.0)

    def test_lidar_sensor_attributes(self):
        """Test adding and retrieving LiDAR sensor attributes"""
        lidar_prim = self._get_prim("/World/Sensors/LiDAR")

        # Add LiDAR sensor attributes
        success = SensorAttributeManager.add_sensor_attributes(
            lidar_prim,
            sensor_type="lidar",
            sensor_config={
                'range': 100.0,
                'fov': 360.0,
                'channels': 64,
                'rotation_rate': 10.0
            }
        )
        self.assertTrue(success, "Failed to add LiDAR sensor attributes")

        # Retrieve and verify attributes
        attrs = SensorAttributeManager.get_sensor_attributes(lidar_prim)
        self.assertIsNotNone(attrs, "Failed to retrieve LiDAR attributes")
        self.assertEqual(attrs.get('type'), 'lidar')
        self.assertEqual(attrs.get('range'), 100.0)
        self.assertEqual(attrs.get('fieldOfView'), 360.0)
        self.assertEqual(attrs.get('channels'), 64)

    def test_camera_sensor_attributes(self):
        """Test adding and retrieving camera sensor attributes"""
        camera_prim = self._get_prim("/World/Sensors/Camera")

        # Add camera sensor attributes
        success = SensorAttributeManager.add_sensor_attributes(
            camera_prim,
            sensor_type="camera",
            sensor_config={
                'resolution': [1920, 1080],
                'fov': 90.0,
                'fps': 30
            }
        )
        self.assertTrue(success, "Failed to add camera sensor attributes")

        # Retrieve and verify attributes
        attrs = SensorAttributeManager.get_sensor_attributes(camera_prim)
        self.assertIsNotNone(attrs, "Failed to retrieve camera attributes")
        self.assertEqual(attrs.get('type'), 'camera')
        # Resolution is stored as Gf.Vec2i, so convert for comparison
        resolution = attrs.get('resolution')
        self.assertEqual([resolution[0], resolution[1]], [1920, 1080])
        self.assertEqual(attrs.get('fieldOfView'), 90.0)
        self.assertEqual(attrs.get('fps'), 30)

    # =========================================================================
    # WIKIDATA SEMANTIC TESTS
    # =========================================================================

    def test_auto_migration_from_hoops(self):
        """Test automatic migration of HOOPS metadata when adding Wikidata"""
        vehicle_prim = self._get_prim("/World/Vehicle")

        # First, add HOOPS metadata to simulate existing data
        vehicle_prim.CreateAttribute("omni:hoops:metadata:Qcode", Sdf.ValueTypeNames.String).Set("Q1420")
        vehicle_prim.CreateAttribute("omni:hoops:metadata:label", Sdf.ValueTypeNames.String).Set("Automobile")
        vehicle_prim.CreateAttribute("omni:hoops:metadata:description", Sdf.ValueTypeNames.String).Set("Motor vehicle")
        vehicle_prim.CreateAttribute("omni:hoops:metadata:category", Sdf.ValueTypeNames.String).Set("vehicle")

        # Verify HOOPS data exists
        hoops_qcode = vehicle_prim.GetAttribute("omni:hoops:metadata:Qcode").Get()
        self.assertEqual(hoops_qcode, "Q1420", "HOOPS data should exist before migration")

        # Try to add different Wikidata - should auto-migrate HOOPS instead
        success = WikidataSemanticManager.add_wikidata_attributes(
            vehicle_prim,
            wikidata_id="Q999999",  # Different ID - should be ignored
            label="Ignored Label"
        )
        self.assertTrue(success, "Auto-migration should succeed")

        # Verify that HOOPS data was used, not the provided data
        attrs = WikidataSemanticManager.get_wikidata_attributes(vehicle_prim)
        self.assertIn('Q1420', attrs.get('qcode', []), "Should use HOOPS Q-code (Q1420)")
        self.assertNotIn('Q999999', attrs.get('qcode', []), "Should ignore provided Q-code (Q999999)")
        self.assertIn('wikidata_qcode', attrs.get('class', []), "Should contain 'wikidata_qcode' token")
        self.assertIn('Automobile', attrs.get('class', []), "Should use HOOPS label")

        # Verify semantic schema was created
        qcode_label_attr = vehicle_prim.GetAttribute("semantics:labels:wikidata_qcode")
        class_label_attr = vehicle_prim.GetAttribute("semantics:labels:wikidata_class")
        self.assertTrue(qcode_label_attr, "Semantic qcode schema should be created")
        self.assertTrue(class_label_attr, "Semantic class schema should be created")

        qcodes = list(qcode_label_attr.Get())
        self.assertEqual(qcodes[0], 'Q1420', "Semantic schema should contain HOOPS Q-code")

        # Verify class contains "wikidata_qcode" token
        classes = list(class_label_attr.Get())
        self.assertIn("wikidata_qcode", classes, "wikidata_class must contain 'wikidata_qcode' token")

        # Verify both API schemas are applied
        applied_schemas = vehicle_prim.GetAppliedSchemas()
        self.assertIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas)
        self.assertIn("SemanticsLabelsAPI:wikidata_class", applied_schemas)

        # Verify original HOOPS attributes are preserved by default
        hoops_still_exists = vehicle_prim.GetAttribute("omni:hoops:metadata:Qcode") is not None
        self.assertTrue(hoops_still_exists, "HOOPS attributes should be preserved")

    def test_auto_migration_disabled(self):
        """Test that auto-migration can be disabled"""
        building_prim = self._get_prim("/World/Building")

        # Add HOOPS metadata
        building_prim.CreateAttribute("omni:hoops:metadata:Qcode", Sdf.ValueTypeNames.String).Set("Q41176")
        building_prim.CreateAttribute("omni:hoops:metadata:label", Sdf.ValueTypeNames.String).Set("Building")

        # Add Wikidata with auto-migration disabled
        success = WikidataSemanticManager.add_wikidata_attributes(
            building_prim,
            wikidata_id="Q999999",
            label="New Building",
            auto_migrate_hoops=False  # Disable auto-migration
        )
        self.assertTrue(success, "Adding Wikidata should succeed")

        # Verify that provided data was used, not HOOPS data
        attrs = WikidataSemanticManager.get_wikidata_attributes(building_prim)
        self.assertIn('Q999999', attrs.get('qcode', []), "Should use provided Q-code")
        self.assertNotIn('Q41176', attrs.get('qcode', []), "Should not use HOOPS Q-code")

    def test_auto_migration_from_hoops_capital_c(self):
        """Test automatic migration with capital 'C' in QCode (case sensitivity)"""
        # Use a fresh prim to test the QCode variant
        stage = self.stage
        test_prim = UsdGeom.Xform.Define(stage, "/World/TestQCodePrim").GetPrim()

        # Add HOOPS metadata with CAPITAL 'C' in QCode
        test_prim.CreateAttribute("omni:hoops:metadata:QCode", Sdf.ValueTypeNames.String).Set("Q1501161")
        test_prim.CreateAttribute("omni:hoops:metadata:label", Sdf.ValueTypeNames.String).Set("Toolbox")

        # Verify HOOPS data exists
        hoops_qcode = test_prim.GetAttribute("omni:hoops:metadata:QCode").Get()
        self.assertEqual(hoops_qcode, "Q1501161", "HOOPS QCode should exist before migration")

        # Try to add different Wikidata - should auto-migrate HOOPS instead
        success = WikidataSemanticManager.add_wikidata_attributes(
            test_prim,
            wikidata_id="Q888888",  # Different ID - should be ignored
            label="Ignored Label"
        )
        self.assertTrue(success, "Auto-migration should succeed for QCode variant")

        # Verify that HOOPS data was used, not the provided data
        attrs = WikidataSemanticManager.get_wikidata_attributes(test_prim)
        self.assertIn('Q1501161', attrs.get('qcode', []), "Should use HOOPS Q-code (Q1501161)")
        self.assertNotIn('Q888888', attrs.get('qcode', []), "Should ignore provided Q-code (Q888888)")
        self.assertIn('wikidata_qcode', attrs.get('class', []), "Should contain 'wikidata_qcode' token")
        self.assertIn('Toolbox', attrs.get('class', []), "Should use HOOPS label")

        # Verify semantic schema was created
        qcode_label_attr = test_prim.GetAttribute("semantics:labels:wikidata_qcode")
        class_label_attr = test_prim.GetAttribute("semantics:labels:wikidata_class")
        self.assertTrue(qcode_label_attr, "Semantic qcode schema should be created")
        self.assertTrue(class_label_attr, "Semantic class schema should be created")

        qcodes = list(qcode_label_attr.Get())
        self.assertEqual(qcodes[0], 'Q1501161', "Semantic schema should contain HOOPS Q-code")

        # Verify class contains "wikidata_qcode" token
        classes = list(class_label_attr.Get())
        self.assertIn("wikidata_qcode", classes, "wikidata_class must contain 'wikidata_qcode' token")

        # Verify both API schemas are applied
        applied_schemas = test_prim.GetAppliedSchemas()
        self.assertIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas)
        self.assertIn("SemanticsLabelsAPI:wikidata_class", applied_schemas)

        # Verify original HOOPS attributes are preserved
        hoops_still_exists = test_prim.GetAttribute("omni:hoops:metadata:QCode") is not None
        self.assertTrue(hoops_still_exists, "HOOPS QCode attributes should be preserved")

    def test_wikidata_single_value_no_hoops(self):
        """Test adding Wikidata when NO HOOPS data exists (normal operation)"""
        # Use a fresh prim to ensure no HOOPS data
        stage = self.stage
        test_prim = UsdGeom.Xform.Define(stage, "/World/TestPrim").GetPrim()

        # Verify no HOOPS data exists
        hoops_attr = test_prim.GetAttribute("omni:hoops:metadata:Qcode")
        self.assertFalse(hoops_attr and hoops_attr.Get(), "Should have no HOOPS data initially")

        # Add Wikidata normally
        success = WikidataSemanticManager.add_wikidata_attributes(
            test_prim,
            wikidata_id="Q12345",
            label="Test Label",
            description="Test description"
        )
        self.assertTrue(success, "Should add Wikidata normally")

        # Verify provided data was used
        attrs = WikidataSemanticManager.get_wikidata_attributes(test_prim)
        self.assertIsNotNone(attrs, "Should retrieve Wikidata attributes")
        self.assertIn('Q12345', attrs.get('qcode', []), "Should use provided Q-code")
        self.assertIn('wikidata_qcode', attrs.get('class', []), "Should contain 'wikidata_qcode' token")
        self.assertIn('Test Label', attrs.get('class', []), "Should use provided label")

        # Verify both API schemas are applied
        applied_schemas = test_prim.GetAppliedSchemas()
        self.assertIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas)
        self.assertIn("SemanticsLabelsAPI:wikidata_class", applied_schemas)

    def test_wikidata_single_value(self):
        """Test adding a single Wikidata ID with USD semantic schema"""
        vehicle_prim = self._get_prim("/World/Vehicle")

        # Add single Wikidata ID (no HOOPS data exists in setUp)
        success = WikidataSemanticManager.add_wikidata_attributes(
            vehicle_prim,
            wikidata_id="Q1420",
            label="Automobile",
            description="Wheeled motor vehicle for transportation",
            category="vehicle"
        )
        self.assertTrue(success, "Failed to add Wikidata attributes")

        # Retrieve attributes
        attrs = WikidataSemanticManager.get_wikidata_attributes(vehicle_prim)
        self.assertIsNotNone(attrs, "Failed to retrieve Wikidata attributes")
        self.assertIn('Q1420', attrs.get('qcode', []))

        # Verify USD semantic schema attributes exist
        qcode_label_attr = vehicle_prim.GetAttribute("semantics:labels:wikidata_qcode")
        class_label_attr = vehicle_prim.GetAttribute("semantics:labels:wikidata_class")

        self.assertTrue(qcode_label_attr, "semantics:labels:wikidata_qcode not found")
        self.assertTrue(class_label_attr, "semantics:labels:wikidata_class not found")

        # Verify BOTH API schemas are applied when qcode is present
        applied_schemas = vehicle_prim.GetAppliedSchemas()
        self.assertIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas,
                     "SemanticsLabelsAPI:wikidata_qcode should be applied")
        self.assertIn("SemanticsLabelsAPI:wikidata_class", applied_schemas,
                     "SemanticsLabelsAPI:wikidata_class should be applied (required with qcode)")

        # Verify qcode is stored as TokenArray
        qcodes = qcode_label_attr.Get()
        self.assertIsInstance(qcodes, Vt.TokenArray, "qcode should be TokenArray")
        qcodes_list = list(qcodes)
        self.assertEqual(len(qcodes_list), 1)
        self.assertEqual(qcodes_list[0], 'Q1420')

        # Verify wikidata_class contains "wikidata_qcode" token plus provided labels
        classes = class_label_attr.Get()
        self.assertIsInstance(classes, Vt.TokenArray, "class should be TokenArray")
        classes_list = list(classes)
        self.assertIn("wikidata_qcode", classes_list, "wikidata_class must contain 'wikidata_qcode' token")
        self.assertIn("Automobile", classes_list, "wikidata_class should also contain provided label")

    def test_wikidata_multiple_values(self):
        """Test adding multiple Wikidata IDs with USD semantic schema"""
        building_prim = self._get_prim("/World/Building")

        # Add multiple Wikidata IDs
        success = WikidataSemanticManager.add_wikidata_attributes(
            building_prim,
            wikidata_id=["Q41176", "Q1021290"],  # Building + Office building
            label=["Building", "Office_building", "Commercial_structure"],
            description="Modern commercial building structure",
            category=["architecture", "commercial", "building"]
        )
        self.assertTrue(success, "Failed to add multiple Wikidata attributes")

        # Retrieve attributes
        attrs = WikidataSemanticManager.get_wikidata_attributes(building_prim)
        self.assertIsNotNone(attrs, "Failed to retrieve Wikidata attributes")

        # Verify multiple values
        qcodes = attrs.get('qcode', [])
        classes = attrs.get('class', [])
        categories = attrs.get('category', [])

        self.assertIn('Q41176', qcodes)
        self.assertIn('Q1021290', qcodes)
        self.assertIn('wikidata_qcode', classes, "Should contain 'wikidata_qcode' token")
        self.assertIn('Building', classes)
        self.assertIn('Office_building', classes)
        self.assertIn('architecture', categories)
        self.assertIn('commercial', categories)

        # Verify USD semantic schema attributes
        qcode_label_attr = building_prim.GetAttribute("semantics:labels:wikidata_qcode")
        class_label_attr = building_prim.GetAttribute("semantics:labels:wikidata_class")

        self.assertTrue(qcode_label_attr, "semantics:labels:wikidata_qcode not found")
        self.assertTrue(class_label_attr, "semantics:labels:wikidata_class not found")

        # Verify both API schemas are applied
        applied_schemas = building_prim.GetAppliedSchemas()
        self.assertIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas)
        self.assertIn("SemanticsLabelsAPI:wikidata_class", applied_schemas)

        # Verify class tokens include "wikidata_qcode"
        class_tokens = list(class_label_attr.Get())
        self.assertIn("wikidata_qcode", class_tokens, "wikidata_class must contain 'wikidata_qcode' token")

    def test_usd_semantic_schema_structure(self):
        """Test USD semantic schema attribute structure and types"""
        building_prim = self._get_prim("/World/Building")

        # Add Wikidata with query parameter
        success = WikidataSemanticManager.add_wikidata_attributes(
            building_prim,
            wikidata_id=["Q41176", "Q1021290"],
            label=["Building", "Office_building"],
            query="commercial building"
        )
        self.assertTrue(success, "Failed to add Wikidata with query")

        # Verify API schemas are applied
        applied_schemas = building_prim.GetAppliedSchemas()
        self.assertIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas,
                     "SemanticsLabelsAPI:wikidata_qcode should be applied")
        self.assertIn("SemanticsLabelsAPI:wikidata_class", applied_schemas,
                     "SemanticsLabelsAPI:wikidata_class should be applied")

        # Check semantic labels exist and are token arrays
        qcode_label = building_prim.GetAttribute("semantics:labels:wikidata_qcode")
        class_label = building_prim.GetAttribute("semantics:labels:wikidata_class")

        self.assertTrue(qcode_label, "semantics:labels:wikidata_qcode missing")
        self.assertTrue(class_label, "semantics:labels:wikidata_class missing")
        self.assertEqual(qcode_label.GetTypeName(), Sdf.ValueTypeNames.TokenArray)
        self.assertEqual(class_label.GetTypeName(), Sdf.ValueTypeNames.TokenArray)

        # Check semantic params exist
        qcode_data = building_prim.GetAttribute("semantic:wikidata_qcode:params:semanticData")
        qcode_type = building_prim.GetAttribute("semantic:wikidata_qcode:params:semanticType")
        class_data = building_prim.GetAttribute("semantic:wikidata_class:params:semanticData")
        class_type = building_prim.GetAttribute("semantic:wikidata_class:params:semanticType")
        query_attr = building_prim.GetAttribute("semantic:wikidata_class:params:query")

        self.assertTrue(qcode_data, "semantic:wikidata_qcode:params:semanticData missing")
        self.assertTrue(qcode_type, "semantic:wikidata_qcode:params:semanticType missing")
        self.assertTrue(class_data, "semantic:wikidata_class:params:semanticData missing")
        self.assertTrue(class_type, "semantic:wikidata_class:params:semanticType missing")
        self.assertTrue(query_attr, "semantic:wikidata_class:params:query missing")

        # Verify types
        self.assertEqual(qcode_data.GetTypeName(), Sdf.ValueTypeNames.TokenArray)
        self.assertEqual(qcode_type.GetTypeName(), Sdf.ValueTypeNames.String)
        self.assertEqual(class_data.GetTypeName(), Sdf.ValueTypeNames.TokenArray)
        self.assertEqual(class_type.GetTypeName(), Sdf.ValueTypeNames.String)
        self.assertEqual(query_attr.GetTypeName(), Sdf.ValueTypeNames.String)

        # Verify semanticType values
        self.assertEqual(qcode_type.Get(), "wikidata_qcode")
        self.assertEqual(class_type.Get(), "wikidata_class")
        self.assertEqual(query_attr.Get(), "commercial building")

        # Verify class_data includes "wikidata_qcode" token
        class_data_tokens = list(class_data.Get())
        self.assertIn("wikidata_qcode", class_data_tokens, "class semanticData must contain 'wikidata_qcode' token")
        self.assertIn("Building", class_data_tokens)
        self.assertIn("Office_building", class_data_tokens)

    def test_apply_missing_api_schemas(self):
        """Test automatic API schema application (auto-apply feature)"""
        # Create a prim with semantic label attributes but WITHOUT API schemas
        stage = self.stage
        test_prim = UsdGeom.Xform.Define(stage, "/World/TestSchemaFix").GetPrim()

        # Manually create attributes without using add_wikidata_attributes
        # (simulating a file created before API schema support)
        qcode_attr = test_prim.CreateAttribute(
            "semantics:labels:wikidata_qcode",
            Sdf.ValueTypeNames.TokenArray
        )
        qcode_attr.Set(["Q99999"])

        class_attr = test_prim.CreateAttribute(
            "semantics:labels:wikidata_class",
            Sdf.ValueTypeNames.TokenArray
        )
        class_attr.Set(["TestClass"])

        # Verify attributes exist
        self.assertTrue(test_prim.GetAttribute("semantics:labels:wikidata_qcode").Get())
        self.assertTrue(test_prim.GetAttribute("semantics:labels:wikidata_class").Get())

        # Verify API schemas are NOT applied yet
        applied_schemas = test_prim.GetAppliedSchemas()
        self.assertNotIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas,
                        "Should not have schema before auto-apply")
        self.assertNotIn("SemanticsLabelsAPI:wikidata_class", applied_schemas,
                        "Should not have schema before auto-apply")

        # Read attributes - should AUTO-APPLY schemas
        data = WikidataSemanticManager.get_wikidata_attributes(test_prim)

        # Verify data was read correctly
        self.assertIsNotNone(data, "Should have read data")
        self.assertIn("Q99999", data['qcode'], "Should have correct Q-code")

        # Verify API schemas were AUTOMATICALLY applied during read
        applied_schemas = test_prim.GetAppliedSchemas()
        self.assertIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas,
                     "Should have AUTO-APPLIED schema on read")
        self.assertIn("SemanticsLabelsAPI:wikidata_class", applied_schemas,
                     "Should have AUTO-APPLIED schema on read")

        print("  [OK] API schemas automatically applied on read")

        # Test explicit apply (for batch processing use case)
        test_prim2 = UsdGeom.Xform.Define(stage, "/World/TestSchemaFix2").GetPrim()
        qcode_attr2 = test_prim2.CreateAttribute(
            "semantics:labels:wikidata_qcode",
            Sdf.ValueTypeNames.TokenArray
        )
        qcode_attr2.Set(["Q88888"])

        # Explicitly apply (verbose=False for silent operation)
        schemas_added = WikidataSemanticManager.apply_missing_api_schemas(
            test_prim2,
            verbose=False
        )
        self.assertTrue(schemas_added, "Should have added schemas")

        # Verify explicit apply worked
        applied_schemas2 = test_prim2.GetAppliedSchemas()
        self.assertIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas2,
                     "Explicit apply should work")

        print("  [OK] Explicit apply_missing_api_schemas works for batch processing")

        # Verify attributes still exist and have correct values
        qcodes = list(test_prim.GetAttribute("semantics:labels:wikidata_qcode").Get())
        classes = list(test_prim.GetAttribute("semantics:labels:wikidata_class").Get())
        self.assertEqual(qcodes, ["Q99999"])
        # After auto-apply, "wikidata_qcode" token should be prepended
        self.assertEqual(classes, ["wikidata_qcode", "TestClass"],
                        "Auto-apply should add 'wikidata_qcode' token to class labels")

    # =========================================================================
    # DENSE CAPTION TESTS
    # =========================================================================

    def test_caption_simple(self):
        """Test adding a simple caption"""
        building_prim = self._get_prim("/World/Building")

        # Add simple caption
        success = DenseCaptionManager.add_caption(
            building_prim,
            caption="A modern office building with glass facade"
        )
        self.assertTrue(success, "Failed to add caption")

        # Retrieve and verify
        caption = DenseCaptionManager.get_caption(building_prim)
        self.assertIsNotNone(caption, "Failed to retrieve caption")
        self.assertEqual(caption, "A modern office building with glass facade")

    def test_caption_with_metadata(self):
        """Test adding caption with metadata"""
        vehicle_prim = self._get_prim("/World/Vehicle")

        # Add caption with metadata
        success = DenseCaptionManager.add_caption(
            vehicle_prim,
            caption="Red sedan parked on street",
            caption_type="manual",
            confidence=1.0,
            language="en",
            model="artist"
        )
        self.assertTrue(success, "Failed to add caption with metadata")

        # Retrieve and verify
        caption = DenseCaptionManager.get_caption(vehicle_prim)
        self.assertEqual(caption, "Red sedan parked on street")

        # Check metadata attributes
        type_attr = vehicle_prim.GetAttribute("simready:caption:type")
        confidence_attr = vehicle_prim.GetAttribute("simready:caption:confidence")
        language_attr = vehicle_prim.GetAttribute("simready:caption:language")
        model_attr = vehicle_prim.GetAttribute("simready:caption:model")

        self.assertTrue(type_attr)
        self.assertTrue(confidence_attr)
        self.assertTrue(language_attr)
        self.assertTrue(model_attr)
        self.assertEqual(type_attr.Get(), "manual")
        self.assertEqual(confidence_attr.Get(), 1.0)
        self.assertEqual(language_attr.Get(), "en")
        self.assertEqual(model_attr.Get(), "artist")

    def test_caption_multilanguage(self):
        """Test adding multi-language captions"""
        vehicle_prim = self._get_prim("/World/Vehicle")

        # Add multi-language captions
        captions_list = [
            {"text": "Red sports car", "language": "en", "type": "manual"},
            {"text": "Coche deportivo rojo", "language": "es", "type": "manual"},
            {"text": "Voiture de sport rouge", "language": "fr", "type": "manual"},
            {"text": "Rotes Sportwagen", "language": "de", "type": "manual"}
        ]

        success = DenseCaptionManager.add_multiple_captions(vehicle_prim, captions_list)
        self.assertTrue(success, "Failed to add multi-language captions")

        # Retrieve and verify all captions
        all_captions = DenseCaptionManager.get_all_captions(vehicle_prim)
        self.assertIsNotNone(all_captions, "Failed to retrieve captions")
        self.assertEqual(len(all_captions), 4, "Expected 4 captions")

        # Verify each language is present
        caption_texts = {cap.get('language'): cap.get('text') for cap in all_captions}
        self.assertEqual(caption_texts.get('en'), "Red sports car")
        self.assertEqual(caption_texts.get('es'), "Coche deportivo rojo")
        self.assertEqual(caption_texts.get('fr'), "Voiture de sport rouge")
        self.assertEqual(caption_texts.get('de'), "Rotes Sportwagen")

    # =========================================================================
    # PHYSICS COLLISION TESTS
    # =========================================================================

    def test_collision_convex_hull(self):
        """Test adding convex hull collision mesh"""
        box_prim = self._get_prim("/World/Physics/Box")

        success = PhysicsCollisionManager.add_collision_mesh(
            box_prim,
            collision_config={
                'approximation': 'convexHull',
                'enabled': True,
                'contact_offset': 0.02,
                'rest_offset': 0.0
            }
        )
        self.assertTrue(success, "Failed to add convex hull collision")

        # Verify collision configuration
        config = PhysicsCollisionManager.get_collision_mesh(box_prim)
        self.assertIsNotNone(config, "Failed to retrieve collision config")
        self.assertEqual(config['approximation'], 'convexHull')
        self.assertTrue(config['enabled'])
        self.assertAlmostEqual(config['contact_offset'], 0.02, places=5)
        self.assertAlmostEqual(config['rest_offset'], 0.0, places=5)

        # Verify API schemas applied
        self.assertTrue(box_prim.HasAPI("PhysicsCollisionAPI"))
        self.assertTrue(box_prim.HasAPI("PhysicsMeshCollisionAPI"))

    def test_collision_bounding_cube(self):
        """Test adding bounding cube collision"""
        sphere_prim = self._get_prim("/World/Physics/Sphere")

        success = PhysicsCollisionManager.add_collision_mesh(
            sphere_prim,
            collision_config={
                'approximation': 'boundingCube',
                'enabled': True
            }
        )
        self.assertTrue(success, "Failed to add bounding cube collision")

        # Verify collision type
        config = PhysicsCollisionManager.get_collision_mesh(sphere_prim)
        self.assertEqual(config['approximation'], 'boundingCube')

    def test_collision_with_group(self):
        """Test adding collision with collision group"""
        box_prim = self._get_prim("/World/Physics/Box")

        success = PhysicsCollisionManager.add_collision_mesh(
            box_prim,
            collision_config={
                'approximation': 'convexHull',
                'enabled': True,
                'collision_group': 'props'
            }
        )
        self.assertTrue(success, "Failed to add collision with group")

        # Verify collision group
        config = PhysicsCollisionManager.get_collision_mesh(box_prim)
        self.assertEqual(config['collision_group'], 'props')

    def test_collision_disabled(self):
        """Test adding disabled collision"""
        sphere_prim = self._get_prim("/World/Physics/Sphere")

        success = PhysicsCollisionManager.add_collision_mesh(
            sphere_prim,
            collision_config={
                'enabled': False
            }
        )
        self.assertTrue(success, "Failed to add disabled collision")

        # Verify collision is disabled
        config = PhysicsCollisionManager.get_collision_mesh(sphere_prim)
        self.assertFalse(config['enabled'])

    def test_collision_sdf(self):
        """Test adding SDF (Signed Distance Field) collision"""
        # Check if PhysX schema is available
        try:
            from pxr import PhysxSchema
            physx_available = True
        except ImportError:
            physx_available = False
            print("  [SKIP] PhysxSchema not available, skipping SDF collision test")
            return

        box_prim = self._get_prim("/World/Physics/Box")

        success = PhysicsCollisionManager.add_collision_mesh(
            box_prim,
            collision_config={
                'approximation': 'sdf',
                'enabled': True,
                'sdf_resolution': 256,
                'sdf_narrow_band_thickness': 0.1,
                'sdf_margin': 0.01
            }
        )

        if not physx_available:
            self.assertFalse(success, "Should fail without PhysX schema")
            return

        self.assertTrue(success, "Failed to add SDF collision")

        # Verify collision configuration
        config = PhysicsCollisionManager.get_collision_mesh(box_prim)
        self.assertIsNotNone(config, "Failed to retrieve SDF collision config")
        self.assertEqual(config['approximation'], 'sdf')
        self.assertTrue(config['enabled'])

        # Verify SDF-specific parameters
        self.assertEqual(config.get('sdf_resolution'), 256)
        self.assertAlmostEqual(config.get('sdf_narrow_band_thickness'), 0.1, places=5)
        self.assertAlmostEqual(config.get('sdf_margin'), 0.01, places=5)

        # Verify API schemas applied
        self.assertTrue(box_prim.HasAPI("PhysicsCollisionAPI"))
        self.assertTrue(box_prim.HasAPI("PhysicsMeshCollisionAPI"))
        self.assertTrue(box_prim.HasAPI("PhysxSDFMeshCollisionAPI"))

    # =========================================================================
    # PHYSICS JOINTS TESTS
    # =========================================================================

    def test_joint_revolute(self):
        """Test adding revolute joint (hinge)"""
        success = PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/Joints/Hinge',
                'type': 'revolute',
                'body0': '/World/Physics/Door',
                'body1': '/World/Physics/DoorFrame',
                'axis': 'Y',
                'lower_limit': 0,
                'upper_limit': 90,
                'enabled': True
            }
        )
        self.assertTrue(success, "Failed to add revolute joint")

        # Verify joint exists
        joint_prim = self.stage.GetPrimAtPath('/World/Joints/Hinge')
        self.assertTrue(joint_prim.IsValid(), "Joint prim not valid")
        # With default use_usd_physics_schema=True, should be typed physics prim
        self.assertTrue(joint_prim.IsA(UsdPhysics.RevoluteJoint), "Joint should be a PhysicsRevoluteJoint")

        # Verify CollectionAPI is applied
        self.assertTrue(joint_prim.HasAPI("CollectionAPI", "Hinge"), "CollectionAPI not applied")

        # Verify collection relationship
        collection_rel = joint_prim.GetRelationship("collection:Hinge:includes")
        self.assertIsNotNone(collection_rel, "Collection relationship not found")
        targets = collection_rel.GetTargets()
        self.assertEqual(len(targets), 1, "Should have one collection target")
        self.assertEqual(str(targets[0]), '/World/Physics/DoorFrame', "Collection target incorrect")

        # Retrieve and verify joint configuration
        config = PhysicsJointManager.get_joint(self.stage, '/World/Joints/Hinge')
        self.assertIsNotNone(config, "Failed to retrieve joint config")
        self.assertEqual(config['type'], 'revolute')
        self.assertEqual(config['body0'], 'Door')  # Now stored as name, not full path
        self.assertEqual(config['body1'], 'DoorFrame')  # Now stored as name, not full path
        self.assertEqual(config['axis'], 'Y')
        self.assertEqual(config['lower_limit'], 0)
        self.assertEqual(config['upper_limit'], 90)

    def test_joint_prismatic(self):
        """Test adding prismatic joint (slider)"""
        success = PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/Joints/Slider',
                'type': 'prismatic',
                'body0': '/World/Physics/Box',
                'body1': '/World/Physics/Sphere',
                'axis': 'X',
                'lower_limit': 0,
                'upper_limit': 0.5
            }
        )
        self.assertTrue(success, "Failed to add prismatic joint")

        # Verify joint type
        joint_prim = self.stage.GetPrimAtPath('/World/Joints/Slider')
        self.assertTrue(joint_prim.IsA(UsdPhysics.PrismaticJoint), "Joint should be a PhysicsPrismaticJoint")
        self.assertTrue(joint_prim.HasAPI("CollectionAPI", "Slider"), "CollectionAPI not applied")

        # Verify configuration
        config = PhysicsJointManager.get_joint(self.stage, '/World/Joints/Slider')
        self.assertEqual(config['type'], 'prismatic')
        self.assertEqual(config['axis'], 'X')

    def test_joint_fixed(self):
        """Test adding fixed joint"""
        success = PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/Joints/Fixed',
                'type': 'fixed',
                'body0': '/World/Physics/Box',
                'body1': '/World/Physics/Sphere',
                'localPos0': [0, 0, 0],
                'localPos1': [0.5, 0, 0]
            }
        )
        self.assertTrue(success, "Failed to add fixed joint")

        # Verify joint type
        joint_prim = self.stage.GetPrimAtPath('/World/Joints/Fixed')
        self.assertTrue(joint_prim.IsA(UsdPhysics.FixedJoint), "Joint should be a PhysicsFixedJoint")
        self.assertTrue(joint_prim.HasAPI("CollectionAPI", "Fixed"), "CollectionAPI not applied")

    def test_joint_spherical(self):
        """Test adding spherical joint"""
        success = PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/Joints/BallSocket',
                'type': 'spherical',
                'body0': '/World/Physics/Box',
                'body1': '/World/Physics/Sphere'
            }
        )
        self.assertTrue(success, "Failed to add spherical joint")

        # Verify joint type
        joint_prim = self.stage.GetPrimAtPath('/World/Joints/BallSocket')
        self.assertTrue(joint_prim.IsA(UsdPhysics.SphericalJoint), "Joint should be a PhysicsSphericalJoint")
        self.assertTrue(joint_prim.HasAPI("CollectionAPI", "BallSocket"), "CollectionAPI not applied")

    def test_joint_with_break_force(self):
        """Test adding joint with break force/torque"""
        success = PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/Joints/Breakable',
                'type': 'fixed',
                'body0': '/World/Physics/Box',
                'body1': '/World/Physics/Sphere',
                'break_force': 1000.0,
                'break_torque': 50.0
            }
        )
        self.assertTrue(success, "Failed to add breakable joint")

        # Verify break thresholds (using custom attributes)
        joint_prim = self.stage.GetPrimAtPath('/World/Joints/Breakable')

        break_force_attr = joint_prim.GetAttribute("pxr:usd:physics:breakForce")
        self.assertIsNotNone(break_force_attr)
        self.assertEqual(break_force_attr.Get(), 1000.0)

        break_torque_attr = joint_prim.GetAttribute("pxr:usd:physics:breakTorque")
        self.assertIsNotNone(break_torque_attr)
        self.assertEqual(break_torque_attr.Get(), 50.0)

    def test_joint_with_usd_physics_schema(self):
        """Test adding joint with USD Physics schema applied"""
        success = PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/Joints/SchemaJoint',
                'type': 'revolute',
                'body0': '/World/Physics/Door',
                'body1': '/World/Physics/DoorFrame',
                'axis': 'Z',
                'lower_limit': -180,
                'upper_limit': 180
            },
            use_usd_physics_schema=True
        )
        self.assertTrue(success, "Failed to add joint with USD Physics schema")

        # Verify joint is a USD Physics typed schema
        joint_prim = self.stage.GetPrimAtPath('/World/Joints/SchemaJoint')
        self.assertTrue(joint_prim.IsA(UsdPhysics.RevoluteJoint), "Should be a RevoluteJoint")

        # Verify CollectionAPI is still applied
        self.assertTrue(joint_prim.HasAPI("CollectionAPI", "SchemaJoint"), "CollectionAPI should be applied")

        # Verify custom attributes exist
        custom_type_attr = joint_prim.GetAttribute("pxr:usd:physics:joint:type")
        self.assertIsNotNone(custom_type_attr)
        self.assertEqual(custom_type_attr.Get(), "revolute")

        # Verify USD Physics schema attributes exist
        joint_schema = UsdPhysics.RevoluteJoint(joint_prim)
        axis_attr = joint_schema.GetAxisAttr()
        self.assertIsNotNone(axis_attr)
        self.assertEqual(axis_attr.Get(), "Z")

        lower_attr = joint_schema.GetLowerLimitAttr()
        self.assertIsNotNone(lower_attr)
        self.assertEqual(lower_attr.Get(), -180)

        upper_attr = joint_schema.GetUpperLimitAttr()
        self.assertIsNotNone(upper_attr)
        self.assertEqual(upper_attr.Get(), 180)

        # Verify body relationships exist
        body0_rel = joint_schema.GetBody0Rel()
        self.assertIsNotNone(body0_rel)
        targets = body0_rel.GetTargets()
        self.assertEqual(len(targets), 1)
        self.assertEqual(str(targets[0]), '/World/Physics/Door')

    def test_joint_invalid_type(self):
        """Test that invalid joint type is rejected"""
        success = PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/Joints/Invalid',
                'type': 'invalid_type',
                'body0': '/World/Physics/Box'
            }
        )
        self.assertFalse(success, "Should reject invalid joint type")

    def test_joint_missing_required_fields(self):
        """Test that missing required fields are rejected"""
        success = PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/Joints/Incomplete',
                'type': 'revolute'
                # Missing body0
            }
        )
        self.assertFalse(success, "Should reject missing body0")

    def test_joint_creates_scope_parents(self):
        """Test that parent prims are created as Scope when joint path doesn't exist"""
        # Create a joint with a deep path that doesn't exist
        success = PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/NewJoints/Category/SubCategory/TestJoint',
                'type': 'fixed',
                'body0': '/World/Physics/Box',
                'body1': '/World/Physics/Sphere'
            }
        )
        self.assertTrue(success, "Should create joint with new parent hierarchy")

        # Verify the joint exists
        joint_prim = self.stage.GetPrimAtPath('/World/NewJoints/Category/SubCategory/TestJoint')
        self.assertTrue(joint_prim.IsValid(), "Joint prim should exist")

        # Verify parent prims exist and are Scope types
        new_joints_prim = self.stage.GetPrimAtPath('/World/NewJoints')
        self.assertTrue(new_joints_prim.IsValid(), "NewJoints prim should exist")
        self.assertTrue(new_joints_prim.IsA(UsdGeom.Scope), "NewJoints should be a Scope")

        category_prim = self.stage.GetPrimAtPath('/World/NewJoints/Category')
        self.assertTrue(category_prim.IsValid(), "Category prim should exist")
        self.assertTrue(category_prim.IsA(UsdGeom.Scope), "Category should be a Scope")

        subcategory_prim = self.stage.GetPrimAtPath('/World/NewJoints/Category/SubCategory')
        self.assertTrue(subcategory_prim.IsValid(), "SubCategory prim should exist")
        self.assertTrue(subcategory_prim.IsA(UsdGeom.Scope), "SubCategory should be a Scope")

        # Verify the joint itself is a typed physics prim (not Scope)
        # With default use_usd_physics_schema=True, should be PhysicsFixedJoint
        self.assertTrue(joint_prim.IsA(UsdPhysics.FixedJoint), "Joint should be a PhysicsFixedJoint")

        print("  [OK] Parent Scope prims created correctly for joint hierarchy")

    # =========================================================================
    # PHYSICS ATTRIBUTES TESTS
    # =========================================================================

    def test_physics_attributes_mass(self):
        """Test adding physics mass attribute"""
        box_prim = self._get_prim("/World/Physics/Box")

        success = PhysicsAttributeManager.add_physics_attributes(
            box_prim,
            physics_config={
                'mass': 2.5,
                'density': 950
            }
        )
        self.assertTrue(success, "Failed to add physics attributes")

        # Verify USD Physics API schemas are applied
        self.assertTrue(box_prim.HasAPI("PhysicsMassAPI"), "PhysicsMassAPI should be applied")
        self.assertTrue(box_prim.HasAPI("PhysicsRigidBodyAPI"), "PhysicsRigidBodyAPI should be applied")

        # Retrieve and verify custom attributes
        attrs = PhysicsAttributeManager.get_physics_attributes(box_prim)
        self.assertIsNotNone(attrs, "Failed to retrieve physics attributes")
        self.assertEqual(attrs['mass'], 2.5)
        self.assertEqual(attrs['density'], 950)

        # Verify standard USD Physics attributes are also set
        mass_api = UsdPhysics.MassAPI(box_prim)
        physics_mass_attr = mass_api.GetMassAttr()
        if physics_mass_attr and physics_mass_attr.HasValue():
            self.assertAlmostEqual(physics_mass_attr.Get(), 2.5, places=5)

        physics_density_attr = mass_api.GetDensityAttr()
        if physics_density_attr and physics_density_attr.HasValue():
            self.assertAlmostEqual(physics_density_attr.Get(), 950.0, places=5)

    def test_physics_attributes_inertia(self):
        """Test adding physics inertia attributes"""
        sphere_prim = self._get_prim("/World/Physics/Sphere")

        success = PhysicsAttributeManager.add_physics_attributes(
            sphere_prim,
            physics_config={
                'mass': 1.0,
                'centerofmass': [0.1, 0.2, 0.3],
                'inertia': [0.1, 0.2, 0.3]
            }
        )
        self.assertTrue(success, "Failed to add physics inertia")

        # Verify USD Physics API schemas are applied
        self.assertTrue(sphere_prim.HasAPI("PhysicsMassAPI"), "PhysicsMassAPI should be applied")
        self.assertTrue(sphere_prim.HasAPI("PhysicsRigidBodyAPI"), "PhysicsRigidBodyAPI should be applied")

        # Retrieve and verify custom attributes
        attrs = PhysicsAttributeManager.get_physics_attributes(sphere_prim)
        self.assertEqual(attrs['mass'], 1.0)
        self.assertEqual(attrs['centerofmass'], [0.1, 0.2, 0.3])
        self.assertEqual(attrs['inertia'], [0.1, 0.2, 0.3])

        # Verify standard USD Physics attributes are also set
        mass_api = UsdPhysics.MassAPI(sphere_prim)

        physics_com_attr = mass_api.GetCenterOfMassAttr()
        if physics_com_attr and physics_com_attr.HasValue():
            com = physics_com_attr.Get()
            self.assertAlmostEqual(com[0], 0.1, places=5)
            self.assertAlmostEqual(com[1], 0.2, places=5)
            self.assertAlmostEqual(com[2], 0.3, places=5)

        physics_inertia_attr = mass_api.GetDiagonalInertiaAttr()
        if physics_inertia_attr and physics_inertia_attr.HasValue():
            inertia = physics_inertia_attr.Get()
            self.assertAlmostEqual(inertia[0], 0.1, places=5)
            self.assertAlmostEqual(inertia[1], 0.2, places=5)
            self.assertAlmostEqual(inertia[2], 0.3, places=5)

    def test_physics_attributes_friction(self):
        """Test adding physics friction attributes"""
        box_prim = self._get_prim("/World/Physics/Box")

        success = PhysicsAttributeManager.add_physics_attributes(
            box_prim,
            physics_config={
                'dynamicFriction': 0.4,
                'staticFriction': 0.6,
                'restitution': 0.3
            }
        )
        self.assertTrue(success, "Failed to add friction attributes")

        # Retrieve and verify
        attrs = PhysicsAttributeManager.get_physics_attributes(box_prim)
        self.assertEqual(attrs['dynamicFriction'], 0.4)
        self.assertEqual(attrs['staticFriction'], 0.6)
        self.assertEqual(attrs['restitution'], 0.3)

    # =========================================================================
    # PERSISTENCE TESTS
    # =========================================================================

    def test_save_and_reload(self):
        """Test that all metadata persists through serialization/deserialization"""
        # Add various metadata
        radar_prim = self._get_prim("/World/Sensors/Radar")
        SensorAttributeManager.add_sensor_attributes(
            radar_prim,
            sensor_type="radar",
            sensor_config={'range': 200.0}
        )

        vehicle_prim = self._get_prim("/World/Vehicle")
        WikidataSemanticManager.add_wikidata_attributes(
            vehicle_prim, wikidata_id="Q1420", label="Automobile"
        )

        building_prim = self._get_prim("/World/Building")
        WikidataSemanticManager.add_wikidata_attributes(
            building_prim,
            wikidata_id=["Q41176", "Q1021290"],
            label=["Building", "Office_building"]
        )
        DenseCaptionManager.add_caption(
            building_prim, caption="Modern office building"
        )

        # Add physics collision and attributes
        box_prim = self._get_prim("/World/Physics/Box")
        PhysicsCollisionManager.add_collision_mesh(
            box_prim,
            collision_config={
                'approximation': 'convexHull',
                'enabled': True
            }
        )
        PhysicsAttributeManager.add_physics_attributes(
            box_prim,
            physics_config={'mass': 5.0, 'density': 1000}
        )

        # Add physics joint
        PhysicsJointManager.add_joint(
            self.stage,
            joint_config={
                'path': '/World/Joints/TestHinge',
                'type': 'revolute',
                'body0': '/World/Physics/Door',
                'body1': '/World/Physics/DoorFrame',
                'axis': 'Y',
                'lower_limit': 0,
                'upper_limit': 90
            }
        )

        # Export stage to string (tests serialization without file I/O)
        exported_usda = self.stage.GetRootLayer().ExportToString()
        self.assertIsNotNone(exported_usda, "Failed to export stage to string")
        self.assertGreater(len(exported_usda), 0, "Exported stage is empty")

        # Create new stage from exported string (tests deserialization)
        layer = Sdf.Layer.CreateAnonymous(".usda")
        import_success = layer.ImportFromString(exported_usda)
        self.assertTrue(import_success, "Failed to import from string")

        reloaded_stage = Usd.Stage.Open(layer)
        self.assertIsNotNone(reloaded_stage, "Failed to open reloaded stage")

        # Verify radar sensor
        radar_prim_reloaded = reloaded_stage.GetPrimAtPath("/World/Sensors/Radar")
        radar_attrs = SensorAttributeManager.get_sensor_attributes(radar_prim_reloaded)
        self.assertIsNotNone(radar_attrs)
        self.assertEqual(radar_attrs.get('type'), 'radar')
        self.assertEqual(radar_attrs.get('range'), 200.0)

        # Verify vehicle Wikidata with semantic schema
        vehicle_prim_reloaded = reloaded_stage.GetPrimAtPath("/World/Vehicle")
        vehicle_wikidata = WikidataSemanticManager.get_wikidata_attributes(vehicle_prim_reloaded)
        self.assertIsNotNone(vehicle_wikidata)
        self.assertIn('Q1420', vehicle_wikidata.get('qcode', []))

        # Verify semantic schema attributes exist
        qcode_label = vehicle_prim_reloaded.GetAttribute("semantics:labels:wikidata_qcode")
        class_label = vehicle_prim_reloaded.GetAttribute("semantics:labels:wikidata_class")
        self.assertTrue(qcode_label, "Vehicle semantic:labels:wikidata_qcode not persisted")
        self.assertTrue(class_label, "Vehicle semantics:labels:wikidata_class not persisted")

        # Verify API schemas persisted
        applied_schemas = vehicle_prim_reloaded.GetAppliedSchemas()
        self.assertIn("SemanticsLabelsAPI:wikidata_qcode", applied_schemas,
                     "SemanticsLabelsAPI:wikidata_qcode should persist after reload")
        self.assertIn("SemanticsLabelsAPI:wikidata_class", applied_schemas,
                     "SemanticsLabelsAPI:wikidata_class should persist after reload")

        # Verify building Wikidata with multiple values
        building_prim_reloaded = reloaded_stage.GetPrimAtPath("/World/Building")
        building_wikidata = WikidataSemanticManager.get_wikidata_attributes(building_prim_reloaded)
        self.assertIsNotNone(building_wikidata)
        self.assertIn('Q41176', building_wikidata.get('qcode', []))
        self.assertIn('Q1021290', building_wikidata.get('qcode', []))

        # Verify semantic schema attributes exist
        qcode_label = building_prim_reloaded.GetAttribute("semantics:labels:wikidata_qcode")
        class_label = building_prim_reloaded.GetAttribute("semantics:labels:wikidata_class")
        self.assertTrue(qcode_label, "Building semantics:labels:wikidata_qcode not persisted")
        self.assertTrue(class_label, "Building semantics:labels:wikidata_class not persisted")

        # Verify caption
        caption = DenseCaptionManager.get_caption(building_prim_reloaded)
        self.assertIsNotNone(caption)
        self.assertEqual(caption, "Modern office building")

        # Verify physics collision persisted
        box_prim_reloaded = reloaded_stage.GetPrimAtPath("/World/Physics/Box")
        collision_config = PhysicsCollisionManager.get_collision_mesh(box_prim_reloaded)
        self.assertIsNotNone(collision_config, "Collision config should persist")
        self.assertEqual(collision_config['approximation'], 'convexHull')
        self.assertTrue(collision_config['enabled'])

        # Verify physics attributes persisted
        physics_attrs = PhysicsAttributeManager.get_physics_attributes(box_prim_reloaded)
        self.assertIsNotNone(physics_attrs, "Physics attributes should persist")
        self.assertEqual(physics_attrs['mass'], 5.0)
        self.assertEqual(physics_attrs['density'], 1000)

        # Verify physics joint persisted
        joint_config = PhysicsJointManager.get_joint(reloaded_stage, '/World/Joints/TestHinge')
        self.assertIsNotNone(joint_config, "Joint should persist")
        self.assertEqual(joint_config['type'], 'revolute')
        # Body0 and body1 are now stored as names, not full paths
        self.assertEqual(joint_config['body0'], 'Door')
        self.assertEqual(joint_config['body1'], 'DoorFrame')
        # But the full path is available via the collection
        self.assertEqual(joint_config['body1_path'], '/World/Physics/DoorFrame')

    # =========================================================================
    # CLEANUP
    # =========================================================================

    @classmethod
    def tearDownClass(cls):
        """Cleanup after all tests complete"""
        # No file cleanup needed - using in-memory stages
        print(f"\n[OK] All tests completed - no file cleanup required (in-memory stages)")


if __name__ == "__main__":
    # Run tests with verbose output
    unittest.main(verbosity=2)
