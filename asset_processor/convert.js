// SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: MIT
// ============================================================================
// Convert Tab - AIF Asset Processor
// Handles conversion workflow using aif-pipeline convert command
// ============================================================================

const CONVERT_API_BASE = '/api';
const CONVERT_LAST_BROWSE_PATH_KEY = 'aif-convert-last-browse-path';

// ============================================================================
// CAD extension → spec file mapping
// ============================================================================

// Map of CAD file extensions to the recommended spec filename
const CAD_SPEC_MAP = {
    // JT converter
    '.jt': 'jt_spec',
    // DGN converter
    '.dgn': 'dgn_spec',
    // HOOPS converter (Creo/STEP/IGES and all other CAD formats)
    '.step': 'creo_spec', '.stp': 'creo_spec',
    '.iges': 'creo_spec', '.igs': 'creo_spec',
    '.sat': 'creo_spec',  '.sab': 'creo_spec',
    '.par': 'creo_spec',  '.psm': 'creo_spec',
    '.asm': 'creo_spec',  '.prt': 'creo_spec',
    '.x_t': 'creo_spec',  '.x_b': 'creo_spec',
    '.sldprt': 'creo_spec', '.sldasm': 'creo_spec',
    '.3dm': 'creo_spec',  '.3ds': 'creo_spec',
    '.dae': 'creo_spec',  '.fbx': 'creo_spec',
    '.obj': 'creo_spec',  '.ply': 'creo_spec',
    '.stl': 'creo_spec',
};

// Loaded spec list (populated from server)
let _convertSpecs = [];

/**
 * Load available spec files from the server and populate the dropdown.
 */
async function loadConvertSpecs() {
    try {
        const response = await fetch(`${CONVERT_API_BASE}/convert/specs`);
        const data = await response.json();
        if (!data.success) return;

        _convertSpecs = data.specs;
        const select = document.getElementById('convertSpecSelect');
        if (!select) return;

        // Keep the first "Auto" option
        while (select.options.length > 1) select.remove(1);

        data.specs.forEach(spec => {
            const opt = document.createElement('option');
            opt.value = spec.path;
            // Friendly label: "creo_spec.json (HOOPS — STEP, Creo, etc.)"
            const label = spec.name === 'creo_spec' ? `${spec.filename}  (HOOPS — STEP, Creo, etc.)`
                        : spec.name === 'jt_spec'   ? `${spec.filename}  (JT converter)`
                        : spec.name === 'dgn_spec'  ? `${spec.filename}  (DGN converter)`
                        : spec.filename;
            opt.textContent = label;
            select.appendChild(opt);
        });

        // Add a "Custom path..." sentinel at the end
        const customOpt = document.createElement('option');
        customOpt.value = '__custom__';
        customOpt.textContent = '📄 Custom path...';
        select.appendChild(customOpt);

        // Restore previously selected spec
        restoreConvertSpecSelection();
    } catch (e) {
        console.warn('Could not load converter specs:', e);
    }
}

/**
 * Detect the recommended spec for a given input file extension.
 * Returns the spec path or null if no match.
 */
function detectSpecForInput(inputPath) {
    if (!inputPath) return null;
    const filename = inputPath.split(/[\/\\]/).pop();
    if (!filename) return null;

    // Extract extension (handle versioned files like file.prt.1)
    const parts = filename.split('.');
    let ext;
    if (parts.length >= 3 && /^\d{1,500}$/.test(parts[parts.length - 1])) {
        ext = '.' + parts[parts.length - 2].toLowerCase();
    } else if (parts.length >= 2) {
        ext = '.' + parts[parts.length - 1].toLowerCase();
    } else {
        return null;
    }

    const specName = CAD_SPEC_MAP[ext];
    if (!specName) return null;

    // Find matching spec from loaded list
    const match = _convertSpecs.find(s => s.name === specName);
    return match ? match.path : null;
}

/**
 * When the spec dropdown changes.
 */
function onConvertSpecSelectChange() {
    const select = document.getElementById('convertSpecSelect');
    if (select.value === '__custom__') {
        // Trigger the file browser and revert the select
        browseConvertSpec();
        return;
    }
    // Update the hidden field
    document.getElementById('convertSpecPath').value = select.value;
    saveConvertState();
    updateSpecHint();
}

function updateSpecHint() {
    const select = document.getElementById('convertSpecSelect');
    const hint = document.getElementById('convertSpecHint');
    if (!hint) return;

    if (!select.value) {
        hint.innerHTML = '💡 Spec is auto-detected from the input file extension: .prt/.asm/.stp/.step/.sldprt/.sldasm → creo_spec, .dgn → dgn_spec, .jt → jt_spec';
    } else if (select.value === '__custom__') {
        hint.innerHTML = '';
    } else {
        const specName = select.options[select.selectedIndex]?.textContent || '';
        hint.innerHTML = `💡 Using: <strong>${specName}</strong>`;
    }
}

function restoreConvertSpecSelection() {
    const stored = document.getElementById('convertSpecPath').value;
    if (!stored) return;
    const select = document.getElementById('convertSpecSelect');
    // Try to match a known option
    for (let i = 0; i < select.options.length; i++) {
        if (select.options[i].value === stored) {
            select.selectedIndex = i;
            updateSpecHint();
            return;
        }
    }
}

