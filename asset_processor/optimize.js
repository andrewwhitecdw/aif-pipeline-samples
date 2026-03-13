// SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: MIT
// ============================================================================
// Optimize Tab - AIF Asset Processor
// Handles optimization workflow using aif-pipeline optimize command
// ============================================================================

const OPTIMIZE_API_BASE = '/api';

// ============================================================================
// State Persistence
// ============================================================================

const OPTIMIZE_STORAGE_KEY = 'aif-optimize-state';
const OPTIMIZE_LAST_BROWSE_PATH_KEY = 'aif-optimize-last-browse-path';

function saveOptimizeState() {
    const state = {
        inputPath: document.getElementById('optimizeInputPath')?.value || '',
        outputPath: document.getElementById('optimizeOutputPath')?.value || '',
        presetPath: document.getElementById('optimizePresetPath')?.value || '',
        customFilenameChecked: document.getElementById('customFilenameCheckbox')?.checked || false,
        customFilename: document.getElementById('customFilenameInput')?.value || ''
    };
    localStorage.setItem(OPTIMIZE_STORAGE_KEY, JSON.stringify(state));
}

function loadOptimizeState() {
    try {
        const stored = localStorage.getItem(OPTIMIZE_STORAGE_KEY);
        if (stored) {
            const state = JSON.parse(stored);
            if (state.inputPath) document.getElementById('optimizeInputPath').value = state.inputPath;
            if (state.outputPath) document.getElementById('optimizeOutputPath').value = state.outputPath;
            const preset = state.presetPath || state.presetSelect || '';
            if (preset) document.getElementById('optimizePresetPath').value = preset;
            if (state.customFilenameChecked !== undefined) {
                document.getElementById('customFilenameCheckbox').checked = state.customFilenameChecked;
            }
            if (state.customFilename) document.getElementById('customFilenameInput').value = state.customFilename;
            
            setTimeout(() => evaluateOptimizeState(), 50);
        }
    } catch (e) {
        console.warn('Could not load optimize state:', e);
    }
}

function setupOptimizeStateListeners() {
    const inputs = ['optimizeInputPath', 'optimizeOutputPath', 'optimizePresetPath', 'customFilenameInput'];
    inputs.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('input', saveOptimizeState);
            el.addEventListener('change', saveOptimizeState);
        }
    });
    
    const checkbox = document.getElementById('customFilenameCheckbox');
    if (checkbox) {
        checkbox.addEventListener('change', saveOptimizeState);
    }
}

// ============================================================================
// Tab Switching
// ============================================================================

document.addEventListener('DOMContentLoaded', () => {
    // Setup mode card switching
    document.querySelectorAll('.mode-card').forEach(card => {
        card.addEventListener('click', () => {
            const targetMode = card.dataset.mode;
            switchMode(targetMode);
        });
    });

    // Setup input/output field watchers for state evaluation
    const inputPath = document.getElementById('optimizeInputPath');
    const outputPath = document.getElementById('optimizeOutputPath');
    const customFilename = document.getElementById('customFilenameInput');

    if (inputPath) {
        inputPath.addEventListener('input', evaluateOptimizeState);
        inputPath.addEventListener('change', evaluateOptimizeState);
    }

    if (outputPath) {
        outputPath.addEventListener('input', evaluateOptimizeState);
        outputPath.addEventListener('change', evaluateOptimizeState);
    }

    if (customFilename) {
        customFilename.addEventListener('input', evaluateOptimizeState);
        customFilename.addEventListener('change', evaluateOptimizeState);
    }
    
    // Setup state persistence
    setupOptimizeStateListeners();
    loadOptimizeState();
    
    // Restore last active mode
    restoreActiveMode();
});

const ACTIVE_MODE_STORAGE_KEY = 'aif-active-mode';

