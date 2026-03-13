// SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: MIT
// ============================================================================
// Metadata Tab - AIF Asset Processor
// Handles metadata creation and application using aif-pipeline metadata command
// ============================================================================

const METADATA_API_BASE = '/api';

// Current editor state
let currentEditorFilePath = null;
let currentEditorData = null;
let currentEditorOriginalData = null; // Keep original structure for saving
let currentEditorTypeMap = {}; // Track original schema types for each property

// Last browse location storage key
const METADATA_LAST_BROWSE_PATH_KEY = 'aif-metadata-last-browse-path';

// ============================================================================
// State Persistence
// ============================================================================

const METADATA_STORAGE_KEY = 'aif-metadata-state';

function saveMetadataState() {
    const state = {
        equipmentType: document.getElementById('metadataEquipmentType')?.value || '',
        createOutput: document.getElementById('metadataCreateOutput')?.value || '',
        applyInput: document.getElementById('metadataApplyInput')?.value || '',
        applyOutput: document.getElementById('metadataApplyOutput')?.value || '',
        primName: document.getElementById('metadataPrimName')?.value || ''
    };
    localStorage.setItem(METADATA_STORAGE_KEY, JSON.stringify(state));
}

function loadMetadataState() {
    try {
        const stored = localStorage.getItem(METADATA_STORAGE_KEY);
        if (stored) {
            const state = JSON.parse(stored);
            if (state.equipmentType) document.getElementById('metadataEquipmentType').value = state.equipmentType;
            if (state.createOutput) document.getElementById('metadataCreateOutput').value = state.createOutput;
            if (state.applyInput) document.getElementById('metadataApplyInput').value = state.applyInput;
            if (state.applyOutput) document.getElementById('metadataApplyOutput').value = state.applyOutput;
            if (state.primName) document.getElementById('metadataPrimName').value = state.primName;
        }
    } catch (e) {
        console.warn('Could not load metadata state:', e);
    }
}

function setupMetadataStateListeners() {
    const inputs = ['metadataEquipmentType', 'metadataCreateOutput', 'metadataApplyInput', 'metadataApplyOutput', 'metadataPrimName'];
    inputs.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('input', saveMetadataState);
            el.addEventListener('change', saveMetadataState);
        }
    });
}

// Initialize state persistence when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    setupMetadataStateListeners();
    loadMetadataState();
});

// ============================================================================
// File Browsing
// ============================================================================

let metadataFileBrowserMode = 'create-output';
let metadataCurrentBrowsePath = null;

function browseMetadataCreateOutput() {
    metadataFileBrowserMode = 'create-output';
    showMetadataFileBrowser('save', '.json');
}

function browseMetadataApplyInput() {
    metadataFileBrowserMode = 'apply-input';
    showMetadataFileBrowser('files', '.json');
}

function browseMetadataApplyOutput() {
    metadataFileBrowserMode = 'apply-output';
    showMetadataFileBrowser('save', '.usda');
}

async function showMetadataFileBrowser(mode = 'files', extension = '') {
    // Create modal
    const modal = document.createElement('div');
    modal.className = 'modal';
    modal.style.display = 'block';

    const headerText = mode === 'save' ? '📂 Set Output Path' :
                       mode === 'folders' ? '📂 Select Folder' :
                       '📄 Select File';

    modal.innerHTML = `
        <div class="modal-content">
            <div class="modal-header">
                <h2>${headerText}</h2>
                <button class="btn-icon modal-close" onclick="closeMetadataFileBrowser()">✕</button>
            </div>
            <div class="modal-body">
                <div class="file-browser-path">
                    <label style="font-size: 0.875rem; color: var(--gray); margin-bottom: 0.5rem; display: block;">Current Location:</label>
                    <input type="text" id="metadataFileBrowserPath" class="path-input" readonly>
                </div>
                ${mode !== 'files' ? `
                <div style="margin-top: 0.75rem; margin-bottom: 0.75rem;">
                    <button class="btn btn-secondary" onclick="createMetadataFolder()">📁 New Folder</button>
                </div>
                ` : ''}
                ${mode === 'save' ? `
                <div class="file-browser-filename" style="margin-top: 1rem;">
                    <label style="font-size: 0.875rem; color: var(--gray); margin-bottom: 0.5rem; display: block;">File Name:</label>
                    <input type="text" id="metadataFileBrowserFilename" class="path-input" placeholder="filename${extension}">
                </div>
                ` : ''}
                <div class="file-browser-list" id="metadataFileBrowserList" style="margin-top: 1rem;">
                    <div class="loading">Loading...</div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeMetadataFileBrowser()">Cancel</button>
                <button class="btn btn-primary" id="metadataFileBrowserSelect" onclick="selectFromMetadataFileBrowser()">
                    ${mode === 'save' ? 'Set' : 'Select'}
                </button>
            </div>
        </div>
    `;

    document.body.appendChild(modal);
    window.metadataFileBrowserModal = modal;
    window.metadataFileBrowserModeType = mode;
    window.metadataFileExtension = extension;

    // Load initial directory - use last browsed path if available
    const lastPath = localStorage.getItem(METADATA_LAST_BROWSE_PATH_KEY);
    await loadMetadataFileBrowser(lastPath || null);
}

