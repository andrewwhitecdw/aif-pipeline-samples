# Library Update Guide

This guide explains how to update the Scene Optimizer processor library from your Kit installation.

## Why Update the Library?

The processor library (`processors.js`) contains definitions for all Scene Optimizer operations. You should update it when:

- You upgrade to a new version of Kit/USD Composer
- New Scene Optimizer operations become available
- You want the latest parameter definitions
- You encounter missing operations in the UI

## Prerequisites

- **Setup script completed** (`setup.ps1` or `setup.sh` — installs all dependencies through `uv`)
- **Kit/USD Composer** installation
- **aif-pipeline config** (optional, can specify Kit path directly)

## Quick Start

### Windows
```batch
asset_processor\update_library.bat
```

### Linux/Mac
```bash
uv run python asset_processor/update_library.py
```

That's it! Refresh your browser to see the updated library.

## Detailed Usage

### Option 1: Use Config File (Recommended)

If you have aif-pipeline configured:

```bash
uv run python asset_processor/update_library.py
```

This reads the Kit path from `~/.aif-pipeline/config.yaml`

### Option 2: Specify Config Path

```bash
uv run python asset_processor/update_library.py --config /path/to/config.yaml
```

### Option 3: Direct Kit Path

```bash
uv run python asset_processor/update_library.py --kit-path "C:/path/to/kit.exe"
```

### Option 4: Custom Output Location

```bash
uv run python asset_processor/update_library.py --output custom_operations.json
```

### Option 5: Extract Only (Don't Generate processors.js)

```bash
uv run python asset_processor/update_library.py --output operations.json --no-generate
```

This is useful if you want to manually review the extracted data before updating.

## What Happens During Update

1. **Find Kit**: Locates Kit executable from config or command line
2. **Launch Kit**: Starts Kit in headless mode (no window)
3. **Load Extension**: Enables Scene Optimizer extension
4. **Extract Operations**: Queries Scene Optimizer API for all operations
5. **Get Parameters**: Extracts all arguments with types, defaults, descriptions
6. **Save JSON**: Writes raw data to `so_operations.json`
7. **Generate JS**: Creates updated `processors.js` with all operations
8. **Preserve Python**: Keeps your custom Python library processors
9. **Auto-Categorize**: Assigns categories based on operation names

## Manual Extraction (Alternative Method)

If the automated method does not work, you can extract manually:

1. **Open Kit**: Launch USD Composer or any Kit app
2. **Enable Extension**: Ensure Scene Optimizer is enabled
3. **Open Script Editor**: Window > Script Editor
4. **Load Script**: Open `extract_operations.py`
5. **Modify Path**: Change `output_file` path if needed
6. **Run**: Click "Run" or press Ctrl+Enter
7. **Check Output**: Verify `so_operations.json` was created
8. **Generate JS**: Run `python update_library.py --no-generate`

## Extracted Data Format

The JSON file contains this structure:

```json
{
  "operationName": {
    "displayName": "Human Readable Name",
    "description": "What this operation does",
    "author": "Scene Optimizer (Internal)",
    "version": [1, 0, 0],
    "visible": true,
    "arguments": [
      {
        "name": "paramName",
        "displayName": "Parameter Label",
        "displayType": "float",
        "description": "What this parameter does",
        "defaultValue": 1.0,
        "min": 0.0,
        "max": 100.0,
        "visible": true
      }
    ]
  }
}
```

## Argument Display Types

The Scene Optimizer API uses these display types:

| Display Type | Maps To | UI Control |
|--------------|---------|------------|
| `bool` | boolean | Checkbox |
| `int` | number | Number input |
| `intSlider` | number | Slider (future) |
| `float` | number | Number input |
| `floatSlider` | number | Slider (future) |
| `floatArray` | array | Array of numbers |
| `text` | string | Text input |
| `textList` | array | Array of strings |
| `primPath` | string | Path input |
| `primPaths` | array | Array of paths |
| `enum` | select | Dropdown |
| `code` | textarea | Code editor |

## Categories

Operations are automatically categorized based on their names:

- **Stage Setup**: Stage-level configuration
- **Geometry**: Mesh operations
- **UVs**: UV coordinate generation
- **Materials**: Material operations
- **Optimization**: Deduplication, optimization
- **Hierarchy**: Transform hierarchy
- **Cleanup**: Removal, pruning
- **Analysis**: Diagnostic operations
- **Finalization**: Final steps (extents, stats)
- **Utilities**: Miscellaneous
- **Python Library**: Custom AIF Pipeline Samples processors

