# AI Factory Equipment Metadata Templates

This directory contains metadata templates for AI Factory equipment types. The templates follow USD naming conventions and use a two-level namespace hierarchy:

- **`aif:core:`** - Common properties shared across all equipment types
- **`aif:spec:`** - Equipment-specific properties

## Quick Start

### Generate a Metadata Template

```bash
python ../create_metadata_template.py --output cdu_metadata.json --type cdu
python ../create_metadata_template.py --output crah_metadata.json --type crah
python ../create_metadata_template.py --output ups_metadata.json --type ups
python ../create_metadata_template.py --output gb300_rack_metadata.json --type gb300_rack
```

### Regenerate Templates from CSV

After updating CSV files in `source/`:

```bash
python regenerate_templates.py
```

Refer to `source/README.md` for the detailed workflow.

## Architecture

The metadata system uses a modular approach with shared and equipment-specific properties:

```
metadata/
├── create_metadata_template.py    # Main script to generate metadata.json
└── templates/
    ├── common_properties.py       # Generated: Properties shared across all equipment (15 props)
    ├── cdu_template.py            # Generated: CDU-specific properties (61 props)
    ├── crah_template.py           # Generated: CRAH-specific properties (31 props)
    ├── ups_template.py            # Generated: UPS-specific properties (31 props)
    ├── gb300_rack_template.py     # Generated: GB300_Rack-specific properties (7 props, with values)
    ├── regenerate_templates.py    # Script to regenerate templates from CSV source files
    └── source/                    # CSV source files with USD types and namespaces
        ├── Common.csv             # Common properties (aif:core namespace)
        ├── CDU.csv                # CDU-specific properties (aif:spec namespace)
        ├── CRAH.csv               # CRAH-specific properties (aif:spec namespace)
        ├── UPS.csv                # UPS-specific properties (aif:spec namespace)
        ├── GB300_Rack.csv         # GB300_Rack-specific properties (with pre-filled values)
        ├── README.md              # Documentation for source files and workflow
        └── README.html            # HTML version of documentation
```

## Property Naming Conventions

All properties follow **USD naming conventions** with a simple two-level namespace hierarchy:

### Namespace Structure

1. **Common Properties**: `aif:core:propertyName`
   - Shared across all equipment types
   - Examples: `aif:core:manufacturer`, `aif:core:modelNumber`, `aif:core:weight`

2. **Equipment-Specific Properties**: `aif:spec:propertyName`
   - Unique to each equipment type
   - Examples: `aif:spec:coolingCapacity`, `aif:spec:nominalVoltage`, `aif:spec:batteryType`

### Naming Rules

- **Base format**: `lowerCamelCase` (USD standard)
- **Always namespaced**: Use `aif:core:` or `aif:spec:` prefix to avoid conflicts
- **No category sub-namespaces**: All specific properties use the same `aif:spec:` prefix

### Examples

```
aif:core:manufacturer             # Common property
aif:core:assetVersion             # Common property
aif:spec:coolingCapacity          # Equipment-specific
aif:spec:nominalVoltage           # Equipment-specific
aif:spec:batteryFloatVoltage      # Equipment-specific
aif:spec:fwsSupplyConnection      # Equipment-specific
```

## Common Properties (`aif:core:`)

All equipment types include these 15 shared properties with the `aif:core:` namespace:

- **Manufacturer Info**: `manufacturer`, `modelNumber`
- **Physical Dimensions**: `overallGeometryDimensions`, `weight`, `height`, `width`, `depth`
- **Installation**: `installationClearance`, `accessibilityRequirement`
- **Asset Metadata**: `assetVersion`, `assetClass`, `assetDescription`, `assetCreationDate`
- **Tooling Versions**: `sceneOptimizerVersion`, `assetValidatorVersion`
- **Documentation**: `connectsToModelDocumentation`

### Version and Date Formats

