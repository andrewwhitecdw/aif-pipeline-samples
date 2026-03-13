# AIF Asset Processor

A sample web front-end that demonstrates how to connect to the `aif-pipeline` CLI layer for asset processing. The interface also includes a visual preset builder for composing Scene Optimizer presets.

## Overview

The AIF Asset Processor provides an intuitive web interface for processing AIF assets — converting, optimizing, validating, and managing metadata. It also includes a drag-and-drop preset builder for visually composing Scene Optimizer processing pipelines.

## Features

- **Visual Preset Builder**: Drag-and-drop interface for composing presets
- **45+ Processors**: Complete library of Scene Optimizer operations
- **Parameter Editing**: Configure each processor with appropriate input controls
- **Reordering**: Easily reorder processors in your preset
- **Duplication**: Duplicate processors with different settings
- **Python Support**: Includes Python library processors from `so/generic/lib`
- **Custom Scripts**: Write custom Python processors
- **Save/Load**: Export to JSON and load existing presets for editing
- **Search & Filter**: Find processors by name, category, or description

## Getting Started

### Prerequisites

You should have already completed the main [Setup Guide](../docs/get-started/setup.md). Before continuing, verify:

1. **USD Composer** installed and built (Kit)
2. **Setup script** run (`setup.ps1` or `setup.sh`) — this installs all dependencies through `uv`
3. **`aif-pipeline --version`** prints a version number (if not, activate the venv or run `uv sync`)
4. **Kit configuration** created (via the +Add button in the UI or `aif-pipeline config add <name> --from` on the CLI)

If any of these are missing, return to the [Setup Guide](../docs/get-started/setup.md) and [Quickstart](../docs/get-started/quickstart.md) first.

### Opening the Tool

**Option 1: Static Mode (No Library Updates)**
1. Open `index.html` in a modern web browser (Chrome, Firefox, Edge)
2. The tool runs entirely in the browser — no server needed
3. You can build and save presets, but cannot run pipeline operations

**Option 2: Server Mode (Full Features)**
1. Start the server from the `aif-pipeline-samples` repo root in a **dedicated terminal**:

```bash
uv run python asset_processor/server.py
```

2. You should see `* Running on http://127.0.0.1:8080`
3. Open http://127.0.0.1:8080 in your browser

