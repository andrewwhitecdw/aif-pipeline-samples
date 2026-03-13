// SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
// SPDX-License-Identifier: MIT
// ============================================================================
// AIF Asset Processor - Main Application
// ============================================================================

class PresetFactory {
    constructor() {
        this.preset = [];
        this.selectedProcessorIndex = null;
        this.expandedIndex = null;
        this.currentFilter = 'all';
        this.searchTerm = '';

        this.init();
    }

    init() {
        this.renderLibrary();
        this.renderCategoryFilters();
        this.setupEventListeners();
        this.updatePresetCount();
    }

    // ========================================================================
    // Rendering
    // ========================================================================

    renderLibrary() {
        const libraryContent = document.getElementById('libraryContent');
        libraryContent.innerHTML = '';

        // Filter processors
        const processors = Object.entries(PROCESSORS).filter(([key, proc]) => {
            // Category filter
            if (this.currentFilter !== 'all' && proc.category !== this.currentFilter) {
                return false;
            }

            // Search filter
            if (this.searchTerm) {
                const searchLower = this.searchTerm.toLowerCase();
                return proc.name.toLowerCase().includes(searchLower) ||
                       proc.description.toLowerCase().includes(searchLower) ||
                       proc.category.toLowerCase().includes(searchLower);
            }

            return true;
        });

        if (processors.length === 0) {
            libraryContent.innerHTML = `
                <div class="empty-state">
                    <p>No processors found</p>
                </div>
            `;
            return;
        }

        processors.forEach(([key, processor]) => {
            const card = this.createProcessorCard(processor, key, true);
            libraryContent.appendChild(card);
        });
    }

    renderCategoryFilters() {
        const filterContainer = document.querySelector('.category-filter');

        // Keep the "All" button
        filterContainer.innerHTML = '<button class="filter-btn active" data-category="all">All</button>';

        // Add category buttons
        CATEGORIES.forEach(cat => {
            const btn = document.createElement('button');
            btn.className = 'filter-btn';
            btn.dataset.category = cat.id;
            btn.textContent = `${cat.icon} ${cat.id}`;
            filterContainer.appendChild(btn);
        });
    }