// ============================================================================
// State Persistence
// ============================================================================

const CONVERT_STORAGE_KEY = 'aif-convert-state';

function saveConvertState() {
    const state = {
        inputPath: document.getElementById('convertInputPath')?.value || '',
        outputPath: document.getElementById('convertOutputPath')?.value || '',
        specPath: document.getElementById('convertSpecPath')?.value || '',
        customFilenameChecked: document.getElementById('convertCustomFilenameCheckbox')?.checked || false,
        customFilename: document.getElementById('convertCustomFilenameInput')?.value || ''
    };
    localStorage.setItem(CONVERT_STORAGE_KEY, JSON.stringify(state));
}

function loadConvertState() {
    try {
        const stored = localStorage.getItem(CONVERT_STORAGE_KEY);
        if (stored) {
            const state = JSON.parse(stored);
            if (state.inputPath) document.getElementById('convertInputPath').value = state.inputPath;
            if (state.outputPath) document.getElementById('convertOutputPath').value = state.outputPath;
            if (state.specPath) document.getElementById('convertSpecPath').value = state.specPath;
            if (state.customFilenameChecked !== undefined) {
                document.getElementById('convertCustomFilenameCheckbox').checked = state.customFilenameChecked;
            }
            if (state.customFilename) document.getElementById('convertCustomFilenameInput').value = state.customFilename;
        }
    } catch (e) {
        console.warn('Could not load convert state:', e);
    }
    // Update output label / custom filename visibility based on restored input
    if (typeof evaluateConvertOutputState === 'function') evaluateConvertOutputState();
}

// Load specs on DOMContentLoaded, then restore selection
document.addEventListener('DOMContentLoaded', () => {
    loadConvertSpecs().then(() => {
        restoreConvertSpecSelection();
        // Re-evaluate in case input was restored and we can auto-detect
        evaluateConvertOutputState();
    });
});

function setupConvertStateListeners() {
    const inputs = ['convertInputPath', 'convertOutputPath', 'convertSpecPath', 'convertCustomFilenameInput'];
    inputs.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('input', saveConvertState);
            el.addEventListener('change', saveConvertState);
        }
    });
    // Checkbox needs change listener
    const checkbox = document.getElementById('convertCustomFilenameCheckbox');
    if (checkbox) {
        checkbox.addEventListener('change', saveConvertState);
    }
}

// Initialize state persistence when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    setupConvertStateListeners();
    loadConvertState();
});

// Load and display current config defaults when mode is activated
async function loadConvertConfigDefaults() {
    try {
        const response = await fetch(`${CONVERT_API_BASE}/config/get-conversion`);
        const data = await response.json();

        if (data.success) {
            const settings = data.settings;
            const specHint = document.querySelector('#convert .field-hint');

            if (specHint && settings.spec) {
                specHint.innerHTML = `💡 Leave empty to use the spec defined in your config.yaml: <strong>${settings.spec}</strong>`;
            } else if (specHint) {
                specHint.innerHTML = `💡 Leave empty to use the spec defined in your config.yaml (no default set)`;
            }
        }
    } catch (e) {
        console.warn('Could not load config defaults:', e);
    }
}

// ============================================================================
// File/Folder Browsing
// ============================================================================

let convertFileBrowserMode = 'input';
let convertCurrentBrowsePath = null;

function browseConvertInput() {
    convertFileBrowserMode = 'input';
    showConvertFileBrowser('both'); // Allow both files and folders
}

function browseConvertOutput() {
    convertFileBrowserMode = 'output';
    showConvertFileBrowser('both'); // Allow both files and folders
}

function browseConvertSpec() {
    convertFileBrowserMode = 'spec';
    showConvertFileBrowser('files');
}

async function showConvertFileBrowser(mode = 'files') {
    // Create modal
    const modal = document.createElement('div');
    modal.className = 'modal';
    modal.style.display = 'block';

    const headerText = mode === 'both' ? '📁 Select File or Folder' :
                       mode === 'folders' ? '📂 Select Folder' :
                       '📄 Select File';

    modal.innerHTML = `
        <div class="modal-content">
            <div class="modal-header">
                <h2>${headerText}</h2>
                <button class="btn-icon modal-close" onclick="closeConvertFileBrowser()">✕</button>
            </div>
            <div class="modal-body">
                <div class="file-browser-path">
                    <label style="font-size: 0.875rem; color: var(--gray); margin-bottom: 0.5rem; display: block;">Current Location:</label>
                    <input type="text" id="convertFileBrowserPath" class="path-input" readonly>
                </div>
                ${mode !== 'files' ? `
                <div style="margin-top: 0.75rem; margin-bottom: 0.75rem;">
                    <button class="btn btn-secondary" onclick="createConvertBrowserFolder()">
                        📁 New Folder
                    </button>
                </div>
                ` : ''}
                <div class="file-browser-list" id="convertFileBrowserList">
                    <div class="loading">Loading...</div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeConvertFileBrowser()">Cancel</button>
                <button class="btn btn-primary" id="convertFileBrowserSelect" onclick="selectFromConvertFileBrowser()" ${mode !== 'files' ? '' : 'disabled'}>Select</button>
            </div>
        </div>
    `;

    document.body.appendChild(modal);
    window.convertFileBrowserModal = modal;
    window.convertFileBrowserMode = mode;

    // Load initial directory - use last browsed path if available
    const lastPath = localStorage.getItem(CONVERT_LAST_BROWSE_PATH_KEY);
    await loadConvertFileBrowser(lastPath || null);
}