function switchMode(modeId) {
    // Update mode cards
    document.querySelectorAll('.mode-card').forEach(card => {
        card.classList.toggle('active', card.dataset.mode === modeId);
    });

    // Update mode content
    document.querySelectorAll('.mode-content').forEach(content => {
        content.classList.toggle('active', content.id === modeId);
    });

    // Save active mode to localStorage
    localStorage.setItem(ACTIVE_MODE_STORAGE_KEY, modeId);

    // Mode-specific initialization
    if (modeId === 'optimize') {
        setTimeout(() => evaluateOptimizeState(), 100);
    } else if (modeId === 'convert') {
        // Load config defaults to show current spec in hint
        if (typeof loadConvertConfigDefaults === 'function') {
            setTimeout(() => loadConvertConfigDefaults(), 100);
        }
    } else if (modeId === 'run') {
        if (typeof loadRunConfigDefaults === 'function') {
            setTimeout(() => loadRunConfigDefaults(), 100);
        }
    }
    // validate and metadata modes don't need special initialization
}

function restoreActiveMode() {
    const savedMode = localStorage.getItem(ACTIVE_MODE_STORAGE_KEY);
    if (savedMode) {
        switchMode(savedMode);
    }
}

// ============================================================================
// State Evaluation and Validation
// ============================================================================

function evaluateOptimizeState() {
    const inputPath = document.getElementById('optimizeInputPath').value.trim();
    const outputPath = document.getElementById('optimizeOutputPath').value.trim();
    const checkbox = document.getElementById('customFilenameCheckbox');
    const filenameInput = document.getElementById('customFilenameInput');
    const infoText = document.getElementById('outputInfoText');

    // Determine if input is a single file
    const isSingleFile = inputPath && isFilePath(inputPath);
    const isFolder = inputPath && !isSingleFile;

    // Update checkbox state
    if (isSingleFile) {
        checkbox.disabled = false;
        document.getElementById('customFilenameLabel').style.opacity = '1';

        // Update info text
        if (!outputPath) {
            infoText.textContent = 'Select an output folder. The file will keep its original name unless you specify a custom filename.';
        } else if (checkbox.checked && filenameInput.value.trim()) {
            infoText.textContent = `Output will be: ${outputPath}/${filenameInput.value.trim()}`;
        } else {
            const originalFilename = extractFilename(inputPath);
            infoText.textContent = `Output will be: ${outputPath}/${originalFilename}`;
        }
    } else if (isFolder) {
        checkbox.disabled = true;
        checkbox.checked = false;
        filenameInput.disabled = true;
        filenameInput.value = '';
        document.getElementById('customFilenameLabel').style.opacity = '0.5';

        // Update info text
        if (!outputPath) {
            infoText.textContent = 'Select an output folder. All files in the input folder will be processed.';
        } else {
            infoText.textContent = `All files from input folder will be optimized to: ${outputPath}/`;
        }
    } else {
        checkbox.disabled = true;
        checkbox.checked = false;
        filenameInput.disabled = true;
        filenameInput.value = '';
        document.getElementById('customFilenameLabel').style.opacity = '0.5';
        infoText.textContent = 'Select an input file or folder to begin.';
    }
}

function toggleCustomFilename() {
    const checkbox = document.getElementById('customFilenameCheckbox');
    const filenameInput = document.getElementById('customFilenameInput');

    if (checkbox.checked) {
        filenameInput.disabled = false;
        filenameInput.focus();

        // Pre-fill with original filename as a suggestion
        if (!filenameInput.value.trim()) {
            const inputPath = document.getElementById('optimizeInputPath').value.trim();
            if (inputPath) {
                const originalFilename = extractFilename(inputPath);
                // Remove extension and add _optimized suffix
                const baseName = originalFilename.replace(/\.(usd[ac]?|usdz)$/i, '');
                const extension = originalFilename.match(/\.(usd[ac]?|usdz)$/i)?.[0] || '.usd';
                filenameInput.value = `${baseName}_optimized${extension}`;
                filenameInput.select();
            }
        }
    } else {
        filenameInput.disabled = true;
        filenameInput.value = '';
    }

    evaluateOptimizeState();
}