async function loadMetadataFileBrowser(path) {
    const listDiv = document.getElementById('metadataFileBrowserList');
    listDiv.innerHTML = '<div class="loading">Loading...</div>';

    try {
        const response = await fetch(`${METADATA_API_BASE}/files/browse`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                path: path,
                mode: 'both'
            })
        });

        const data = await response.json();

        if (!data.success) {
            listDiv.innerHTML = `<div class="error">Error: ${data.error}</div>`;
            return;
        }

        metadataCurrentBrowsePath = data.currentPath;
        document.getElementById('metadataFileBrowserPath').value = data.currentPath;
        
        // Remember this location for next time
        localStorage.setItem(METADATA_LAST_BROWSE_PATH_KEY, data.currentPath);

        // Render items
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
            const size = item.size ? ` (${formatMetadataFileSize(item.size)})` : '';

            itemDiv.innerHTML = `
                <span class="file-browser-icon">${icon}</span>
                <span class="file-browser-name">${item.name}${size}</span>
            `;

            itemDiv.onclick = (e) => selectMetadataFileBrowserItem(item, e);

            listDiv.appendChild(itemDiv);
        });

    } catch (e) {
        listDiv.innerHTML = `<div class="error">Error loading files: ${e.message}</div>`;
    }
}

function selectMetadataFileBrowserItem(item, event) {
    if (item.type === 'directory') {
        // Navigate into directories
        loadMetadataFileBrowser(item.path);
    } else if (item.type === 'file') {
        if (window.metadataFileBrowserModeType === 'files') {
            // Select file
            metadataCurrentBrowsePath = item.path;

            // Highlight selected file
            document.querySelectorAll('.file-browser-item').forEach(el => {
                el.classList.remove('selected');
            });
            if (event && event.currentTarget) {
                event.currentTarget.classList.add('selected');
            }
        } else if (window.metadataFileBrowserModeType === 'save') {
            // For save mode, clicking a file fills in the filename
            const filenameInput = document.getElementById('metadataFileBrowserFilename');
            if (filenameInput) {
                filenameInput.value = item.name;
            }
        }
    }
}

function selectFromMetadataFileBrowser() {
    let finalPath = metadataCurrentBrowsePath;

    // For save mode, combine path with filename
    if (window.metadataFileBrowserModeType === 'save') {
        const filenameInput = document.getElementById('metadataFileBrowserFilename');
        let filename = filenameInput ? filenameInput.value.trim() : '';

        if (!filename) {
            alert('Please enter a filename');
            return;
        }

        // Add extension if missing
        if (window.metadataFileExtension && !filename.endsWith(window.metadataFileExtension)) {
            filename += window.metadataFileExtension;
        }

        // Combine path with filename
        finalPath = metadataCurrentBrowsePath.replace(/[\/\\]{1,500}$/, '') + '/' + filename;
    }

    if (!finalPath) {
        return;
    }

    // Set the path in the appropriate input
    if (metadataFileBrowserMode === 'create-output') {
        document.getElementById('metadataCreateOutput').value = finalPath;
    } else if (metadataFileBrowserMode === 'apply-input') {
        document.getElementById('metadataApplyInput').value = finalPath;
    } else if (metadataFileBrowserMode === 'apply-output') {
        document.getElementById('metadataApplyOutput').value = finalPath;
    } else if (metadataFileBrowserMode === 'editor-load') {
        // Load the selected file into the editor
        loadMetadataFileFromPath(finalPath);
    }

    // Save state after file selection
    saveMetadataState();
    
    closeMetadataFileBrowser();
}

async function createMetadataFolder() {
    const name = prompt('New folder name:');
    if (!name || !name.trim()) return;

    try {
        const response = await fetch('/api/files/mkdir', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: metadataCurrentBrowsePath, name: name.trim() })
        });
        const data = await response.json();
        if (data.success) {
            await loadMetadataFileBrowser(data.path);
        } else {
            alert(`Could not create folder: ${data.error}`);
        }
    } catch (e) {
        alert(`Error creating folder: ${e.message}`);
    }
}

function closeMetadataFileBrowser() {
    if (window.metadataFileBrowserModal) {
        window.metadataFileBrowserModal.remove();
        window.metadataFileBrowserModal = null;
    }
}

function formatMetadataFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(1) + ' GB';
}

// ============================================================================
// Create Metadata
// ============================================================================