    renderPreset() {
        const presetContent = document.getElementById('presetContent');

        if (this.preset.length === 0) {
            presetContent.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">🎨</div>
                    <h3>Build Your Preset</h3>
                    <p>Drag processors from the library to create your custom preset</p>
                    <p class="hint">Processors will execute in the order they appear</p>
                </div>
            `;
            return;
        }

        presetContent.innerHTML = '';
        this.preset.forEach((processor, index) => {
            const card = this.createProcessorCard(processor.definition, processor.key, false, index);
            presetContent.appendChild(card);
        });

        this.updatePresetCount();
    }

    createProcessorCard(processor, key, isLibrary, index = null) {
        const card = document.createElement('div');
        const isExpanded = !isLibrary && index === this.expandedIndex;
        card.className = `processor-card${!isLibrary && !isExpanded ? ' collapsed' : ''}`;
        card.draggable = true;
        card.dataset.key = key;

        if (!isLibrary) {
            card.dataset.index = index;
            card.style.borderLeftColor = processor.color;
        }

        if (isLibrary) {
            card.title = processor.description;
        }

        const categoryDef = CATEGORIES.find(c => c.id === processor.category);
        const icon = categoryDef ? categoryDef.icon : '📦';

        card.innerHTML = `
            <div class="card-header">
                <div class="card-icon">${icon}</div>
                <div class="card-title">
                    <h3>${processor.name}</h3>
                    <span class="card-category" style="background: ${processor.color}20; color: ${processor.color}">
                        ${processor.category}
                    </span>
                </div>
                ${!isLibrary ? '<div class="card-chevron">&#9654;</div>' : ''}
            </div>
            <div class="card-description" title="${processor.description}">${processor.description}</div>
            ${!isLibrary ? `
                <div class="card-actions">
                    <button class="edit-btn" data-index="${index}">⚙️ Configure</button>
                    <button class="duplicate-btn" data-index="${index}">📋 Duplicate</button>
                    <button class="delete-btn" data-index="${index}">🗑️ Remove</button>
                </div>
                <div class="card-order">${index + 1}</div>
            ` : ''}
        `;

        // Drag events
        card.addEventListener('dragstart', (e) => this.handleDragStart(e, isLibrary, key, index));
        card.addEventListener('dragend', (e) => this.handleDragEnd(e));

        if (!isLibrary) {
            card.addEventListener('dragover', (e) => this.handleDragOver(e));
            card.addEventListener('drop', (e) => this.handleDrop(e, index));

            // Accordion toggle on header click
            card.querySelector('.card-header').addEventListener('click', (e) => {
                if (e.target.closest('.card-actions')) return;
                this.expandedIndex = (this.expandedIndex === index) ? null : index;
                this.renderPreset();
            });
        }

        // Button events for preset cards
        if (!isLibrary) {
            card.querySelector('.edit-btn').addEventListener('click', (e) => {
                e.stopPropagation();
                this.editProcessor(index);
            });
            card.querySelector('.duplicate-btn').addEventListener('click', (e) => {
                e.stopPropagation();
                this.duplicateProcessor(index);
            });
            card.querySelector('.delete-btn').addEventListener('click', (e) => {
                e.stopPropagation();
                this.deleteProcessor(index);
            });
        }

        return card;
    }

    // ========================================================================
    // Drag and Drop
    // ========================================================================

    handleDragStart(e, isLibrary, key, index) {
        e.target.classList.add('dragging');
        e.dataTransfer.effectAllowed = 'copy';

        const dragData = {
            isLibrary,
            key,
            index
        };

        e.dataTransfer.setData('text/plain', JSON.stringify(dragData));
    }

    handleDragEnd(e) {
        e.target.classList.remove('dragging');
        document.querySelectorAll('.drag-over').forEach(el => el.classList.remove('drag-over'));
    }

    handleDragOver(e) {
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';

        const target = e.target.closest('.processor-card');
        if (target) {
            target.classList.add('drag-over');
        }
    }

    handleDrop(e, targetIndex) {
        e.preventDefault();
        e.stopPropagation();

        const target = e.target.closest('.processor-card');
        if (target) {
            target.classList.remove('drag-over');
        }

        const dragData = JSON.parse(e.dataTransfer.getData('text/plain'));

        if (dragData.isLibrary) {
            // Adding from library
            this.addProcessorToPreset(dragData.key, targetIndex);
        } else {
            // Reordering within preset
            this.reorderProcessor(dragData.index, targetIndex);
        }
    }

    // Also handle drop on empty preset area or below existing cards
    setupPresetDropZone() {
        const presetContent = document.getElementById('presetContent');

        presetContent.addEventListener('dragover', (e) => {
            // Allow dropping anywhere in the preset area
            e.preventDefault();
            e.dataTransfer.dropEffect = 'copy';
        });

        presetContent.addEventListener('drop', (e) => {
            // Only handle drops on the empty area (not on cards)
            if (!e.target.closest('.processor-card')) {
                e.preventDefault();
                const dragData = JSON.parse(e.dataTransfer.getData('text/plain'));
                if (dragData.isLibrary) {
                    // Add to the end of the preset
                    this.addProcessorToPreset(dragData.key, null);
                } else if (dragData.index !== undefined) {
                    // Reordering - move to end
                    this.reorderProcessor(dragData.index, this.preset.length - 1);
                }
            }
        });
    }

    // ========================================================================
    // Preset Management
    // ========================================================================

    addProcessorToPreset(key, position = null) {
        const definition = PROCESSORS[key];
        if (!definition) return;

        const parameters = {};
        Object.entries(definition.parameters).forEach(([paramKey, paramDef]) => {
            parameters[paramKey] = paramDef.default;
        });

        const processor = {
            key,
            definition,
            parameters
        };

        if (position === null || position >= this.preset.length) {
            this.preset.push(processor);
        } else {
            this.preset.splice(position, 0, processor);
            if (this.expandedIndex !== null && this.expandedIndex >= position) {
                this.expandedIndex++;
            }
        }

        this.renderPreset();
    }

    reorderProcessor(fromIndex, toIndex) {
        if (fromIndex === toIndex) return;

        const wasExpanded = this.expandedIndex === fromIndex;
        const processor = this.preset[fromIndex];
        this.preset.splice(fromIndex, 1);

        if (fromIndex < toIndex) {
            toIndex--;
        }

        this.preset.splice(toIndex, 0, processor);

        if (this.selectedProcessorIndex === fromIndex) {
            this.selectedProcessorIndex = toIndex;
        }

        if (wasExpanded) {
            this.expandedIndex = toIndex;
        } else {
            this.expandedIndex = null;
        }

        this.renderPreset();
    }

    duplicateProcessor(index) {
        const original = this.preset[index];
        const duplicate = {
            key: original.key,
            definition: original.definition,
            parameters: JSON.parse(JSON.stringify(original.parameters))
        };
        if (original.originalPython) {
            duplicate.originalPython = original.originalPython;
        }
        this.preset.splice(index + 1, 0, duplicate);

        if (this.expandedIndex !== null && this.expandedIndex > index) {
            this.expandedIndex++;
        }

        this.renderPreset();
    }

    deleteProcessor(index) {
        this.preset.splice(index, 1);

        if (this.selectedProcessorIndex === index) {
            this.selectedProcessorIndex = null;
            this.closeParameterEditor();
        } else if (this.selectedProcessorIndex > index) {
            this.selectedProcessorIndex--;
        }

        if (this.expandedIndex === index) {
            this.expandedIndex = null;
        } else if (this.expandedIndex !== null && this.expandedIndex > index) {
            this.expandedIndex--;
        }

        this.renderPreset();
    }

    editProcessor(index) {
        this.selectedProcessorIndex = index;
        this.expandedIndex = index;
        this.renderPreset();
        this.renderParameterEditor();
    }

    updatePresetCount() {
        document.getElementById('processorCount').textContent =
            `${this.preset.length} processor${this.preset.length !== 1 ? 's' : ''}`;
    }

    // ========================================================================
    // Parameter Editor
    // ========================================================================

    renderParameterEditor() {
        const editorContent = document.getElementById('editorContent');

        if (this.selectedProcessorIndex === null) {
            editorContent.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">👈</div>
                    <p>Select a processor to edit its parameters</p>
                </div>
            `;
            return;
        }

        const processor = this.preset[this.selectedProcessorIndex];
        const { definition, parameters } = processor;

        let html = `
            <h3 style="margin-bottom: 1rem; color: var(--dark);">${definition.name}</h3>
            <p style="margin-bottom: 1.5rem; font-size: 0.875rem; color: var(--gray);">${definition.description}</p>
        `;

        // Render parameter inputs
        Object.entries(definition.parameters).forEach(([key, paramDef]) => {
            html += this.createParameterInput(key, paramDef, parameters[key]);
        });

        // For custom Python scripts only (not library processors with pythonFile)
        if (!definition.pythonFile && definition.pythonCode !== undefined) {
            html += `
                <div class="param-group">
                    <button class="btn btn-secondary" id="loadPythonFileBtn" style="width: 100%;">
                        📂 Load Python File
                    </button>
                </div>
            `;
        }

        editorContent.innerHTML = html;

        // Setup input change listeners
        this.setupParameterListeners();
    }