## Troubleshooting

### "Config file not found"

**Solution**: Create config or use `--kit-path`:
```bash
uv run python asset_processor/update_library.py --kit-path "C:/path/to/kit.exe"
```

### "Kit executable not found"

**Solution**: Verify the path in your config file:
```bash
cat ~/.aif-pipeline/config.yaml
```

Or check if Kit is actually at that location.

### "Kit exited with code 1"

**Solution**: Check Kit output in the console. Common issues:
- Scene Optimizer extension not found
- Missing dependencies
- Permission issues

Try running Kit manually first to verify it works.

### "PyYAML not installed"

**Solution**:
```bash
uv sync
```

### "Output file was not created"

**Solution**:
- Check the Kit output for Python errors
- Verify write permissions to the output directory
- Try running `extract_operations.py` manually in Kit's Script Editor

### "Update takes too long"

This is normal! Kit takes 30-60 seconds to:
- Launch
- Load extensions
- Query operations
- Save output
- Shutdown

Be patient and check the console output.

### "Browser shows old library after update"

**Solution**: Hard refresh your browser:
- Chrome/Edge: Ctrl+F5 or Ctrl+Shift+R
- Firefox: Ctrl+Shift+R
- Safari: Cmd+Shift+R

### "Some operations are missing"

**Solution**: Check if they are marked as `"visible": false` in the JSON. Hidden operations are intentionally excluded from the UI.

## Verifying the Update

After updating, check:

1. **File exists**: `processors.js` has a recent timestamp
2. **File size**: Should be larger if new operations were added
3. **Console**: Open browser console (F12) and check for JavaScript errors
4. **Library**: Search for a newly added operation in the UI
5. **Count**: The library should show the new operation count

## Reverting an Update

If something goes wrong:

1. **Restore backup**: The old `processors.js` is not automatically backed up, so keep a copy before updating
2. **Git revert**: If using Git: `git checkout -- processors.js`
3. **Manual fix**: Edit `processors.js` directly to fix issues

## Best Practices

- **Backup first**: Copy `processors.js` before updating
- **Test presets**: After updating, load and test existing presets
- **Check parameters**: Verify parameter types and defaults are correct
- **Report issues**: If an operation is miscategorized or has wrong parameters, report it

## Updating Python Library Processors

The update script preserves your custom Python library processors:
- `python_remove_coinciding`
- `python_validate_materials`
- `python_deduplicate_hierarchies`
- `python_split_by_geom_subsets`
- `python_material_replacement`
- `python_transform_stage`
- `python_set_forward`
- `python_add_layers`
- `python_custom`

These are hardcoded in `update_library.py` and always included in the generated `processors.js`.

To add new Python library processors:

1. Add your `.py` file to `so/generic/lib/`
2. Edit `update_library.py` and add your processor to the `python_lib_processors` dict
3. Run the updater

## Advanced Usage

### Dry Run (Preview Changes)

```bash
uv run python asset_processor/update_library.py --output preview.json --no-generate
```

Then compare `preview.json` with your current library.

### Update Multiple Times

The script is idempotent - you can run it multiple times safely. Each run overwrites the previous `processors.js`.

### Custom Categories

Edit `update_library.py` function `get_category()` to customize how operations are categorized.

### Custom Colors

Edit the `category_colors` dict in `update_library.py` to change category colors.

## Support

For issues with the library updater:

1. Check this guide first
2. Verify Kit and Python installations
3. Run with verbose output (check console)
4. Review the generated JSON for correctness
5. Report bugs with error messages and Kit version

## Example Session

Here's what a successful update looks like:

```
$ uv run python asset_processor/update_library.py
======================================================================
AIF Asset Processor - Library Updater
======================================================================

Reading config from: C:\Users\username\.aif-pipeline\config.yaml
✓ Found Kit: C:\...\kit.exe

Launching Kit: C:\...\kit.exe
This can take 30-60 seconds...
Running: ...

--- Kit Output ---
✓ Exported 41 operations to D:\...\so_operations.json

✓ Extracted 41 operations

Operations extracted:
  - boxClip
  - computeExtents
  - countVertices
  ...

Generating D:\...\processors.js...
✓ Generated D:\...\processors.js
  Total processors: 50

======================================================================
✓ Library update complete!
======================================================================

JSON output: D:\...\so_operations.json
JavaScript output: D:\...\processors.js

Refresh your browser to see the updated library.
```

Now refresh your browser and enjoy the updated library! 🎉
