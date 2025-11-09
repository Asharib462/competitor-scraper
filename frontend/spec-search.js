// API Configuration
const API_BASE_URL = 'http://localhost:8001/api/v1';

// State Management
let currentResults = [];

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    initializeForm();
});

function initializeForm() {
    const form = document.getElementById('specForm');
    form.addEventListener('submit', handleSearch);
}

// Number input increment/decrement functions
function incrementValue(fieldId) {
    const input = document.getElementById(fieldId);
    const step = parseFloat(input.step) || 1;
    const currentValue = parseFloat(input.value) || 0;
    input.value = (currentValue + step).toFixed(getDecimalPlaces(step));
}

function decrementValue(fieldId) {
    const input = document.getElementById(fieldId);
    const step = parseFloat(input.step) || 1;
    const currentValue = parseFloat(input.value) || 0;
    const min = parseFloat(input.min);

    let newValue = currentValue - step;

    // Respect min attribute if present
    if (!isNaN(min) && newValue < min) {
        newValue = min;
    }

    input.value = newValue.toFixed(getDecimalPlaces(step));
}

function getDecimalPlaces(step) {
    const stepStr = step.toString();
    if (stepStr.includes('.')) {
        return stepStr.split('.')[1].length;
    }
    return 0;
}

// Form submission handler
async function handleSearch(event) {
    event.preventDefault();

    // Get form data
    const formData = new FormData(event.target);
    const params = buildSearchParams(formData);

    // Validate at least one parameter is provided
    if (Object.keys(params).length === 0) {
        showError('Please specify at least one search parameter.');
        return;
    }

    // Show loading state
    showLoading();

    try {
        // Make API call
        const queryString = new URLSearchParams(params).toString();
        const response = await fetch(`${API_BASE_URL}/products/search-by-specs?${queryString}`);

        if (!response.ok) {
            throw new Error(`API error: ${response.statusText}`);
        }

        const data = await response.json();

        // Display results
        displayResults(data);

    } catch (error) {
        console.error('Search error:', error);
        showError(`Failed to search products: ${error.message}`);
    }
}

function buildSearchParams(formData) {
    const params = {};

    // Model Number (competitor product model)
    const modelNumber = formData.get('modelNumber');
    if (modelNumber && modelNumber.trim()) {
        params.model_number = modelNumber.trim();
    }

    // Competitor name
    const competitorName = formData.get('competitorName');
    if (competitorName && competitorName.trim()) {
        params.competitor_name = competitorName.trim();
    }

    // Orifice size
    const orificeSize = parseFloat(formData.get('orificeSize'));
    if (!isNaN(orificeSize) && orificeSize > 0) {
        params.orifice_size_mm = orificeSize;
    }

    // Supply voltage
    const supplyVoltage = parseFloat(formData.get('supplyVoltage'));
    if (!isNaN(supplyVoltage) && supplyVoltage > 0) {
        params.supply_voltage_v = supplyVoltage;
    }

    // Inlet connection size
    const inletSize = parseFloat(formData.get('inletSize'));
    if (!isNaN(inletSize) && inletSize > 0) {
        params.inlet_connection_size = inletSize;
        // Only include inlet_unit if inletSize is provided
        params.inlet_unit = formData.get('inletUnit') || 'mm';
    }

    // Power consumption
    const powerConsumption = parseFloat(formData.get('powerConsumption'));
    if (!isNaN(powerConsumption) && powerConsumption > 0) {
        params.power_consumption_w = powerConsumption;
    }

    // Frequency
    const frequency = parseFloat(formData.get('frequency'));
    if (!isNaN(frequency) && frequency > 0) {
        params.frequency_hz = frequency;
    }

    // Flow value
    const flowValue = parseFloat(formData.get('flowValue'));
    if (!isNaN(flowValue) && flowValue > 0) {
        params.flow_value = flowValue;
        // Only include flow_unit if flowValue is provided
        params.flow_unit = formData.get('flowUnit') || 'Kv';
    }

    // Max working pressure
    const maxPressure = parseFloat(formData.get('maxPressure'));
    if (!isNaN(maxPressure) && maxPressure > 0) {
        params.max_working_pressure = maxPressure;
        // Only include pressure_unit if maxPressure is provided
        params.pressure_unit = formData.get('pressureUnit') || 'bar';
    }

    // Temperature range (can be negative, so check for valid number, excluding defaults)
    const minTemp = parseFloat(formData.get('minTemp'));
    if (!isNaN(minTemp) && minTemp !== 0) {
        params.min_medium_temp_c = minTemp;
    }

    const maxTemp = parseFloat(formData.get('maxTemp'));
    // Exclude default value of 0
    if (!isNaN(maxTemp) && maxTemp !== 0) {
        params.max_medium_temp_c = maxTemp;
    }

    return params;
}

