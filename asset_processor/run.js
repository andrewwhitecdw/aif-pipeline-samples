// SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: MIT
// ============================================================================
// Run Tab - AIF Asset Processor
// Handles end-to-end pipeline execution using aif-pipeline run command
// ============================================================================

const RUN_API_BASE = '/api';
const RUN_LAST_BROWSE_PATH_KEY = 'aif-run-last-browse-path';

// ============================================================================
// State Persistence
// ============================================================================

const RUN_STORAGE_KEY = 'aif-run-state';

function saveRunState() {
    const state = {
        inputPath: document.getElementById('runInputPath')?.value || '',
        outputPath: document.getElementById('runOutputPath')?.value || '',
        specPath: document.getElementById('runSpecPath')?.value || '',
        presetPath: document.getElementById('runPresetPath')?.value || '',
        stepConvert: document.getElementById('runStepConvert')?.checked ?? true,
        stepOptimize: document.getElementById('runStepOptimize')?.checked ?? true,
        stepValidate: document.getElementById('runStepValidate')?.checked ?? true,
        skipExisting: document.getElementById('runSkipExisting')?.checked ?? false
    };
    localStorage.setItem(RUN_STORAGE_KEY, JSON.stringify(state));
}

function loadRunState() {
    try {
        const stored = localStorage.getItem(RUN_STORAGE_KEY);
        if (stored) {
            const state = JSON.parse(stored);
            if (state.inputPath) document.getElementById('runInputPath').value = state.inputPath;
            if (state.outputPath) document.getElementById('runOutputPath').value = state.outputPath;
            if (state.specPath) document.getElementById('runSpecPath').value = state.specPath;
            if (state.presetPath) document.getElementById('runPresetPath').value = state.presetPath;
            if (state.stepConvert !== undefined) document.getElementById('runStepConvert').checked = state.stepConvert;
            if (state.stepOptimize !== undefined) document.getElementById('runStepOptimize').checked = state.stepOptimize;
            if (state.stepValidate !== undefined) document.getElementById('runStepValidate').checked = state.stepValidate;
            if (state.skipExisting !== undefined) document.getElementById('runSkipExisting').checked = state.skipExisting;
        }
    } catch (e) {
        console.warn('Could not load run state:', e);
    }
}

function setupRunStateListeners() {
    const textInputs = ['runInputPath', 'runOutputPath', 'runSpecPath', 'runPresetPath'];
    textInputs.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('input', saveRunState);
            el.addEventListener('change', saveRunState);
        }
    });

    const checkboxes = ['runStepConvert', 'runStepOptimize', 'runStepValidate', 'runSkipExisting'];
    checkboxes.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('change', saveRunState);
        }
    });
}

// Initialize state persistence when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    setupRunStateListeners();
    loadRunState();
});

// Load and display config defaults when run mode is activated
async function loadRunConfigDefaults() {
    try {
        const response = await fetch(`${RUN_API_BASE}/config/get-conversion`);
        const data = await response.json();
        if (data.success) {
            const specHint = document.getElementById('runSpecHint');
            if (specHint && data.settings.spec) {
                specHint.innerHTML = `💡 Leave empty to use config default: <strong>${data.settings.spec}</strong>`;
            }
        }
    } catch (_) { /* ignore */ }

    try {
        const response = await fetch(`${RUN_API_BASE}/config/get-optimization`);
        const data = await response.json();
        if (data.success) {
            const presetHint = document.getElementById('runPresetHint');
            if (presetHint && data.settings.preset) {
                presetHint.innerHTML = `💡 Leave empty to use config default: <strong>${data.settings.preset}</strong>`;
            }
        }
    } catch (_) { /* ignore */ }
}

// ============================================================================
// File/Folder Browsing
// ============================================================================

let runFileBrowserMode = 'input';
let runCurrentBrowsePath = null;
let runFileBrowserDisplayMode = 'folders'; // 'folders', 'files', 'both'

function browseRunInput() {
    runFileBrowserMode = 'input';
    showRunFileBrowser('folders');
}

function browseRunOutput() {
    runFileBrowserMode = 'output';
    showRunFileBrowser('folders');
}

function browseRunSpec() {
    runFileBrowserMode = 'spec';
    showRunFileBrowser('files');
}

function browseRunPreset() {
    runFileBrowserMode = 'preset';
    showRunFileBrowser('files');
}

