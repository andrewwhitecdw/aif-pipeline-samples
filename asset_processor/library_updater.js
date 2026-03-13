// SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: MIT
// ============================================================================
// Library Updater UI
// Handles UI for updating the processor library from Kit
// ============================================================================

// Check if server is running
const API_BASE = '/api';
let serverAvailable = false;

// Global state
let selectedConfigPath = null;
let selectedKitPath = null;
let updateInProgress = false;

const KIT_SELECTOR_COLLAPSED_KEY = 'aif-kit-selector-collapsed';
const LIBRARY_BUILT_CONFIG_KEY = 'aif-library-built-config'; // stores config name the library was last built with

// ============================================================================
// Initialization
// ============================================================================

document.addEventListener('DOMContentLoaded', () => {
    applyKitSelectorCollapsedState();
    document.getElementById('kitSelectorCollapsedBar')?.addEventListener('click', toggleKitSelectorCollapsed);
    document.getElementById('kitSelectorCollapseBtn')?.addEventListener('click', () => {
        const container = document.getElementById('kitSelectorContainer');
        if (container && !container.classList.contains('collapsed')) toggleKitSelectorCollapsed();
    });
    checkServerAvailability().then(() => {
        if (serverAvailable) {
            loadKitVersions();
        }
    });
    setupUpdateLibraryListeners();
});

function applyKitSelectorCollapsedState() {
    const container = document.getElementById('kitSelectorContainer');
    const bar = document.getElementById('kitSelectorCollapsedBar');
    const collapsed = localStorage.getItem(KIT_SELECTOR_COLLAPSED_KEY) === 'true';
    if (container && bar) {
        container.classList.toggle('collapsed', collapsed);
        bar.setAttribute('aria-expanded', String(!collapsed));
        bar.title = collapsed ? 'Click to expand' : 'Click to collapse';
    }
}

function toggleKitSelectorCollapsed() {
    const container = document.getElementById('kitSelectorContainer');
    const bar = document.getElementById('kitSelectorCollapsedBar');
    if (!container || !bar) return;
    const collapsed = !container.classList.contains('collapsed');
    container.classList.toggle('collapsed', collapsed);
    localStorage.setItem(KIT_SELECTOR_COLLAPSED_KEY, String(collapsed));
    bar.setAttribute('aria-expanded', String(!collapsed));
    bar.title = collapsed ? 'Click to expand' : 'Click to collapse';
}

function updateKitSelectorActiveSummary(activeConfig) {
    const el = document.getElementById('kitSelectorActiveSummary');
    if (!el) return;
    if (activeConfig) {
        el.textContent = `${activeConfig.displayName} (${activeConfig.kitVersion})`;
    } else {
        el.textContent = 'No active config';
    }

    // Evaluate whether the "Update Library" button should be enabled
    evaluateLibraryUpdateBtn(activeConfig);
}

/**
 * Enable/disable the "Update Library" button based on whether the active config
 * matches the config the processor library was last built with.
 */
function evaluateLibraryUpdateBtn(activeConfig) {
    const btn = document.getElementById('kitUpdateLibraryBtn');
    if (!btn) return;

    const builtWith = localStorage.getItem(LIBRARY_BUILT_CONFIG_KEY);

    if (!activeConfig) {
        btn.disabled = true;
        btn.title = 'No active config';
        return;
    }

    if (builtWith && builtWith === activeConfig.name) {
        // Library is up-to-date with active config
        btn.disabled = true;
        btn.classList.remove('kit-update-library-stale');
        btn.title = 'Processor library is up-to-date with the active config';
    } else {
        // Library is stale or was never built
        btn.disabled = false;
        btn.classList.add('kit-update-library-stale');
        if (builtWith) {
            btn.title = `Library was built with "${builtWith}" — click to update for "${activeConfig.displayName}"`;
        } else {
            btn.title = `Click to build the processor library from "${activeConfig.displayName}"`;
        }
    }
}

/** Current active config (cached after loadKitVersions). */
let _currentActiveConfig = null;

/**
 * Trigger a library update from the active Kit config.
 * Reuses the existing switchAndUpdateLibrary flow.
 */