async function loadConvertFileBrowser(path) {
    const listDiv = document.getElementById('convertFileBrowserList');
    listDiv.innerHTML = '<div class="loading">Loading...</div>';

    try {
        const browseMode = window.convertFileBrowserMode === 'folders' ? 'folders' :
                           window.convertFileBrowserMode === 'files' ? 'files' : 'both';
        const browseBody = { path: path, mode: browseMode };
        // Show all file types when browsing for CAD input
        if (browseMode === 'both') {
            browseBody.extensions = '*';
        }
        const response = await fetch(`${CONVERT_API_BASE}/files/browse`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(browseBody)
        });

        const data = await response.json();

        if (!data.success) {
            listDiv.innerHTML = `<div class="error">Error: ${data.error}</div>`;
            return;
        }

        convertCurrentBrowsePath = data.currentPath;
        document.getElementById('convertFileBrowserPath').value = data.currentPath;
        
        // Remember this location for next time
        localStorage.setItem(CONVERT_LAST_BROWSE_PATH_KEY, data.currentPath);

        // In folder/both modes the current folder is always a valid selection
        const selectBtn = document.getElementById('convertFileBrowserSelect');
        if (selectBtn && window.convertFileBrowserMode === 'files') {
            selectBtn.disabled = true;
        }

        listDiv.innerHTML = '';

        if (data.items.length === 0) {
            listDiv.innerHTML = '<div class="empty-state"><p>Empty directory</p></div>';
            return;
        }

        data.items.forEach(item => {
            const itemDiv = document.createElement('div');
            itemDiv.className = 'file-browser-item';
            itemDiv.dataset.path = item.path;
            itemDiv.dataset.type = item.type;

            const icon = item.isParent ? '⬆️' : (item.type === 'directory' ? '📁' : '📄');
            const size = item.size ? ` (${formatConvertFileSize(item.size)})` : '';

            itemDiv.innerHTML = `
                <span class="file-browser-icon">${icon}</span>
                <span class="file-browser-name">${item.name}${size}</span>
            `;

            itemDiv.onclick = (e) => selectConvertFileBrowserItem(item, e);

            listDiv.appendChild(itemDiv);
        });

    } catch (e) {
        listDiv.innerHTML = `<div class="error">Error loading files: ${e.message}</div>`;
    }
}

function selectConvertFileBrowserItem(item, event) {
    if (item.type === 'directory') {
        loadConvertFileBrowser(item.path);
    } else if (item.type === 'file' && (window.convertFileBrowserMode === 'files' || window.convertFileBrowserMode === 'both')) {
        convertCurrentBrowsePath = item.path;
        const selectBtn = document.getElementById('convertFileBrowserSelect');
        if (selectBtn) selectBtn.disabled = false;

        document.querySelectorAll('.file-browser-item').forEach(el => {
            el.classList.remove('selected');
        });
        if (event && event.currentTarget) {
            event.currentTarget.classList.add('selected');
        }
    }
}

function selectFromConvertFileBrowser() {
    if (!convertCurrentBrowsePath) {
        return;
    }

    // Set the path in the appropriate input
    if (convertFileBrowserMode === 'input') {
        document.getElementById('convertInputPath').value = convertCurrentBrowsePath;
    } else if (convertFileBrowserMode === 'output') {
        document.getElementById('convertOutputPath').value = convertCurrentBrowsePath;
    } else if (convertFileBrowserMode === 'spec') {
        document.getElementById('convertSpecPath').value = convertCurrentBrowsePath;
        // Try to match to a known dropdown option, otherwise leave as custom
        const select = document.getElementById('convertSpecSelect');
        let matched = false;
        for (let i = 0; i < select.options.length; i++) {
            if (select.options[i].value === convertCurrentBrowsePath) {
                select.selectedIndex = i;
                matched = true;
                break;
            }
        }
        if (!matched) {
            // Add a temporary custom option
            const customOpt = select.querySelector('option[value="__custom__"]');
            if (customOpt) {
                const filename = convertCurrentBrowsePath.split(/[\/\\]/).pop();
                customOpt.textContent = `📄 ${filename}`;
                customOpt.value = convertCurrentBrowsePath;
                select.value = convertCurrentBrowsePath;
            }
        }
        updateSpecHint();
    }

    // Save state after file selection
    saveConvertState();
    evaluateConvertOutputState();
    
    closeConvertFileBrowser();
}

function closeConvertFileBrowser() {
    if (window.convertFileBrowserModal) {
        window.convertFileBrowserModal.remove();
        window.convertFileBrowserModal = null;
    }
}