async function showRunFileBrowser(mode = 'folders') {
    runFileBrowserDisplayMode = mode;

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
                <button class="btn-icon modal-close" onclick="closeRunFileBrowser()">✕</button>
            </div>
            <div class="modal-body">
                <div class="file-browser-path">
                    <label style="font-size: 0.875rem; color: var(--gray); margin-bottom: 0.5rem; display: block;">Current Location:</label>
                    <input type="text" id="runFileBrowserPath" class="path-input" readonly>
                </div>
                <div class="file-browser-list" id="runFileBrowserList">
                    <div class="loading">Loading...</div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeRunFileBrowser()">Cancel</button>
                <button class="btn btn-primary" id="runFileBrowserSelect" onclick="selectFromRunFileBrowser()" ${mode !== 'files' ? '' : 'disabled'}>Select</button>
            </div>
        </div>
    `;

    document.body.appendChild(modal);
    window.runFileBrowserModal = modal;

    const lastPath = localStorage.getItem(RUN_LAST_BROWSE_PATH_KEY);
    await loadRunFileBrowser(lastPath || null);
}

async function loadRunFileBrowser(path) {
    const listDiv = document.getElementById('runFileBrowserList');
    listDiv.innerHTML = '<div class="loading">Loading...</div>';

    try {
        const browseMode = runFileBrowserDisplayMode === 'files' ? 'both' : 'folders';

        const response = await fetch(`${RUN_API_BASE}/files/browse`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: path, mode: browseMode })
        });

        const data = await response.json();

        if (!data.success) {
            listDiv.innerHTML = `<div class="error">Error: ${data.error}</div>`;
            return;
        }

        runCurrentBrowsePath = data.currentPath;
        document.getElementById('runFileBrowserPath').value = data.currentPath;
        localStorage.setItem(RUN_LAST_BROWSE_PATH_KEY, data.currentPath);

        // In folder modes the current folder is always a valid selection
        const selectBtn = document.getElementById('runFileBrowserSelect');
        if (selectBtn && runFileBrowserDisplayMode === 'files') {
            selectBtn.disabled = true;
        }

        listDiv.innerHTML = '';

        if (data.items.length === 0) {
            listDiv.innerHTML = '<div class="empty-state"><p>Empty directory</p></div>';
            return;
        }

        data.items.forEach(item => {
            // When browsing for files (spec/preset), filter to .json only for non-directories
            if (runFileBrowserDisplayMode === 'files' && item.type === 'file') {
                if (!item.name.toLowerCase().endsWith('.json')) return;
            }

            const itemDiv = document.createElement('div');
            itemDiv.className = 'file-browser-item';
            itemDiv.dataset.path = item.path;
            itemDiv.dataset.type = item.type;

            const icon = item.isParent ? '⬆️' : (item.type === 'directory' ? '📁' : '📄');
            const size = item.size ? ` (${formatRunFileSize(item.size)})` : '';

            itemDiv.innerHTML = `
                <span class="file-browser-icon">${icon}</span>
                <span class="file-browser-name">${item.name}${size}</span>
            `;

            itemDiv.onclick = (e) => selectRunFileBrowserItem(item, e);
            listDiv.appendChild(itemDiv);
        });

    } catch (e) {
        listDiv.innerHTML = `<div class="error">Error loading files: ${e.message}</div>`;
    }
}

function selectRunFileBrowserItem(item, event) {
    if (item.type === 'directory') {
        loadRunFileBrowser(item.path);
    } else if (item.type === 'file' && runFileBrowserDisplayMode === 'files') {
        runCurrentBrowsePath = item.path;
        const selectBtn = document.getElementById('runFileBrowserSelect');
        if (selectBtn) selectBtn.disabled = false;

        document.querySelectorAll('#runFileBrowserList .file-browser-item').forEach(el => {
            el.classList.remove('selected');
        });
        if (event && event.currentTarget) {
            event.currentTarget.classList.add('selected');
        }
    }
}

function selectFromRunFileBrowser() {
    if (!runCurrentBrowsePath) return;

    if (runFileBrowserMode === 'input') {
        document.getElementById('runInputPath').value = runCurrentBrowsePath;
    } else if (runFileBrowserMode === 'output') {
        document.getElementById('runOutputPath').value = runCurrentBrowsePath;
    } else if (runFileBrowserMode === 'spec') {
        document.getElementById('runSpecPath').value = runCurrentBrowsePath;
    } else if (runFileBrowserMode === 'preset') {
        document.getElementById('runPresetPath').value = runCurrentBrowsePath;
    }

    saveRunState();
    closeRunFileBrowser();
}

function closeRunFileBrowser() {
    if (window.runFileBrowserModal) {
        window.runFileBrowserModal.remove();
        window.runFileBrowserModal = null;
    }
}

function formatRunFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(1) + ' GB';
}

// ============================================================================
// Run Pipeline
// ============================================================================

async function runPipeline() {
    const inputPath = document.getElementById('runInputPath').value.trim();
    const outputPath = document.getElementById('runOutputPath').value.trim();
    const specPath = document.getElementById('runSpecPath').value.trim();
    const presetPath = document.getElementById('runPresetPath').value.trim();

    const stepConvert = document.getElementById('runStepConvert').checked;
    const stepOptimize = document.getElementById('runStepOptimize').checked;
    const stepValidate = document.getElementById('runStepValidate').checked;
    const skipExisting = document.getElementById('runSkipExisting').checked;

    // Validate inputs
    if (!inputPath) {
        alert('Please specify an input directory containing CAD source files');
        return;
    }
    if (!outputPath) {
        alert('Please specify an output directory');
        return;
    }

    // Build steps list
    const steps = [];
    if (stepConvert) steps.push('convert');
    if (stepOptimize) steps.push('optimize');
    if (stepValidate) steps.push('validate');

    if (steps.length === 0) {
        alert('Please select at least one step to run');
        return;
    }

    // Show progress section
    const progressSection = document.getElementById('runProgressSection');
    const logDiv = document.getElementById('runLog');
    progressSection.style.display = 'block';
    logDiv.innerHTML = '';

    // Disable run button, show cancel
    const runBtn = document.getElementById('runPipelineBtn');
    runBtn.disabled = true;
    runBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Running Pipeline...';
    document.getElementById('cancelRunBtn').style.display = '';

    try {
        const response = await fetch(`${RUN_API_BASE}/run/start`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                inputPath,
                outputPath,
                specPath: specPath || null,
                presetPath: presetPath || null,
                steps,
                skipExisting
            })
        });

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error);
        }

        addRunLog('status', 'Pipeline started...');

        // Connect to event stream
        const eventSource = new EventSource(`${RUN_API_BASE}/run/stream`);

        eventSource.onmessage = (event) => {
            const msg = JSON.parse(event.data);

            if (msg.type === 'status') {
                addRunLog('status', msg.message);
            } else if (msg.type === 'step') {
                addRunLog('step', msg.message);
            } else if (msg.type === 'progress') {
                updateRunProgress(msg.message);
            } else if (msg.type === 'output') {
                addRunLog('output', msg.message);
            } else if (msg.type === 'success') {
                addRunLog('success', msg.message);
                runComplete(true);
            } else if (msg.type === 'cancelled') {
                addRunLog('status', msg.message);
                runComplete('cancelled');
            } else if (msg.type === 'error') {
                addRunLog('error', msg.message);
                runComplete(false);
            } else if (msg.type === 'done') {
                eventSource.close();
            }
        };

        eventSource.onerror = () => {
            addRunLog('error', 'Connection lost');
            eventSource.close();
            runComplete(false);
        };

    } catch (e) {
        addRunLog('error', `Failed to start pipeline: ${e.message}`);
        runComplete(false);
    }
}

function addRunLog(type, message) {
    const logDiv = document.getElementById('runLog');

    // Freeze any active progress line
    const active = logDiv.querySelector('.log-progress');
    if (active) {
        active.classList.remove('log-progress');
        active.classList.add('log-output');
    }

    const line = document.createElement('div');
    line.className = type === 'step' ? 'log-step' : `log-${type}`;

    const time = new Date().toLocaleTimeString();
    line.textContent = `[${time}] ${message}`;

    logDiv.appendChild(line);
    logDiv.parentElement.scrollTop = logDiv.parentElement.scrollHeight;
}

function cleanRunProgressText(text) {
    return text.replace(/\|[#\d\s.]{1,500}\|\s{0,100}/, '| ');
}

function updateRunProgress(message) {
    const logDiv = document.getElementById('runLog');
    const time = new Date().toLocaleTimeString();

    let progressLine = logDiv.querySelector('.log-progress');
    if (!progressLine) {
        progressLine = document.createElement('div');
        progressLine.className = 'log-progress';
        logDiv.appendChild(progressLine);
    }
    progressLine.textContent = `[${time}] ${cleanRunProgressText(message)}`;
    logDiv.parentElement.scrollTop = logDiv.parentElement.scrollHeight;
}

function runComplete(status) {
    const runBtn = document.getElementById('runPipelineBtn');
    runBtn.disabled = false;
    document.getElementById('cancelRunBtn').style.display = 'none';

    if (status === true) {
        runBtn.textContent = '✓ Pipeline Complete';
    } else if (status === 'cancelled') {
        runBtn.textContent = '⊘ Pipeline Cancelled';
    } else {
        runBtn.textContent = '✗ Pipeline Failed';
    }
    setTimeout(() => {
        runBtn.textContent = '🚀 Run Pipeline';
    }, 3000);
}

async function cancelRun() {
    const cancelBtn = document.getElementById('cancelRunBtn');
    cancelBtn.disabled = true;
    cancelBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Cancelling...';

    try {
        const resp = await fetch(`${RUN_API_BASE}/run/cancel`, { method: 'POST' });
        const data = await resp.json();
        if (!data.success) {
            addRunLog('error', data.error || 'Cancel failed');
        }
    } catch (e) {
        addRunLog('error', `Cancel request failed: ${e.message}`);
    } finally {
        cancelBtn.disabled = false;
        cancelBtn.textContent = '✕ Cancel';
    }
}

// ============================================================================
// Global Exports
// ============================================================================

window.browseRunInput = browseRunInput;
window.browseRunOutput = browseRunOutput;
window.browseRunSpec = browseRunSpec;
window.browseRunPreset = browseRunPreset;
window.runPipeline = runPipeline;
window.cancelRun = cancelRun;
window.loadRunConfigDefaults = loadRunConfigDefaults;
window.closeRunFileBrowser = closeRunFileBrowser;
window.selectFromRunFileBrowser = selectFromRunFileBrowser;
window.selectRunCurrentFolder = selectRunCurrentFolder;
