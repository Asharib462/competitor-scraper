// Configuration
const API_BASE_URL = 'http://localhost:8001';

// DOM Elements
const searchForm = document.getElementById('searchForm');
const manufacturerSelect = document.getElementById('manufacturer');
const modelNumberInput = document.getElementById('modelNumber');
const autocompleteResults = document.getElementById('autocompleteResults');
const searchBtn = document.getElementById('searchBtn');
const resultsSection = document.getElementById('resultsSection');
const emptyState = document.getElementById('emptyState');
const errorState = document.getElementById('errorState');
const loadingState = document.getElementById('loadingState');
const resultsGrid = document.getElementById('resultsGrid');
const queryInfo = document.getElementById('queryInfo');
const resultsCount = document.getElementById('resultsCount');
const productModal = document.getElementById('productModal');

// State
let autocompleteTimeout = null;
let currentSearch = null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
});

function setupEventListeners() {
    // Form submission
    searchForm.addEventListener('submit', handleSearch);

    // Autocomplete
    modelNumberInput.addEventListener('input', handleAutocompleteInput);
    modelNumberInput.addEventListener('focus', handleAutocompleteInput);

    // Close autocomplete when clicking outside
    document.addEventListener('click', (e) => {
        if (!e.target.closest('.autocomplete-wrapper')) {
            hideAutocomplete();
        }
    });

    // Modal close on background click
    productModal.addEventListener('click', (e) => {
        if (e.target === productModal) {
            closeModal();
        }
    });
}

// Autocomplete functionality
function handleAutocompleteInput(e) {
    const query = e.target.value.trim();
    const manufacturer = manufacturerSelect.value;

    // Clear existing timeout
    if (autocompleteTimeout) {
        clearTimeout(autocompleteTimeout);
    }

    // Hide autocomplete if query is too short
    if (query.length < 1) {
        hideAutocomplete();
        return;
    }

    // Debounce the API call
    autocompleteTimeout = setTimeout(() => {
        fetchAutocomplete(query, manufacturer);
    }, 300);
}

async function fetchAutocomplete(query, manufacturer) {
    try {
        let url = `${API_BASE_URL}/api/v1/products/autocomplete?q=${encodeURIComponent(query)}`;

        if (manufacturer) {
            url += `&manufacturer=${encodeURIComponent(manufacturer)}`;
        }

        const response = await fetch(url);

        if (!response.ok) {
            throw new Error('Autocomplete request failed');
        }

        const data = await response.json();
        displayAutocomplete(data.suggestions);
    } catch (error) {
        console.error('Autocomplete error:', error);
        hideAutocomplete();
    }
}

function displayAutocomplete(suggestions) {
    if (suggestions.length === 0) {
        hideAutocomplete();
        return;
    }

    autocompleteResults.innerHTML = suggestions.map(item => `
        <div class="autocomplete-item" onclick="selectAutocomplete('${escapeHtml(item.model_number)}', '${escapeHtml(item.manufacturer)}')">
            <div class="autocomplete-model">${escapeHtml(item.model_number)}</div>
            <div class="autocomplete-meta">${escapeHtml(item.manufacturer)}</div>
        </div>
    `).join('');

    autocompleteResults.classList.add('active');
}

function selectAutocomplete(modelNumber, manufacturer) {
    modelNumberInput.value = modelNumber;

    // Set manufacturer if it matches one of our options
    const manufacturerLower = manufacturer.toLowerCase();
    const option = Array.from(manufacturerSelect.options).find(opt =>
        opt.text.toLowerCase().includes(manufacturerLower)
    );

    if (option) {
        manufacturerSelect.value = option.value;
    }

    hideAutocomplete();

    // Focus on search button
    searchBtn.focus();
}

function hideAutocomplete() {
    autocompleteResults.classList.remove('active');
    autocompleteResults.innerHTML = '';
}

// Search functionality
async function handleSearch(e) {
    e.preventDefault();

    const manufacturer = manufacturerSelect.value;
    const modelNumber = modelNumberInput.value.trim();

    if (!modelNumber) {
        showError('Please enter a model number');
        return;
    }

    // Store current search
    currentSearch = { manufacturer, modelNumber };

    // Hide all states first, then show loading
    hideAllStates();
    showLoading();

    // Perform the search
    await performSearch(modelNumber);
}