async function createMetadata() {
    const equipmentType = document.getElementById('metadataEquipmentType').value;
    const outputPath = document.getElementById('metadataCreateOutput').value.trim();

    // Validate inputs
    if (!equipmentType) {
        alert('Please select an equipment type');
        return;
    }

    if (!outputPath) {
        alert('Please specify an output path for the metadata template');
        return;
    }

    // Disable button and show status
    const createBtn = document.getElementById('createMetadataBtn');
    const statusDiv = document.getElementById('createMetadataStatus');
    const originalText = createBtn.textContent;

    createBtn.disabled = true;
    createBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Creating...';
    statusDiv.style.display = 'none';

    try {
        const response = await fetch(`${METADATA_API_BASE}/metadata/create`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                equipmentType,
                outputPath
            })
        });

        const data = await response.json();

        if (data.success) {
            statusDiv.className = 'metadata-status success';
            statusDiv.innerHTML = `✓ Created! Loading into editor...`;
            statusDiv.style.display = 'block';

            createBtn.textContent = '✓ Created!';
            
            // Automatically load the created file into the editor
            await loadMetadataFileFromPath(outputPath);
            
            // Also set it as the apply input
            document.getElementById('metadataApplyInput').value = outputPath;
            saveMetadataState();
            
            setTimeout(() => {
                createBtn.textContent = originalText;
                createBtn.disabled = false;
                statusDiv.style.display = 'none';
            }, 2000);
        } else {
            throw new Error(data.error);
        }
    } catch (e) {
        statusDiv.className = 'metadata-status error';
        statusDiv.innerHTML = `✗ Error: ${e.message}`;
        statusDiv.style.display = 'block';

        createBtn.textContent = originalText;
        createBtn.disabled = false;
    }
}

// ============================================================================
// Apply Metadata
// ============================================================================

async function applyMetadata() {
    const inputPath = document.getElementById('metadataApplyInput').value.trim();
    const outputPath = document.getElementById('metadataApplyOutput').value.trim();
    const primName = document.getElementById('metadataPrimName').value.trim();

    // Validate inputs
    if (!inputPath) {
        alert('Please specify a metadata JSON file');
        return;
    }

    if (!outputPath) {
        alert('Please specify an output path for the USDC file');
        return;
    }

    if (!primName) {
        alert('Please specify a prim name');
        return;
    }

    // Disable button and show status
    const applyBtn = document.getElementById('applyMetadataBtn');
    const statusDiv = document.getElementById('applyMetadataStatus');
    const originalText = applyBtn.textContent;

    applyBtn.disabled = true;
    applyBtn.innerHTML = '<span class="hourglass-spin">⏳</span> Applying...';
    statusDiv.style.display = 'none';

    try {
        const response = await fetch(`${METADATA_API_BASE}/metadata/apply`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                inputPath,
                outputPath,
                primName
            })
        });

        const data = await response.json();

        if (data.success) {
            statusDiv.className = 'metadata-status success';
            statusDiv.innerHTML = `✓ Metadata applied successfully: <code>${outputPath}</code>`;
            statusDiv.style.display = 'block';

            applyBtn.textContent = '✓ Applied!';
            setTimeout(() => {
                applyBtn.textContent = originalText;
                applyBtn.disabled = false;
            }, 2000);
        } else {
            throw new Error(data.error);
        }
    } catch (e) {
        statusDiv.className = 'metadata-status error';
        statusDiv.innerHTML = `✗ Error: ${e.message}`;
        statusDiv.style.display = 'block';

        applyBtn.textContent = originalText;
        applyBtn.disabled = false;
    }
}

// ============================================================================
// Metadata Editor Functions
// ============================================================================

async function loadMetadataFile() {
    // Show file browser to select a JSON file
    metadataFileBrowserMode = 'editor-load';
    showMetadataFileBrowser('files', '.json');
}

async function loadMetadataFileFromPath(filePath) {
    const fileNameSpan = document.getElementById('editorFileName');
    const filePathSpan = document.getElementById('editorFilePath');
    const editBtn = document.getElementById('editMetadataBtn');
    const statusDiv = document.getElementById('editorStatus');
    
    try {
        const response = await fetch(`${METADATA_API_BASE}/files/read`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: filePath })
        });
        
        const data = await response.json();
        
        if (data.success) {
            // Try to parse as JSON
            try {
                currentEditorOriginalData = JSON.parse(data.content);
                currentEditorData = JSON.parse(data.content); // Deep copy
            } catch {
                currentEditorData = null;
                currentEditorOriginalData = null;
                statusDiv.className = 'metadata-status error';
                statusDiv.innerHTML = '✗ Invalid JSON format';
                statusDiv.style.display = 'block';
                return;
            }
            
            currentEditorFilePath = filePath;
            const fileName = filePath.split(/[/\\]/).pop();
            fileNameSpan.textContent = fileName;
            filePathSpan.textContent = filePath;
            filePathSpan.title = filePath;
            
            // Enable edit button
            editBtn.disabled = false;
            
            statusDiv.style.display = 'none';
        } else {
            throw new Error(data.error);
        }
    } catch (e) {
        statusDiv.className = 'metadata-status error';
        statusDiv.innerHTML = `✗ Error loading file: ${e.message}`;
        statusDiv.style.display = 'block';
    }
}