async function createConvertBrowserFolder() {
    const pathInput = document.getElementById('convertFileBrowserPath');
    if (!pathInput || !pathInput.value) return;
    const parentPath = pathInput.value.trim();
    if (parentPath === 'drives') {
        alert('Navigate into a drive first, then create a folder.');
        return;
    }
    const name = prompt('New folder name:');
    if (!name || !name.trim()) return;
    try {
        const response = await fetch(`${CONVERT_API_BASE}/files/mkdir`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: parentPath, name: name.trim() })
        });
        const data = await response.json();
        if (data.success) {
            await loadConvertFileBrowser(data.path);
        } else {
            alert(data.error || 'Could not create folder');
        }
    } catch (e) {
        alert('Error: ' + (e.message || 'Could not create folder'));
    }
}

function formatConvertFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(1) + ' GB';
}

// ============================================================================
// Convert Output: File vs Folder logic
// ============================================================================

/**
 * Check if a path looks like a file (has a common extension).
 */
function isConvertInputFile(path) {
    if (!path) return false;
    // Broad check — any path with a dot-extension in the last segment
    const filename = path.split(/[\/\\]/).pop();
    return filename && /\.\w{1,10}$/.test(filename);
}

/**
 * Evaluate whether the custom filename option should be shown,
 * and auto-select the recommended spec for the input file.
 * Called when input or output path changes.
 */
let _lastAutoSpecInput = ''; // track so we only auto-select once per input change

function evaluateConvertOutputState() {
    const inputPath = document.getElementById('convertInputPath').value.trim();
    const outputPath = document.getElementById('convertOutputPath').value.trim();
    const customRow = document.getElementById('convertCustomFilenameRow');
    const infoDiv = document.getElementById('convertOutputInfo');
    const infoText = document.getElementById('convertOutputInfoText');
    const label = document.getElementById('convertOutputLabel');
    const checkbox = document.getElementById('convertCustomFilenameCheckbox');
    const filenameInput = document.getElementById('convertCustomFilenameInput');

    const isSingleFile = isConvertInputFile(inputPath);

    if (isSingleFile) {
        label.textContent = 'Output';
        customRow.style.display = 'block';
        infoDiv.style.display = 'flex';

        // Ensure the filename input enabled state matches the checkbox
        filenameInput.disabled = !checkbox.checked;

        if (!outputPath) {
            infoText.textContent = 'Select an output folder. Optionally specify a custom filename.';
        } else if (checkbox.checked && filenameInput.value.trim()) {
            infoText.textContent = `Output: ${outputPath.replace(/[\/\\]{1,500}$/, '')}/${filenameInput.value.trim()}`;
        } else {
            const origName = inputPath.split(/[\/\\]/).pop();
            const usdName = origName.replace(/\.[^.]{1,500}$/, '.usd');
            infoText.textContent = `Output: ${outputPath.replace(/[\/\\]{1,500}$/, '')}/${usdName}`;
        }
    } else {
        label.textContent = 'Output';
        customRow.style.display = 'none';
        checkbox.checked = false;
        filenameInput.disabled = true;
        filenameInput.value = '';
        infoDiv.style.display = 'none';
    }

    // Auto-select spec when input changes (only if user hasn't manually chosen)
    autoSelectSpec(inputPath);
}

/**
 * Auto-select the recommended spec for the current input file.
 * Only auto-selects if the dropdown is on "Auto" or if this is a new input.
 */
function autoSelectSpec(inputPath) {
    if (_lastAutoSpecInput === inputPath) return; // no change
    _lastAutoSpecInput = inputPath;

    const select = document.getElementById('convertSpecSelect');
    if (!select || _convertSpecs.length === 0) return;

    const recommended = detectSpecForInput(inputPath);
    if (recommended) {
        // Auto-select the matching option
        for (let i = 0; i < select.options.length; i++) {
            if (select.options[i].value === recommended) {
                select.selectedIndex = i;
                document.getElementById('convertSpecPath').value = recommended;
                saveConvertState();
                updateSpecHint();
                return;
            }
        }
    } else {
        // No match — reset to Auto
        select.selectedIndex = 0;
        document.getElementById('convertSpecPath').value = '';
        saveConvertState();
        updateSpecHint();
    }
}

function toggleConvertCustomFilename() {
    const checkbox = document.getElementById('convertCustomFilenameCheckbox');
    const filenameInput = document.getElementById('convertCustomFilenameInput');

    if (checkbox.checked) {
        filenameInput.disabled = false;
        filenameInput.focus();

        // Pre-fill with original filename converted to .usd
        if (!filenameInput.value.trim()) {
            const inputPath = document.getElementById('convertInputPath').value.trim();
            if (inputPath) {
                const origName = inputPath.split(/[\/\\]/).pop();
                filenameInput.value = origName.replace(/\.[^.]{1,500}$/, '.usd');
            }
        }
    } else {
        filenameInput.disabled = true;
    }
    evaluateConvertOutputState();
}