    createParameterInput(key, paramDef, value) {
        const { type, label, description } = paramDef;

        let inputHtml = '';

        switch (type) {
            case 'number':
            case 'float':
            case 'int':
                inputHtml = `
                    <input type="number"
                           class="param-input"
                           data-param="${key}"
                           value="${value}"
                           step="${type === 'int' ? '1' : 'any'}">
                `;
                break;

            case 'string':
                inputHtml = `
                    <input type="text"
                           class="param-input"
                           data-param="${key}"
                           value="${value}">
                `;
                break;

            case 'boolean':
                inputHtml = `
                    <label class="param-checkbox">
                        <input type="checkbox"
                               data-param="${key}"
                               ${value ? 'checked' : ''}>
                        <span>${label}</span>
                    </label>
                `;
                break;

            case 'select':
                inputHtml = `
                    <select class="param-select" data-param="${key}">
                        ${paramDef.options.map(opt => `
                            <option value="${opt.value}" ${value === opt.value ? 'selected' : ''}>
                                ${opt.label}
                            </option>
                        `).join('')}
                    </select>
                `;
                break;

            case 'array':
                const arrayValues = Array.isArray(value) ? value : [];
                inputHtml = `
                    <div class="param-array" data-param="${key}">
                        ${arrayValues.map((item, index) => `
                            <div class="param-array-item">
                                <input type="text" value="${item}" data-index="${index}">
                                <button class="remove-array-item" data-index="${index}">✕</button>
                            </div>
                        `).join('')}
                        <button class="add-array-btn">+ Add Item</button>
                    </div>
                `;
                break;

            case 'textarea':
                inputHtml = `
                    <textarea class="param-textarea"
                              data-param="${key}"
                              placeholder="Enter Python code...">${value}</textarea>
                `;
                break;
        }

        if (type === 'boolean') {
            return `
                <div class="param-group">
                    ${inputHtml}
                    ${description ? `<div class="param-description">${description}</div>` : ''}
                </div>
            `;
        }

        return `
            <div class="param-group">
                <label class="param-label">${label}</label>
                ${description ? `<div class="param-description">${description}</div>` : ''}
                ${inputHtml}
            </div>
        `;
    }