function openMetadataEditorModal() {
    if (!currentEditorData) {
        alert('No file loaded. Create or load a template first.');
        return;
    }
    
    const modal = document.getElementById('metadataEditorModal');
    const propertiesList = document.getElementById('metadataPropertiesList');
    
    // Build type map from the ORIGINAL data to preserve original schema types
    // (e.g. float2_array, float3_array, float3) even if currentEditorData was modified.
    currentEditorTypeMap = {};
    flattenObject(currentEditorOriginalData, '', {}, currentEditorTypeMap);

    // Flatten current data for rendering (values may differ from original)
    const flattenedProperties = flattenObject(currentEditorData, '', {});
    
    let html = '';
    
    for (const [key, value] of Object.entries(flattenedProperties)) {
        const schemaType = currentEditorTypeMap[key] || 'string';
        html += renderPropertyItem(key, value, schemaType);
    }
    
    propertiesList.innerHTML = html;
    
    modal.style.display = 'block';
    modal.classList.add('show');
}

function flattenObject(obj, prefix = '', result = {}, typeMap = {}) {
    for (const [key, value] of Object.entries(obj)) {
        // Skip non-editable fields
        if (key === 'type' || key === 'description') {
            continue;
        }
        
        const fullKey = prefix ? `${prefix}.${key}` : key;
        
        if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
            // Check if this looks like a "type/default" property definition
            // e.g., {"type": "string", "default": "value"}
            if (value.hasOwnProperty('type') && (value.hasOwnProperty('default') || value.hasOwnProperty('value'))) {
                // Property definition: { type, default } or { type, value } (apply_metadata format)
                const val = value.value !== undefined ? value.value : value.default;
                result[fullKey] = val;
                const schemaType = (value.type && typeof value.type === 'string') ? value.type.toLowerCase() : inferType(val);
                typeMap[fullKey] = schemaType;
                typeMap[`${fullKey}.default`] = schemaType;
                typeMap[`${fullKey}.value`] = schemaType;
            } else if (value.hasOwnProperty('value')) {
                // Object with only 'value' - use it and infer type
                result[fullKey] = value.value;
                const schemaType = inferType(value.value);
                typeMap[fullKey] = schemaType;
                typeMap[`${fullKey}.value`] = schemaType;
            } else {
                // Regular nested object - recurse
                flattenObject(value, fullKey, result, typeMap);
            }
        } else {
            // Leaf value (string, number, boolean, array, null)
            result[fullKey] = value;
            // Infer type from actual value
            typeMap[fullKey] = inferType(value);
        }
    }
    return result;
}

function inferType(value) {
    if (value === null || value === undefined) {
        return 'null';
    } else if (typeof value === 'boolean') {
        return 'boolean';
    } else if (typeof value === 'number') {
        // Check if it's a float or int - if it has a decimal or is explicitly a float
        return Number.isInteger(value) ? 'int' : 'float';
    } else if (Array.isArray(value)) {
        // Check if it's a vector type (array of numbers)
        if (value.length === 3 && value.every(v => typeof v === 'number')) {
            return 'float3';
        }
        return 'array';
    } else if (typeof value === 'object') {
        return 'object';
    } else {
        return 'string';
    }
}

function unflattenObject(flatObj) {
    const result = {};
    
    for (const [key, value] of Object.entries(flatObj)) {
        const parts = key.split('.');
        let current = result;
        
        for (let i = 0; i < parts.length - 1; i++) {
            if (!current[parts[i]]) {
                current[parts[i]] = {};
            }
            current = current[parts[i]];
        }
        
        current[parts[parts.length - 1]] = value;
    }
    
    return result;
}

function closeMetadataEditorModal() {
    const modal = document.getElementById('metadataEditorModal');
    modal.style.display = 'none';
    modal.classList.remove('show');
}

// Property key patterns that typically represent non-negative values (dimensions, counts, etc.)
function shouldDisallowNegative(key) {
    const k = (key || '').toLowerCase();
    const nonNegativePatterns = [
        'count', 'width', 'height', 'length', 'depth', 'size', 'capacity', 'weight',
        'index', 'version', 'quantity', 'port', 'phase', 'slot', 'level', 'rating',
        'percentage', 'ratio', 'voltage', 'power', 'rpm', 'amps', 'watts', 'tons',
        'cfm', 'efficiency', 'area', 'volume', 'mass', 'nominal', 'rated', 'num', 'qty',
        'pressure', 'flow', 'frequency', 'hertz'
    ];
    return nonNegativePatterns.some(p => k.includes(p));
}

