// SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: MIT
// ============================================================================
// Validate Tab - AIF Asset Processor
// Handles validation workflow using aif-pipeline validate command
// ============================================================================

const VALIDATE_API_BASE = '/api';

// Global queue reference for streaming
let validateQueue = null;

// ============================================================================
// State Persistence
// ============================================================================

const VALIDATE_STORAGE_KEY = 'aif-validate-state';
const VALIDATE_LAST_BROWSE_PATH_KEY = 'aif-validate-last-browse-path';

function saveValidateState() {
    const state = {
        // Kit validation
        inputPath: document.getElementById('validateInputPath')?.value || '',
        outputPath: document.getElementById('validateOutputPath')?.value || '',
        fixOutputPath: document.getElementById('validateFixOutputPath')?.value || '',
        fix: document.getElementById('validateFix')?.checked || false,
        skipExisting: document.getElementById('validateSkipExisting')?.checked || false,
        // OAV validation
        oavInputPath: document.getElementById('oavInputPath')?.value || '',
        oavCategory: document.getElementById('oavCategory')?.value || '',
        oavRule: document.getElementById('oavRule')?.value || ''
    };
    localStorage.setItem(VALIDATE_STORAGE_KEY, JSON.stringify(state));
}

function loadValidateState() {
    try {
        const stored = localStorage.getItem(VALIDATE_STORAGE_KEY);
        if (stored) {
            const state = JSON.parse(stored);
            // Kit validation
            if (state.inputPath) document.getElementById('validateInputPath').value = state.inputPath;
            if (state.outputPath) document.getElementById('validateOutputPath').value = state.outputPath;
            if (state.fixOutputPath) document.getElementById('validateFixOutputPath').value = state.fixOutputPath;
            if (state.fix !== undefined) {
                document.getElementById('validateFix').checked = state.fix;
                toggleFixOutputSection(); // Show/hide fix output section based on saved state
            }
            if (state.skipExisting !== undefined) document.getElementById('validateSkipExisting').checked = state.skipExisting;
            // OAV validation
            if (state.oavInputPath) document.getElementById('oavInputPath').value = state.oavInputPath;
            if (state.oavCategory) document.getElementById('oavCategory').value = state.oavCategory;
            if (state.oavRule) document.getElementById('oavRule').value = state.oavRule;
        }
    } catch (e) {
        console.warn('Could not load validate state:', e);
    }
}

function setupValidateStateListeners() {
    // Kit validation inputs
    const kitInputs = ['validateInputPath', 'validateOutputPath', 'validateFixOutputPath'];
    kitInputs.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('input', saveValidateState);
            el.addEventListener('change', saveValidateState);
        }
    });
    
    const checkboxes = ['validateFix', 'validateSkipExisting'];
    checkboxes.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('change', saveValidateState);
        }
    });

    // OAV validation inputs
    const oavInputs = ['oavInputPath'];
    oavInputs.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('input', saveValidateState);
            el.addEventListener('change', saveValidateState);
        }
    });

    const oavSelects = ['oavCategory', 'oavRule'];
    oavSelects.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('change', saveValidateState);
        }
    });
}

// ============================================================================
// UI Toggle Functions
// ============================================================================

function toggleFixOutputSection() {
    const fixCheckbox = document.getElementById('validateFix');
    const fixOutputSection = document.getElementById('validateFixOutputSection');
    if (fixCheckbox && fixOutputSection) {
        fixOutputSection.style.display = fixCheckbox.checked ? 'block' : 'none';
    }
}

function toggleFeatureSettings() {
    const modeSelect = document.getElementById('settingValMode');
    const featureSettings = document.getElementById('featureSettings');
    if (modeSelect && featureSettings) {
        featureSettings.style.display = modeSelect.value === 'feature' ? 'block' : 'none';
    }
}

function toggleFineGrainedTimeout() {
    const fineGrainedCheckbox = document.getElementById('settingValFineGrained');
    const timeoutSection = document.getElementById('fineGrainedTimeoutSection');
    if (fineGrainedCheckbox && timeoutSection) {
        timeoutSection.style.display = fineGrainedCheckbox.checked ? 'block' : 'none';
    }
}

// Initialize state persistence when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    setupValidateStateListeners();
    loadValidateState();
    loadValidationConfigDefaults();
});