// Extracted search logic that can be called from both form and image upload
async function performSearch(modelNumber) {
    try {
        // Use search-by-specs endpoint which handles model number search better
        const url = `${API_BASE_URL}/api/v1/products/search-by-specs?model_number=${encodeURIComponent(modelNumber)}`;

        const response = await fetch(url);

        if (!response.ok) {
            if (response.status === 404) {
                const errorData = await response.json();
                showEmpty(errorData.detail || 'Product not found');
                return;
            }
            throw new Error(`Search failed: ${response.statusText}`);
        }

        const data = await response.json();

        if (data.total_results === 0) {
            showEmpty(`No Danfoss equivalents found for ${modelNumber}`);
            return;
        }

        displayResults(data);

    } catch (error) {
        console.error('Search error:', error);
        showError(error.message || 'Failed to search for products. Please check the API is running.');
    } finally {
        hideLoading();
    }
}

function displayResults(data) {
    hideAllStates();

    // Check if this is a Danfoss direct search
    const isDanfossSearch = data.query.source === "Danfoss direct search";

    // Show query info
    const manufacturerName = manufacturerSelect.options[manufacturerSelect.selectedIndex].text;
    if (isDanfossSearch) {
        queryInfo.innerHTML = `
            Showing Danfoss product: <strong>${escapeHtml(data.query.model_number)}</strong>
        `;
    } else {
        queryInfo.innerHTML = `
            Showing Danfoss equivalents for: <strong>${escapeHtml(manufacturerName)} ${escapeHtml(data.query.model_number)}</strong>
        `;
    }

    // Show results count
    resultsCount.textContent = `Found ${data.total_results} matching product${data.total_results !== 1 ? 's' : ''}`;

    // Display results
    resultsGrid.innerHTML = data.danfoss_equivalents.map(item => createResultCard(item)).join('');

    // Populate competitor panel (only for competitor product searches, not Danfoss direct)
    if (currentSearch && !isDanfossSearch) {
        populateCompetitorPanel(currentSearch.manufacturer, currentSearch.modelNumber, data);
    } else {
        // Hide competitor panel for Danfoss direct searches
        const panel = document.getElementById('competitorPanel');
        if (panel) {
            panel.style.display = 'none';
        }
    }

    // Show results section
    resultsSection.style.display = 'block';
}

function createResultCard(item) {
    const { product, match_score, match_type, key_specs, differences, compatible_coils } = item;

    // Match badge
    const matchBadge = `
        <div class="match-badge match-${match_type}">
            ${match_type.charAt(0).toUpperCase() + match_type.slice(1)}
        </div>
    `;

    // Match score
    const scoreDisplay = `
        <div class="match-score">${Math.round(match_score)}% Match</div>
    `;

    // Key specs
    const specsHtml = key_specs.length > 0 ? `
        <div class="key-specs">
            <h4>Key Specifications</h4>
            <div class="specs-list">
                ${key_specs.map(spec => `
                    <div class="spec-item">
                        <div class="spec-content">
                            <div class="spec-name">${escapeHtml(spec.key)}</div>
                            <div class="spec-value">${escapeHtml(spec.value)}</div>
                        </div>
                    </div>
                `).join('')}
            </div>
        </div>
    ` : '';

    // Differences
    const differencesHtml = differences && differences.length > 0 ? `
        <div class="differences">
            <h4>Notable Differences</h4>
            <ul class="differences-list">
                ${differences.map(diff => `<li>${escapeHtml(diff)}</li>`).join('')}
            </ul>
        </div>
    ` : '';

    // Compatible coils
    const coilsHtml = compatible_coils && compatible_coils.length > 0 ? `
        <div class="compatible-coils">
            <h4>Compatible Coils</h4>
            <div class="coils-list">
                ${compatible_coils.map(coil => `
                    <div class="coil-item">
                        <strong>${escapeHtml(coil.model_number)}</strong> -
                        ${escapeHtml(coil.voltage)}, ${escapeHtml(coil.frequency)}, ${escapeHtml(coil.power)}
                    </div>
                `).join('')}
            </div>
        </div>
    ` : '';

    return `
        <div class="result-card">
            <div class="result-header">
                <div class="result-title">
                    <h3 class="result-model">${escapeHtml(product.model_number)}</h3>
                    ${product.product_code ? `<p class="result-code" style="color: #007bff; font-weight: 600; font-size: 0.9rem; margin: 2px 0;">Product Code: ${escapeHtml(product.product_code)}</p>` : ''}
                    <p class="result-name">${escapeHtml(product.product_name || '')}</p>
                    ${product.series ? `<p class="result-series">${escapeHtml(product.series)}</p>` : ''}
                </div>
                <div>
                    ${matchBadge}
                    ${scoreDisplay}
                </div>
            </div>

            ${specsHtml}
            ${differencesHtml}
            ${coilsHtml}

            <div class="product-actions">
                <button class="btn-details" onclick="showProductDetails(${product.id})">
                    View Full Specifications
                </button>
            </div>
        </div>
    `;
}