// Wire up input change listeners after DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    const inputEl = document.getElementById('convertInputPath');
    const outputEl = document.getElementById('convertOutputPath');
    const filenameEl = document.getElementById('convertCustomFilenameInput');
    if (inputEl) {
        inputEl.addEventListener('input', evaluateConvertOutputState);
        inputEl.addEventListener('change', evaluateConvertOutputState);
    }
    if (outputEl) {
        outputEl.addEventListener('input', evaluateConvertOutputState);
        outputEl.addEventListener('change', evaluateConvertOutputState);
    }
    if (filenameEl) {
        filenameEl.addEventListener('input', evaluateConvertOutputState);
        filenameEl.addEventListener('change', evaluateConvertOutputState);
    }
});

// ============================================================================
// Conversion Settings
// ============================================================================

function secondsToHMS(totalSeconds) {
    const hours = Math.floor(totalSeconds / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const seconds = totalSeconds % 60;
    return { hours, minutes, seconds };
}

function hmsToSeconds(hours, minutes, seconds) {
    return (hours * 3600) + (minutes * 60) + seconds;
}

function updateConversionTimeoutDisplay() {
    const hours = parseInt(document.getElementById('settingTimeoutHours').value) || 0;
    const minutes = parseInt(document.getElementById('settingTimeoutMinutes').value) || 0;
    const seconds = parseInt(document.getElementById('settingTimeoutSeconds').value) || 0;
    const total = hmsToSeconds(hours, minutes, seconds);
    document.getElementById('settingTimeoutTotal').textContent = `${total} seconds`;
}

async function openConversionSettings() {
    const modal = document.getElementById('conversionSettingsModal');
    modal.style.display = 'block';
    modal.classList.add('show');

    // Load current settings
    try {
        const response = await fetch(`${CONVERT_API_BASE}/config/get-conversion`);
        const data = await response.json();

        if (data.success) {
            const settings = data.settings;

            document.getElementById('settingSpec').value = settings.spec || '';
            document.getElementById('settingConcurrent').value = settings.concurrent || 64;

            // Convert timeout seconds to h/m/s
            const timeout = settings.timeout || 7200;
            const { hours, minutes, seconds } = secondsToHMS(timeout);
            document.getElementById('settingTimeoutHours').value = hours;
            document.getElementById('settingTimeoutMinutes').value = minutes;
            document.getElementById('settingTimeoutSeconds').value = seconds;
            updateConversionTimeoutDisplay();

            document.getElementById('settingSkipExisting').checked = settings.skip_existing || false;

            document.getElementById('settingsLoadError').style.display = 'none';

            // Add event listeners for timeout inputs
            document.getElementById('settingTimeoutHours').addEventListener('input', updateConversionTimeoutDisplay);
            document.getElementById('settingTimeoutMinutes').addEventListener('input', updateConversionTimeoutDisplay);
            document.getElementById('settingTimeoutSeconds').addEventListener('input', updateConversionTimeoutDisplay);
        } else {
            document.getElementById('settingsLoadError').textContent = `Error loading settings: ${data.error}`;
            document.getElementById('settingsLoadError').style.display = 'block';
        }
    } catch (e) {
        document.getElementById('settingsLoadError').textContent = `Error: ${e.message}`;
        document.getElementById('settingsLoadError').style.display = 'block';
    }
}

function closeConversionSettings() {
    const modal = document.getElementById('conversionSettingsModal');
    modal.style.display = 'none';
    modal.classList.remove('show');
}

async function saveConversionSettings() {
    // Convert h/m/s to total seconds
    const hours = parseInt(document.getElementById('settingTimeoutHours').value) || 0;
    const minutes = parseInt(document.getElementById('settingTimeoutMinutes').value) || 0;
    const seconds = parseInt(document.getElementById('settingTimeoutSeconds').value) || 0;
    const totalTimeout = hmsToSeconds(hours, minutes, seconds);

    const settings = {
        spec: document.getElementById('settingSpec').value.trim() || null,
        concurrent: parseInt(document.getElementById('settingConcurrent').value) || 64,
        timeout: totalTimeout || 7200,
        skip_existing: document.getElementById('settingSkipExisting').checked
    };

    // Disable save button
    const saveBtn = document.getElementById('saveSettingsBtn');
    const originalText = saveBtn.textContent;
    saveBtn.disabled = true;
    saveBtn.textContent = '💾 Saving...';

    try {
        const response = await fetch(`${CONVERT_API_BASE}/config/save-conversion`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ settings })
        });

        const data = await response.json();

        if (data.success) {
            saveBtn.textContent = '✓ Saved!';

            // Reload config defaults to update the hint text
            loadConvertConfigDefaults();

            setTimeout(() => {
                closeConversionSettings();
                saveBtn.textContent = originalText;
                saveBtn.disabled = false;
            }, 1500);
        } else {
            alert(`Error saving settings: ${data.error}`);
            saveBtn.textContent = originalText;
            saveBtn.disabled = false;
        }
    } catch (e) {
        alert(`Error: ${e.message}`);
        saveBtn.textContent = originalText;
        saveBtn.disabled = false;
    }
}

// ============================================================================
// Run Conversion
// ============================================================================