    setupParameterListeners() {
        const editorContent = document.getElementById('editorContent');

        // Simple inputs
        editorContent.querySelectorAll('.param-input, .param-select, .param-textarea').forEach(input => {
            input.addEventListener('change', (e) => {
                this.updateParameter(e.target.dataset.param, e.target.value);
            });
        });

        // Checkboxes
        editorContent.querySelectorAll('input[type="checkbox"]').forEach(input => {
            input.addEventListener('change', (e) => {
                this.updateParameter(e.target.dataset.param, e.target.checked);
            });
        });

        // Array inputs
        editorContent.querySelectorAll('.param-array').forEach(arrayContainer => {
            const paramKey = arrayContainer.dataset.param;

            // Array item changes
            arrayContainer.querySelectorAll('.param-array-item input').forEach(input => {
                input.addEventListener('change', (e) => {
                    this.updateArrayItem(paramKey, parseInt(e.target.dataset.index), e.target.value);
                });
            });

            // Remove item
            arrayContainer.querySelectorAll('.remove-array-item').forEach(btn => {
                btn.addEventListener('click', (e) => {
                    this.removeArrayItem(paramKey, parseInt(e.target.dataset.index));
                });
            });

            // Add item
            arrayContainer.querySelector('.add-array-btn').addEventListener('click', () => {
                this.addArrayItem(paramKey);
            });
        });

        // Python file loader
        const loadPythonBtn = document.getElementById('loadPythonFileBtn');
        if (loadPythonBtn) {
            loadPythonBtn.addEventListener('click', () => {
                document.getElementById('loadPythonInput').click();
            });
        }
    }

    updateParameter(key, value) {
        if (this.selectedProcessorIndex === null) return;

        const processor = this.preset[this.selectedProcessorIndex];
        const paramDef = processor.definition.parameters[key];

        // Type conversion
        if (paramDef.type === 'number' || paramDef.type === 'float' || paramDef.type === 'int') {
            value = paramDef.type === 'int' ? parseInt(value, 10) : parseFloat(value);
        } else if (paramDef.type === 'select' && paramDef.options) {
            // Select values come as strings from HTML — convert to match
            // the original option value type (number or string)
            const matchingOpt = paramDef.options.find(
                opt => String(opt.value) === String(value)
            );
            if (matchingOpt !== undefined) {
                value = matchingOpt.value;  // Use the original typed value
            }
        }

        processor.parameters[key] = value;
        if (processor.definition.pythonFile) {
            delete processor.originalPython;
        }
    }

    updateArrayItem(paramKey, index, value) {
        if (this.selectedProcessorIndex === null) return;

        const processor = this.preset[this.selectedProcessorIndex];
        if (!Array.isArray(processor.parameters[paramKey])) {
            processor.parameters[paramKey] = [];
        }
        processor.parameters[paramKey][index] = value;
        if (processor.definition.pythonFile) delete processor.originalPython;
    }

    addArrayItem(paramKey) {
        if (this.selectedProcessorIndex === null) return;

        const processor = this.preset[this.selectedProcessorIndex];
        if (!Array.isArray(processor.parameters[paramKey])) {
            processor.parameters[paramKey] = [];
        }
        processor.parameters[paramKey].push('');
        if (processor.definition.pythonFile) delete processor.originalPython;
        this.renderParameterEditor();
    }

    removeArrayItem(paramKey, index) {
        if (this.selectedProcessorIndex === null) return;

        const processor = this.preset[this.selectedProcessorIndex];
        if (Array.isArray(processor.parameters[paramKey])) {
            processor.parameters[paramKey].splice(index, 1);
            if (processor.definition.pythonFile) delete processor.originalPython;
            this.renderParameterEditor();
        }
    }

    closeParameterEditor() {
        this.selectedProcessorIndex = null;
        this.renderParameterEditor();
    }

    // ========================================================================
    // Save/Load Preset
    // ========================================================================

    async savePreset() {
        if (this.preset.length === 0) {
            alert('Cannot save an empty preset. Add at least one processor.');
            return;
        }

        showSavePresetBrowser();
    }