> **Important: Closing the browser does not stop the server.** The server process continues running in the terminal where you started it. You must stop it explicitly: press **Ctrl+C** in the server terminal, or close the terminal window. If you forget, the next time you start the server you will get an "Address already in use" error — see [Troubleshooting](#server-wont-start--port-already-in-use) below.

### Building Your First Preset

1. **Browse the Library** (left panel)
   - View all available Scene Optimizer processors
   - Use the search box to find specific processors
   - Filter by category (Geometry, Materials, Optimization, and others)

2. **Drag to Preset Area** (center panel)
   - Drag a processor card from the library to your preset area
   - The preset area shows the order of execution (top to bottom)
   - Library items remain - you can add the same processor multiple times with different settings

3. **Configure Parameters** (right panel)
   - Click "⚙️ Configure" on any processor in your preset
   - Edit parameters in the right panel
   - Different input types: numbers, text, checkboxes, dropdowns, arrays

4. **Reorder Processors**
   - Drag processors within the preset area to reorder them
   - Execution order matters! For example, `editStageMetrics` should usually be first

5. **Save Your Preset**
   - Click "💾 Save Preset" in the header
   - Downloads a JSON file compatible with Scene Optimizer
   - Use with: `aif-pipeline optimize <input> --preset <your-preset>.json`

## Updating the Processor Library

The processor library can be automatically updated from your Kit installation to get the latest operations and parameters.

### Method 1: UI-Based Update (Easiest)

**Start the server** in a dedicated terminal:

```bash
uv run python asset_processor/server.py
```

On Linux you can background it if you prefer:

```bash
uv run python asset_processor/server.py > /dev/null 2>&1 &
```

**In the browser:**
1. Open http://127.0.0.1:8080
2. Click **🔄 Update Library** button
3. Choose update method:
   - **Auto-detect**: Uses `~/.aif-pipeline/config.yaml`
   - **Config File**: Browse to your config file
   - **Kit Path**: Enter Kit executable path directly
4. Click **🚀 Start Update**
5. Watch the progress in real-time
6. Page reloads automatically when complete

The server provides:
- Real-time progress streaming
- Automatic config detection
- File browser for config selection
- Live log output from Kit

### Method 2: Automated Update (Command Line)

**Windows:**
```bash
asset_processor\update_library.bat
```

**Linux/Mac:**
```bash
uv run python asset_processor/update_library.py
```

This will:
1. Read your Kit path from `~/.aif-pipeline/config.yaml`
2. Launch Kit in headless mode
3. Extract all Scene Optimizer operations and parameters
4. Generate an updated `processors.js` file
5. Preserve your custom Python library processors

**Options:**
```bash
# Use a specific config file
uv run python asset_processor/update_library.py --config /path/to/config.yaml

# Use a direct Kit path
uv run python asset_processor/update_library.py --kit-path "C:/path/to/kit.exe"

# Extract only (do not generate processors.js)
uv run python asset_processor/update_library.py --output operations.json --no-generate
```

### Method 3: Manual Extraction in Kit

1. Open USD Composer (or any Kit app with Scene Optimizer)
2. Go to **Window > Script Editor**
3. Open `extract_operations.py` in the script editor
4. Modify the `output_file` path if needed
5. Click **Run** or press **Ctrl+Enter**
6. The operations are saved to `so_operations.json`
7. Manually update `processors.js` or run:
   ```bash
   uv run python asset_processor/update_library.py --no-generate
   ```

### After Updating

1. Refresh your browser (Ctrl+F5 or Cmd+Shift+R)
2. The library will show all newly available operations
3. Check the browser console for any errors

### Requirements

- **Setup script completed** (`setup.ps1` or `setup.sh` — installs all dependencies). Refer to the [Setup Guide](../docs/get-started/setup.md).
- **Kit/USD Composer** installed and built. Refer to [Kit Installation](../docs/get-started/setup.md#kit-installation).
- **Kit configuration** created via the +Add button in the Asset Processor UI or `aif-pipeline config add <name> --from` on the CLI. Refer to the [Quickstart](../docs/get-started/quickstart.md#step-2-add-a-kit-configuration).
- **Scene Optimizer** extension enabled in your Kit build

## Preset Best Practices

### Recommended Preset Structure

Most presets should follow this general pattern:

1. **Stage Setup** - Configure units and up-axis
   - `editStageMetrics` (metersPerUnit=1.0, upAxis=Z)

2. **Coordinate Conversion** (if needed)
   - `python_set_forward` or `python_transform_stage`

3. **Topology Cleanup** (before optimization)
   - `python_remove_coinciding` or `python_split_by_geom_subsets`
   - `meshCleanup`

4. **Geometry Optimization**
   - `decimateMeshes`
   - `generateNormals`

5. **Material Optimization** (pass 1)
   - `optimizeMaterials` (mode: Remove Unbound)

6. **Deduplication**
   - `deduplicateGeometry` or `python_deduplicate_hierarchies`

7. **Cleanup** (after optimization)
   - `pruneLeaves`
   - `optimizePrimvars`

8. **Material Optimization** (pass 2)
   - `optimizeMaterials` (mode: Deduplicate)
   - `python_validate_materials` (optional)

9. **Final Cleanup**
   - `removeSmallGeometry`
   - `pruneLeaves`

10. **Finalization**
    - `computeExtents` (should be last!)

### Tips

- **Order Matters**: Operations execute sequentially. Cleanup before deduplication!
- **Stage Metrics First**: Set `metersPerUnit` early - affects tolerance values
- **Multiple Passes**: It's common to run cleanup operations multiple times
- **Test Incrementally**: Build complex presets gradually, testing at each stage

## Processor Categories

### Stage Setup
Configure stage-level settings (units, up-axis, transforms)

### Geometry
Mesh operations: cleanup, decimation, splitting, merging, normals

### UVs
UV coordinate generation: atlas UVs, projection UVs

### Materials
Material consolidation, cleanup, and organization

### Optimization
Deduplication, primvar optimization, time sample reduction

### Hierarchy
Transform hierarchy operations: flattening, pivot adjustments

### Cleanup
Remove empty prims, small geometry, unused attributes

### Analysis
Diagnostic operations: find coinciding meshes, occluded meshes, statistics

### Finalization
Compute extents, print stats

### Python Library
Custom Python processors from `so/generic/lib`:
- `remove_coinciding_meshes.py`
- `validate_fix_material_binding_api.py`
- `deduplicate_hierarchies_by_display_name.py`
- `split_non_composed_by_geom_subsets.py`
- `material_replacement.py`
- `transform_stage.py`
- `set_forward.py`
- `add_layers.py`

## Python Processors

### Using Library Processors

Library processors reference scripts in `$AIF_PIPELINE_SAMPLES_ROOT/so/generic/lib`. When you add them to your preset and save, the tool automatically generates code that:
1. Loads the script from the library path
2. Calls the appropriate function with your configured parameters
3. Base64-encodes the code for the preset JSON

### Custom Python Scripts

Use the "Custom Python Script" processor to write your own code:
1. Drag "Custom Python Script" to your preset
2. Click "⚙️ Configure"
3. Write Python code in the text area
4. Click "📂 Load Python File" to import from a .py file

**Available in Python context:**
```python
import omni.usd
import omni.kit.commands
from pxr import Usd, UsdGeom, Sdf

# Get current stage
stage = omni.usd.get_context().get_stage()

# Execute Scene Optimizer operations
from omni.scene.optimizer.core import ExecutionContext
# ... see existing library scripts for examples
```

## Loading Existing Presets

1. Click "📂 Load Preset" in the header
2. Select a Scene Optimizer JSON preset file
3. The tool will parse the preset and reconstruct the processor cards
4. Built-in operations are matched automatically
5. Python scripts are detected and matched to library processors when possible
6. Custom Python code is loaded into "Custom Python Script" processors

## Technical Details

### File Structure

```
asset_processor/
├── index.html          # Main UI
├── styles.css          # Styling
├── app.js              # Application logic
├── processors.js       # Processor definitions (45+ operations)
└── README.md           # This file
```

### Preset JSON Format

Scene Optimizer presets are JSON arrays of operation objects:

```json
[
  {
    "operation": "editStageMetrics",
    "metersPerUnit": 1.0,
    "upAxis": 2
  },
  {
    "operation": "pythonScript",
    "python": "base64-encoded-python-code"
  },
  {
    "operation": "decimateMeshes",
    "paths": [],
    "maxMeanError": 0.0001
  }
]
```

### Browser Compatibility

- Chrome 90+
- Firefox 88+
- Edge 90+
- Safari 14+

Older browsers might not support all ES6 features used in `app.js`.

## Integration with AIF Pipeline

Presets created with this tool are fully compatible with the `aif-pipeline` CLI:

```bash
# Optimize a single USD file
aif-pipeline optimize input.usd output.usd --preset my_preset.json

# Optimize all USD files in a directory
aif-pipeline optimize input_dir/ output_dir/ --preset my_preset.json

# Full pipeline: convert + optimize
aif-pipeline run cad_input/ final_output/ \
  --spec creo_spec.json \
  --preset my_preset.json
```

## Examples

Example presets are available in the `so/` folder:

- `so/generic/generic_preset.json` - Base preset for all CAD conversions
- `so/spt/gb300/gb300_monolithic.json` - GB300 equipment with hierarchy deduplication
- `so/spt/gb300/gb300_payloads.json` - GB300 with external payloads
- `so/trane/220LL.json` - HVAC equipment preset
- `so/vertiv/*/` - Power equipment presets

Load these presets to see how they are structured and modify them for your needs.

## Troubleshooting

### Preset does not load
- Ensure the JSON file is valid Scene Optimizer format (array of operations)
- Check browser console for error messages (F12)

### Python processor not working
- Verify `AIF_PIPELINE_SAMPLES_ROOT` environment variable is set
- Ensure the library file exists in `so/generic/lib/`
- Check that function names match in `app.js:generatePythonFunctionCall()`

### Drag and drop not working
- Some older browsers might not support HTML5 drag and drop
- Try a modern browser (Chrome, Firefox, Edge)

### Parameters not saving
- Click outside the input field to trigger the change event
- Check browser console for JavaScript errors

### Server does not start — port already in use

A previous server process might still be running. Find and stop it:

**Windows (PowerShell):**
```powershell
netstat -ano | findstr :8080
taskkill /PID <PID> /F
```

**Linux:**
```bash
# Option 1: kill by port
kill $(lsof -t -i:8080)

# Option 2: if lsof is not available
fuser -k 8080/tcp

# Option 3: find the process first
ss -tlnp | grep :8080
# then kill by PID
kill <PID>
```

## Future Enhancements

Potential features for future versions:

- [ ] Preset templates/wizard
- [ ] Visual preset diff/comparison
- [ ] Preset validation (check for common mistakes)
- [ ] Live preset preview (if USD stage available)
- [ ] Cloud preset library
- [ ] Collaborative preset editing
- [ ] Preset versioning/history
- [ ] Processor documentation tooltips
- [ ] Parameter constraints/validation
- [ ] Export to Python script (non-preset format)

## Contributing

This tool is part of the AIF Pipeline Samples repository. To contribute:

1. Test thoroughly in multiple browsers
2. Follow existing code style
3. Update this README if adding features
4. Add new processors to `processors.js` with full parameter definitions

## License

Part of the AIF Pipeline Samples project. Refer to the repository root for license information.

## Contact

For questions, issues, or feature requests related to the Preset Factory, contact the AIF Pipeline Samples maintainers.