async function runConvert() {
    const inputPath = document.getElementById('convertInputPath').value.trim();
    let outputPath = document.getElementById('convertOutputPath').value.trim();
    const specPath = document.getElementById('convertSpecPath').value.trim();
    const customFilenameCheckbox = document.getElementById('convertCustomFilenameCheckbox');
    const customFilenameInput = document.getElementById('convertCustomFilenameInput');

    // Validate inputs
    if (!inputPath) {
        alert('Please specify an input CAD file or folder');
        return;
    }

    if (!outputPath) {
        alert('Please specify an output path');
        return;
    }

    // Handle custom output filename for single-file input
    if (isConvertInputFile(inputPath) && customFilenameCheckbox && customFilenameCheckbox.checked) {
        const customFilename = customFilenameInput.value.trim();
        if (!customFilename) {
            alert('Please specify a custom output filename or uncheck the custom filename option');
            return;
        }
        // Combine output folder with custom filename
        outputPath = outputPath.replace(/[\/\\]{1,500}$/, '') + '/' + customFilename;
    }

    // Show progress section, hide previous report
    const progressSection = document.getElementById('convertProgressSection');
    const logDiv = document.getElementById('convertLog');
    progressSection.style.display = 'block';
    logDiv.innerHTML = '';
    document.getElementById('convertReportSection').style.display = 'none';
    document.getElementById('convertReport').innerHTML = '';
    document.getElementById('convertKitLogSection').style.display = 'none';
    document.getElementById('convertKitLog').innerHTML = '';

    // Disable run button, show cancel button
    const runBtn = document.getElementById('runConvertBtn');
    runBtn.disabled = true;
    runBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Converting...';
    document.getElementById('cancelConvertBtn').style.display = '';

    try {
        // Call backend API to run conversion
        const response = await fetch(`${CONVERT_API_BASE}/convert/run`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                inputPath,
                outputPath,
                specPath: specPath || null
            })
        });

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error);
        }

        addConvertLog('status', 'Conversion started...');

        // Connect to event stream for progress
        const eventSource = new EventSource(`${CONVERT_API_BASE}/convert/stream`);

        eventSource.onmessage = (event) => {
            const msg = JSON.parse(event.data);

            if (msg.type === 'status') {
                addConvertLog('status', msg.message);
            } else if (msg.type === 'progress') {
                updateConvertProgress(msg.message);
            } else if (msg.type === 'output') {
                addConvertLog('output', msg.message);
            } else if (msg.type === 'success') {
                addConvertLog('success', msg.message);
                convertComplete(true);
            } else if (msg.type === 'cancelled') {
                addConvertLog('status', msg.message);
                convertComplete('cancelled');
            } else if (msg.type === 'error') {
                addConvertLog('error', msg.message);
                convertComplete(false);
            } else if (msg.type === 'done') {
                eventSource.close();
                loadConversionReport(outputPath, inputPath);
            }
        };

        eventSource.onerror = (error) => {
            addConvertLog('error', 'Connection lost');
            eventSource.close();
            convertComplete(false);
            loadConversionReport(outputPath, inputPath);
        };

    } catch (e) {
        addConvertLog('error', `Failed to start conversion: ${e.message}`);
        convertComplete(false);
    }
}

function addConvertLog(type, message) {
    const logDiv = document.getElementById('convertLog');

    // Freeze any active progress line so it becomes permanent
    const active = logDiv.querySelector('.log-progress');
    if (active) {
        active.classList.remove('log-progress');
        active.classList.add('log-output');
    }

    const line = document.createElement('div');
    line.className = `log-${type}`;

    const time = new Date().toLocaleTimeString();
    line.textContent = `[${time}] ${message}`;

    logDiv.appendChild(line);
    logDiv.parentElement.scrollTop = logDiv.parentElement.scrollHeight;
}

