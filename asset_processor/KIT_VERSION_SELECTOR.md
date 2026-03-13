# Kit Version Selector - User Guide

## Overview

The Preset Factory now features a **seamless Kit version selector** that lets you switch between different Kit configurations and automatically update the processor library - all from the UI!

## Features

### 🎛️ Visual Kit Version Cards

At the top of the interface, you will see cards for each Kit configuration:

```
┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐
│ [ACTIVE]            │  │                     │  │                     │
│ Active Config       │  │ ngc_109             │  │ fat_110             │
│ 📦 109.0.3          │  │ 📦 109.0.3          │  │ 📦 110.0.0          │
│ .../kit/kit.exe     │  │ .../kit/kit.exe     │  │ .../kit/kit.exe     │
└─────────────────────┘  └─────────────────────┘  └─────────────────────┘
   ✓ GREEN BORDER          MUTED APPEARANCE         MUTED APPEARANCE
```

### 🎨 Visual Indicators

- **Active config**: Green border, bright colors, "ACTIVE" badge
- **Inactive configs**: Muted appearance, slightly transparent
- **Hover effect**: Card lifts up and brightens
- **Updating**: Pulsing animation while extracting processors

### 🚀 One-Click Update

1. **Click any inactive Kit version card**
2. Confirm the switch
3. Watch real-time progress in the floating log
4. Page auto-refreshes with new processor library

### 📊 Real-Time Progress

A floating log panel appears during updates showing:
- Config switching status
- Kit launch progress
- Operation extraction progress
- Success/error messages
- Live output from Kit

## How It Works

### Backend (server.py)

**New API Endpoints:**
- `GET /api/configs/list` - Lists all Kit configurations
  - Scans `~/.aif-pipeline/` directory
  - Reads `config.yaml` (active) and `*_config.yaml` (named configs)
  - Extracts Kit version from VERSION file
  - Returns JSON with config details

- `POST /api/config/switch` - Switches active configuration
  - Uses `aif-pipeline config use <name>`
  - Validates config exists

- `POST /api/library/update` (enhanced) - Updates library
  - Accepts `configName` parameter
  - Automatically resolves config path
  - Launches Kit and extracts operations

### Frontend

**Kit Version Display (library_updater.js):**
- `loadKitVersions()` - Fetches and renders config cards
- `createKitCard()` - Creates styled card elements
- `handleKitCardClick()` - Handles switching and updating
- `switchAndUpdateLibrary()` - Orchestrates the update process

**Floating Log Panel:**
- Shows/hides automatically during updates
- Terminal-style output with color coding
- Minimize button for less intrusive monitoring
- Auto-scrolls to latest messages

**Visual Feedback:**
- Active card has green border and badge
- Inactive cards are semi-transparent
- Updating cards show pulse animation
- Success notification toast after completion

## Usage

### Setup Multiple Kit Versions

```bash
# Add named configs for different Kit versions
aif-pipeline config add ngc_109 --from "D:/build/ngc/USD_Composer_109.0.3"
aif-pipeline config add fat_110 --from "D:/build/usd_composer-fat/110.0.0.release"

# List all configs
aif-pipeline config list
```

### Switch and Update from UI

1. **Start the server:**
   ```bash
   python asset_processor/server.py
   ```

2. **Open browser:**
   ```
   http://127.0.0.1:8080
   ```

3. **Switch Kit version:**
   - Click any Kit version card
   - Confirm the switch
   - Watch the progress in floating log
   - Wait for automatic page refresh

4. **Use updated library:**
   - Processors from the new Kit version are now available
   - Build presets with the latest operations

## Technical Details

### Config Detection

The system looks for configs in `~/.aif-pipeline/`:
- `config.yaml` - Active configuration (marked with green border)
- `*_config.yaml` - Named configurations (for example, `ngc_109_config.yaml`)

### Kit Version Extraction

Kit version is read from:
```
<release_dir>/VERSION
```

Where `release_dir` is specified in the config's `kit.release_dir` field.

### Update Flow