function isFilePath(path) {
    // Check if path ends with a USD file extension
    return /\.(usd|usda|usdc|usdz)$/i.test(path);
}

function extractFilename(path) {
    // Extract filename from path (handle both forward and backslashes)
    const parts = path.split(/[\/\\]/);
    return parts[parts.length - 1];
}

// ============================================================================
// Optimization Settings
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

function updateOptimizationTimeoutDisplay() {
    const hours = parseInt(document.getElementById('settingOptTimeoutHours').value) || 0;
    const minutes = parseInt(document.getElementById('settingOptTimeoutMinutes').value) || 0;
    const seconds = parseInt(document.getElementById('settingOptTimeoutSeconds').value) || 0;
    const total = hmsToSeconds(hours, minutes, seconds);
    document.getElementById('settingOptTimeoutTotal').textContent = `${total} seconds`;
}

async function openOptimizationSettings() {
    const modal = document.getElementById('optimizationSettingsModal');
    modal.style.display = 'block';
    modal.classList.add('show');

    // Load current settings
    try {
        const response = await fetch(`${OPTIMIZE_API_BASE}/config/get-optimization`);
        const data = await response.json();

        if (data.success) {
            const settings = data.settings;

            document.getElementById('settingOptPreset').value = settings.preset || '';
            document.getElementById('settingOptConcurrent').value = settings.concurrent || 4;

            // Convert timeout seconds to h/m/s
            const timeout = settings.timeout || 3600;
            const { hours, minutes, seconds } = secondsToHMS(timeout);
            document.getElementById('settingOptTimeoutHours').value = hours;
            document.getElementById('settingOptTimeoutMinutes').value = minutes;
            document.getElementById('settingOptTimeoutSeconds').value = seconds;
            updateOptimizationTimeoutDisplay();

            document.getElementById('settingOptSkipExisting').checked = settings.skip_existing || false;
            document.getElementById('settingOptDynamicPreset').checked = settings.dynamic_preset || false;

            document.getElementById('optimizationSettingsLoadError').style.display = 'none';

            // Add event listeners for timeout inputs
            document.getElementById('settingOptTimeoutHours').addEventListener('input', updateOptimizationTimeoutDisplay);
            document.getElementById('settingOptTimeoutMinutes').addEventListener('input', updateOptimizationTimeoutDisplay);
            document.getElementById('settingOptTimeoutSeconds').addEventListener('input', updateOptimizationTimeoutDisplay);
        } else {
            document.getElementById('optimizationSettingsLoadError').textContent = `Error loading settings: ${data.error}`;
            document.getElementById('optimizationSettingsLoadError').style.display = 'block';
        }
    } catch (e) {
        document.getElementById('optimizationSettingsLoadError').textContent = `Error: ${e.message}`;
        document.getElementById('optimizationSettingsLoadError').style.display = 'block';
    }
}

function closeOptimizationSettings() {
    const modal = document.getElementById('optimizationSettingsModal');
    modal.style.display = 'none';
    modal.classList.remove('show');
}