async function triggerLibraryUpdate() {
    if (updateInProgress) {
        alert('Library update already in progress');
        return;
    }

    if (!_currentActiveConfig) {
        showNotification('No active config to update from', 'error');
        return;
    }

    const btn = document.getElementById('kitUpdateLibraryBtn');
    if (btn) btn.disabled = true;

    try {
        await switchAndUpdateLibrary(_currentActiveConfig);
    } finally {
        if (btn) btn.disabled = false;
    }
}

window.triggerLibraryUpdate = triggerLibraryUpdate;

async function checkServerAvailability() {
    try {
        const response = await fetch(`${API_BASE}/config/find`, {
            method: 'GET',
            timeout: 1000
        });
        serverAvailable = response.ok;
        return serverAvailable;
    } catch (e) {
        serverAvailable = false;
        return false;
    }
}

// ============================================================================
// Kit Version Management
// ============================================================================

async function loadKitVersions() {
    const container = document.getElementById('kitVersionCards');

    try {
        const response = await fetch(`${API_BASE}/configs/list`);
        const data = await response.json();

        if (!data.success) {
            let msg = '';
            if (data.error === 'No configurations found') {
                msg = 'No Kit configurations found.';
            } else {
                msg = 'Could not load Kit configurations';
                if (data.error) {
                    msg += `: ${data.error}`;
                }
            }
            if (data.hint) {
                msg += `<br><small style="color: var(--gray);">${data.hint}</small>`;
            }
            container.innerHTML = `<div class="kit-card-loading">${msg}</div>`;
            updateKitSelectorActiveSummary(null);
            if (data.error !== 'No configurations found') {
                console.error('Error loading kit versions:', data.error);
            }
            return;
        }

        if (data.configs.length === 0) {
            container.innerHTML = `
                <div class="kit-card-loading">
                    No Kit configurations found.<br>
                    <small style="color: var(--gray);">Click the <strong>+Add</strong> button above to add a Kit configuration.<br>Point it to the Kit project root (the folder containing repo.bat / repo.sh, or the NGC extract directory). Do not point to _build/ or a subdirectory.</small>
                </div>
            `;
            updateKitSelectorActiveSummary(null);
            return;
        }

        // Render Kit version cards and update collapsed bar summary
        const activeConfig = data.configs.find(c => c.isActive) || data.configs[0];
        _currentActiveConfig = activeConfig || null;
        updateKitSelectorActiveSummary(activeConfig);

        container.innerHTML = '';
        data.configs.forEach(config => {
            const card = createKitCard(config);
            container.appendChild(card);
        });

    } catch (e) {
        container.innerHTML = `
            <div class="kit-card-loading">
                Error loading Kit configurations: ${e.message}<br>
                <small style="color: var(--gray);">Is the server running? Check console for details.</small>
            </div>
        `;
        updateKitSelectorActiveSummary(null);
        console.error('Error loading kit versions:', e);
    }
}

function createKitCard(config) {
    const card = document.createElement('div');
    card.className = `kit-card ${config.isActive ? 'active' : 'inactive'}`;
    card.dataset.configName = config.name;

    card.innerHTML = `
        ${config.isActive ? '<div class="kit-card-badge">Active</div>' : ''}
        <div class="kit-card-name">${config.displayName}</div>
        <div class="kit-card-version">📦 ${config.kitVersion}</div>
        <div class="kit-card-path">${truncatePath(config.kitPath || 'No kit path')}</div>
        <button class="kit-card-delete-btn" title="Delete configuration">🗑</button>
        <button class="kit-card-info-btn" title="View config file">ℹ️</button>
    `;

    // Delete button handler
    const deleteBtn = card.querySelector('.kit-card-delete-btn');
    deleteBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        openDeleteKitConfigModal(config);
    });

    // Info button handler (stop propagation so it doesn't trigger the card click)
    const infoBtn = card.querySelector('.kit-card-info-btn');
    infoBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        openConfigViewer(config);
    });

    // Add click handler
    card.addEventListener('click', () => handleKitCardClick(config));

    return card;
}