// Product details modal
async function showProductDetails(productId) {
    try {
        const response = await fetch(`${API_BASE_URL}/api/v1/products/${productId}`);

        if (!response.ok) {
            throw new Error('Failed to fetch product details');
        }

        const data = await response.json();
        displayProductModal(data.product, data.compatible_coils || []);

    } catch (error) {
        console.error('Product details error:', error);
        alert('Failed to load product details');
    }
}

function displayProductModal(product, compatibleCoils) {
    const modalTitle = document.getElementById('modalTitle');
    const modalBody = document.getElementById('modalBody');

    modalTitle.textContent = product.model_number;

    // Build specifications table
    const specs = [
        { label: 'Product Name', value: product.product_name },
        { label: 'Series', value: product.series },
        { label: 'Manufacturer', value: product.manufacturer },
        { label: 'Inlet Connection', value: product.inlet_connection_type ? `${product.inlet_size_in?.toFixed(3)}" ${product.inlet_connection_type}` : null },
        { label: 'Outlet Connection', value: product.outlet_connection_type ? `${product.outlet_size_in?.toFixed(3)}" ${product.outlet_connection_type}` : null },
        { label: 'Max Working Pressure', value: product.max_working_pressure_psi ? `${product.max_working_pressure_psi.toFixed(0)} PSI` : null },
        { label: 'Max Differential Pressure', value: product.max_diff_pressure_psi ? `${product.max_diff_pressure_psi.toFixed(0)} PSI` : null },
        { label: 'Medium Temperature Range', value: product.medium_temp_min_c !== null && product.medium_temp_max_c !== null ? `${product.medium_temp_min_c}°C to ${product.medium_temp_max_c}°C` : null },
        { label: 'Ambient Temperature Range', value: product.ambient_temp_min_c !== null && product.ambient_temp_max_c !== null ? `${product.ambient_temp_min_c}°C to ${product.ambient_temp_max_c}°C` : null },
        { label: 'Voltage (AC)', value: product.voltage_ac ? `${product.voltage_ac} V` : null },
        { label: 'Voltage (DC)', value: product.voltage_dc ? `${product.voltage_dc} V` : null },
        { label: 'Frequency', value: product.frequency_hz ? `${product.frequency_hz} Hz` : null },
        { label: 'Power', value: product.power_watts ? `${product.power_watts} W` : null },
        { label: 'Cv Value', value: product.cv_value?.toFixed(2) },
        { label: 'Kv Value', value: product.kv_value?.toFixed(2) },
        { label: 'Orifice Size', value: product.orifice_size_mm ? `${product.orifice_size_mm} mm` : null },
        { label: 'Refrigerants', value: product.refrigerants?.join(', ') || null }
    ];

    const specsHtml = specs
        .filter(spec => spec.value)
        .map(spec => `
            <div class="detail-row">
                <div class="detail-label">${spec.label}</div>
                <div class="detail-value">${escapeHtml(String(spec.value))}</div>
            </div>
        `).join('');

    const coilsHtml = compatibleCoils.length > 0 ? `
        <div class="detail-row">
            <div class="detail-label">Compatible Coils</div>
            <div class="detail-value">
                ${compatibleCoils.map(coil =>
                    `${escapeHtml(coil.model_number)} (${escapeHtml(coil.voltage)}, ${escapeHtml(coil.power)})`
                ).join('<br>')}
            </div>
        </div>
    ` : '';

    modalBody.innerHTML = specsHtml + coilsHtml;

    // Show modal
    productModal.style.display = 'flex';
}