function cleanProgressText(text) {
    // Strip tqdm ASCII bar (e.g. "|##4               | 29/118") → "| 29/118"
    return text.replace(/\|[#\d\s.]{1,500}\|\s{0,100}/, '| ');
}

function updateConvertProgress(message) {
    const logDiv = document.getElementById('convertLog');
    const time = new Date().toLocaleTimeString();

    // Reuse existing progress line or create one
    let progressLine = logDiv.querySelector('.log-progress');
    if (!progressLine) {
        progressLine = document.createElement('div');
        progressLine.className = 'log-progress';
        logDiv.appendChild(progressLine);
    }
    progressLine.textContent = `[${time}] ${cleanProgressText(message)}`;
    logDiv.parentElement.scrollTop = logDiv.parentElement.scrollHeight;
}

function convertComplete(status) {
    const runBtn = document.getElementById('runConvertBtn');
    runBtn.disabled = false;
    document.getElementById('cancelConvertBtn').style.display = 'none';

    if (status === true) {
        runBtn.textContent = '✓ Conversion Complete';
    } else if (status === 'cancelled') {
        runBtn.textContent = '⊘ Conversion Cancelled';
    } else {
        runBtn.textContent = '✗ Conversion Failed';
    }
    setTimeout(() => {
        runBtn.textContent = '🔄 Run Conversion';
    }, 3000);
}

async function cancelConvert() {
    const cancelBtn = document.getElementById('cancelConvertBtn');
    cancelBtn.disabled = true;
    cancelBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Cancelling...';

    try {
        const resp = await fetch(`${CONVERT_API_BASE}/convert/cancel`, { method: 'POST' });
        const data = await resp.json();
        if (!data.success) {
            addConvertLog('error', data.error || 'Cancel failed');
        }
    } catch (e) {
        addConvertLog('error', `Cancel request failed: ${e.message}`);
    } finally {
        cancelBtn.disabled = false;
        cancelBtn.textContent = '✕ Cancel';
    }
}

// ============================================================================
// Conversion Report
// ============================================================================

/**
 * Format conversion_log.txt for display. The log has:
 *  - Header lines (version, paths, settings)
 *  - Separator lines (====...)
 *  - Column header: STATUS\tINPUT_FILE\tOUTPUT_FILE\tTIME\tCONVERTER\tVERSION
 *  - Tab-separated data rows: SUCCESS/FAILED/TIMEOUT/CRASH/ERROR/UNKNOWN ...
 *  - Summary and Kit Log Analysis sections
 */
function formatConversionLog(content) {
    const escape = (s) => {
        const div = document.createElement('div');
        div.textContent = s;
        return div.innerHTML;
    };
    const lines = content.split(/\r?\n/);
    const sectionTitles = new Set([
        'Conversion Summary', 'Kit Log Analysis',
        'CAD to USD Conversion Log'
    ]);
    const statusRe = /^(SUCCESS|FAILED|TIMEOUT|CRASH|ERROR|UNKNOWN)\t/;
    const columnHeaderRe = /^STATUS\tINPUT_FILE\t/;

    const html = lines.map((line) => {
        const escaped = escape(line);

        // Separator lines
        if (/^={1,500}$/.test(line) || /^-{1,500}$/.test(line)) {
            return `<div class="report-divider">${escaped}</div>`;
        }
        // Section titles
        if (sectionTitles.has(line.trim())) {
            return `<div class="report-section-title">${escaped}</div>`;
        }
        // Column header row
        if (columnHeaderRe.test(line)) {
            return `<div class="report-column-header">${escaped}</div>`;
        }
        // Data rows with status
        const statusMatch = line.match(statusRe);
        if (statusMatch) {
            const status = statusMatch[1];
            const cls = status === 'SUCCESS' ? 'report-status-success'
                : status === 'TIMEOUT' ? 'report-status-timeout'
                : 'report-status-fail';
            return `<div class="report-data-row ${cls}">${escaped}</div>`;
        }
        // Summary stats with numbers
        const colored = escaped
            .replace(/(Successful conversions:\s{0,100})(\d{1,10})/g, '$1<span class="report-inline-success">$2</span>')
            .replace(/(Failed conversions:\s{0,100})(\d{1,10})/g, '$1<span class="report-inline-fail">$2</span>')
            .replace(/(Empty geometry warnings:\s{0,100})(\d{1,10})/g, '$1<span class="report-inline-warnings">$2</span>')
            .replace(/(Crashes:\s{0,100})(\d{1,10})/g, '$1<span class="report-inline-fail">$2</span>')
            .replace(/(Unknown status:\s{0,100})(\d{1,10})/g, '$1<span class="report-inline-warnings">$2</span>');
        return `<div class="report-line">${colored}</div>`;
    }).join('');
    return html;
}

/**
 * Format conversion_timeout_log.txt for display.
 * Each line: "<filepath> (Time taken: <time>)"
 */
function formatTimeoutLog(content) {
    const escape = (s) => {
        const div = document.createElement('div');
        div.textContent = s;
        return div.innerHTML;
    };
    const lines = content.split(/\r?\n/).filter(l => l.trim());
    if (lines.length === 0) return '';

    let html = '<div class="report-divider">' + escape('='.repeat(100)) + '</div>';
    html += '<div class="report-section-title report-status-timeout">Timed Out Files (' + lines.length + ')</div>';
    html += '<div class="report-divider">' + escape('='.repeat(100)) + '</div>';
    for (const line of lines) {
        html += `<div class="report-data-row report-status-timeout">${escape(line)}</div>`;
    }
    return html;
}

async function loadConversionReport(outputPath, inputPath) {
    const reportSection = document.getElementById('convertReportSection');
    const reportDiv = document.getElementById('convertReport');
    if (!reportSection || !reportDiv) return;

    // If outputPath looks like a file (has extension), use its parent directory
    let base = outputPath.replace(/[/\\]{1,500}$/, '');
    if (/\.[^/\\]{1,500}$/.test(base)) {
        base = base.replace(/[/\\][^/\\]{1,500}$/, '');
    }

    // Try default name first, then fall back to finding the newest timestamped log
    let reportContent = null;

    // Attempt 1: conversion_log.txt
    try {
        const resp = await fetch(`${CONVERT_API_BASE}/files/read`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: base + '/conversion_log.txt' })
        });
        const data = await resp.json();
        if (data.success && data.content) reportContent = data.content;
    } catch (_) { /* ignore */ }

    // Attempt 2: browse for conversion_log_*.txt (skip_existing mode)
    if (!reportContent) {
        try {
            const browseResp = await fetch(`${CONVERT_API_BASE}/files/browse`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ path: base, mode: 'all' })
            });
            const browseData = await browseResp.json();
            if (browseData.success && browseData.items) {
                const logFiles = browseData.items
                    .filter(item => item.type === 'file' && /^conversion_log.{0,500}\.txt$/i.test(item.name))
                    .sort((a, b) => b.name.localeCompare(a.name)); // newest timestamp first
                if (logFiles.length > 0) {
                    const readResp = await fetch(`${CONVERT_API_BASE}/files/read`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ path: logFiles[0].path })
                    });
                    const readData = await readResp.json();
                    if (readData.success && readData.content) reportContent = readData.content;
                }
            }
        } catch (_) { /* ignore */ }
    }

    // Try loading timeout log from parent of input directory
    let timeoutContent = null;
    if (inputPath) {
        // Parent of input path: strip trailing slashes, then go up one level
        const inputClean = inputPath.replace(/[/\\]{1,500}$/, '');
        const parentDir = inputClean.replace(/[/\\][^/\\]{1,500}$/, '');
        const timeoutPath = parentDir + '/conversion_timeout_log.txt';
        try {
            const resp = await fetch(`${CONVERT_API_BASE}/files/read`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ path: timeoutPath })
            });
            const data = await resp.json();
            if (data.success && data.content && data.content.trim()) {
                timeoutContent = data.content;
            }
        } catch (_) { /* ignore */ }
    }

    // For single-file conversion, try to load the .kit.log
    // Uses `base` (the output directory, already resolved above)
    let kitLogContent = null;
    if (inputPath && isConvertInputFile(inputPath)) {
        // Browse the output directory for any .kit.log file
        try {
            const browseResp = await fetch(`${CONVERT_API_BASE}/files/browse`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ path: base, mode: 'files', extensions: '*' })
            });
            const browseData = await browseResp.json();
            if (browseData.success && browseData.items) {
                const kitLogs = browseData.items
                    .filter(item => item.type === 'file' && /\.kit\.log$/i.test(item.name))
                    .sort((a, b) => b.name.localeCompare(a.name));
                if (kitLogs.length > 0) {
                    const readResp = await fetch(`${CONVERT_API_BASE}/files/read`, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ path: kitLogs[0].path })
                    });
                    const readData = await readResp.json();
                    if (readData.success && readData.content && readData.content.trim()) {
                        kitLogContent = readData.content;
                    }
                }
            }
        } catch (_) { /* ignore */ }
    }

    // Render conversion report
    reportSection.style.display = 'block';
    if (reportContent || timeoutContent) {
        let html = '';
        if (reportContent) {
            html += formatConversionLog(reportContent);
        }
        if (timeoutContent) {
            html += formatTimeoutLog(timeoutContent);
        }
        reportDiv.innerHTML = html;
        reportDiv.classList.remove('empty');
    } else {
        reportDiv.textContent = 'Conversion log not found or not yet available.';
        reportDiv.classList.add('empty');
    }

    // Render kit log in its own section
    const kitLogSection = document.getElementById('convertKitLogSection');
    const kitLogDiv = document.getElementById('convertKitLog');
    if (kitLogSection && kitLogDiv) {
        if (kitLogContent) {
            kitLogSection.style.display = 'block';
            kitLogDiv.innerHTML = formatKitLog(kitLogContent);
        } else {
            kitLogSection.style.display = 'none';
            kitLogDiv.innerHTML = '';
        }
    }
}