function truncatePath(path, maxLength = 40) {
    if (!path || path.length <= maxLength) return path;
    return '...' + path.slice(-maxLength);
}

async function handleKitCardClick(config) {
    if (updateInProgress) {
        alert('Library update already in progress');
        return;
    }

    if (config.isActive) {
        // Already active - nothing to do
        console.log('This Kit version is already active');
        return;
    }

    // Mark as updating
    const cards = document.querySelectorAll('.kit-card');
    cards.forEach(c => c.classList.add('updating'));

    try {
        const response = await fetch(`${API_BASE}/config/switch`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ configName: config.name })
        });
        const data = await response.json();

        if (!data.success) {
            showNotification(`Failed to switch config: ${data.error}`, 'error');
            return;
        }

        // Reload cards to reflect new active state
        await loadKitVersions();

    } catch (e) {
        showNotification(`Error switching config: ${e.message}`, 'error');
    } finally {
        cards.forEach(c => c.classList.remove('updating'));
    }
}

async function switchAndUpdateLibrary(config) {
    updateInProgress = true;

    // Track changes during update
    let changesInfo = {
        added: [],
        removed: [],
        modified: []
    };

    // Show progress in a notification or log area
    addLogMessage('status', `Switching to ${config.displayName}...`);

    // Start the update directly (the server will switch if needed)
    const requestData = {
        configName: config.name
    };

    try {
        const response = await fetch(`${API_BASE}/library/update`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestData)
        });

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error);
        }

        addLogMessage('status', 'Update started...');

        // Connect to event stream
        const eventSource = new EventSource(`${API_BASE}/library/update/stream`);

        eventSource.onmessage = (event) => {
            const msg = JSON.parse(event.data);

            if (msg.type === 'status') {
                addLogMessage('status', msg.message);
            } else if (msg.type === 'output') {
                addLogMessage('output', msg.message);

                // Capture changes information
                const line = msg.message;

                // Stop capturing when we see the separator or "Operations extracted"
                if (line.includes('=======') || line.includes('Operations extracted:')) {
                    changesInfo.section = null;
                }

                if (line.includes('[+] Added operations')) {
                    changesInfo.section = 'added';
                } else if (line.includes('[-] Removed operations')) {
                    changesInfo.section = 'removed';
                } else if (line.includes('[~] Modified operations')) {
                    changesInfo.section = 'modified';
                } else if (line.includes('[=] Unchanged operations')) {
                    changesInfo.section = null; // Don't capture unchanged
                } else if (changesInfo.section === 'added' && line.trim().startsWith('+ ')) {
                    changesInfo.added.push(line.trim().substring(2));
                } else if (changesInfo.section === 'removed' && line.trim().startsWith('- ')) {
                    changesInfo.removed.push(line.trim().substring(2));
                } else if (changesInfo.section === 'modified' && line.trim().startsWith('~ ')) {
                    changesInfo.modified.push(line.trim().substring(2));
                }
            } else if (msg.type === 'success') {
                addLogMessage('success', msg.message);
                eventSource.close();
                kitCardUpdateComplete(true, config, changesInfo);
            } else if (msg.type === 'error') {
                addLogMessage('error', msg.message);
                eventSource.close();
                kitCardUpdateComplete(false, config);
            } else if (msg.type === 'done') {
                eventSource.close();
            }
        };

        eventSource.onerror = (error) => {
            addLogMessage('error', 'Connection lost');
            eventSource.close();
            kitCardUpdateComplete(false, config);
        };

    } catch (e) {
        addLogMessage('error', `Failed to start update: ${e.message}`);
        kitCardUpdateComplete(false, config);
    }
}

async function kitCardUpdateComplete(success, config, changesInfo) {
    updateInProgress = false;

    if (success) {
        // Record which config the library was built with
        localStorage.setItem(LIBRARY_BUILT_CONFIG_KEY, config.name);

        // Reload kit versions to show new active state (also re-evaluates button)
        await loadKitVersions();

        // Always show changes summary (even if no changes)
        if (changesInfo) {
            showChangesSummary(config, changesInfo);
        } else {
            // No changes info - just show notification and reload
            showNotification(`Library updated with ${config.displayName}`, 'success');
            setTimeout(() => {
                window.location.reload(true);
            }, 2000);
        }
    } else {
        showNotification('Library update failed', 'error');
    }
}