    async generatePresetJSON() {
        const operations = [];

        for (const processor of this.preset) {
            const { definition, parameters } = processor;

            if (definition.operation === 'pythonScript') {
                if (processor.originalPython) {
                    operations.push({
                        operation: 'pythonScript',
                        python: processor.originalPython
                    });
                } else {
                    let pythonCode = '';

                    if (definition.pythonFile) {
                        pythonCode = await this.loadPythonLibraryFile(definition.pythonFile, parameters);
                    } else if (parameters.code) {
                        pythonCode = parameters.code;
                    }

                    if (pythonCode) {
                        operations.push({
                            operation: 'pythonScript',
                            python: btoa(pythonCode)
                        });
                    }
                }
            } else {
                // Built-in processor — coerce parameter types before saving
                const coerced = {};
                const floatKeys = new Set();
                for (const [key, val] of Object.entries(parameters)) {
                    const paramDef = definition.parameters[key];
                    if (paramDef && (paramDef.type === 'float' || paramDef.type === 'number')) {
                        coerced[key] = parseFloat(val);
                        if (isNaN(coerced[key])) coerced[key] = paramDef.default || 0;
                        const isFloat = paramDef.type === 'float' ||
                            (paramDef.type === 'number' && String(paramDef.default).includes('.'));
                        if (isFloat) floatKeys.add(key);
                    } else if (paramDef && paramDef.type === 'int') {
                        coerced[key] = parseInt(val, 10);
                        if (isNaN(coerced[key])) coerced[key] = paramDef.default || 0;
                    } else if (paramDef && paramDef.type === 'select' && paramDef.options) {
                        const match = paramDef.options.find(opt => String(opt.value) === String(val));
                        coerced[key] = match !== undefined ? match.value : val;
                    } else {
                        coerced[key] = val;
                    }
                }

                const operation = {
                    operation: definition.operation,
                    ...coerced
                };
                operations.push(operation);
                if (floatKeys.size > 0) {
                    if (!this._presetFloatKeys) this._presetFloatKeys = [];
                    this._presetFloatKeys.push({ opIndex: operations.length - 1, keys: floatKeys });
                }
            }
        }

        let json = JSON.stringify(operations, null, 4);

        // Post-process: ensure float-typed values have decimal points
        if (this._presetFloatKeys) {
            for (const { keys } of this._presetFloatKeys) {
                for (const key of keys) {
                    const re = new RegExp(`("${key}":\\s*)(-?\\d+)(\\s*[,\\n}])`, 'g');
                    json = json.replace(re, (m, pre, num, post) => `${pre}${num}.0${post}`);
                }
            }
            this._presetFloatKeys = null;
        }

        return json + '\n';
    }

    async loadPythonLibraryFile(filename, parameters) {
        // Generate Python code that loads the library file
        // This is the pattern used in the presets
        const code = `
import os

lib_path = os.path.join(os.environ["AIF_PIPELINE_SAMPLES_ROOT"], "so", "generic", "lib")
script_file = os.path.join(lib_path, "${filename}")

# Load and execute the library script
exec(compile(open(script_file).read(), script_file, 'exec'))

# Call the main function with parameters if needed
${this.generatePythonFunctionCall(filename, parameters)}
`;
        return code;
    }

    generatePythonFunctionCall(filename, parameters) {
        // Map filenames to their main function calls
        const functionMap = {
            'remove_coinciding_meshes.py': 'remove_coinciding_meshes',
            'validate_fix_material_binding_api.py': 'validate_and_fix_material_binding_apis',
            'deduplicate_hierarchies_by_display_name.py': 'process_duplicate_hierarchies',
            'split_non_composed_by_geom_subsets.py': 'split_non_composed_by_geom_subsets',
            'material_replacement.py': 'replace_materials',
            'transform_stage.py': 'transform_stage',
            'set_forward.py': 'set_forward',
            'add_layers.py': 'add_layers'
        };

        const funcName = functionMap[filename];
        if (!funcName) return '# Function call not specified';

        // Build parameter string
        const params = Object.entries(parameters)
            .filter(([key, value]) => value !== '' && value !== null && value !== undefined)
            .map(([key, value]) => {
                if (typeof value === 'string') {
                    return `${key}="${value}"`;
                } else if (typeof value === 'boolean') {
                    return `${key}=${value ? 'True' : 'False'}`;
                } else if (Array.isArray(value)) {
                    const items = value.map(v => `"${v}"`).join(', ');
                    return `${key}=[${items}]`;
                } else {
                    return `${key}=${value}`;
                }
            })
            .join(', ');

        return `${funcName}(${params})`;
    }