// For float3, treat as non-negative when key suggests dimensions/size (not position/coordinates)
function shouldDisallowNegativeVector(key) {
    const k = (key || '').toLowerCase();
    return /dimension|size|extent|width|height|depth|length|scale/.test(k);
}

function renderPropertyItem(key, value, schemaType) {
    const inputId = `prop_${key.replace(/[^a-zA-Z0-9]/g, '_')}`;
    
    let inputHtml = '';
    const nonNegative = shouldDisallowNegative(key);
    const minAttr = nonNegative ? ' min="0"' : '';

    // Determine input type based on schema type
    const normalizedType = normalizeSchemaType(schemaType);
    
    if (value === null || value === undefined) {
        // Use schema type to determine appropriate input for null values
        if (normalizedType === 'float' || normalizedType === 'int') {
            inputHtml = `<input type="number" id="${inputId}" data-key="${key}" data-schema-type="${normalizedType}" value="" step="${normalizedType === 'int' ? '1' : 'any'}" placeholder="0"${minAttr}>`;
        } else if (normalizedType === 'boolean') {
            inputHtml = `<input type="checkbox" id="${inputId}" data-key="${key}" data-schema-type="${normalizedType}">`;
        } else {
            inputHtml = `<input type="text" id="${inputId}" data-key="${key}" data-schema-type="${normalizedType}" value="" placeholder="">`;
        }
    } else if (normalizedType === 'boolean') {
        inputHtml = `<input type="checkbox" id="${inputId}" data-key="${key}" data-schema-type="boolean" ${value ? 'checked' : ''}>`;
    } else if (normalizedType === 'float') {
        inputHtml = `<input type="number" id="${inputId}" data-key="${key}" data-schema-type="float" value="${value}" step="any"${minAttr}>`;
    } else if (normalizedType === 'int') {
        inputHtml = `<input type="number" id="${inputId}" data-key="${key}" data-schema-type="int" value="${value}" step="1"${minAttr}>`;
    } else if (normalizedType === 'float3' || (Array.isArray(value) && value.length === 3 && value.every(v => typeof v === 'number'))) {
        inputHtml = renderArrayField(inputId, key, value, 'float3');
    } else if (Array.isArray(value)) {
        // Preserve the original schema type (e.g. float2_array) so collection
        // knows how to parse items back.  Fall back to 'array' if not specific.
        const arraySchemaType = (schemaType && schemaType !== normalizedType) ? schemaType : 'array';
        inputHtml = renderArrayField(inputId, key, value, arraySchemaType);
    } else if (typeof value === 'object') {
        inputHtml = `<textarea id="${inputId}" data-key="${key}" data-schema-type="object">${JSON.stringify(value, null, 2)}</textarea>`;
    } else {
        // String type - text input
        const strValue = String(value);
        inputHtml = `<input type="text" id="${inputId}" data-key="${key}" data-schema-type="string" value="${escapeHtml(strValue)}">`;
    }
    
    // Format display name from the key
    const displayName = formatPropertyLabel(key);
    
    return `
        <div class="property-item">
            <div class="property-item-label">${displayName}</div>
            <div class="property-item-input">${inputHtml}</div>
        </div>
    `;
}

// Normalize various schema type names to consistent internal types
function normalizeSchemaType(schemaType) {
    if (!schemaType) return 'string';
    
    const type = schemaType.toLowerCase();
    
    // Float types
    if (type === 'float' || type === 'double' || type === 'number' || type === 'float64' || type === 'float32') {
        return 'float';
    }
    // Integer types
    if (type === 'int' || type === 'integer' || type === 'int32' || type === 'int64') {
        return 'int';
    }
    // Boolean
    if (type === 'bool' || type === 'boolean') {
        return 'boolean';
    }
    // 3-component float types (float3 is canonical; vector3f/gfvec3f are legacy aliases)
    if (type === 'float3' || type === 'vector3f' || type === 'gfvec3f' || type === 'double3' || type === 'vector3d') {
        return 'float3';
    }
    // Array types (float2_array, float3_array, etc. — legacy *2d_array and vector3f* aliases also accepted)
    if (type === 'array' || type === 'float2_array' || type === 'double2_array' || type === 'int2_array' ||
        type === 'float3_array' || type === 'double3_array' || type === 'string_array' ||
        type === 'vector3f_array' || type === 'vector3d_array' ||
        type === 'float2d_array' || type === 'double2d_array' || type === 'int2d_array' ||
        type === 'string2d_array' || type === 'vector3f2d_array' || type === 'vector3d2d_array') {
        return 'array';
    }
    // Object
    if (type === 'object') {
        return 'object';
    }
    // Default to string
    return 'string';
}

