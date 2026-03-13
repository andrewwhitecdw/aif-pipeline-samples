# Quick Start Guide

## 5-Minute Tutorial

### Prerequisites

Make sure you have completed the main [Setup Guide](../docs/get-started/setup.md) and the CLI section of the [Quickstart](../docs/get-started/quickstart.md) first. You should have:
- USD Composer installed and built
- Setup script run (`setup.ps1` or `setup.sh`)
- `aif-pipeline --version` prints a version number
- At least one Kit configuration (`aif-pipeline config show` shows `kit.path` populated)

### Step 1: Open the Tool

**Option A - Static Mode (Quick):**
1. Navigate to `aif-pipeline-samples/asset_processor/`
2. Double-click `index.html` to open in your browser
3. You should see three panels: Library (left), Preset Builder (center), Parameters (right)

**Option B - Server Mode (Full Features):**
1. Start server: `uv run python asset_processor/server.py`
2. Open http://127.0.0.1:8080

### Step 2: Build a Simple Preset

Let's create a basic preset for cleaning up a CAD-converted USD file:

1. **Add Stage Metrics** (required first step)
   - Find "Edit Stage Metrics" in the library (or search for it)
   - Drag it to the empty preset area
   - The card appears with #1 badge

2. **Add Mesh Cleanup**
   - Search for "Mesh Cleanup" in the library
   - Drag it below the Edit Stage Metrics card
   - Now you have 2 processors

3. **Add Decimation**
   - Search for "Decimate"
   - Drag "Decimate Meshes" to the preset
   - This reduces polygon count

4. **Add Generate Normals**
   - Search for "Generate Normals"
   - Drag it to the preset

5. **Add Compute Extents**
   - Search for "Compute Extents"
   - Drag it to the end (should always be last!)

### Step 3: Configure Parameters

1. Click "⚙️ Configure" on the "Decimate Meshes" card
2. The right panel shows all parameters
3. Change "Max Mean Error" to `0.0001` (0.1mm tolerance)
4. Leave other settings as default

### Step 4: Save Your Preset

1. Click "💾 Save Preset" in the header
2. Choose a location and filename (for example, `my_first_preset.json`)
3. The JSON file is downloaded

### Step 5: Use Your Preset

From the command line:

```bash
uv run aif-pipeline optimize input.usd output.usd --preset my_first_preset.json
```

## What You Just Created

Your preset will execute these operations in order:

1. **editStageMetrics** - Set metersPerUnit=1.0, upAxis=Z
2. **meshCleanup** - Merge vertices, remove degenerate faces
3. **decimateMeshes** - Reduce polygons with 0.1mm max error
4. **generateNormals** - Compute smooth normals
5. **computeExtents** - Calculate bounding boxes

This is a minimal but effective preset for cleaning up CAD geometry!

## Next Steps

### Try a More Complex Preset

Load an existing preset to see advanced patterns:

1. Click "📂 Load Preset"
2. Navigate to `aif-pipeline-samples/so/generic/generic_preset.json`
3. Explore how it is structured with 14 operations
4. Modify it for your needs

### Experiment with Python Processors

1. Search for "Python" in the library
2. Try "Remove Coinciding Meshes (Python)"
3. This uses custom Python code from `so/generic/lib/`
4. Click configure to see the tolerance parameter

### Duplicate and Modify

1. Click "📋 Duplicate" on any processor in your preset
2. Configure each copy with different parameters
3. Example: Run `meshCleanup` twice with different tolerances

### Reorder Processors

1. Drag processors within the preset area
2. Watch the order numbers update
3. Try moving "Compute Extents" to the top - notice it should be last!

## Common Presets to Try

### Minimal Cleanup
```
1. editStageMetrics
2. meshCleanup
3. computeExtents
```

### Standard CAD Optimization
```
1. editStageMetrics
2. meshCleanup
3. decimateMeshes
4. generateNormals
5. optimizeMaterials (Remove Unbound)
6. deduplicateGeometry
7. pruneLeaves
8. optimizeMaterials (Deduplicate)
9. removeSmallGeometry
10. computeExtents
```

### With Python Processing
```
1. editStageMetrics
2. Remove Coinciding Meshes (Python)
3. meshCleanup
4. decimateMeshes
5. generateNormals
6. Deduplicate Hierarchies (Python)
7. Validate Material Bindings (Python)
8. computeExtents
```

## Tips

- **Search is your friend**: With 45+ processors, use search to find what you need
- **Categories help**: Filter by category to see related processors
- **Read descriptions**: Hover over or read the description on each card
- **Start simple**: Begin with 3-5 processors, then add more
- **Test early**: Run your preset on a test asset before processing hundreds of files
- **Save often**: Export presets at different stages of development

## Keyboard Shortcuts

Currently the tool uses mouse/touch only, but you can:
- Use Tab to navigate between inputs in the parameter panel
- Press Enter in search to jump to first result
- Use Ctrl+F to open browser find (helps searching the library)

## Troubleshooting

**Q: Drag and drop is not working**
A: Make sure you are using a modern browser (Chrome, Firefox, Edge)

**Q: My preset saved but does not work with aif-pipeline**
A: Check that `AIF_PIPELINE_SAMPLES_ROOT` environment variable is set and points to the correct directory

**Q: I cannot find a processor**
A: Use the search box - try searching for keywords like "mesh", "material", "clean", "optimize"

**Q: Parameters are not saving**
A: Click outside the input field or press Tab to trigger the save

**Q: The page is blank**
A: Check browser console (F12) for JavaScript errors. Ensure all files (index.html, app.js, processors.js, styles.css) are in the same directory.

## Resources

- **Main README**: `README.md` - Full documentation
- **Example Presets**: `aif-pipeline-samples/so/` - Real-world preset examples
- **Python Library**: `aif-pipeline-samples/so/generic/lib/` - Custom processor scripts
- **Scene Optimizer Docs**: See Omniverse Kit documentation

Happy preset building! 🎨