    loadPreset() {
        document.getElementById('loadPresetInput').click();
    }

    async handleLoadPreset(file) {
        try {
            const text = await file.text();
            const operations = JSON.parse(text);

            if (!Array.isArray(operations)) {
                alert('Invalid preset format: expected array of operations');
                return;
            }

            this.preset = [];
            this.selectedProcessorIndex = null;

            // Parse operations
            for (const op of operations) {
                if (op.operation === 'pythonScript') {
                    // Python script - decode and create custom processor
                    const pythonCode = atob(op.python);

                    // Try to match with known library processors
                    let matched = false;
                    for (const [key, def] of Object.entries(PROCESSORS)) {
                        if (def.operation === 'pythonScript' && def.pythonFile) {
                            if (pythonCode.includes(def.pythonFile)) {
                                this.addProcessorToPreset(key);
                                const lastIndex = this.preset.length - 1;
                                this.preset[lastIndex].originalPython = op.python;
                                matched = true;
                                break;
                            }
                        }
                    }

                    if (!matched) {
                        // Custom Python code
                        this.addProcessorToPreset('python_custom');
                        const lastIndex = this.preset.length - 1;
                        this.preset[lastIndex].parameters.code = pythonCode;
                    }
                } else {
                    // Built-in processor - find matching definition
                    const matchingKey = Object.keys(PROCESSORS).find(key =>
                        PROCESSORS[key].operation === op.operation &&
                        PROCESSORS[key].operation !== 'pythonScript'
                    );

                    if (matchingKey) {
                        this.addProcessorToPreset(matchingKey);
                        const lastIndex = this.preset.length - 1;

                        // Copy parameters
                        const { operation, ...params } = op;
                        this.preset[lastIndex].parameters = { ...params };
                    }
                }
            }

            this.renderPreset();
            this.closeParameterEditor();

        } catch (error) {
            console.error('Error loading preset:', error);
            alert(`Error loading preset: ${error.message}`);
        }
    }

    async handleLoadPythonFile(file) {
        if (this.selectedProcessorIndex === null) return;

        try {
            const text = await file.text();
            const processor = this.preset[this.selectedProcessorIndex];

            if (processor.definition.parameters.code) {
                processor.parameters.code = text;
                this.renderParameterEditor();
            }
        } catch (error) {
            console.error('Error loading Python file:', error);
            alert(`Error loading Python file: ${error.message}`);
        }
    }

    clearPreset() {
        if (this.preset.length === 0) return;

        if (confirm('Are you sure you want to clear the entire preset?')) {
            this.preset = [];
            this.selectedProcessorIndex = null;
            this.renderPreset();
            this.closeParameterEditor();
        }
    }

    // ========================================================================
    // Event Listeners
    // ========================================================================

    setupEventListeners() {
        // Header buttons
        document.getElementById('savePresetBtn').addEventListener('click', () => this.savePreset());
        document.getElementById('loadPresetBtn').addEventListener('click', () => this.loadPreset());
        document.getElementById('clearPresetBtn').addEventListener('click', () => this.clearPreset());

        // Editor close button
        document.getElementById('closeEditorBtn').addEventListener('click', () => this.closeParameterEditor());

        // Search
        document.getElementById('searchProcessors').addEventListener('input', (e) => {
            this.searchTerm = e.target.value;
            this.renderLibrary();
        });

        // Category filters
        document.querySelectorAll('.filter-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                this.currentFilter = e.target.dataset.category;
                this.renderLibrary();
            });
        });

        // File inputs
        document.getElementById('loadPresetInput').addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                this.handleLoadPreset(e.target.files[0]);
            }
            e.target.value = '';
        });

        document.getElementById('loadPythonInput').addEventListener('change', (e) => {
            if (e.target.files.length > 0) {
                this.handleLoadPythonFile(e.target.files[0]);
            }
            e.target.value = '';
        });

        // Preset drop zone
        this.setupPresetDropZone();
    }
}

// ============================================================================
// Resizable Library Panel
// ============================================================================