// Load validation defaults from config (for fix setting)
async function loadValidationConfigDefaults() {
    try {
        const response = await fetch(`${VALIDATE_API_BASE}/config/get-validation`);
        const data = await response.json();
        
        if (data.success && data.settings) {
            const globalFix = data.settings.fix || false;
            const globalSkipExisting = data.settings.skip_existing || false;
            
            // Apply global fix setting to main UI if not overridden by saved state
            const fixCheckbox = document.getElementById('validateFix');
            const fixNotice = document.getElementById('validateFixGlobalNotice');
            const skipCheckbox = document.getElementById('validateSkipExisting');
            
            // Check if there's saved state that should override
            const stored = localStorage.getItem(VALIDATE_STORAGE_KEY);
            const savedState = stored ? JSON.parse(stored) : null;
            
            // If no saved state or fix wasn't explicitly set, use config default
            if (!savedState || savedState.fix === undefined) {
                if (fixCheckbox) {
                    fixCheckbox.checked = globalFix;
                    toggleFixOutputSection();
                }
            }
            
            // Show notice if global fix is enabled
            if (fixNotice) {
                fixNotice.style.display = globalFix ? 'inline' : 'none';
            }
            
            // Apply skip_existing from config if not in saved state
            if (!savedState || savedState.skipExisting === undefined) {
                if (skipCheckbox) {
                    skipCheckbox.checked = globalSkipExisting;
                }
            }
        }
    } catch (e) {
        console.warn('Could not load validation config defaults:', e);
    }
}

// ============================================================================
// File/Folder Browsing
// ============================================================================

let validateFileBrowserMode = 'input';
let validateCurrentBrowsePath = null;

function browseValidateInput() {
    validateFileBrowserMode = 'input';
    showValidateFileBrowser('both'); // Allow both files and folders
}

function browseValidateOutput() {
    validateFileBrowserMode = 'output';
    showValidateFileBrowser('folders');
}

function browseValidateFixOutput() {
    validateFileBrowserMode = 'fix-output';
    showValidateFileBrowser('folders');
}