function showChangesSummary(config, changesInfo) {
    const hasChanges = changesInfo.added.length > 0 || changesInfo.removed.length > 0 || changesInfo.modified.length > 0;

    // Create modal HTML
    let changesHtml = `
        <div style="background: rgba(0,0,0,0.8); position: fixed; top: 0; left: 0; right: 0; bottom: 0;
                    display: flex; align-items: center; justify-content: center; z-index: 10000;">
            <div style="background: white; border-radius: 12px; padding: 2rem; max-width: 600px;
                        max-height: 80vh; overflow-y: auto; box-shadow: 0 8px 32px rgba(0,0,0,0.3);">
                <h2 style="margin: 0 0 1rem 0; color: #2c3e50;">Library Updated</h2>
                <p style="color: #7f8c8d; margin-bottom: 1.5rem;">
                    Switched to <strong>${config.displayName}</strong> (${config.kitVersion})
                </p>
    `;

    if (!hasChanges) {
        changesHtml += `
            <div style="padding: 1rem; background: #f8f9fa; border-radius: 6px; margin-bottom: 1rem;">
                <p style="margin: 0; color: #6c757d;">No changes detected - operations are identical</p>
            </div>
        `;
    }

    if (changesInfo.added.length > 0) {
        changesHtml += `
            <div style="margin-bottom: 1rem;">
                <h3 style="color: #27ae60; font-size: 1rem; margin-bottom: 0.5rem;">
                    ✓ Added Operations (${changesInfo.added.length})
                </h3>
                <ul style="margin: 0; padding-left: 1.5rem; color: #555;">
                    ${changesInfo.added.map(op => `<li>${op}</li>`).join('')}
                </ul>
            </div>
        `;
    }

    if (changesInfo.removed.length > 0) {
        changesHtml += `
            <div style="margin-bottom: 1rem;">
                <h3 style="color: #e74c3c; font-size: 1rem; margin-bottom: 0.5rem;">
                    ✗ Removed Operations (${changesInfo.removed.length})
                </h3>
                <ul style="margin: 0; padding-left: 1.5rem; color: #555;">
                    ${changesInfo.removed.map(op => `<li>${op}</li>`).join('')}
                </ul>
            </div>
        `;
    }

    if (changesInfo.modified.length > 0) {
        changesHtml += `
            <div style="margin-bottom: 1rem;">
                <h3 style="color: #f39c12; font-size: 1rem; margin-bottom: 0.5rem;">
                    ⟳ Modified Operations (${changesInfo.modified.length})
                </h3>
                <ul style="margin: 0; padding-left: 1.5rem; color: #555;">
                    ${changesInfo.modified.map(op => `<li>${op}</li>`).join('')}
                </ul>
            </div>
        `;
    }

    changesHtml += `
                <button onclick="document.getElementById('changesModal').remove(); window.location.reload(true);"
                        style="width: 100%; padding: 0.75rem; background: #4A90E2; color: white;
                               border: none; border-radius: 6px; font-size: 1rem; cursor: pointer;
                               margin-top: 1rem;">
                    OK - Reload Page
                </button>
            </div>
        </div>
    `;

    const modal = document.createElement('div');
    modal.id = 'changesModal';
    modal.innerHTML = changesHtml;
    document.body.appendChild(modal);
}