function formatKitLog(content) {
    // Truncate very long logs to last ~500 lines
    const lines = content.split('\n');
    const maxLines = 500;
    let displayContent = content;
    let truncatedNote = '';
    if (lines.length > maxLines) {
        displayContent = lines.slice(-maxLines).join('\n');
        truncatedNote = `<div class="kit-log-truncated">Showing last ${maxLines} of ${lines.length} lines</div>`;
    }

    const escaped = displayContent
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;');

    return `${truncatedNote}${escaped}`;
}

// Make functions global for onclick handlers
window.browseConvertInput = browseConvertInput;
window.browseConvertOutput = browseConvertOutput;
window.browseConvertSpec = browseConvertSpec;
window.onConvertSpecSelectChange = onConvertSpecSelectChange;
window.toggleConvertCustomFilename = toggleConvertCustomFilename;
window.evaluateConvertOutputState = evaluateConvertOutputState;
window.openConversionSettings = openConversionSettings;
window.closeConversionSettings = closeConversionSettings;
window.saveConversionSettings = saveConversionSettings;
window.runConvert = runConvert;
window.cancelConvert = cancelConvert;
window.loadConvertConfigDefaults = loadConvertConfigDefaults;
window.closeConvertFileBrowser = closeConvertFileBrowser;
window.createConvertBrowserFolder = createConvertBrowserFolder;
window.selectFromConvertFileBrowser = selectFromConvertFileBrowser;
window.selectConvertCurrentFolder = selectConvertCurrentFolder;