function closeModal() {
    productModal.style.display = 'none';
}

// UI State Management
function showLoading() {
    loadingState.style.display = 'block';
    searchBtn.disabled = true;
    searchBtn.querySelector('.btn-text').style.display = 'none';
    searchBtn.querySelector('.btn-loader').style.display = 'inline';
}

function hideLoading() {
    loadingState.style.display = 'none';
    searchBtn.disabled = false;
    searchBtn.querySelector('.btn-text').style.display = 'inline';
    searchBtn.querySelector('.btn-loader').style.display = 'none';
}

function showEmpty(message) {
    hideAllStates();
    document.getElementById('emptyMessage').textContent = message;
    emptyState.style.display = 'block';
}

function showError(message) {
    hideAllStates();
    document.getElementById('errorMessage').textContent = message;
    errorState.style.display = 'block';
}

function hideAllStates() {
    resultsSection.style.display = 'none';
    emptyState.style.display = 'none';
    errorState.style.display = 'none';
    loadingState.style.display = 'none';
}

function resetSearch() {
    hideAllStates();
    modelNumberInput.focus();
}

// Image Upload Functionality - Initialize after DOM is ready
let selectedImageFile = null;

function setupImageUpload() {
    const imageInput = document.getElementById('imageInput');
    const imagePreview = document.getElementById('imagePreview');
    const previewImg = document.getElementById('previewImg');
    const fileName = document.getElementById('fileName');
    const identifyBtn = document.getElementById('identifyBtn');
    const imageResult = document.getElementById('imageResult');
    const imageResultContent = document.getElementById('imageResultContent');

    console.log('Setting up image upload...');
    console.log('Elements found:', {
        imageInput: !!imageInput,
        imagePreview: !!imagePreview,
        previewImg: !!previewImg,
        fileName: !!fileName,
        identifyBtn: !!identifyBtn
    });

    // Handle image selection
    if (imageInput) {
        imageInput.addEventListener('change', function(e) {
            console.log('Image selected');
            const file = e.target.files[0];
            if (file) {
                console.log('File details:', file.name, file.size, file.type);
                selectedImageFile = file;
                fileName.textContent = file.name;

                // Show preview
                const reader = new FileReader();
                reader.onload = function(e) {
                    console.log('Image loaded, displaying preview');
                    previewImg.src = e.target.result;
                    imagePreview.style.display = 'block';
                    imageResult.style.display = 'none';
                };
                reader.readAsDataURL(file);
            }
        });
        console.log('Image input listener attached');
    } else {
        console.error('imageInput element not found!');
    }

    // Handle identify button click
    if (identifyBtn) {
        identifyBtn.addEventListener('click', async function() {
            console.log('Identify button clicked');
            if (!selectedImageFile) {
                alert('Please select an image first');
                return;
            }

            console.log('Starting identification...');
            // Show loading
            identifyBtn.disabled = true;
            identifyBtn.textContent = '🔄 Identifying...';
            imageResult.style.display = 'none';

            try {
                const formData = new FormData();
                formData.append('file', selectedImageFile);

                console.log('Calling API:', `${API_BASE_URL}/api/v1/products/identify-from-image`);

                const response = await fetch(`${API_BASE_URL}/api/v1/products/identify-from-image`, {
                    method: 'POST',
                    body: formData
                });

                console.log('API response status:', response.status);

                if (!response.ok) {
                    const errorData = await response.json();
                    console.error('API error:', errorData);
                    throw new Error(errorData.detail || 'Failed to identify product');
                }

                const data = await response.json();
                console.log('API response data:', data);
                displayImageResult(data);

            } catch (error) {
                console.error('Image identification error:', error);
                imageResultContent.innerHTML = `
                    <div style="color: #dc3545;">
                        <strong>Error:</strong> ${escapeHtml(error.message)}
                    </div>
                `;
                imageResult.style.display = 'block';
            } finally {
                identifyBtn.disabled = false;
                identifyBtn.innerHTML = '🔍 Identify Product';
            }
        });
        console.log('Identify button listener attached');
    } else {
        console.error('identifyBtn element not found!');
    }
}

// Call setup when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', setupImageUpload);
} else {
    setupImageUpload();
}