function showNotification(message, type) {
    // Simple notification - you could make this fancier
    const notification = document.createElement('div');
    notification.style.cssText = `
        position: fixed;
        top: 80px;
        right: 20px;
        background: ${type === 'success' ? '#50C878' : type === 'warning' ? '#F39C12' : '#E74C3C'};
        color: white;
        padding: 1rem 1.5rem;
        border-radius: 8px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.2);
        z-index: 10000;
        animation: slideIn 0.3s;
    `;
    notification.textContent = message;

    document.body.appendChild(notification);

    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s';
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

// ============================================================================
// Add Kit Config Modal (aif-pipeline config add --from)
// ============================================================================

let addConfigBrowseCurrentPath = null;

function openAddKitConfigModal() {
    const modal = document.getElementById('addKitConfigModal');
    if (!modal) return;
    document.getElementById('addConfigName').value = '';
    document.getElementById('addConfigKitPath').value = '';
    const errEl = document.getElementById('addKitConfigError');
    if (errEl) {
        errEl.style.display = 'none';
        errEl.textContent = '';
    }
    modal.classList.add('show');
}

function closeAddKitConfigModal() {
    const modal = document.getElementById('addKitConfigModal');
    if (modal) modal.classList.remove('show');
}

function showAddKitConfigError(msg) {
    const errEl = document.getElementById('addKitConfigError');
    if (errEl) {
        errEl.textContent = msg;
        errEl.style.display = 'block';
    }
}

async function submitAddKitConfig() {
    const name = document.getElementById('addConfigName')?.value?.trim();
    const fromPath = document.getElementById('addConfigKitPath')?.value?.trim();
    const errEl = document.getElementById('addKitConfigError');
    const btn = document.getElementById('addKitConfigSubmitBtn');
    if (errEl) errEl.style.display = 'none';

    if (!name) {
        showAddKitConfigError('Config name is required.');
        return;
    }
    if (!fromPath) {
        showAddKitConfigError('Kit install location is required.');
        return;
    }
    if (/[/\\]/.test(name)) {
        showAddKitConfigError('Config name cannot contain path separators.');
        return;
    }

    if (btn) btn.disabled = true;
    try {
        const response = await fetch(`${API_BASE}/configs/add`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name, fromPath })
        });
        const data = await response.json();

        if (data.success) {
            closeAddKitConfigModal();
            await loadKitVersions();
            showNotification(`Added config "${name}"`, 'success');
        } else {
            showAddKitConfigError(data.error || 'Failed to add config');
        }
    } catch (e) {
        showAddKitConfigError(e.message || 'Request failed');
    } finally {
        if (btn) btn.disabled = false;
    }
}

// Browse folder modal for Kit install path
function browseAddConfigKitPath() {
    const pathInput = document.getElementById('addConfigKitPath');
    const initialPath = pathInput?.value?.trim() || null;
    addConfigBrowseCurrentPath = initialPath;
    const browseModal = document.getElementById('addKitConfigBrowseModal');
    if (browseModal) browseModal.classList.add('show');
    loadAddConfigBrowse(initialPath);
}

function closeAddKitConfigBrowseModal() {
    const browseModal = document.getElementById('addKitConfigBrowseModal');
    if (browseModal) browseModal.classList.remove('show');
    addConfigBrowseCurrentPath = null;
}

async function loadAddConfigBrowse(path) {
    const listEl = document.getElementById('addConfigBrowseList');
    const pathEl = document.getElementById('addConfigBrowsePath');
    if (!listEl || !pathEl) return;

    listEl.innerHTML = '<div class="loading">Loading...</div>';
    try {
        const response = await fetch(`${API_BASE}/files/browse`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: path || null, mode: 'folders' })
        });
        const data = await response.json();

        if (!data.success) {
            listEl.innerHTML = `<div class="error">${data.error || 'Failed to load'}</div>`;
            return;
        }

        addConfigBrowseCurrentPath = data.currentPath;
        pathEl.value = data.currentPath;

        if (!data.items || data.items.length === 0) {
            listEl.innerHTML = '<div class="empty-state">Empty directory</div>';
            return;
        }

        listEl.innerHTML = '';
        data.items.forEach(item => {
            const div = document.createElement('div');
            div.className = 'file-browser-item';
            div.dataset.path = item.path;
            const icon = item.isParent ? '⬆️' : '📁';
            div.innerHTML = `<span class="file-browser-icon">${icon}</span><span class="file-browser-name">${item.name}</span>`;
            div.onclick = () => {
                if (item.type === 'directory') {
                    loadAddConfigBrowse(item.path);
                }
            };
            listEl.appendChild(div);
        });
    } catch (e) {
        listEl.innerHTML = `<div class="error">${e.message || 'Error'}</div>`;
    }
}

