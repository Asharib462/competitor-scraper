// Configuration
const API_BASE_URL = 'http://localhost:8000';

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

    if (!manufacturer || !modelNumber) {
        showError('Please select a manufacturer and enter a model number');
        return;
    }

    // Store current search
    currentSearch = { manufacturer, modelNumber };

    // Show loading state
    showLoading();
    hideAllStates();

    try {
        const url = `${API_BASE_URL}/api/v1/products/search?model_number=${encodeURIComponent(modelNumber)}&manufacturer=${encodeURIComponent(manufacturer)}&limit=20`;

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

    // Show query info
    const manufacturerName = manufacturerSelect.options[manufacturerSelect.selectedIndex].text;
    queryInfo.innerHTML = `
        Showing Danfoss equivalents for: <strong>${escapeHtml(manufacturerName)} ${escapeHtml(data.query.model_number)}</strong>
    `;

    // Show results count
    resultsCount.textContent = `Found ${data.total_results} matching product${data.total_results !== 1 ? 's' : ''}`;

    // Display results
    resultsGrid.innerHTML = data.danfoss_equivalents.map(item => createResultCard(item)).join('');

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
                    <div class="spec-item spec-${spec.status}">
                        <div class="spec-icon">${spec.icon}</div>
                        <div class="spec-content">
                            <div class="spec-name">${escapeHtml(spec.name)}</div>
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

// Utility functions
function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Make functions globally accessible for onclick handlers
window.selectAutocomplete = selectAutocomplete;
window.showProductDetails = showProductDetails;
window.closeModal = closeModal;
window.resetSearch = resetSearch;
