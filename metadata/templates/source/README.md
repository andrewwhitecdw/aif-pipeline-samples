# Equipment Template Source Files

CSV source files for generating Python equipment templates with automatic property name standardization and namespace application. Refer to [Metadata](../../../docs/workflows/metadata.md) for the full metadata workflow.

---

## Source Spreadsheet

Properties are defined in an internal source spreadsheet (maintained separately).

Export the relevant tabs (Common, CDU, CRAH, UPS, GB300_Rack) as CSV files to this directory.

## Quick Workflow

1. **Export from your Excel spreadsheet** (5 tabs):
   - `Common` tab → Export as `Common.csv`
   - `CDU` tab → Export as `CDU.csv`
   - `CRAH` tab → Export as `CRAH.csv`
   - `UPS` tab → Export as `UPS.csv`
   - `GB300_Rack` tab → Export as `GB300_Rack.csv` (optional, if you have specific asset data)
   
   **Note:** Filename matching is case-insensitive - use whatever Excel exports by default.

2. **Copy all CSV files to this directory** (replacing any existing CSVs)

3. **Regenerate templates:**
   ```bash
   python metadata/templates/regenerate_templates.py
   ```

4. **Test the output:**
   ```bash
   python metadata/create_metadata_template.py --output test.json --type cdu
   ```

**Every iteration:** Export all tabs → Copy all CSVs here → Run regeneration script

## Files

```
source/
├── Common.csv        # Shared properties (aif:core: namespace) - 15 properties
├── CDU.csv           # CDU-only properties (aif:spec: namespace) - 61 properties
├── CRAH.csv          # CRAH-only properties (aif:spec: namespace) - 31 properties
├── UPS.csv           # UPS-only properties (aif:spec: namespace) - 31 properties
└── GB300_Rack.csv    # GB300_Rack properties (aif:spec: namespace, with values) - 7 properties
```

**Note:** Filenames are case-insensitive. `Common.csv`, `COMMON.csv`, `cdu.csv`, `CDU.csv`, or any casing variation will work.

## CSV Format

| Column | Name | Used By Generator |
|--------|------|------------------|
| 1 | Parameter | ✅ Property name (converted to camelCase) |
| 2 | Value | ✅ Actual value (for specific assets like GB300_Rack) |
| 3 | USD Attribute Namespace | ✅ Full namespace (for example, `aif:core:manufacturer`) |
| 4 | Attribute Type | ✅ Type (for example, `string`, `float`, `float2_array`, `float3_array`) |
| 5 | Description | ✅ Property description |
| 6 | SI Unit Values | ❌ Ignored (informational only) |
| 7 | Needed | ❌ Ignored (informational only) |

**Notes:**
- Row 1 = header (skipped)
- Rows starting with `--` or `---` = comments (skipped)
- Empty rows = skipped
- Columns 1-5 are used by the generator
- For generic templates (CDU, CRAH, UPS): Column 2 (Value) is empty
- For specific assets (GB300_Rack): Column 2 contains actual values

## What Gets Auto-Generated

### Full Namespace from CSV
```
CSV Column 3                       → Generated Property
──────────────────────────────────────────────────────────────
aif:core:manufacturer              → aif:core:manufacturer
aif:spec:coolingCapacity           → aif:spec:coolingCapacity
aif:spec:batteryFloatVoltage       → aif:spec:batteryFloatVoltage
```

### Attribute Type to USD Type Mapping

The Attribute Type column maps to USD `Sdf.ValueTypeNames` in `apply_metadata.py`:

```
Attribute Type       → USD Type (Sdf.ValueTypeNames)
──────────────────────────────────────────────────────────────
string               → String
int                  → Int
float                → Float
double               → Double
bool                 → Bool
float3               → Float3            (3-component float tuple)
double3              → Double3           (3-component double tuple)
color3f              → Color3f           (RGB float color)
token                → Token
asset                → Asset             (file path reference)
float2_array         → Float2Array       (array of x,y float pairs)
double2_array        → Double2Array      (array of x,y double pairs)
int2_array           → Int2Array         (array of x,y int pairs)
float3_array         → Float3Array       (array of x,y,z float tuples)
double3_array        → Double3Array      (array of x,y,z double tuples)
color3f_array        → Color3fArray      (array of RGB float colors)
float_array          → FloatArray        (flat array of floats)
int_array            → IntArray          (flat array of ints)
string_array         → StringArray       (array of strings)
```