function setupLibraryResize() {
    const handle = document.getElementById('libraryResizeHandle');
    const library = document.querySelector('.library-panel');
    if (!handle || !library) return;

    const STORAGE_KEY = 'aif-library-panel-width';

    // Restore saved width
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) {
        library.style.width = saved + 'px';
    }

    let startX = 0;
    let startWidth = 0;

    function onMouseDown(e) {
        e.preventDefault();
        startX = e.clientX;
        startWidth = library.getBoundingClientRect().width;
        handle.classList.add('dragging');
        document.addEventListener('mousemove', onMouseMove);
        document.addEventListener('mouseup', onMouseUp);
        document.body.style.cursor = 'col-resize';
        document.body.style.userSelect = 'none';
    }

    function onMouseMove(e) {
        const delta = e.clientX - startX;
        const newWidth = Math.max(240, Math.min(startWidth + delta, window.innerWidth * 0.6));
        library.style.width = newWidth + 'px';
    }

    function onMouseUp() {
        handle.classList.remove('dragging');
        document.removeEventListener('mousemove', onMouseMove);
        document.removeEventListener('mouseup', onMouseUp);
        document.body.style.cursor = '';
        document.body.style.userSelect = '';
        // Persist width
        localStorage.setItem(STORAGE_KEY, Math.round(library.getBoundingClientRect().width));
    }

    handle.addEventListener('mousedown', onMouseDown);
}

// ============================================================================
// Save Preset File Browser
// ============================================================================

const PRESET_LAST_SAVE_PATH_KEY = 'aif-preset-last-save-path';
const PRESET_API_BASE = '';

async function showSavePresetBrowser() {
    const modal = document.createElement('div');
    modal.className = 'modal';
    modal.style.display = 'block';

    modal.innerHTML = `
        <div class="modal-content">
            <div class="modal-header">
                <h2>💾 Save Preset</h2>
                <button class="btn-icon modal-close" onclick="closeSavePresetBrowser()">✕</button>
            </div>
            <div class="modal-body">
                <div style="margin-bottom: 1rem;">
                    <label style="font-size: 0.875rem; color: var(--gray); margin-bottom: 0.35rem; display: block;">Filename:</label>
                    <div style="display: flex; gap: 0.5rem; align-items: center;">
                        <input type="text" id="savePresetFilename" class="path-input" placeholder="my_preset" value="custom_preset" style="flex: 1;">
                        <span style="color: var(--gray); font-weight: 600;">.json</span>
                    </div>
                </div>
                <div class="file-browser-path">
                    <label style="font-size: 0.875rem; color: var(--gray); margin-bottom: 0.35rem; display: block;">Save to:</label>
                    <div style="display: flex; gap: 0.5rem;">
                        <input type="text" id="savePresetBrowserPath" class="path-input" style="flex: 1;"
                               onkeydown="if(event.key==='Enter'){loadSavePresetBrowser(this.value);}">
                        <button class="btn btn-secondary" onclick="loadSavePresetBrowser(document.getElementById('savePresetBrowserPath').value)">Go</button>
                    </div>
                </div>
                <div style="margin-top: 0.75rem; margin-bottom: 0.75rem;">
                    <button class="btn btn-secondary" onclick="createSavePresetBrowserFolder()">
                        📁 New Folder
                    </button>
                </div>
                <div class="file-browser-list" id="savePresetBrowserList">
                    <div class="loading">Loading...</div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeSavePresetBrowser()">Cancel</button>
                <button class="btn btn-primary" id="savePresetConfirmBtn" onclick="confirmSavePreset()">💾 Save</button>
            </div>
        </div>
    `;

    document.body.appendChild(modal);
    window.savePresetModal = modal;

    // Focus the filename input
    setTimeout(() => {
        const input = document.getElementById('savePresetFilename');
        if (input) { input.focus(); input.select(); }
    }, 100);

    // Load initial directory
    const lastPath = localStorage.getItem(PRESET_LAST_SAVE_PATH_KEY);
    await loadSavePresetBrowser(lastPath || null);
}

function closeSavePresetBrowser() {
    if (window.savePresetModal) {
        window.savePresetModal.remove();
        window.savePresetModal = null;
    }
}