function formatPropertyLabel(key) {
    // Get the property name from the path
    // e.g., "properties.aif:core:manufacturer" -> "Manufacturer"
    const parts = key.split('.');
    
    // Find the part that contains the actual property name (usually has colons)
    let label = parts[parts.length - 1];
    
    // If the last part is "value", use the second to last
    if (label === 'value' && parts.length > 1) {
        label = parts[parts.length - 2];
    }
    
    // Extract the meaningful name from namespace (e.g., "aif:core:manufacturer" -> "manufacturer")
    const colonParts = label.split(':');
    if (colonParts.length > 1) {
        label = colonParts[colonParts.length - 1];
    }
    
    // Convert camelCase or snake_case to Title Case
    label = label
        .replace(/_/g, ' ')
        .replace(/([a-z])([A-Z])/g, '$1 $2')
        .replace(/\b\w/g, c => c.toUpperCase());
    
    return label;
}

function renderArrayField(inputId, key, value, schemaType) {
    // Check if this is a fixed-size vector type
    const isVector = schemaType === 'float3';
    const vectorNonNegative = isVector && shouldDisallowNegativeVector(key);
    const vectorMinAttr = vectorNonNegative ? ' min="0"' : '';

    let html = `<div class="array-editor ${isVector ? 'fixed-size' : ''}" id="${inputId}" data-key="${key}" data-schema-type="${schemaType}">`;

    value.forEach((item, index) => {
        if (isVector) {
            // Vector type - no remove buttons, inline layout, float inputs
            html += `<input type="number" value="${item}" data-index="${index}" step="any" class="vector-input"${vectorMinAttr}>`;
        } else {
            // For 2D array items (arrays), display as JSON so "[0, 12]" not "0,12"
            const displayValue = (Array.isArray(item) || (typeof item === 'object' && item !== null))
                ? JSON.stringify(item)
                : String(item);
            html += `
                <div class="array-item">
                    <input type="text" value="${escapeHtml(displayValue)}" data-index="${index}">
                    <button type="button" class="btn-remove" onclick="removeArrayItem('${inputId}', ${index})">✕</button>
                </div>
            `;
        }
    });
    
    // Only show add button for variable-size arrays
    if (!isVector) {
        html += `<button type="button" class="btn-add-item" onclick="addArrayItem('${inputId}')">+ Add Item</button>`;
    }
    
    html += '</div>';
    
    return html;
}

function escapeHtml(str) {
    return str
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;');
}

function collectFormDataFromModal() {
    if (!currentEditorOriginalData) return;
    
    const propertiesList = document.getElementById('metadataPropertiesList');
    const inputs = propertiesList.querySelectorAll('[data-key]');
    
    // Collect all values from the form
    const formValues = {};
    
    inputs.forEach(input => {
        const key = input.dataset.key;
        const schemaType = input.dataset.schemaType || 'string';
        
        let value;
        if (schemaType === 'boolean') {
            value = input.checked;
        } else if (schemaType === 'float') {
            const val = input.value;
            if (val === '' || val === null) {
                value = 0.0;
            } else {
                // Ensure float type is preserved
                value = parseFloat(val);
                // Force float representation even for whole numbers
                if (Number.isInteger(value)) {
                    value = value + 0.0; // This keeps it as a number but hints at float
                }
            }
        } else if (schemaType === 'int') {
            const val = input.value;
            value = val === '' ? 0 : parseInt(val, 10);
        } else if (schemaType === 'float3') {
            // Collect all vector inputs
            const vectorInputs = input.querySelectorAll('.vector-input');
            value = Array.from(vectorInputs).map(vi => {
                const v = parseFloat(vi.value);
                return isNaN(v) ? 0.0 : v;
            });
        } else if (schemaType === 'array' || schemaType.endsWith('_array')) {
            const items = input.querySelectorAll('.array-item input');
            if (schemaType.endsWith('_array') && schemaType !== 'string_array' && schemaType !== 'token_array') {
                // For typed array types (float2_array, float3_array, etc.) parse each item as JSON
                // so "[0, 12]" becomes [0, 12] instead of staying a string
                value = Array.from(items).map(item => {
                    try { return JSON.parse(item.value); } catch { return item.value; }
                });
            } else {
                value = Array.from(items).map(item => item.value);
            }
        } else if (schemaType === 'object') {
            try {
                value = JSON.parse(input.value);
            } catch {
                value = input.value;
            }
        } else {
            // String type - just use the value as-is
            value = input.value;
        }
        
        formValues[key] = value;
    });
    
    // Merge values back into the original structure
    currentEditorData = mergeValuesIntoOriginal(currentEditorOriginalData, formValues);
}

/**
 * Normalize properties to the format apply_metadata.py expects: each property
 * must be { type: string, value: any }. Preserves "description" when present.
 * Type must be re-stored exactly as loaded (e.g. float2_array, float3) or USD will break.
 * Prefer prop.type from the in-memory property object so we never collapse to "string".
 */