function selectAddConfigBrowseFolder() {
    const pathInput = document.getElementById('addConfigKitPath');
    if (pathInput && addConfigBrowseCurrentPath) {
        pathInput.value = addConfigBrowseCurrentPath;
    }
    closeAddKitConfigBrowseModal();
}

// ============================================================================
// Delete Kit Config
// ============================================================================

let deleteConfigPending = null;

function openDeleteKitConfigModal(config) {
    deleteConfigPending = config;
    const modal = document.getElementById('deleteKitConfigModal');
    if (!modal) return;

    const nameEl = document.getElementById('deleteConfigName');
    if (nameEl) nameEl.textContent = config.displayName;

    const activeWarning = document.getElementById('deleteConfigActiveWarning');
    if (activeWarning) {
        activeWarning.style.display = config.isActive ? 'block' : 'none';
    }

    const errEl = document.getElementById('deleteKitConfigError');
    if (errEl) errEl.style.display = 'none';

    modal.classList.add('show');
}

function closeDeleteKitConfigModal() {
    const modal = document.getElementById('deleteKitConfigModal');
    if (modal) modal.classList.remove('show');
    deleteConfigPending = null;
}

async function submitDeleteKitConfig() {
    if (!deleteConfigPending) return;

    const btn = document.getElementById('deleteKitConfigSubmitBtn');
    const errEl = document.getElementById('deleteKitConfigError');
    if (errEl) errEl.style.display = 'none';
    if (btn) btn.disabled = true;

    try {
        const response = await fetch(`${API_BASE}/configs/delete`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ name: deleteConfigPending.name })
        });
        const data = await response.json();

        if (data.success) {
            closeDeleteKitConfigModal();
            await loadKitVersions();
            showNotification(data.message, data.wasActive && !data.activatedName ? 'warning' : 'success');
        } else {
            if (errEl) {
                errEl.textContent = data.error || 'Failed to delete config';
                errEl.style.display = 'block';
            }
        }
    } catch (e) {
        if (errEl) {
            errEl.textContent = e.message || 'Request failed';
            errEl.style.display = 'block';
        }
    } finally {
        if (btn) btn.disabled = false;
    }
}

// ============================================================================
// Event Listeners
// ============================================================================

function setupUpdateLibraryListeners() {
    // Update Library button (may not exist if removed from UI)
    const updateBtn = document.getElementById('updateLibraryBtn');
    if (updateBtn) {
        updateBtn.addEventListener('click', openUpdateModal);
    }

    // Browse config button
    const browseBtn = document.getElementById('browseConfigBtn');
    if (browseBtn) {
        browseBtn.addEventListener('click', () => {
            document.getElementById('selectConfigInput').click();
        });
    }

    // Config file selection
    const configInput = document.getElementById('selectConfigInput');
    if (configInput) {
        configInput.addEventListener('change', handleConfigFileSelect);
    }

    // Kit path input
    const kitPathInput = document.getElementById('kitPathInput');
    if (kitPathInput) {
        kitPathInput.addEventListener('input', handleKitPathInput);
    }

    // Radio button changes
    document.querySelectorAll('input[name="updateMethod"]').forEach(radio => {
        radio.addEventListener('change', handleUpdateMethodChange);
    });
}

// ============================================================================
// Modal Controls
// ============================================================================

async function openUpdateModal() {
    if (!serverAvailable) {
        alert(
            'Server not detected!\n\n' +
            'To use the library updater from the UI, you need to run the server:\n\n' +
            'python server.py\n\n' +
            'Alternatively, run the update script directly:\n' +
            'python update_library.py'
        );
        return;
    }

    const modal = document.getElementById('updateLibraryModal');
    modal.classList.add('show');

    // Auto-detect config
    await autoDetectConfig();
}

function closeUpdateModal() {
    const modal = document.getElementById('updateLibraryModal');
    modal.classList.remove('show');

    // Reset state
    updateInProgress = false;
    document.getElementById('updateProgress').style.display = 'none';
    document.getElementById('updateLog').innerHTML = '';
    document.getElementById('startUpdateBtn').disabled = false;
}