// Display results
function displayResults(data) {
    hideAllStates();

    if (!data.danfoss_equivalents || data.danfoss_equivalents.length === 0) {
        showEmpty('No matching products found. Try adjusting your specifications.');
        return;
    }

    currentResults = data.danfoss_equivalents;

    // Update results count
    const resultsCount = document.getElementById('resultsCount');
    resultsCount.textContent = `Found ${data.total_results} matching product${data.total_results !== 1 ? 's' : ''}`;

    // Render result cards
    const resultsGrid = document.getElementById('resultsGrid');
    resultsGrid.innerHTML = data.danfoss_equivalents.map((item, index) => createResultCard(item, index)).join('');

    // Add click handlers to make cards expandable
    data.danfoss_equivalents.forEach((item, index) => {
        const card = document.getElementById(`result-card-${index}`);
        if (card) {
            card.addEventListener('click', () => {
                card.classList.toggle('expanded');
            });
        }
    });

    // Show results section
    document.getElementById('resultsSection').style.display = 'block';

    // Scroll to results
    document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function createResultCard(item, index) {
    const matchClass = getMatchClass(item.match_type);
    const matchLabel = getMatchLabel(item.match_type);
    const product = item.product;

    return `
        <div class="result-card" id="result-card-${index}">
            <div class="result-header">
                <div class="result-title">
                    <div class="result-model">${escapeHtml(product.model_number)}</div>
                    <div class="result-name">${escapeHtml(product.product_name || 'Danfoss Solenoid Valve')}</div>
                </div>
                <div>
                    <div class="match-badge ${matchClass}">${matchLabel}</div>
                    <div class="match-score">${item.match_score.toFixed(0)}%</div>
                </div>
            </div>

            <div class="click-hint">Click to view details ▼</div>

            <div class="key-specs">
                <h4>Key Specifications</h4>
                <div class="specs-grid">
                    ${createSpecItem('🔌', 'Supply Voltage', (product.voltage_ac || product.voltage_dc) ? `${Number(product.voltage_ac || product.voltage_dc).toFixed(0)} V ${product.voltage_ac ? 'AC' : 'DC'}` : 'N/A')}
                    ${createSpecItem('⚡', 'Frequency', (product.frequency_hz !== null && product.frequency_hz !== undefined) ? `${Number(product.frequency_hz).toFixed(0)} Hz` : 'N/A')}
                    ${createSpecItem('⚙️', 'Power', (product.power_watts !== null && product.power_watts !== undefined) ? `${Number(product.power_watts).toFixed(0)} W` : 'N/A')}
                    ${createSpecItem('🔹', 'Orifice Size', (product.orifice_size_mm !== null && product.orifice_size_mm !== undefined) ? `${Number(product.orifice_size_mm).toFixed(2)} mm` : 'N/A')}
                    ${createSpecItem('🔧', 'Inlet Connection', formatConnection(product))}
                    ${createSpecItem('💧', 'Flow Coefficient', formatFlow(product))}
                    ${createSpecItem('📊', 'Max Pressure', formatPressure(product))}
                    ${createSpecItem('🌡️', 'Temperature Range', formatTemperature(product))}
                    ${createSpecItem('🏭', 'Series', product.series || 'N/A')}
                </div>
            </div>
        </div>
    `;
}

function createSpecItem(icon, name, value, isProminent = false) {
    const prominentClass = isProminent ? 'spec-item-prominent' : '';
    return `
        <div class="spec-item ${prominentClass}">
            <span class="spec-icon">${icon}</span>
            <div class="spec-content">
                <div class="spec-name">${name}</div>
                <div class="spec-value">${value}</div>
            </div>
        </div>
    `;
}

function formatConnection(product) {
    const parts = [];

    if (product.inlet_connection_type) {
        parts.push(product.inlet_connection_type);
    }

    if (product.inlet_size_in !== null && product.inlet_size_in !== undefined) {
        parts.push(`${Number(product.inlet_size_in).toFixed(3)}"`);
    }

    return parts.length > 0 ? parts.join(' ') : 'N/A';
}

function formatFlow(product) {
    if (product.kv_value !== null && product.kv_value !== undefined) {
        return `Kv ${Number(product.kv_value).toFixed(2)}`;
    }
    if (product.cv_value !== null && product.cv_value !== undefined) {
        return `Cv ${Number(product.cv_value).toFixed(2)}`;
    }
    return 'N/A';
}

function formatPressure(product) {
    if (product.max_working_pressure_psi !== null && product.max_working_pressure_psi !== undefined) {
        return `${Number(product.max_working_pressure_psi).toFixed(0)} PSI`;
    }
    return 'N/A';
}

function formatTemperature(product) {
    const parts = [];

    if (product.medium_temp_min_c !== null && product.medium_temp_min_c !== undefined) {
        parts.push(`${Number(product.medium_temp_min_c).toFixed(0)}°C`);
    }

    if (product.medium_temp_max_c !== null && product.medium_temp_max_c !== undefined) {
        if (parts.length > 0) {
            parts.push('to');
        }
        parts.push(`${Number(product.medium_temp_max_c).toFixed(0)}°C`);
    }

    return parts.length > 0 ? parts.join(' ') : 'N/A';
}

function getMatchClass(matchType) {
    const classMap = {
        'exact': 'match-exact',
        'equivalent': 'match-equivalent',
        'similar': 'match-similar',
        'alternative': 'match-alternative',
        'weak': 'match-weak',
        'minimal': 'match-minimal',
        'poor': 'match-poor'
    };
    return classMap[matchType] || 'match-poor';
}

function getMatchLabel(matchType) {
    const labelMap = {
        'exact': 'Exact Match',
        'equivalent': 'Equivalent',
        'similar': 'Similar',
        'alternative': 'Alternative',
        'weak': 'Weak Match',
        'minimal': 'Minimal Match',
        'poor': 'Poor Match'
    };
    return labelMap[matchType] || 'Match';
}

// State management functions
function showLoading() {
    hideAllStates();
    document.getElementById('loadingState').style.display = 'block';
}

function showEmpty(message) {
    hideAllStates();
    const emptyMessage = document.getElementById('emptyMessage');
    emptyMessage.textContent = message;
    document.getElementById('emptyState').style.display = 'block';
}

function showError(message) {
    hideAllStates();
    const errorMessage = document.getElementById('errorMessage');
    errorMessage.textContent = message;
    document.getElementById('errorState').style.display = 'block';
}

function hideAllStates() {
    document.getElementById('resultsSection').style.display = 'none';
    document.getElementById('loadingState').style.display = 'none';
    document.getElementById('emptyState').style.display = 'none';
    document.getElementById('errorState').style.display = 'none';
}

function resetSearch() {
    hideAllStates();
    document.getElementById('specForm').reset();
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

// Utility functions
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