async function showValidateFileBrowser(mode = 'files') {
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
                <button class="btn-icon modal-close" onclick="closeValidateFileBrowser()">✕</button>
            </div>
            <div class="modal-body">
                <div class="file-browser-path">
                    <label style="font-size: 0.875rem; color: var(--gray); margin-bottom: 0.5rem; display: block;">Current Location:</label>
                    <input type="text" id="validateFileBrowserPath" class="path-input" readonly>
                </div>
                ${mode !== 'files' ? `
                <div style="margin-top: 0.75rem; margin-bottom: 0.75rem;">
                    <button class="btn btn-secondary" onclick="createValidateBrowserFolder()" id="validateBrowserNewFolderBtn">📁 New Folder</button>
                </div>
                ` : ''}
                <div class="file-browser-list" id="validateFileBrowserList">
                    <div class="loading">Loading...</div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeValidateFileBrowser()">Cancel</button>
                <button class="btn btn-primary" id="validateFileBrowserSelect" onclick="selectFromValidateFileBrowser()" ${mode !== 'files' ? '' : 'disabled'}>Select</button>
            </div>
        </div>
    `;

    document.body.appendChild(modal);
    window.validateFileBrowserModal = modal;
    window.validateFileBrowserModeType = mode;

    // Load initial directory - use last browsed path if available
    const lastPath = localStorage.getItem(VALIDATE_LAST_BROWSE_PATH_KEY);
    await loadValidateFileBrowser(lastPath || null);
}

async function loadValidateFileBrowser(path) {
    const listDiv = document.getElementById('validateFileBrowserList');
    listDiv.innerHTML = '<div class="loading">Loading...</div>';

    try {
        const response = await fetch(`${VALIDATE_API_BASE}/files/browse`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                path: path,
                mode: window.validateFileBrowserModeType === 'folders' ? 'folders' :
                      window.validateFileBrowserModeType === 'files' ? 'files' : 'both'
            })
        });

        const data = await response.json();

        if (!data.success) {
            listDiv.innerHTML = `<div class="error">Error: ${data.error}</div>`;
            return;
        }

        validateCurrentBrowsePath = data.currentPath;
        document.getElementById('validateFileBrowserPath').value = data.currentPath;
        
        // Remember this location for next time
        localStorage.setItem(VALIDATE_LAST_BROWSE_PATH_KEY, data.currentPath);

        // In folder/both modes the current folder is always a valid selection
        const selectBtn = document.getElementById('validateFileBrowserSelect');
        if (selectBtn && window.validateFileBrowserModeType === 'files') {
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
            const size = item.size ? ` (${formatValidateFileSize(item.size)})` : '';

            itemDiv.innerHTML = `
                <span class="file-browser-icon">${icon}</span>
                <span class="file-browser-name">${item.name}${size}</span>
            `;

            itemDiv.onclick = (e) => selectValidateFileBrowserItem(item, e);

            listDiv.appendChild(itemDiv);
        });

    } catch (e) {
        listDiv.innerHTML = `<div class="error">Error loading files: ${e.message}</div>`;
    }
}

function selectValidateFileBrowserItem(item, event) {
    if (item.type === 'directory') {
        loadValidateFileBrowser(item.path);
    } else if (item.type === 'file' && (window.validateFileBrowserModeType === 'files' || window.validateFileBrowserModeType === 'both')) {
        validateCurrentBrowsePath = item.path;
        const selectBtn = document.getElementById('validateFileBrowserSelect');
        if (selectBtn) selectBtn.disabled = false;

        document.querySelectorAll('.file-browser-item').forEach(el => {
            el.classList.remove('selected');
        });
        if (event && event.currentTarget) {
            event.currentTarget.classList.add('selected');
        }
    }
}

async function createValidateBrowserFolder() {
    const pathInput = document.getElementById('validateFileBrowserPath');
    if (!pathInput || !pathInput.value) return;
    const parentPath = pathInput.value.trim();
    if (parentPath === 'drives') {
        alert('Navigate into a drive first, then create a folder.');
        return;
    }
    const name = prompt('New folder name:');
    if (!name || !name.trim()) return;
    const trimmedName = name.trim();
    try {
        const response = await fetch(`${VALIDATE_API_BASE}/files/mkdir`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: parentPath, name: trimmedName })
        });
        const data = await response.json();
        if (data.success) {
            await loadValidateFileBrowser(data.path);
        } else {
            alert(data.error || 'Could not create folder');
        }
    } catch (e) {
        alert('Error: ' + (e.message || 'Could not create folder'));
    }
}

function selectFromValidateFileBrowser() {
    if (!validateCurrentBrowsePath) {
        return;
    }

    // Set the path in the appropriate input
    if (validateFileBrowserMode === 'input') {
        document.getElementById('validateInputPath').value = validateCurrentBrowsePath;
    } else if (validateFileBrowserMode === 'output') {
        document.getElementById('validateOutputPath').value = validateCurrentBrowsePath;
    } else if (validateFileBrowserMode === 'fix-output') {
        document.getElementById('validateFixOutputPath').value = validateCurrentBrowsePath;
    } else if (validateFileBrowserMode === 'oav-input') {
        document.getElementById('oavInputPath').value = validateCurrentBrowsePath;
    }

    // Save state after file selection
    saveValidateState();
    
    closeValidateFileBrowser();
}

function closeValidateFileBrowser() {
    if (window.validateFileBrowserModal) {
        window.validateFileBrowserModal.remove();
        window.validateFileBrowserModal = null;
    }
}

function formatValidateFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(1) + ' GB';
}

// ============================================================================
// Validation Settings
// ============================================================================

function secondsToHMSValidate(totalSeconds) {
    const hours = Math.floor(totalSeconds / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const seconds = totalSeconds % 60;
    return { hours, minutes, seconds };
}

function hmsToSecondsValidate(hours, minutes, seconds) {
    return (hours * 3600) + (minutes * 60) + seconds;
}

function updateValidationTimeoutDisplay() {
    const hours = parseInt(document.getElementById('settingValTimeoutHours').value) || 0;
    const minutes = parseInt(document.getElementById('settingValTimeoutMinutes').value) || 0;
    const seconds = parseInt(document.getElementById('settingValTimeoutSeconds').value) || 0;
    const total = hmsToSecondsValidate(hours, minutes, seconds);
    document.getElementById('settingValTimeoutTotal').textContent = `${total} seconds`;
}

// Mapping of config keys to element IDs for tooltips
const VALIDATION_TOOLTIP_MAP = {
    'validation.mode': 'settingValMode',
    'validation.concurrent': 'settingValConcurrent',
    'validation.timeout': 'settingValTimeoutHours',
    'validation.skip_existing': 'settingValSkipExisting',
    'validation.fix': 'settingValFix',
    'validation.csv_output': 'settingValCsvOutput',
    'validation.fine_grained': 'settingValFineGrained',
    'validation.timeout_per_rule': 'settingValTimeoutPerRule',
    'validation.native_geometry_filter': 'settingValNativeGeomFilter',
    'validation.validator_version': 'settingValValidatorVersion',
    'validation.so_validator_version': 'settingValSoValidatorVersion',
    'validation.feature.name': 'settingValFeatureName',
    'validation.feature.version': 'settingValFeatureVersion',
    'validation.feature.predicate': 'settingValPredicate'
};

function isReasonableValidationTooltip(text) {
    /**
     * Config comment extraction can attach block comments (e.g. Feature Validation Mode
     * section) to the wrong key. Only use tooltips that look like a single-line hint.
     */
    if (!text || typeof text !== 'string') return false;
    const t = text.trim();
    if (t.length > 200) return false;
    if (t.includes('=====') || t.includes('Feature Validation') || t.includes('To enable feature') || t.includes('# feature:')) return false;
    return true;
}

function applyValidationTooltips(tooltips) {
    /**
     * Apply tooltips from config comments to the validation settings modal.
     * Tooltips are applied to the field-hint element associated with each input.
     * Skips tooltips that look like block comments (e.g. Feature section) so
     * the HTML default hint is kept (e.g. for Native Geometry Filter).
     */
    for (const [configKey, tooltip] of Object.entries(tooltips)) {
        const elementId = VALIDATION_TOOLTIP_MAP[configKey];
        if (!elementId) continue;
        if (!isReasonableValidationTooltip(tooltip)) continue;

        const element = document.getElementById(elementId);
        if (!element) continue;

        const settingField = element.closest('.setting-field');
        if (settingField) {
            const hint = settingField.querySelector('.field-hint');
            if (hint) {
                hint.textContent = tooltip;
                hint.title = tooltip;
            }
        }
    }
}

async function openValidationSettings() {
    const modal = document.getElementById('validationSettingsModal');
    modal.style.display = 'block';
    modal.classList.add('show');

    // Reset checkboxes to unchecked before loading (prevents browser state persistence)
    document.getElementById('settingValSkipExisting').checked = false;
    document.getElementById('settingValFix').checked = false;
    document.getElementById('settingValCsvOutput').checked = false;
    document.getElementById('settingValNativeGeomFilter').checked = false;
    document.getElementById('settingValFineGrained').checked = false;

    // Load current settings
    try {
        const response = await fetch(`${VALIDATE_API_BASE}/config/get-validation`);
        const data = await response.json();
        console.log('Validation settings loaded:', data.settings); // Debug log

        if (data.success) {
            const settings = data.settings;

            // Mode settings
            const mode = settings.mode || 'standard';
            document.getElementById('settingValMode').value = mode;
            toggleFeatureSettings();

            // Feature settings (if mode is 'feature')
            if (settings.feature) {
                document.getElementById('settingValFeatureName').value = settings.feature.name || '';
                document.getElementById('settingValFeatureVersion').value = settings.feature.version || '';
                document.getElementById('settingValPredicate').value = settings.feature.predicate || 'Any';
            } else {
                document.getElementById('settingValFeatureName').value = '';
                document.getElementById('settingValFeatureVersion').value = '';
                document.getElementById('settingValPredicate').value = 'Any';
            }

            // Performance settings
            document.getElementById('settingValConcurrent').value = settings.concurrent || 10;

            // Convert timeout seconds to h/m/s
            const timeout = settings.timeout || 7200;
            const { hours, minutes, seconds } = secondsToHMSValidate(timeout);
            document.getElementById('settingValTimeoutHours').value = hours;
            document.getElementById('settingValTimeoutMinutes').value = minutes;
            document.getElementById('settingValTimeoutSeconds').value = seconds;
            updateValidationTimeoutDisplay();

            // Fine-grained settings
            document.getElementById('settingValFineGrained').checked = !!settings.fine_grained;
            document.getElementById('settingValTimeoutPerRule').value = settings.timeout_per_rule || 600;
            toggleFineGrainedTimeout();

            // Options - use explicit boolean checks (!! converts to boolean, handles undefined/null)
            document.getElementById('settingValSkipExisting').checked = !!settings.skip_existing;
            document.getElementById('settingValFix').checked = !!settings.fix;
            document.getElementById('settingValCsvOutput').checked = settings.csv_output !== false; // Default true
            document.getElementById('settingValNativeGeomFilter').checked = !!settings.native_geometry_filter;
            
            console.log('Fix setting from config:', settings.fix, '-> checkbox:', !!settings.fix); // Debug

            // Versions
            document.getElementById('settingValValidatorVersion').value = settings.validator_version || '';
            document.getElementById('settingValSoValidatorVersion').value = settings.so_validator_version || '';

            // Apply tooltips from config comments
            if (data.tooltips) {
                applyValidationTooltips(data.tooltips);
            }

            document.getElementById('validationSettingsLoadError').style.display = 'none';

            // Add event listeners for timeout inputs
            document.getElementById('settingValTimeoutHours').addEventListener('input', updateValidationTimeoutDisplay);
            document.getElementById('settingValTimeoutMinutes').addEventListener('input', updateValidationTimeoutDisplay);
            document.getElementById('settingValTimeoutSeconds').addEventListener('input', updateValidationTimeoutDisplay);
        } else {
            document.getElementById('validationSettingsLoadError').textContent = `Error loading settings: ${data.error}`;
            document.getElementById('validationSettingsLoadError').style.display = 'block';
        }
    } catch (e) {
        document.getElementById('validationSettingsLoadError').textContent = `Error: ${e.message}`;
        document.getElementById('validationSettingsLoadError').style.display = 'block';
    }
}

function closeValidationSettings() {
    const modal = document.getElementById('validationSettingsModal');
    modal.style.display = 'none';
    modal.classList.remove('show');
}

async function saveValidationSettings() {
    // Convert h/m/s to total seconds
    const hours = parseInt(document.getElementById('settingValTimeoutHours').value) || 0;
    const minutes = parseInt(document.getElementById('settingValTimeoutMinutes').value) || 0;
    const seconds = parseInt(document.getElementById('settingValTimeoutSeconds').value) || 0;
    const totalTimeout = hmsToSecondsValidate(hours, minutes, seconds);

    const mode = document.getElementById('settingValMode').value;

    const settings = {
        mode: mode,
        concurrent: parseInt(document.getElementById('settingValConcurrent').value) || 10,
        timeout: totalTimeout || 7200,
        skip_existing: document.getElementById('settingValSkipExisting').checked,
        fix: document.getElementById('settingValFix').checked,
        csv_output: document.getElementById('settingValCsvOutput').checked,
        fine_grained: document.getElementById('settingValFineGrained').checked,
        timeout_per_rule: parseInt(document.getElementById('settingValTimeoutPerRule').value) || 600,
        native_geometry_filter: document.getElementById('settingValNativeGeomFilter').checked
    };

    // Add feature settings if in feature mode
    if (mode === 'feature') {
        const featureName = document.getElementById('settingValFeatureName').value.trim();
        const featureVersion = document.getElementById('settingValFeatureVersion').value.trim();
        const predicate = document.getElementById('settingValPredicate').value;
        
        if (featureName) {
            settings.feature = {
                name: featureName,
                version: featureVersion || '1.0.0',
                predicate: predicate
            };
        }
    }

    // Versions are read-only (set by config add --from); do not send them on save

    // Disable save button
    const saveBtn = document.getElementById('saveValSettingsBtn');
    const originalText = saveBtn.textContent;
    saveBtn.disabled = true;
    saveBtn.textContent = '💾 Saving...';

    try {
        const response = await fetch(`${VALIDATE_API_BASE}/config/save-validation`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ settings })
        });

        const data = await response.json();

        if (data.success) {
            saveBtn.textContent = '✓ Saved!';
            
            // Update main UI to reflect new global fix setting
            const globalFix = settings.fix;
            const fixCheckbox = document.getElementById('validateFix');
            const fixNotice = document.getElementById('validateFixGlobalNotice');
            
            if (fixCheckbox) {
                fixCheckbox.checked = globalFix;
                toggleFixOutputSection();
            }
            if (fixNotice) {
                fixNotice.style.display = globalFix ? 'inline' : 'none';
            }
            
            setTimeout(() => {
                closeValidationSettings();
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
// Run Validation
// ============================================================================

async function runValidate() {
    const inputPath = document.getElementById('validateInputPath').value.trim();
    const outputPath = document.getElementById('validateOutputPath').value.trim();
    const applyFix = document.getElementById('validateFix').checked;
    const skipExisting = document.getElementById('validateSkipExisting').checked;
    const fixOutputPath = document.getElementById('validateFixOutputPath')?.value.trim() || '';

    // Validate inputs
    if (!inputPath) {
        alert('Please specify an input USD file or folder');
        return;
    }

    if (!outputPath) {
        alert('Please specify an output folder for validation results');
        return;
    }

    // Note: fixOutputPath is optional - if empty, files are modified in-place

    // Show progress section and clear previous report
    const progressSection = document.getElementById('validateProgressSection');
    const logDiv = document.getElementById('validateLog');
    const reportSection = document.getElementById('validateReportSection');
    const reportDiv = document.getElementById('validateReport');
    progressSection.style.display = 'block';
    logDiv.innerHTML = '';
    if (reportSection) reportSection.style.display = 'none';
    if (reportDiv) reportDiv.textContent = '';

    // Disable run button
    const runBtn = document.getElementById('runValidateBtn');
    runBtn.disabled = true;
    runBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Validating...';
    document.getElementById('cancelValidateBtn').style.display = '';

    try {
        // Call backend API to run validation
        const response = await fetch(`${VALIDATE_API_BASE}/validate/run`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                inputPath,
                outputPath,
                fix: applyFix,
                fixOutputPath: applyFix ? fixOutputPath : null,
                skipExisting
            })
        });

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error);
        }

        addValidateLog('status', 'Validation started...');

        // Connect to event stream for progress
        const eventSource = new EventSource(`${VALIDATE_API_BASE}/validate/stream`);
        let validationFinished = false;

        eventSource.onmessage = (event) => {
            const msg = JSON.parse(event.data);

            if (msg.type === 'status') {
                addValidateLog('status', msg.message);
            } else if (msg.type === 'progress') {
                updateValidateProgress(msg.message);
            } else if (msg.type === 'output') {
                addValidateLog('output', msg.message);
            } else if (msg.type === 'success') {
                addValidateLog('success', msg.message);
                if (!validationFinished) {
                    validationFinished = true;
                    validateComplete(true);
                }
            } else if (msg.type === 'cancelled') {
                addValidateLog('status', msg.message);
                if (!validationFinished) {
                    validationFinished = true;
                    validateComplete('cancelled');
                }
            } else if (msg.type === 'error') {
                addValidateLog('error', msg.message);
                if (!validationFinished) {
                    validationFinished = true;
                    validateComplete(false);
                }
            } else if (msg.type === 'done') {
                eventSource.close();
                if (!validationFinished) {
                    validationFinished = true;
                    validateComplete(false);
                }
                loadValidationReport(outputPath);
            }
        };

        eventSource.onerror = (error) => {
            addValidateLog('error', 'Connection lost');
            eventSource.close();
            if (!validationFinished) {
                validationFinished = true;
                validateComplete(false);
            }
            loadValidationReport(outputPath);
        };

    } catch (e) {
        addValidateLog('error', `Failed to start validation: ${e.message}`);
        validateComplete(false);
    }
}

function addValidateLog(type, message) {
    const logDiv = document.getElementById('validateLog');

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

function updateValidateProgress(message) {
    const logDiv = document.getElementById('validateLog');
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

function validateComplete(status) {
    const runBtn = document.getElementById('runValidateBtn');
    runBtn.disabled = false;
    document.getElementById('cancelValidateBtn').style.display = 'none';

    if (status === true) {
        runBtn.textContent = '✓ Validation Complete';
    } else if (status === 'cancelled') {
        runBtn.textContent = '⊘ Validation Cancelled';
    } else {
        runBtn.textContent = '✗ Validation Failed';
    }
    setTimeout(() => {
        runBtn.textContent = '✅ Run Kit Validation';
    }, 3000);
}

async function cancelValidate() {
    const cancelBtn = document.getElementById('cancelValidateBtn');
    cancelBtn.disabled = true;
    cancelBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Cancelling...';

    try {
        const resp = await fetch(`${VALIDATE_API_BASE}/validate/cancel`, { method: 'POST' });
        const data = await resp.json();
        if (!data.success) {
            addValidateLog('error', data.error || 'Cancel failed');
        }
    } catch (e) {
        addValidateLog('error', `Cancel request failed: ${e.message}`);
    } finally {
        cancelBtn.disabled = false;
        cancelBtn.textContent = '✕ Cancel';
    }
}

/**
 * Format validation_report.txt for display. Uses the structure from
 * scripts/validate.py (generate_validation_report): section headers,
 * dividers, and severity lines so we can style them.
 */
function formatValidationReportText(content) {
    const escape = (s) => {
        const div = document.createElement('div');
        div.textContent = s;
        return div.innerHTML;
    };
    const lines = content.split(/\r?\n/);
    const sectionTitles = new Set([
        'VALIDATION CONFIGURATION', 'OVERALL STATISTICS', 'SUMMARY BY VALIDATION RULE',
        'SUMMARY BY SEVERITY', 'TIMING SUMMARY', 'VALIDATION COMMAND TEMPLATE',
        'TIMEOUT SUMMARY', 'DETAILED FILE RESULTS', 'USD ASSET VALIDATION REPORT'
    ]);
    const severityLineRe = /^(Failures|Warnings|Errors|Infos):\s{0,100}(\d{1,10})\s{0,100}$/;
    const html = lines.map((line) => {
        const escaped = escape(line);
        if (/^={1,500}$/.test(line) || /^-{1,500}$/.test(line)) {
            return `<div class="report-divider">${escaped}</div>`;
        }
        if (sectionTitles.has(line.trim()) || /^File:\s{1,100}.{1,500}/.test(line)) {
            return `<div class="report-section-title">${escaped}</div>`;
        }
        const severityMatch = line.match(severityLineRe);
        if (severityMatch) {
            const [, severity, count] = severityMatch;
            const cls = severity.toLowerCase();
            return `<div class="report-severity-line report-${cls}">${escaped}</div>`;
        }
        // Inline severity styling: "5 Failures", "1 Warnings", etc. (from rule summary lines)
        const withSpans = escaped
            .replace(/(\d{1,10})\s{1,100}Failures/g, '<span class="report-inline-failures">$1 Failures</span>')
            .replace(/(\d{1,10})\s{1,100}Warnings/g, '<span class="report-inline-warnings">$1 Warnings</span>')
            .replace(/(\d{1,10})\s{1,100}Errors/g, '<span class="report-inline-errors">$1 Errors</span>')
            .replace(/(\d{1,10})\s{1,100}Infos/g, '<span class="report-inline-infos">$1 Infos</span>')
            .replace(/(\d{1,10})F\s/g, '<span class="report-inline-failures">$1F</span> ')
            .replace(/(\d{1,10})W\s/g, '<span class="report-inline-warnings">$1W</span> ')
            .replace(/(\d{1,10})E\s/g, '<span class="report-inline-errors">$1E</span> ')
            .replace(/(\d{1,10})I\s/g, '<span class="report-inline-infos">$1I</span> ');
        return `<div class="report-line">${withSpans}</div>`;
    }).join('');
    return html;
}

async function loadValidationReport(outputPath) {
    const reportSection = document.getElementById('validateReportSection');
    const reportDiv = document.getElementById('validateReport');
    if (!reportSection || !reportDiv) return;

    const reportPath = outputPath.replace(/\/{1,500}$/, '') + '/validation_report.txt';

    try {
        const response = await fetch(`${VALIDATE_API_BASE}/files/read`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: reportPath })
        });
        const data = await response.json();

        reportSection.style.display = 'block';
        if (data.success && data.content) {
            reportDiv.innerHTML = formatValidationReportText(data.content);
            reportDiv.classList.remove('empty');
        } else {
            reportDiv.textContent = data.error || 'Report not generated or not yet available.';
            reportDiv.classList.add('empty');
        }
    } catch (e) {
        reportSection.style.display = 'block';
        reportDiv.textContent = 'Could not load report: ' + (e.message || 'Unknown error');
        reportDiv.classList.add('empty');
    }
}

// ============================================================================
// Omni Asset Validator (OAV) Functions
// ============================================================================

function browseOavInput() {
    validateFileBrowserMode = 'oav-input';
    showValidateFileBrowser('files');  // File-only mode so user can select a specific .usd/.usda/.usdc/.usdz file
}

function toggleOavRuleSelect() {
    // The rule select is always visible but we could add logic here if needed
}

async function runOavValidate() {
    const inputPath = document.getElementById('oavInputPath').value.trim();
    const category = document.getElementById('oavCategory').value;
    const rule = document.getElementById('oavRule').value;

    // Validate inputs
    if (!inputPath) {
        alert('Please specify an input USD file');
        return;
    }

    // Show progress section
    const progressSection = document.getElementById('oavProgressSection');
    const logDiv = document.getElementById('oavLog');
    progressSection.style.display = 'block';
    logDiv.innerHTML = '';

    // Disable run button
    const runBtn = document.getElementById('runOavBtn');
    runBtn.disabled = true;
    runBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Validating...';

    try {
        // Call backend API to run OAV validation
        const response = await fetch(`${VALIDATE_API_BASE}/oav/run`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                inputPath,
                category: category || null,
                rule: rule || null
            })
        });

        const data = await response.json();
        if (!data.success) {
            addOavLog('error', data.error);
            oavComplete(false);
            return;
        }

        // Connect to SSE stream for progress
        const eventSource = new EventSource(`${VALIDATE_API_BASE}/oav/stream`);

        eventSource.onmessage = (event) => {
            const msg = JSON.parse(event.data);

            if (msg.type === 'done') {
                eventSource.close();
                oavComplete(true);
                return;
            }

            if (msg.type === 'keepalive') {
                return;
            }

            addOavLog(msg.type, msg.message);
        };

        eventSource.onerror = (error) => {
            addOavLog('error', 'Connection lost');
            eventSource.close();
            oavComplete(false);
        };

    } catch (e) {
        addOavLog('error', `Failed to start validation: ${e.message}`);
        oavComplete(false);
    }
}

function addOavLog(type, message) {
    const logDiv = document.getElementById('oavLog');
    const line = document.createElement('div');
    line.className = `log-${type}`;

    const time = new Date().toLocaleTimeString();
    line.textContent = `[${time}] ${message}`;

    logDiv.appendChild(line);
    logDiv.parentElement.scrollTop = logDiv.parentElement.scrollHeight;
}

function oavComplete(success) {
    const runBtn = document.getElementById('runOavBtn');
    runBtn.disabled = false;

    if (success) {
        runBtn.textContent = '✓ Validation Complete';
        setTimeout(() => {
            runBtn.textContent = '🔍 Run Omni Validation';
        }, 3000);
    } else {
        runBtn.textContent = '✗ Validation Failed';
        setTimeout(() => {
            runBtn.textContent = '🔍 Run Omni Validation';
        }, 3000);
    }
}

// Make functions global for onclick handlers
window.browseValidateInput = browseValidateInput;
window.browseValidateOutput = browseValidateOutput;
window.browseValidateFixOutput = browseValidateFixOutput;
window.openValidationSettings = openValidationSettings;
window.closeValidationSettings = closeValidationSettings;
window.saveValidationSettings = saveValidationSettings;
window.runValidate = runValidate;
window.cancelValidate = cancelValidate;
window.closeValidateFileBrowser = closeValidateFileBrowser;
window.selectFromValidateFileBrowser = selectFromValidateFileBrowser;
window.selectValidateCurrentFolder = selectValidateCurrentFolder;
window.createValidateBrowserFolder = createValidateBrowserFolder;
window.toggleFixOutputSection = toggleFixOutputSection;
window.toggleFeatureSettings = toggleFeatureSettings;
window.toggleFineGrainedTimeout = toggleFineGrainedTimeout;
window.loadValidationConfigDefaults = loadValidationConfigDefaults;

// OAV functions
window.browseOavInput = browseOavInput;
window.runOavValidate = runOavValidate;
window.toggleOavRuleSelect = toggleOavRuleSelect;