function displayImageResult(data) {
    const imageResultContent = document.getElementById('imageResultContent');
    const imageResult = document.getElementById('imageResult');

    // Display extracted information
    let html = '<table style="width: 100%; border-collapse: collapse;">';

    const fields = [
        { key: 'model_number', label: 'Model Number' },
        { key: 'brand', label: 'Brand/Manufacturer' },
        { key: 'product_type', label: 'Product Type' },
        { key: 'product_name', label: 'Product Name' },
        { key: 'series', label: 'Series' },
        { key: 'catalog_number', label: 'Catalog Number' },
        { key: 'serial_number', label: 'Serial Number' }
    ];

    fields.forEach(field => {
        const value = data[field.key];
        if (value !== null && value !== undefined && value !== '') {
            const displayValue = field.format ? field.format(value) : escapeHtml(value);
            html += `
                <tr style="border-bottom: 1px solid #dee2e6;">
                    <td style="padding: 10px; font-weight: 600; width: 40%;">${field.label}:</td>
                    <td style="padding: 10px;">${displayValue}</td>
                </tr>
            `;
        }
    });

    html += '</table>';

    // Add search button if model number is available
    if (data.model_number) {
        html += `
            <button onclick="searchFromImageData('${escapeHtml(data.model_number)}', '${escapeHtml(data.brand || '')}')"
                    class="btn-primary" style="width: 100%; margin-top: 15px;">
                🔍 Find Danfoss Equivalent for ${escapeHtml(data.model_number)}
            </button>
        `;
    }

    imageResultContent.innerHTML = html;
    imageResult.style.display = 'block';
}

// Search from image data
function searchFromImageData(modelNumber, brand) {
    // Store the search info
    currentSearch = { manufacturer: brand, modelNumber: modelNumber };

    // Hide image result and show loading
    document.getElementById('imageResult').style.display = 'none';
    hideAllStates();
    showLoading();

    // Perform the search
    performSearch(modelNumber);
}

// Utility functions
function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Competitor Panel Functions
function toggleCompetitorPanel() {
    const panel = document.getElementById('competitorPanel');
    panel.classList.toggle('collapsed');
}

async function fetchAndDisplayCompetitorProduct(manufacturer, modelNumber) {
    try {
        // First try to get the full product details
        const searchUrl = `${API_BASE_URL}/api/v1/products/search?model_number=${encodeURIComponent(modelNumber)}&manufacturer=${encodeURIComponent(manufacturer)}&limit=1`;
        const response = await fetch(searchUrl);

        if (!response.ok) {
            console.warn('Could not fetch competitor product details');
            return null;
        }

        const data = await response.json();

        // Extract competitor product info from the query
        populateCompetitorPanel(manufacturer, modelNumber, data);

        return data;
    } catch (error) {
        console.error('Error fetching competitor product:', error);
        return null;
    }
}

function populateCompetitorPanel(manufacturer, modelNumber, searchData) {
    const panel = document.getElementById('competitorPanel');
    const context = document.getElementById('competitorContext');
    const model = document.getElementById('competitorModel');
    const mfr = document.getElementById('competitorManufacturer');
    const specs = document.getElementById('competitorSpecs');

    // Show panel
    panel.style.display = 'block';

    // Set context
    context.textContent = `Finding Danfoss alternatives for ${manufacturer.toUpperCase()} ${modelNumber}`;

    // Set product info
    model.textContent = modelNumber;
    mfr.textContent = getManufacturerDisplayName(manufacturer);

    // Build specs table from query data
    const specsHtml = buildCompetitorSpecsTable(searchData);
    specs.innerHTML = specsHtml;

    // Build comparison table if we have results
    if (searchData && searchData.danfoss_equivalents && searchData.danfoss_equivalents.length > 0) {
        buildComparisonTable(searchData);
    }
}

function getManufacturerDisplayName(manufacturer) {
    const names = {
        'sporlan': 'Sporlan Division',
        'parker': 'Parker Hannifin',
        'sanhua': 'Sanhua Europe',
        'copeland': 'Copeland Alco Controls'
    };
    return names[manufacturer.toLowerCase()] || manufacturer;
}