- **Version Numbers**: Use [Semantic Versioning (SemVer)](https://semver.org/) format: `MAJOR.MINOR.PATCH`
  - Start at `0.1.0` for early-stage/experimental metadata
  - Increment MINOR for backwards-compatible additions
  - Increment MAJOR for breaking changes
  - Example: `aif:core:assetVersion: "0.1.0"`

- **Dates**: Use [ISO 8601](https://en.wikipedia.org/wiki/ISO_8601) format: `YYYY-MM-DD`
  - Simple date: `"2026-01-21"`
  - With time: `"2026-01-21T14:30:00Z"`
  - Example: `aif:core:assetCreationDate: "2026-01-21"`

## Equipment Types

### CDU (Coolant Distribution Unit)

**Total Properties**: 76 (15 common + 61 specific)

**Specific Properties Include**:
- Cooling properties (capacity curves, flow rates, temperatures)
- Pump properties (speed, redundancy, power consumption, flow curves)
- Electrical properties (voltage, current, frequency, power ratings)
- Piping connections (FWS/TCS supply/return with unique IDs)
- Filtration and circuit volumes
- Motor specifications and control

**Example**:
```bash
python create_metadata_template.py --output cdu_metadata.json --type cdu
```

### CRAH (Computer Room Air Handler)

**Total Properties**: 46 (15 common + 31 specific)

**Specific Properties Include**:
- Cooling capacity (nominal, total, sensible)
- Fan and airflow properties (CFM, pressure, motor power)
- Coil properties (rows, face velocity)
- Piping (diameters, connections)
- Electrical properties (voltage, current, frequency, phase, panel access)
- Additional features (humidification, filters, monitoring)

**Example**:
```bash
python create_metadata_template.py --output crah_metadata.json --type crah
```

### UPS (Uninterruptible Power Supply)

**Total Properties**: 46 (15 common + 31 specific)

**Specific Properties Include**:
- Input electrical properties (voltage, current, frequency, phase, THDi)
- Battery properties (type, voltage, charging)
- Output properties (voltage, frequency, phase, THD)
- Physical and environmental (enclosure, temperature, humidity, altitude)
- Communication (options, protocols, compatibility)

**Example**:
```bash
python create_metadata_template.py --output ups_metadata.json --type ups
```

### GB300_Rack (NVIDIA DGX GB300)

**Total Properties**: 22 (15 common + 7 specific)

**Specific Asset Template**: This template includes pre-filled values for a specific equipment instance.

**Specific Properties Include**:
- Name plate power (126000 watts)
- Required air flow rate (float3_array with temperature, delta-T, CFM data)
- Required liquid flow rate (float3_array with temperature, LPM/kW, total LPM data)
- Heat capture ratio (80%)
- Liquid side PQ curve (polynomial equation)
- Physical characteristics (internal structure, door perforations)

**Example**:
```bash
python create_metadata_template.py --output gb300_rack_metadata.json --type gb300_rack
```

## Usage

### Generate a Template

```bash
# CDU template
python create_metadata_template.py --output cdu_metadata.json --type cdu

# CRAH template
python create_metadata_template.py --output crah_metadata.json --type crah

# UPS template
python create_metadata_template.py --output ups_metadata.json --type ups

# GB300_Rack template (with pre-filled values)
python create_metadata_template.py --output gb300_rack_metadata.json --type gb300_rack
```

### Output Format

The generated JSON file contains:

```json
{
    "properties": {
        "aif:core:manufacturer": {
            "type": "string",
            "value": "",
            "description": "Equipment manufacturer name"
        },
        "aif:spec:coolingCapacity": {
            "type": "float",
            "value": 0.0,
            "description": "Cooling capacity in Watts"
        },
        ...
    },
    "metadata": {
        "description": "AI Factory equipment metadata",
        "version": "0.1.0",
        "equipment_type": "CDU",
        "namespace": "aif",
        "created": "2026-01-21",
        "updated": "2026-01-21"
    }
}
```

### Property Types

Supported attribute types (mapped to USD `Sdf.ValueTypeNames` in `apply_metadata.py`):

| Attribute Type | USD Type | Description |
|----------------|----------|-------------|
| `string` | `String` | Text values |
| `int` | `Int` | Integer numbers |
| `float` | `Float` | Floating point numbers |
| `bool` | `Bool` | Boolean values |
| `float3` | `Float3` | 3-component float tuple (for example, dimensions) |
| `float2_array` | `Float2Array` | Array of (x,y) float pairs (for example, flow curves) |
| `float3_array` | `Float3Array` | Array of (x,y,z) float tuples (for example, multi-parameter curves) |
| `float_array` | `FloatArray` | Flat array of floats |
| `string_array` | `StringArray` | Array of strings |

Refer to `metadata/templates/source/README.md` for the full mapping table.

## Adding New Equipment Types

To add a new equipment type:

1. **Create template file**: `metadata/templates/new_equipment_template.py`

```python
def get_new_equipment_properties() -> Dict[str, Dict[str, Any]]:
    return {
        "aif:spec:specificProperty": {
            "type": "float",
            "value": 0.0,
            "description": "Description here"
        },
        ...
    }
```

2. **Import in main script**: Update `create_metadata_template.py`:

```python
from new_equipment_template import get_new_equipment_properties

equipment_functions = {
    "cdu": get_cdu_properties,
    "crah": get_crah_properties,
    "ups": get_ups_properties,
    "gb300_rack": get_gb300_rack_properties,
    "new": get_new_equipment_properties  # Add here
}
```

3. **Add to choices**: Update argument parser:

```python
parser.add_argument(
    "--type",
    choices=["cdu", "crah", "ups", "gb300_rack", "new"],  # Add here
    ...
)
```

## USD Integration

These templates are designed to integrate with USD assets:

```python
from pxr import Usd, Sdf

# Load template
with open('cdu_metadata.json') as f:
    metadata = json.load(f)

# Apply to USD prim
stage = Usd.Stage.Open('my_asset.usd')
prim = stage.GetPrimAtPath('/Root/CDU_01')

for prop_name, prop_data in metadata['properties'].items():
    attr = prim.CreateAttribute(
        prop_name, 
        Sdf.ValueTypeNames.Find(prop_data['type'])
    )
    attr.Set(prop_data['value'])
    attr.SetCustomDataByKey('description', prop_data['description'])
```

## Best Practices

1. **Always use namespaces**: Use `aif:core:` for common properties, `aif:spec:` for equipment-specific
2. **Two-level hierarchy only**: Keep it simple with just `aif:core:` and `aif:spec:` prefixes
3. **Use USD type names**: Stick to USD-supported data types
4. **Include descriptions**: Every property should have a clear description
5. **Follow camelCase**: Use `lowerCamelCase` for consistency with USD conventions
6. **Descriptive property names**: Make property names self-documenting (for example, `batteryFloatVoltage` not just `voltage`)
7. **Provide defaults**: Always include a sensible default value

## References

- [USD Property Naming](https://openusd.org/release/glossary.html#attribute)
- [USD Data Types](https://openusd.org/release/api/_usd__page__datatypes.html)
- [USD Namespaces](https://openusd.org/release/glossary.html#property-namespace)