// Make it global for onclick
window.closeUpdateModal = closeUpdateModal;
window.startLibraryUpdate = startLibraryUpdate;

// ============================================================================
// Auto-detect Config
// ============================================================================

async function autoDetectConfig() {
    const detailsDiv = document.getElementById('autoConfigDetails');

    try {
        const response = await fetch(`${API_BASE}/config/find`);
        const data = await response.json();

        if (data.success) {
            detailsDiv.innerHTML = `
                <small>✓ Found: ${data.configPath}</small><br>
                <small>Kit: ${data.kitPath || 'Not specified in config'}</small>
            `;
        } else {
            detailsDiv.innerHTML = `
                <small>✗ ${data.error}</small><br>
                <small>Expected: ${data.defaultPath || '~/.aif-pipeline/config.yaml'}</small>
            `;
        }
    } catch (e) {
        detailsDiv.innerHTML = `<small>✗ Error: ${e.message}</small>`;
    }
}

// ============================================================================
// Config File Selection
// ============================================================================

async function handleConfigFileSelect(e) {
    const file = e.target.files[0];
    if (!file) return;

    // Select the config radio button
    document.querySelector('input[value="config"]').checked = true;

    // Show file path
    selectedConfigPath = file.path || file.name;
    document.getElementById('selectedConfigPath').textContent = `Selected: ${selectedConfigPath}`;

    // Validate config
    try {
        const formData = new FormData();
        formData.append('configPath', selectedConfigPath);

        const response = await fetch(`${API_BASE}/config/validate`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ configPath: selectedConfigPath })
        });

        const data = await response.json();

        if (data.success) {
            document.getElementById('selectedConfigPath').innerHTML = `
                ✓ Valid config<br>
                Kit: ${data.kitPath}
            `;
        } else {
            document.getElementById('selectedConfigPath').innerHTML = `
                ✗ ${data.error}
            `;
        }
    } catch (e) {
        document.getElementById('selectedConfigPath').innerHTML = `✗ Error: ${e.message}`;
    }
}

// ============================================================================
// Kit Path Input
// ============================================================================

function handleKitPathInput(e) {
    selectedKitPath = e.target.value;

    // Select the kit radio button
    document.querySelector('input[value="kit"]').checked = true;
}

// ============================================================================
// Update Method Change
// ============================================================================

function handleUpdateMethodChange(e) {
    // Visual feedback - highlight selected option
    document.querySelectorAll('.config-option').forEach(opt => {
        opt.style.borderColor = 'var(--border)';
        opt.style.background = 'transparent';
    });

    e.target.closest('.config-option').style.borderColor = 'var(--primary)';
    e.target.closest('.config-option').style.background = 'rgba(74, 144, 226, 0.05)';
}

// ============================================================================
// Start Library Update
// ============================================================================

async function startLibraryUpdate() {
    if (updateInProgress) return;

    const method = document.querySelector('input[name="updateMethod"]:checked').value;

    // Validate selection
    if (method === 'config' && !selectedConfigPath) {
        alert('Please select a config file');
        return;
    }

    if (method === 'kit' && !selectedKitPath) {
        alert('Please enter the Kit executable path');
        return;
    }

    // Prepare request
    const requestData = {};

    if (method === 'config') {
        requestData.configPath = selectedConfigPath;
    } else if (method === 'kit') {
        requestData.kitPath = selectedKitPath;
    }
    // For 'auto', send empty object to use defaults

    // Show progress
    updateInProgress = true;
    document.getElementById('updateProgress').style.display = 'block';
    document.getElementById('startUpdateBtn').disabled = true;
    document.getElementById('startUpdateBtn').innerHTML = '<span class="hourglass-spin">⏳</span> Updating...';

    const logDiv = document.getElementById('updateLog');
    logDiv.innerHTML = '';

    try {
        // Start update
        const response = await fetch(`${API_BASE}/library/update`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestData)
        });

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error);
        }

        addLogMessage('status', 'Update started...');

        // Connect to event stream
        const eventSource = new EventSource(`${API_BASE}/library/update/stream`);

        eventSource.onmessage = (event) => {
            const msg = JSON.parse(event.data);

            if (msg.type === 'status') {
                addLogMessage('status', msg.message);
            } else if (msg.type === 'output') {
                addLogMessage('output', msg.message);
            } else if (msg.type === 'success') {
                addLogMessage('success', msg.message);
                eventSource.close();
                updateComplete(true);
            } else if (msg.type === 'error') {
                addLogMessage('error', msg.message);
                eventSource.close();
                updateComplete(false);
            } else if (msg.type === 'done') {
                eventSource.close();
            }
        };

        eventSource.onerror = (error) => {
            addLogMessage('error', 'Connection lost');
            eventSource.close();
            updateComplete(false);
        };

    } catch (e) {
        addLogMessage('error', `Failed to start update: ${e.message}`);
        updateComplete(false);
    }
}