function normalizePropertiesForApply(data, typeMap) {
    if (!data || typeof data.properties !== 'object') return;
    const props = data.properties;
    const normalized = {};
    for (const [propName, prop] of Object.entries(props)) {
        const typeKey = 'properties.' + propName;
        let type = null;
        let value;
        let description;
        if (prop !== null && typeof prop === 'object' && !Array.isArray(prop) && ('value' in prop || 'default' in prop)) {
            value = prop.value !== undefined ? prop.value : prop.default;
            if (typeof prop.description === 'string') description = prop.description;
            // Prefer typeMap (built from original data) over prop.type to prevent
            // type corruption (e.g. float2_array → string on repeated saves)
            type = (typeMap && typeMap[typeKey] && String(typeMap[typeKey]).toLowerCase()) || (prop.type && String(prop.type).toLowerCase()) || 'string';
        } else {
            value = prop;
            type = (typeMap && typeMap[typeKey] && String(typeMap[typeKey]).toLowerCase()) || inferType(value);
            if (type === 'null') type = 'string';
        }
        const entry = { type: type, value: value };
        if (description !== undefined) entry.description = description;
        normalized[propName] = entry;
    }
    data.properties = normalized;
}

function mergeValuesIntoOriginal(original, formValues) {
    // Deep clone the original
    const result = JSON.parse(JSON.stringify(original));
    
    for (const [flatKey, newValue] of Object.entries(formValues)) {
        setNestedValue(result, flatKey, newValue);
    }
    
    return result;
}

function setNestedValue(obj, flatKey, value) {
    const parts = flatKey.split('.');
    let current = obj;
    
    for (let i = 0; i < parts.length - 1; i++) {
        if (!current[parts[i]]) {
            current[parts[i]] = {};
        }
        current = current[parts[i]];
    }
    
    const lastKey = parts[parts.length - 1];
    const existing = current[lastKey];

    // Preserve type/value or type/default structure when updating
    if (existing && typeof existing === 'object' && existing.hasOwnProperty('type')) {
        if (existing.hasOwnProperty('value')) {
            current[lastKey].value = value;
        } else if (existing.hasOwnProperty('default')) {
            current[lastKey].default = value;
        } else {
            current[lastKey] = { type: existing.type, value: value };
        }
    } else {
        current[lastKey] = value;
    }
}

function customStringify(obj, typeMap, indent = 2, currentPath = '', level = 0) {
    const spaces = ' '.repeat(indent * level);
    const nextSpaces = ' '.repeat(indent * (level + 1));
    
    if (obj === null) return 'null';
    if (obj === undefined) return 'null';
    
    if (Array.isArray(obj)) {
        if (obj.length === 0) return '[]';
        
        // Check if this is a vector type or inline array
        const schemaType = getSchemaType(typeMap, currentPath);
        const isVector = schemaType === 'float3' || 
                        (obj.length === 3 && obj.every(v => typeof v === 'number'));
        // Small inner arrays of primitives (e.g. [0, 12] in float2_array) → inline
        const isSmallPrimitiveArray = obj.length <= 4 && obj.every(v => typeof v === 'number' || typeof v === 'string');
        
        const items = obj.map((item, index) => {
            const itemPath = currentPath ? `${currentPath}[${index}]` : `[${index}]`;
            if (typeof item === 'number' && (isVector || isSmallPrimitiveArray)) {
                // Format as float
                return formatFloat(item);
            }
            return customStringify(item, typeMap, indent, itemPath, level + 1);
        });
        
        // For vectors and small primitive arrays, keep on single line
        if (isVector || isSmallPrimitiveArray) {
            return `[${items.join(', ')}]`;
        }
        
        return `[\n${items.map(i => nextSpaces + i).join(',\n')}\n${spaces}]`;
    }
    
    if (typeof obj === 'object') {
        const keys = Object.keys(obj);
        if (keys.length === 0) return '{}';
        
        const entries = keys.map(key => {
            const keyPath = currentPath ? `${currentPath}.${key}` : key;
            const value = obj[key];
            const schemaType = getSchemaType(typeMap, keyPath);
            
            let valueStr;
            if (typeof value === 'number') {
                // Check if this should be a float
                if (schemaType === 'float' || schemaType === 'double' || schemaType === 'number') {
                    valueStr = formatFloat(value);
                } else if (schemaType === 'int' || schemaType === 'integer') {
                    valueStr = Math.round(value).toString();
                } else {
                    // Default: check if it looks like an integer or float
                    // If no type info, preserve original representation
                    valueStr = Number.isInteger(value) ? value.toString() : formatFloat(value);
                }
            } else {
                valueStr = customStringify(value, typeMap, indent, keyPath, level + 1);
            }
            
            return `${nextSpaces}"${escapeJsonString(key)}": ${valueStr}`;
        });
        
        return `{\n${entries.join(',\n')}\n${spaces}}`;
    }
    
    if (typeof obj === 'boolean') return obj ? 'true' : 'false';
    if (typeof obj === 'number') {
        const schemaType = getSchemaType(typeMap, currentPath);
        if (schemaType === 'int' || schemaType === 'integer') {
            return Math.round(obj).toString();
        }
        return formatFloat(obj);
    }
    if (typeof obj === 'string') return `"${escapeJsonString(obj)}"`;
    
    return String(obj);
}