async function saveOptimizationSettings() {
    // Convert h/m/s to total seconds
    const hours = parseInt(document.getElementById('settingOptTimeoutHours').value) || 0;
    const minutes = parseInt(document.getElementById('settingOptTimeoutMinutes').value) || 0;
    const seconds = parseInt(document.getElementById('settingOptTimeoutSeconds').value) || 0;
    const totalTimeout = hmsToSeconds(hours, minutes, seconds);

    const settings = {
        preset: document.getElementById('settingOptPreset').value.trim() || null,
        concurrent: parseInt(document.getElementById('settingOptConcurrent').value) || 4,
        timeout: totalTimeout || 3600,
        skip_existing: document.getElementById('settingOptSkipExisting').checked,
        dynamic_preset: document.getElementById('settingOptDynamicPreset').checked
    };

    // Disable save button
    const saveBtn = document.getElementById('saveOptSettingsBtn');
    const originalText = saveBtn.textContent;
    saveBtn.disabled = true;
    saveBtn.textContent = '💾 Saving...';

    try {
        const response = await fetch(`${OPTIMIZE_API_BASE}/config/save-optimization`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ settings })
        });

        const data = await response.json();

        if (data.success) {
            saveBtn.textContent = '✓ Saved!';
            setTimeout(() => {
                closeOptimizationSettings();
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
// Preset Browsing
// ============================================================================

const PRESET_LAST_DIR_KEY = 'aif-optimize-last-preset-dir';

async function browseForPreset() {
    fileBrowserMode = 'preset';
    const lastPresetDir = localStorage.getItem(PRESET_LAST_DIR_KEY);
    if (lastPresetDir) {
        localStorage.setItem(OPTIMIZE_LAST_BROWSE_PATH_KEY, lastPresetDir);
    }
    await showFileBrowser('files');

    const header = window.fileBrowserModal?.querySelector('.modal-header h2');
    if (header) header.textContent = '📄 Select Scene Optimizer Preset (.json)';
}

// ============================================================================
// File/Folder Browsing
// ============================================================================

let fileBrowserMode = 'input'; // 'input' or 'output'
let currentBrowsePath = null;

function browseOptimizeInput() {
    fileBrowserMode = 'input';
    showFileBrowser('both'); // Allow both files and folders
}

function browseOptimizeOutput() {
    fileBrowserMode = 'output';
    showFileBrowser('folders');
}

async function showFileBrowser(mode = 'files') {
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
                <button class="btn-icon modal-close" onclick="closeFileBrowser()">✕</button>
            </div>
            <div class="modal-body">
                <div class="file-browser-path">
                    <label style="font-size: 0.875rem; color: var(--gray); margin-bottom: 0.5rem; display: block;">Current Location:</label>
                    <input type="text" id="fileBrowserPath" class="path-input" readonly>
                </div>
                ${mode !== 'files' ? `
                <div style="margin-top: 0.75rem; margin-bottom: 0.75rem;">
                    <button class="btn btn-secondary" onclick="createOptimizeBrowserFolder()">
                        📁 New Folder
                    </button>
                </div>
                ` : ''}
                <div class="file-browser-list" id="fileBrowserList">
                    <div class="loading">Loading...</div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeFileBrowser()">Cancel</button>
                <button class="btn btn-primary" id="fileBrowserSelect" onclick="selectFromFileBrowser()" ${mode !== 'files' ? '' : 'disabled'}>Select</button>
            </div>
        </div>
    `;

    document.body.appendChild(modal);
    window.fileBrowserModal = modal;
    window.fileBrowserMode = mode;
    window.fileBrowserDisplayMode = mode; // actual mode sent to server API (files/folders/both)

    // Load initial directory - use last browsed path if available
    const lastPath = localStorage.getItem(OPTIMIZE_LAST_BROWSE_PATH_KEY);
    await loadFileBrowser(lastPath || null);
}

async function loadFileBrowser(path) {
    const listDiv = document.getElementById('fileBrowserList');
    listDiv.innerHTML = '<div class="loading">Loading...</div>';

    try {
        const response = await fetch(`${OPTIMIZE_API_BASE}/files/browse`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                path: path,
                mode: window.fileBrowserDisplayMode || window.fileBrowserMode
            })
        });

        const data = await response.json();

        if (!data.success) {
            listDiv.innerHTML = `<div class="error">Error: ${data.error}</div>`;
            return;
        }

        currentBrowsePath = data.currentPath;
        document.getElementById('fileBrowserPath').value = data.currentPath;
        
        // Remember this location for next time
        localStorage.setItem(OPTIMIZE_LAST_BROWSE_PATH_KEY, data.currentPath);

        // In folder/both modes the current folder is always a valid selection
        const selectBtn = document.getElementById('fileBrowserSelect');
        if (selectBtn && window.fileBrowserMode === 'files') {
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
            const size = item.size ? ` (${formatFileSize(item.size)})` : '';

            itemDiv.innerHTML = `
                <span class="file-browser-icon">${icon}</span>
                <span class="file-browser-name">${item.name}${size}</span>
            `;

            itemDiv.onclick = (e) => selectFileBrowserItem(item, e);

            listDiv.appendChild(itemDiv);
        });

    } catch (e) {
        listDiv.innerHTML = `<div class="error">Error loading files: ${e.message}</div>`;
    }
}

function selectFileBrowserItem(item, event) {
    if (item.type === 'directory') {
        loadFileBrowser(item.path);
    } else if (item.type === 'file' && (window.fileBrowserMode === 'files' || window.fileBrowserMode === 'both' || window.fileBrowserMode === 'preset')) {
        currentBrowsePath = item.path;
        const selectBtn = document.getElementById('fileBrowserSelect');
        if (selectBtn) selectBtn.disabled = false;

        document.querySelectorAll('.file-browser-item').forEach(el => {
            el.classList.remove('selected');
        });
        if (event && event.currentTarget) {
            event.currentTarget.classList.add('selected');
        }
    }
}

async function createOptimizeBrowserFolder() {
    const pathInput = document.getElementById('fileBrowserPath');
    if (!pathInput || !pathInput.value) return;
    const parentPath = pathInput.value.trim();
    if (parentPath === 'drives') {
        alert('Navigate into a drive first, then create a folder.');
        return;
    }
    const name = prompt('New folder name:');
    if (!name || !name.trim()) return;
    try {
        const response = await fetch(`${OPTIMIZE_API_BASE}/files/mkdir`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: parentPath, name: name.trim() })
        });
        const data = await response.json();
        if (data.success) {
            await loadFileBrowser(data.path);
        } else {
            alert(data.error || 'Could not create folder');
        }
    } catch (e) {
        alert('Error: ' + (e.message || 'Could not create folder'));
    }
}

function selectFromFileBrowser() {
    if (!currentBrowsePath) {
        return;
    }

    // Set the path in the appropriate input
    if (fileBrowserMode === 'input') {
        document.getElementById('optimizeInputPath').value = currentBrowsePath;
    } else if (fileBrowserMode === 'preset') {
        document.getElementById('optimizePresetPath').value = currentBrowsePath;
        // Remember the parent directory so the next Browse opens here
        const parentDir = currentBrowsePath.replace(/\\/g, '/').replace(/\/[^/]+$/, '');
        localStorage.setItem(PRESET_LAST_DIR_KEY, parentDir);
    } else {
        document.getElementById('optimizeOutputPath').value = currentBrowsePath;
    }

    closeFileBrowser();

    // Evaluate state after path selection
    evaluateOptimizeState();
    
    // Save state after file selection
    saveOptimizeState();
}

function closeFileBrowser() {
    if (window.fileBrowserModal) {
        window.fileBrowserModal.remove();
        window.fileBrowserModal = null;
    }
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(1) + ' GB';
}

// ============================================================================
// Run Optimization
// ============================================================================

async function runOptimize() {
    const inputPath = document.getElementById('optimizeInputPath').value.trim();
    let outputPath = document.getElementById('optimizeOutputPath').value.trim();
    const presetPath = document.getElementById('optimizePresetPath').value.trim();
    const customFilenameCheckbox = document.getElementById('customFilenameCheckbox');
    const customFilenameInput = document.getElementById('customFilenameInput');

    // Validate inputs
    if (!inputPath) {
        alert('Please specify an input file or folder');
        return;
    }

    if (!outputPath) {
        alert('Please specify an output location');
        return;
    }

    if (!presetPath) {
        alert('Please select a preset');
        return;
    }

    // Handle custom filename for single file input
    if (isFilePath(inputPath) && customFilenameCheckbox.checked) {
        const customFilename = customFilenameInput.value.trim();
        if (!customFilename) {
            alert('Please specify a custom filename or uncheck the custom filename option');
            return;
        }

        // Validate filename has USD extension
        if (!isFilePath(customFilename)) {
            alert('Custom filename must have a USD extension (.usd, .usda, .usdc, or .usdz)');
            return;
        }

        // Combine output folder with custom filename
        outputPath = outputPath.replace(/[\/\\]{1,500}$/, '') + '/' + customFilename;
    }

    // Show progress section
    const progressSection = document.getElementById('optimizeProgressSection');
    const logDiv = document.getElementById('optimizeLog');
    progressSection.style.display = 'block';
    logDiv.innerHTML = '';

    // Hide previous report
    const reportSection = document.getElementById('optimizeReportSection');
    if (reportSection) {
        reportSection.style.display = 'none';
        const kitLogDiv = document.getElementById('optimizeKitLog');
        if (kitLogDiv) kitLogDiv.innerHTML = '';
    }

    // Disable run button
    const runBtn = document.getElementById('runOptimizeBtn');
    runBtn.disabled = true;
    runBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Running...';
    document.getElementById('cancelOptimizeBtn').style.display = '';

    try {
        // Call backend API to run optimize
        const response = await fetch(`${OPTIMIZE_API_BASE}/optimize/run`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                inputPath,
                outputPath,
                presetPath
            })
        });

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error);
        }

        addOptimizeLog('status', 'Optimization started...');

        // Connect to event stream for progress
        const eventSource = new EventSource(`${OPTIMIZE_API_BASE}/optimize/stream`);

        eventSource.onmessage = (event) => {
            const msg = JSON.parse(event.data);

            if (msg.type === 'status') {
                addOptimizeLog('status', msg.message);
            } else if (msg.type === 'progress') {
                updateOptimizeProgress(msg.message);
            } else if (msg.type === 'output') {
                addOptimizeLog('output', msg.message);
            } else if (msg.type === 'success') {
                addOptimizeLog('success', msg.message);
                eventSource.close();
                optimizeComplete(true);
                loadOptimizeReport(outputPath, inputPath);
            } else if (msg.type === 'cancelled') {
                addOptimizeLog('status', msg.message);
                eventSource.close();
                optimizeComplete('cancelled');
            } else if (msg.type === 'error') {
                addOptimizeLog('error', msg.message);
                eventSource.close();
                optimizeComplete(false);
                loadOptimizeReport(outputPath, inputPath);
            } else if (msg.type === 'done') {
                eventSource.close();
            }
        };

        eventSource.onerror = (error) => {
            addOptimizeLog('error', 'Connection lost');
            eventSource.close();
            optimizeComplete(false);
        };

    } catch (e) {
        addOptimizeLog('error', `Failed to start optimization: ${e.message}`);
        optimizeComplete(false);
    }
}

function addOptimizeLog(type, message) {
    const logDiv = document.getElementById('optimizeLog');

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

function updateOptimizeProgress(message) {
    const logDiv = document.getElementById('optimizeLog');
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

function optimizeComplete(status) {
    const runBtn = document.getElementById('runOptimizeBtn');
    runBtn.disabled = false;
    document.getElementById('cancelOptimizeBtn').style.display = 'none';

    if (status === true) {
        runBtn.textContent = '✓ Optimization Complete';
    } else if (status === 'cancelled') {
        runBtn.textContent = '⊘ Optimization Cancelled';
    } else {
        runBtn.textContent = '✗ Optimization Failed';
    }
    setTimeout(() => {
        runBtn.textContent = '🚀 Run Optimization';
    }, 3000);
}

async function cancelOptimize() {
    const cancelBtn = document.getElementById('cancelOptimizeBtn');
    cancelBtn.disabled = true;
    cancelBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Cancelling...';

    try {
        const resp = await fetch(`${OPTIMIZE_API_BASE}/optimize/cancel`, { method: 'POST' });
        const data = await resp.json();
        if (!data.success) {
            addOptimizeLog('error', data.error || 'Cancel failed');
        }
    } catch (e) {
        addOptimizeLog('error', `Cancel request failed: ${e.message}`);
    } finally {
        cancelBtn.disabled = false;
        cancelBtn.textContent = '✕ Cancel';
    }
}

async function loadOptimizeReport(outputPath, inputPath) {
    const reportSection = document.getElementById('optimizeReportSection');
    const kitLogDiv = document.getElementById('optimizeKitLog');
    if (!reportSection || !kitLogDiv) return;

    // Only attempt for single-file input
    if (!inputPath || !isFilePath(inputPath)) return;

    let kitLogContent = null;

    // Determine possible .kit.log paths
    // optimize.py names them <stem>.kit.log (e.g. model.usdc → model.kit.log)
    const candidates = [];

    if (isFilePath(outputPath)) {
        // outputPath is a specific file like /out/model.usdc
        // Try <stem>.kit.log first (optimize convention)
        const dir = outputPath.replace(/[\/\\][^\/\\]{1,500}$/, '');
        const filename = outputPath.split(/[\/\\]/).pop();
        const stem = filename.replace(/\.[^.]{1,500}$/, '');
        candidates.push(dir + '/' + stem + '.kit.log');
        // Also try <full>.kit.log as fallback
        candidates.push(outputPath + '.kit.log');
    } else {
        // Output is a folder – try to find .kit.log files inside it
        try {
            const browseResp = await fetch(`${OPTIMIZE_API_BASE}/files/browse`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ path: outputPath.replace(/[\/\\]{1,500}$/, ''), mode: 'files', extensions: '*' })
            });
            const browseData = await browseResp.json();
            if (browseData.success && browseData.items) {
                const kitLogs = browseData.items
                    .filter(item => item.type === 'file' && /\.kit\.log$/i.test(item.name))
                    .sort((a, b) => b.name.localeCompare(a.name));
                if (kitLogs.length > 0) {
                    candidates.push(kitLogs[0].path);
                }
            }
        } catch (_) { /* ignore */ }
    }

    for (const logPath of candidates) {
        try {
            const resp = await fetch(`${OPTIMIZE_API_BASE}/files/read`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ path: logPath })
            });
            const data = await resp.json();
            if (data.success && data.content && data.content.trim()) {
                kitLogContent = data.content;
                break;
            }
        } catch (_) { /* ignore */ }
    }

    if (kitLogContent) {
        reportSection.style.display = 'block';

        const lines = kitLogContent.split('\n');
        const maxLines = 500;
        let displayContent = kitLogContent;
        let truncatedNote = '';
        if (lines.length > maxLines) {
            displayContent = lines.slice(-maxLines).join('\n');
            truncatedNote = `<div class="kit-log-truncated">Showing last ${maxLines} of ${lines.length} lines</div>`;
        }

        const escaped = displayContent
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;');

        kitLogDiv.innerHTML = `${truncatedNote}${escaped}`;
    } else {
        reportSection.style.display = 'none';
        kitLogDiv.innerHTML = '';
    }
}

// Make functions global for onclick handlers
window.switchMode = switchMode;
window.browseOptimizeInput = browseOptimizeInput;
window.browseOptimizeOutput = browseOptimizeOutput;
window.browseForPreset = browseForPreset;
window.runOptimize = runOptimize;
window.cancelOptimize = cancelOptimize;
window.toggleCustomFilename = toggleCustomFilename;
window.evaluateOptimizeState = evaluateOptimizeState;
window.openOptimizationSettings = openOptimizationSettings;
window.closeOptimizationSettings = closeOptimizationSettings;
window.saveOptimizationSettings = saveOptimizationSettings;
window.closeFileBrowser = closeFileBrowser;
window.selectFromFileBrowser = selectFromFileBrowser;
window.selectCurrentFolder = selectCurrentFolder;
window.createOptimizeBrowserFolder = createOptimizeBrowserFolder;