// ============================================================================
// Update Complete
// ============================================================================

async function updateComplete(success) {
    updateInProgress = false;
    document.getElementById('startUpdateBtn').disabled = false;

    if (success) {
        document.getElementById('startUpdateBtn').textContent = '✓ Update Complete';
        document.getElementById('startUpdateBtn').classList.remove('btn-primary');
        document.getElementById('startUpdateBtn').classList.add('btn-success');

        // Reload processors.js
        setTimeout(() => {
            addLogMessage('status', 'Reloading page to apply changes...');
            setTimeout(() => {
                window.location.reload(true);
            }, 2000);
        }, 1000);
    } else {
        document.getElementById('startUpdateBtn').textContent = '✗ Update Failed';
        document.getElementById('startUpdateBtn').classList.remove('btn-primary');
        document.getElementById('startUpdateBtn').classList.add('btn-danger');

        setTimeout(() => {
            document.getElementById('startUpdateBtn').textContent = '🚀 Retry Update';
            document.getElementById('startUpdateBtn').classList.remove('btn-danger');
            document.getElementById('startUpdateBtn').classList.add('btn-primary');
        }, 3000);
    }
}

// ============================================================================
// Log Messages
// ============================================================================

function addLogMessage(type, message) {
    // Show floating log if not visible
    const floatingLog = document.getElementById('floatingLog');
    if (floatingLog.style.display === 'none') {
        floatingLog.style.display = 'flex';
    }

    const logDiv = document.getElementById('floatingLogContent');

    const line = document.createElement('div');
    line.className = `log-${type}`;

    // Add timestamp
    const time = new Date().toLocaleTimeString();
    line.textContent = `[${time}] ${message}`;

    logDiv.appendChild(line);

    // Auto-scroll to bottom
    logDiv.scrollTop = logDiv.scrollHeight;
}

function closeFloatingLog() {
    document.getElementById('floatingLog').style.display = 'none';
}

// Make it global for onclick
window.closeFloatingLog = closeFloatingLog;

// ============================================================================
// Config Viewer (read-only)
// ============================================================================

async function openConfigViewer(config) {
    const modal = document.getElementById('configViewerModal');
    const titleEl = document.getElementById('configViewerTitle');
    const pathEl = document.getElementById('configViewerPath');
    const contentEl = document.getElementById('configViewerContent');

    titleEl.textContent = `📄 ${config.displayName}`;
    pathEl.textContent = config.path || 'Unknown path';
    contentEl.textContent = 'Loading...';

    modal.style.display = 'block';
    modal.classList.add('show');

    try {
        const response = await fetch(`${API_BASE}/files/read`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: config.path })
        });
        const data = await response.json();

        if (data.success) {
            contentEl.textContent = data.content;
        } else {
            contentEl.textContent = `Error reading file: ${data.error}`;
        }
    } catch (e) {
        contentEl.textContent = `Error: ${e.message}`;
    }
}

function closeConfigViewer() {
    const modal = document.getElementById('configViewerModal');
    modal.style.display = 'none';
    modal.classList.remove('show');
}

window.closeConfigViewer = closeConfigViewer;