function buildCompetitorSpecsTable(searchData) {
    if (!searchData || !searchData.danfoss_equivalents || searchData.danfoss_equivalents.length === 0) {
        return '<p style="color: #6c757d; font-size: 0.9rem;">No specification data available</p>';
    }

    // We can infer competitor specs from the first match's differences
    const firstMatch = searchData.danfoss_equivalents[0];

    let html = '';

    // Show key specs that are being matched
    if (firstMatch.product) {
        const specs = [
            { label: 'Connection Type', value: firstMatch.product.inlet_connection_type },
            { label: 'Connection Size', value: firstMatch.product.inlet_size_in ? `${firstMatch.product.inlet_size_in.toFixed(3)}"` : null },
            { label: 'Max Pressure', value: firstMatch.product.max_working_pressure_psi ? `${firstMatch.product.max_working_pressure_psi.toFixed(0)} PSI` : null },
            { label: 'Temperature Range', value: (firstMatch.product.medium_temp_min_c !== null && firstMatch.product.medium_temp_max_c !== null) ? `${firstMatch.product.medium_temp_min_c}°C to ${firstMatch.product.medium_temp_max_c}°C` : null },
            { label: 'Voltage', value: firstMatch.product.voltage_ac ? `${firstMatch.product.voltage_ac.toFixed(0)}V AC` : (firstMatch.product.voltage_dc ? `${firstMatch.product.voltage_dc.toFixed(0)}V DC` : null) },
            { label: 'Flow Coefficient', value: firstMatch.product.cv_value ? `Cv ${firstMatch.product.cv_value.toFixed(2)}` : (firstMatch.product.kv_value ? `Kv ${firstMatch.product.kv_value.toFixed(2)}` : null) }
        ];

        specs.forEach(spec => {
            if (spec.value) {
                html += `
                    <div class="spec-table-row">
                        <div class="spec-table-label">${spec.label}</div>
                        <div class="spec-table-value">${spec.value}</div>
                    </div>
                `;
            }
        });
    }

    return html || '<p style="color: #6c757d; font-size: 0.9rem;">Specification details unavailable</p>';
}

function buildComparisonTable(searchData) {
    if (!searchData || !searchData.danfoss_equivalents || searchData.danfoss_equivalents.length === 0) {
        return;
    }

    const comparisonSection = document.getElementById('comparisonSection');
    const comparisonTable = document.getElementById('comparisonTable');

    // Get the top 3 matches for comparison
    const topMatches = searchData.danfoss_equivalents.slice(0, 3);

    let html = '<table class="comparison-table">';
    html += '<thead><tr>';
    html += '<th>Specification</th>';
    topMatches.forEach((match, idx) => {
        html += `<th>Match ${idx + 1}<br><small>${match.product.model_number}</small></th>`;
    });
    html += '</tr></thead><tbody>';

    // Build rows for key specs
    const specs = [
        { label: 'Match Score', key: 'match_score', format: (v) => `${v}%` },
        { label: 'Connection Type', key: 'inlet_connection_type' },
        { label: 'Connection Size', key: 'inlet_size_in', format: (v) => v ? `${v.toFixed(3)}"` : 'N/A' },
        { label: 'Max Pressure', key: 'max_working_pressure_psi', format: (v) => v ? `${v.toFixed(0)} PSI` : 'N/A' },
        { label: 'Voltage', key: 'voltage', custom: (p) => p.voltage_ac ? `${p.voltage_ac.toFixed(0)}V AC` : (p.voltage_dc ? `${p.voltage_dc.toFixed(0)}V DC` : 'N/A') }
    ];

    specs.forEach(spec => {
        html += '<tr>';
        html += `<td class="spec-name-col">${spec.label}</td>`;

        topMatches.forEach(match => {
            let value;
            if (spec.key === 'match_score') {
                value = spec.format(match.match_score);
            } else if (spec.custom) {
                value = spec.custom(match.product);
            } else {
                const rawValue = match.product[spec.key];
                value = spec.format ? spec.format(rawValue) : (rawValue || 'N/A');
            }
            html += `<td>${value}</td>`;
        });

        html += '</tr>';
    });

    html += '</tbody></table>';

    comparisonTable.innerHTML = html;
    comparisonSection.style.display = 'block';
}

// Make functions globally accessible for onclick handlers
window.selectAutocomplete = selectAutocomplete;
window.showProductDetails = showProductDetails;
window.closeModal = closeModal;
window.resetSearch = resetSearch;
window.searchFromImage = searchFromImage;
window.toggleCompetitorPanel = toggleCompetitorPanel;