// Get schema type, checking both direct path and parent path for type/default structures
function getSchemaType(typeMap, path) {
    // Direct match
    if (typeMap[path]) {
        return normalizeSchemaType(typeMap[path]);
    }
    
    // Check parent path (for type/default structures where we mapped parent.default)
    const parts = path.split('.');
    if (parts.length >= 2) {
        const parentPath = parts.slice(0, -1).join('.');
        if (typeMap[parentPath]) {
            return normalizeSchemaType(typeMap[parentPath]);
        }
    }
    
    return null;
}

function formatFloat(num) {
    // Ensure the number has a decimal point for float representation
    if (Number.isInteger(num)) {
        return num.toFixed(1); // 1 -> 1.0
    }
    return num.toString();
}

function escapeJsonString(str) {
    return str
        .replace(/\\/g, '\\\\')
        .replace(/"/g, '\\"')
        .replace(/\n/g, '\\n')
        .replace(/\r/g, '\\r')
        .replace(/\t/g, '\\t');
}

async function saveMetadataFromModal() {
    if (!currentEditorFilePath || !currentEditorData) {
        alert('No file to save.');
        return;
    }
    
    // Collect form data
    collectFormDataFromModal();
    
    // Normalize properties to { type, value } so apply_metadata.py accepts the file
    normalizePropertiesForApply(currentEditorData, currentEditorTypeMap);
    
    // Use custom stringifier to preserve float types
    const content = customStringify(currentEditorData, currentEditorTypeMap, 2);
    
    try {
        const response = await fetch(`${METADATA_API_BASE}/files/write`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                path: currentEditorFilePath,
                content: content
            })
        });
        
        const data = await response.json();
        
        if (data.success) {
            closeMetadataEditorModal();
            
            const statusDiv = document.getElementById('editorStatus');
            statusDiv.className = 'metadata-status success';
            statusDiv.innerHTML = `✓ Saved successfully`;
            statusDiv.style.display = 'block';
            
            setTimeout(() => {
                statusDiv.style.display = 'none';
            }, 2000);
        } else {
            throw new Error(data.error);
        }
    } catch (e) {
        alert(`Error saving: ${e.message}`);
    }
}

function addArrayItem(inputId) {
    const container = document.getElementById(inputId);
    const items = container.querySelectorAll('.array-item');
    const newIndex = items.length;
    
    const newItem = document.createElement('div');
    newItem.className = 'array-item';
    newItem.innerHTML = `
        <input type="text" value="" data-index="${newIndex}">
        <button type="button" class="btn-remove" onclick="removeArrayItem('${inputId}', ${newIndex})">✕</button>
    `;
    
    container.insertBefore(newItem, container.querySelector('.btn-add-item'));
}

function removeArrayItem(inputId, index) {
    const container = document.getElementById(inputId);
    const items = container.querySelectorAll('.array-item');
    if (items[index]) {
        items[index].remove();
        // Re-index remaining items
        container.querySelectorAll('.array-item').forEach((item, i) => {
            item.querySelector('input').dataset.index = i;
            item.querySelector('.btn-remove').setAttribute('onclick', `removeArrayItem('${inputId}', ${i})`);
        });
    }
}

async function saveMetadataFile() {
    // This function is no longer used - saving happens via the modal
    // Keeping for compatibility
    if (currentEditorData && currentEditorFilePath) {
        openMetadataEditorModal();
    }
}

function useEditorFileForApply() {
    if (!currentEditorFilePath) {
        alert('No file loaded in editor. Create or load a template first.');
        return;
    }
    
    document.getElementById('metadataApplyInput').value = currentEditorFilePath;
    saveMetadataState();
}

// Make functions global for onclick handlers
window.browseMetadataCreateOutput = browseMetadataCreateOutput;
window.browseMetadataApplyInput = browseMetadataApplyInput;
window.browseMetadataApplyOutput = browseMetadataApplyOutput;
window.createMetadata = createMetadata;
window.applyMetadata = applyMetadata;
window.closeMetadataFileBrowser = closeMetadataFileBrowser;
window.createMetadataFolder = createMetadataFolder;
window.selectFromMetadataFileBrowser = selectFromMetadataFileBrowser;
window.loadMetadataFile = loadMetadataFile;
window.saveMetadataFile = saveMetadataFile;
window.useEditorFileForApply = useEditorFileForApply;
window.openMetadataEditorModal = openMetadataEditorModal;
window.closeMetadataEditorModal = closeMetadataEditorModal;
window.saveMetadataFromModal = saveMetadataFromModal;
window.addArrayItem = addArrayItem;
window.removeArrayItem = removeArrayItem;