### Value Embedding (for specific assets)
```
GB300_Rack.csv Column 2            → Template Value
──────────────────────────────────────────────────────────────
126000                             → "value": 126000
80                                 → "value": 80
y=6.8306e-4x^2+1.4357e-2x...       → "value": "y=6.8306e-4x^2+1.4357e-2x..."
```

### Version and Date Formats

The templates use standard formats for consistency:

- **Version Numbers**: [Semantic Versioning (SemVer)](https://semver.org/) - `MAJOR.MINOR.PATCH`
  - Start at `0.1.0` for early-stage/experimental metadata
  - Example: `"version": "0.1.0"`
  
- **Dates**: [ISO 8601](https://en.wikipedia.org/wiki/ISO_8601) - `YYYY-MM-DD` or `YYYY-MM-DDTHH:MM:SSZ`
  - Simple date: `"2026-01-21"`
  - With time: `"2026-01-21T14:30:00Z"`
  - Example: `"created": "2026-01-21"`

## Regenerating Templates

```bash
# Regenerate all equipment
python metadata/templates/regenerate_templates.py

# Regenerate specific equipment only
python regenerate_templates.py --equipment cdu
python regenerate_templates.py --equipment crah,ups
```

**What it does:**
- Reads `Common.csv` → generates `common_properties.py`
- Reads `{EQUIPMENT}.csv` → generates `{equipment}_template.py`
- Uses full namespace from CSV (Column 3)
- Uses USD type from CSV (Column 4)
- Embeds values from CSV for specific assets (Column 2)

## Current Common Properties (15)

From Common.csv:
- Manufacturer, Model_Number
- Overall_Geometry_Dimensions, Weight, Height, Width, Depth
- Installation_Clearance, Accessibility_Requirement
- Asset_Version, Asset_Class, Asset_Description, Asset_Creation_Date
- Scene_Optimizer_Version, Asset_Validator_Version
- Connects_To_Model_Documentation

## Verifying Output

After regeneration, test the templates:

```bash
python metadata/create_metadata_template.py --output test.json --type cdu
```

Check `test.json` for:
- ✅ Full USD namespaces from CSV (for example, `aif:core:manufacturer`)
- ✅ Correct USD data types from CSV
- ✅ Descriptions from CSV
- ✅ Values embedded for specific assets (GB300_Rack)

## Files Generated

When you run `regenerate_templates.py`:

```
metadata/templates/
├── common_properties.py     ← Generated from Common.csv
├── cdu_template.py          ← Generated from CDU.csv
├── crah_template.py         ← Generated from CRAH.csv
├── ups_template.py          ← Generated from UPS.csv
└── gb300_rack_template.py   ← Generated from GB300_Rack.csv (with values)
```

**⚠️ These are code-generated files — do not edit them manually!**

## Adding New Equipment

1. Create `{EQUIPMENT}.csv` in this directory (for example, `PDU.csv`)
2. Include all 7 columns with proper USD namespaces and types
3. Update `regenerate_templates.py` to recognize the new equipment in the `available_equipment` list
4. Run `python regenerate_templates.py --equipment {equipment}`

## Troubleshooting

**Error: "COMMON.csv not found"**
- Export your Common tab from Excel to CSV (any casing: `Common.csv`, `COMMON.csv`, and others)
- The script searches case-insensitively for files matching the pattern

**Property in wrong namespace**
- Common properties → must be in `Common.csv` with `aif:core:` namespace
- Equipment-specific → must be in `{EQUIPMENT}.csv` with `aif:spec:` namespace

**Property not using correct namespace**
- Check Column 3 (USD Attribute Namespace) in the CSV
- Should be full namespace: `aif:core:propertyName` or `aif:spec:propertyName`

**Wrong data type**
- Check Column 4 (Attribute Type) in the CSV
- Valid types: `string`, `int`, `float`, `float2_array`, `float3_array`