```
┌─────────────┐
│ Click Card  │
└──────┬──────┘
       │
       ▼
┌────────────────────┐
│ Confirm Switch?    │
└──────┬─────────────┘
       │ Yes
       ▼
┌────────────────────┐
│ Show Floating Log  │
└──────┬─────────────┘
       │
       ▼
┌────────────────────┐
│ POST /api/library/ │
│ update             │
│ {configName: "..."}│
└──────┬─────────────┘
       │
       ▼
┌────────────────────┐
│ Server: Resolve    │
│ config path        │
└──────┬─────────────┘
       │
       ▼
┌────────────────────┐
│ Server: Launch Kit │
│ Extract operations │
└──────┬─────────────┘
       │
       ▼
┌────────────────────┐
│ Server: Generate   │
│ processors.js      │
└──────┬─────────────┘
       │
       ▼
┌────────────────────┐
│ Server: Send       │
│ success message    │
└──────┬─────────────┘
       │
       ▼
┌────────────────────┐
│ Client: Reload     │
│ page with new      │
│ processors         │
└────────────────────┘
```

### Real-Time Streaming

Progress updates use **Server-Sent Events (SSE)**:
```javascript
// Client connects to stream
eventSource = new EventSource('/api/library/update/stream');

// Server sends messages
eventSource.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    // Display in log based on type
};
```

Message types:
- `status` - Blue text (for example, "Launching Kit...")
- `output` - Gray text (Kit output)
- `error` - Red text (Errors)
- `success` - Green text (Completion)
- `done` - Closes stream

## Benefits

✅ **No manual config editing** - Click to switch
✅ **Visual confirmation** - See which Kit is active
✅ **Automatic updates** - Library refreshes automatically
✅ **Real-time feedback** - Watch the progress
✅ **Multiple versions** - Easy to manage multiple Kits
✅ **Error handling** - Clear error messages if something fails
✅ **Seamless UX** - No complex dialogs or forms

## Troubleshooting

### "No Kit configurations found"

**Solution:** Create configs with aif-pipeline:
```bash
aif-pipeline config add mykit --from "D:/path/to/kit"
```

### Kit version shows "Unknown"

**Solution:** Ensure your config has `kit.release_dir` set and that directory contains a `VERSION` file.

### Update fails with "Config not found"

**Solution:** Verify the config exists:
```bash
aif-pipeline config list
```

### Server not responding

**Solution:** Make sure the server is running:
```bash
python server.py
```

Check browser console (F12) for JavaScript errors.

## Future Enhancements

Potential additions:
- [ ] Drag and drop to reorder Kit configs
- [ ] Edit config settings from UI
- [ ] Delete config from UI
- [ ] Show operation count per Kit version
- [ ] Compare processors between Kit versions
- [ ] Preset compatibility warnings
- [ ] Automatic update check on startup
- [ ] Keyboard shortcuts (for example, 1-9 to switch)

## Architecture

### Files Modified

- `server.py` - Added `/api/configs/list`, `/api/config/switch`
- `index.html` - Added Kit selector section, floating log
- `styles.css` - Added Kit card and floating log styles
- `library_updater.js` - Added Kit management functions

### Files Created

- `KIT_VERSION_SELECTOR.md` - This guide

### Integration Points

- **aif-pipeline CLI** - Uses `config list`, `config use` commands
- **Config system** - Reads from `~/.aif-pipeline/` directory
- **Scene Optimizer** - Extracts operations through the API
- **processors.js** - Generated with new operations

## Example Session

```
1. User opens http://127.0.0.1:8080
2. Sees three Kit version cards:
   - Active Config (109.0.3) ← GREEN BORDER
   - ngc_109 (109.0.3)
   - fat_110 (110.0.0)
3. Clicks "fat_110" card
4. Confirms: "Switch to fat_110 (110.0.0) and update library?"
5. Floating log appears:
   [14:23:01] Switching to fat_110...
   [14:23:02] Update started...
   [14:23:05] Launching Kit...
   [14:23:45] ✓ Exported 45 operations
   [14:23:46] Generating processors.js...
   [14:23:47] ✓ Generated processors.js
   [14:23:47] ✓ Library update complete!
6. Success notification: "Library updated with fat_110"
7. Page auto-refreshes after 2 seconds
8. Kit cards now show fat_110 with green border
9. Library panel shows processors from Kit 110
```

Enjoy the seamless Kit version switching! 🎉