async function loadSavePresetBrowser(path) {
    const listDiv = document.getElementById('savePresetBrowserList');
    listDiv.innerHTML = '<div class="loading">Loading...</div>';

    try {
        const response = await fetch(`${PRESET_API_BASE}/api/files/browse`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path, mode: 'both', extensions: ['.json'] })
        });
        const data = await response.json();

        if (!data.success) {
            listDiv.innerHTML = `<div class="error">Error: ${data.error}</div>`;
            return;
        }

        window._savePresetCurrentPath = data.currentPath;
        document.getElementById('savePresetBrowserPath').value = data.currentPath;
        localStorage.setItem(PRESET_LAST_SAVE_PATH_KEY, data.currentPath);

        let html = '';
        for (const item of data.items) {
            if (item.type === 'directory') {
                const icon = item.isParent ? '⬆️' : (item.isDrive ? '💻' : '📁');
                const name = item.isParent ? (item.isDriveSelector ? item.name : '..') : item.name;
                const escapedPath = item.path.replace(/\\/g, '\\\\').replace(/'/g, "\\'");
                html += `
                    <div class="file-browser-item" onclick="loadSavePresetBrowser('${escapedPath}')">
                        <span class="file-browser-icon">${icon}</span>
                        <span class="file-browser-name">${name}</span>
                    </div>
                `;
            } else if (item.type === 'file' && item.name.endsWith('.json')) {
                // Show existing .json files so user can see what's already there
                html += `
                    <div class="file-browser-item file-item-dimmed" onclick="prefillSavePresetFilename('${item.name.replace(/'/g, "\\'")}')" title="Click to overwrite this file">
                        <span class="file-browser-icon">📄</span>
                        <span class="file-browser-name">${item.name}</span>
                    </div>
                `;
            }
        }

        listDiv.innerHTML = html || '<div class="empty">Empty folder</div>';
    } catch (e) {
        listDiv.innerHTML = `<div class="error">Error: ${e.message}</div>`;
    }
}

function prefillSavePresetFilename(filename) {
    const input = document.getElementById('savePresetFilename');
    if (input) {
        // Strip .json extension for the input
        input.value = filename.replace(/\.json$/i, '');
        input.focus();
        input.select();
    }
}

async function createSavePresetBrowserFolder() {
    const currentPath = window._savePresetCurrentPath;
    if (!currentPath) return;

    const folderName = prompt('New folder name:');
    if (!folderName || !folderName.trim()) return;

    try {
        const resp = await fetch(`${PRESET_API_BASE}/api/files/mkdir`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: currentPath, name: folderName.trim() })
        });
        const data = await resp.json();
        if (data.success) {
            await loadSavePresetBrowser(currentPath);
        } else {
            alert('Failed to create folder: ' + (data.error || 'Unknown error'));
        }
    } catch (e) {
        alert('Error creating folder: ' + e.message);
    }
}

async function confirmSavePreset() {
    const filenameInput = document.getElementById('savePresetFilename');
    const saveDir = window._savePresetCurrentPath;

    if (!filenameInput || !saveDir) return;

    let filename = filenameInput.value.trim();
    if (!filename) {
        alert('Please enter a filename.');
        filenameInput.focus();
        return;
    }

    // Ensure .json extension
    if (!filename.toLowerCase().endsWith('.json')) {
        filename += '.json';
    }

    const fullPath = saveDir.replace(/[\/\\]{1,500}$/, '') + '/' + filename;

    // Generate preset JSON
    const presetJSON = await window.presetFactory.generatePresetJSON();

    // Save via backend
    const btn = document.getElementById('savePresetConfirmBtn');
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = 'Saving...';

    try {
        const resp = await fetch(`${PRESET_API_BASE}/api/files/write`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ path: fullPath, content: presetJSON })
        });
        const data = await resp.json();

        if (data.success) {
            btn.textContent = '✓ Saved!';
            setTimeout(() => closeSavePresetBrowser(), 800);
        } else {
            alert('Failed to save: ' + (data.error || 'Unknown error'));
            btn.textContent = origText;
            btn.disabled = false;
        }
    } catch (e) {
        alert('Error saving preset: ' + e.message);
        btn.textContent = origText;
        btn.disabled = false;
    }
}

// Export save preset browser functions
window.showSavePresetBrowser = showSavePresetBrowser;
window.closeSavePresetBrowser = closeSavePresetBrowser;
window.loadSavePresetBrowser = loadSavePresetBrowser;
window.prefillSavePresetFilename = prefillSavePresetFilename;
window.createSavePresetBrowserFolder = createSavePresetBrowserFolder;
window.confirmSavePreset = confirmSavePreset;

// ============================================================================
// Initialize Application
// ============================================================================

document.addEventListener('DOMContentLoaded', () => {
    window.presetFactory = new PresetFactory();
    setupLibraryResize();
});
