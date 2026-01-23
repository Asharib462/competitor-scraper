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

    // Limit to top 10 results
    const topResults = data.danfoss_equivalents.slice(0, 10);
    currentResults = topResults;

    // Update results count
    const resultsCount = document.getElementById('resultsCount');
    const totalCount = data.total_results;
    const showingCount = topResults.length;

    if (totalCount > showingCount) {
        resultsCount.textContent = `Showing top ${showingCount} of ${totalCount} matching product${totalCount !== 1 ? 's' : ''}`;
    } else {
        resultsCount.textContent = `Found ${totalCount} matching product${totalCount !== 1 ? 's' : ''}`;
    }

    // Render result cards (top 10 only)
    const resultsGrid = document.getElementById('resultsGrid');
    resultsGrid.innerHTML = topResults.map((item, index) => createResultCard(item, index)).join('');

    // Add click handlers to make cards expandable
    topResults.forEach((item, index) => {
        const card = document.getElementById(`result-card-${index}`);
        if (card) {
            card.addEventListener('click', () => {
                card.classList.toggle('expanded');
            });
        }
    });

    // Check if this is a Danfoss direct search
    const isDanfossSearch = data.query && data.query.source === "Danfoss direct search";

    // Populate competitor panel if model number is available (only for competitor searches, not Danfoss direct)
    const modelNumber = document.getElementById('modelNumber').value.trim();
    if (modelNumber && !isDanfossSearch) {
        populateCompetitorPanel(modelNumber, data);
    } else if (isDanfossSearch) {
        // Hide competitor panel for Danfoss direct searches
        const panel = document.getElementById('competitorPanel');
        if (panel) {
            panel.style.display = 'none';
        }
    }

    // Show results section
    document.getElementById('resultsSection').style.display = 'block';

    // Scroll to results
    document.getElementById('resultsSection').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function createResultCard(item, index) {
    const matchClass = getMatchClass(item.match_type);
    const matchLabel = getMatchLabel(item.match_type);
    const product = item.product;

    // Generate ALL available specs dynamically
    const allSpecs = generateAllProductSpecs(product);

    // Generate field-level match information
    let fieldMatchesHtml = '';
    if (item.field_matches && item.field_matches.length > 0) {
        fieldMatchesHtml = `
            <div class="field-matches-section" style="margin: 16px 0; padding: 12px; background: #f8f9fa; border-radius: 6px;">
                <h4 style="margin-bottom: 12px; font-size: 0.9rem; color: #495057;">📊 Parameter Matching Details</h4>
                <div style="display: grid; gap: 8px;">
                    ${item.field_matches.map(fm => {
                        const matchPercent = fm.match_score.toFixed(0);
                        const barColor = fm.match_score >= 90 ? '#28a745' :
                                       fm.match_score >= 75 ? '#5cb85c' :
                                       fm.match_score >= 60 ? '#f0ad4e' :
                                       fm.match_score >= 40 ? '#ff9800' : '#dc3545';
                        return `
                            <div style="padding: 8px; background: white; border-radius: 4px; border-left: 4px solid ${barColor};">
                                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px;">
                                    <strong style="font-size: 0.85rem;">${fm.icon} ${escapeHtml(fm.field_name)}</strong>
                                    <span style="font-weight: 700; color: ${barColor}; font-size: 0.9rem;">${matchPercent}%</span>
                                </div>
                                <div style="display: flex; gap: 8px; font-size: 0.8rem; color: #666;">
                                    <span>Competitor: <strong>${escapeHtml(fm.competitor_value)}</strong></span>
                                    <span style="color: #999;">→</span>
                                    <span>Danfoss: <strong style="color: ${barColor};">${escapeHtml(fm.danfoss_value)}</strong></span>
                                </div>
                                <div style="margin-top: 4px; height: 4px; background: #e9ecef; border-radius: 2px; overflow: hidden;">
                                    <div style="width: ${matchPercent}%; height: 100%; background: ${barColor}; transition: width 0.3s;"></div>
                                </div>
                            </div>
                        `;
                    }).join('')}
                </div>
            </div>
        `;
    }

    return `
        <div class="result-card" id="result-card-${index}">
            <div class="result-header">
                <div class="result-title">
                    <div class="result-model">${escapeHtml(product.model_number)}</div>
                    ${product.product_code ? `<div class="result-code" style="color: #007bff; font-weight: 600; font-size: 0.9rem; margin: 2px 0;">Product Code: ${escapeHtml(product.product_code)}</div>` : ''}
                    <div class="result-name">${escapeHtml(product.product_name || 'Danfoss Solenoid Valve')}</div>
                </div>
                <div>
                    <div class="match-badge ${matchClass}">${matchLabel}</div>
                    <div class="match-score">${item.match_score.toFixed(0)}%</div>
                </div>
            </div>

            ${fieldMatchesHtml}

            <div class="click-hint">Click to view all ${allSpecs.length} specifications ▼</div>

            <div class="key-specs">
                <h4>All Product Specifications</h4>
                <div class="specs-grid">
                    ${allSpecs.map(spec => createSpecItem(spec.icon, spec.label, spec.value)).join('')}
                </div>
            </div>
        </div>
    `;
}

// Generate ALL available product specifications dynamically
// This function iterates through ALL product properties and displays any with values
function generateAllProductSpecs(product) {
    const specs = [];

    // Define field metadata (labels, icons, and formatting)
    // This covers ALL database columns from the products table
    const fieldMetadata = {
        // Identifiers
        'id': { icon: '🔑', label: 'Product ID', format: (v) => v },
        'manufacturer_id': { icon: '🏭', label: 'Manufacturer ID', format: (v) => v },
        'product_code': { icon: '🏷️', label: 'Product Code', format: (v) => v },
        'model_number': { icon: '🔢', label: 'Model Number', format: (v) => v },
        'series': { icon: '🏭', label: 'Series', format: (v) => v },
        'product_name': { icon: '📦', label: 'Product Name', format: (v) => v },
        'manufacturer': { icon: '🏢', label: 'Manufacturer', format: (v) => v },
        'product_type': { icon: '🏷️', label: 'Product Type', format: (v) => v },

        // Electrical Specifications
        'voltage_ac': { icon: '🔌', label: 'Voltage AC', format: (v) => `${v.toFixed(0)} V` },
        'voltage_dc': { icon: '🔌', label: 'Voltage DC', format: (v) => `${v.toFixed(0)} V` },
        'voltage_range': { icon: '🔌', label: 'Voltage Range', format: (v) => v },
        'frequency_hz': { icon: '⚡', label: 'Frequency', format: (v) => `${v.toFixed(0)} Hz` },
        'frequency_range': { icon: '⚡', label: 'Frequency Range', format: (v) => v },
        'power_watts': { icon: '⚙️', label: 'Power Consumption', format: (v) => `${v.toFixed(0)} W` },

        // Additional Product Information
        'enclosure': { icon: '🛡️', label: 'Enclosure', format: (v) => v },
        'coil_compatibility': { icon: '🔗', label: 'Coil Compatibility', format: (v) => v },
        'notes': { icon: '📝', label: 'Notes', format: (v) => v },

        // Connection Specifications (ALL variations from database)
        'inlet_connection_type': { icon: '🔧', label: 'Inlet Connection Type', format: (v) => v },
        'inlet_size_in': { icon: '📏', label: 'Inlet Size', format: (v) => `${v.toFixed(3)}"` },
        'outlet_connection_type': { icon: '🔧', label: 'Outlet Connection Type', format: (v) => v },
        'outlet_size_in': { icon: '📏', label: 'Outlet Size', format: (v) => `${v.toFixed(3)}"` },
        'connection_type': { icon: '🔧', label: 'Connection Type', format: (v) => v },
        'connection_size_in': { icon: '📏', label: 'Connection Size', format: (v) => `${v.toFixed(3)}"` },
        'port_size_in': { icon: '📏', label: 'Port Size', format: (v) => `${v.toFixed(3)}"` },

        // Flow Specifications
        'cv_value': { icon: '💧', label: 'Flow Coefficient (Cv)', format: (v) => v.toFixed(2) },
        'kv_value': { icon: '💧', label: 'Flow Coefficient (Kv)', format: (v) => v.toFixed(2) },
        'orifice_size_mm': { icon: '🔹', label: 'Orifice Size', format: (v) => `${v.toFixed(2)} mm` },

        // Pressure Specifications (ALL variations from database)
        'max_working_pressure_psi': { icon: '📊', label: 'Max Working Pressure', format: (v) => `${v.toFixed(0)} PSI` },
        'max_diff_pressure_psi': { icon: '📊', label: 'Max Differential Pressure', format: (v) => `${v.toFixed(0)} PSI` },
        'min_diff_pressure_psi': { icon: '📊', label: 'Min Differential Pressure', format: (v) => `${v.toFixed(0)} PSI` },

        // Temperature Specifications (ALL variations from database)
        'medium_temp_min_c': { icon: '🌡️', label: 'Medium Temp Min', format: (v) => `${v}°C` },
        'medium_temp_max_c': { icon: '🌡️', label: 'Medium Temp Max', format: (v) => `${v}°C` },
        'ambient_temp_min_c': { icon: '🌡️', label: 'Ambient Temp Min', format: (v) => `${v}°C` },
        'ambient_temp_max_c': { icon: '🌡️', label: 'Ambient Temp Max', format: (v) => `${v}°C` },

        // Material and Construction
        'body_material': { icon: '🔩', label: 'Body Material', format: (v) => v },
        'seal_material': { icon: '🔩', label: 'Seal Material', format: (v) => v },

        // Valve Operations
        'valve_operation': { icon: '⚙️', label: 'Valve Operation', format: (v) => v },

        // Data Quality
        'data_completeness': { icon: '📊', label: 'Data Completeness', format: (v) => `${v.toFixed(0)}%` },

        // TXV / Expansion Valve Specific Fields
        'capacity_kw': { icon: '⚡', label: 'Capacity (kW)', format: (v) => `${v} kW` },
        'capacity_tr': { icon: '❄️', label: 'Capacity (TR)', format: (v) => `${v} TR` },
        'bleed_percent': { icon: '💨', label: 'Bleed', format: (v) => `${v}%` },
        'equalization_size_in': { icon: '📏', label: 'Equalization Size', format: (v) => `${v}"` },
        'equalization_connection_type': { icon: '🔧', label: 'Equalization Connection', format: (v) => v },
        'equalizer_tube_length_in': { icon: '📏', label: 'Equalizer Tube Length', format: (v) => `${v}"` },
        'direction': { icon: '➡️', label: 'Direction', format: (v) => v },
        'check_valve': { icon: '✅', label: 'Check Valve', format: (v) => v },
        'capillary_tube_length_in': { icon: '📏', label: 'Capillary Tube Length', format: (v) => `${v}"` },
        'mop_point_c': { icon: '🌡️', label: 'MOP Point', format: (v) => `${v}°C` },

        // Filter Drier Specific Fields
        'type_designation': { icon: '🏷️', label: 'Type Designation', format: (v) => v },
        'outlet_size_mm': { icon: '📏', label: 'Outlet Size (mm)', format: (v) => `${v} mm` },
        'connection_size': { icon: '📏', label: 'Connection Size', format: (v) => v },
        'connection_solder_size_in': { icon: '🔧', label: 'Solder Size', format: (v) => `${v}"` },
        'connection_weld_size_in': { icon: '🔧', label: 'Weld Size', format: (v) => `${v}"` },
        'filter_application': { icon: '🔬', label: 'Filter Application', format: (v) => v },
    };

    // Fields to skip (internal/irrelevant)
    const skipFields = ['id', 'manufacturer_id', 'created_at', 'updated_at', 'is_active', 'is_competitor', 'data_completeness'];

    console.log('=== generateAllProductSpecs called ===');
    console.log('Product:', product);
    console.log('Total fields in product:', Object.keys(product).length);

    // Iterate through ALL properties of the product
    for (const [key, value] of Object.entries(product)) {
        // Skip if field should be excluded
        if (skipFields.includes(key)) continue;

        // Skip if value is null, undefined, empty string, or 0 (for numeric fields where 0 means no data)
        if (value === null || value === undefined || value === '') continue;
        if (typeof value === 'number' && value === 0) continue;

        // Skip arrays (like refrigerants) for now
        if (Array.isArray(value)) continue;

        // Get metadata for this field
        const metadata = fieldMetadata[key];

        if (metadata) {
            // Use defined metadata - with try-catch to handle any formatting errors
            try {
                specs.push({
                    icon: metadata.icon,
                    label: metadata.label,
                    value: metadata.format(value)
                });
            } catch (e) {
                // If formatting fails, show raw value
                specs.push({
                    icon: metadata.icon,
                    label: metadata.label,
                    value: String(value)
                });
            }
        } else {
            // Field not in metadata - create a generic entry
            const label = key.split('_').map(word => word.charAt(0).toUpperCase() + word.slice(1)).join(' ');
            specs.push({
                icon: '📋',
                label: label,
                value: typeof value === 'number' ? value.toFixed(2) : String(value)
            });
        }
    }

    console.log('Generated specs count:', specs.length);
    console.log('Specs to display:', specs);
    console.log('=== End generateAllProductSpecs ===');

    return specs;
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

// Tab Switching
function switchTab(tabName) {
    // Hide all tabs
    document.getElementById('advancedTab').style.display = 'none';
    document.getElementById('imageTab').style.display = 'none';

    // Show selected tab
    document.getElementById(tabName + 'Tab').style.display = 'block';

    // Update tab button styles
    const tabs = document.querySelectorAll('.tab-btn');
    tabs.forEach(tab => {
        tab.classList.remove('active');
        tab.style.borderBottom = '3px solid transparent';
        tab.style.color = '#6c757d';
    });

    // Highlight active tab
    event.target.classList.add('active');
    event.target.style.borderBottom = '3px solid #ED1C24';
    event.target.style.color = '#212529';
}

// Competitor Panel Functions
function toggleCompetitorPanel() {
    const panel = document.getElementById('competitorPanel');
    panel.classList.toggle('collapsed');
}

async function populateCompetitorPanel(modelNumber, data) {
    const panel = document.getElementById('competitorPanel');
    const context = document.getElementById('competitorContext');
    const model = document.getElementById('competitorModel');
    const mfr = document.getElementById('competitorManufacturer');
    const specs = document.getElementById('competitorSpecs');

    if (!panel) {
        return;
    }

    // Always show panel when we have a model number search
    if (!modelNumber || !data || !data.danfoss_equivalents || data.danfoss_equivalents.length === 0) {
        panel.style.display = 'none';
        return;
    }

    // Show panel
    panel.style.display = 'block';
    panel.classList.remove('collapsed'); // Ensure it's expanded by default

    // Get competitor name if available
    const competitorName = document.getElementById('competitorName') ? document.getElementById('competitorName').value.trim() : '';

    // Set context
    if (competitorName) {
        context.textContent = `Finding Danfoss alternatives for ${competitorName.toUpperCase()} ${modelNumber}`;
    } else {
        context.textContent = `Finding Danfoss alternatives for model ${modelNumber}`;
    }

    // Set product info
    model.textContent = modelNumber;
    mfr.textContent = competitorName || 'Competitor Product';

    // Fetch the actual competitor product from database
    let competitorProduct = null;
    try {
        const response = await fetch(`${API_BASE_URL}/products/by-model/${encodeURIComponent(modelNumber)}`);
        if (response.ok) {
            competitorProduct = await response.json();
        }
    } catch (error) {
        console.error('Error fetching competitor product:', error);
    }

    // Generate comprehensive specs
    let specsHtml = '';

    if (competitorProduct) {
        // We have the actual competitor product - show its specs!
        const allSpecs = generateAllProductSpecs(competitorProduct);

        // Show competitor product specs
        specsHtml = `
            <div style="background: #d1ecf1; padding: 10px; border-radius: 4px; margin-bottom: 10px; font-size: 0.85rem;">
                <strong>📋 Competitor Product Specifications</strong><br>
                ${escapeHtml(competitorProduct.model_number)} - ${escapeHtml(competitorProduct.product_name || 'Product')}
            </div>
        `;

        if (allSpecs.length > 0) {
            allSpecs.forEach(spec => {
                specsHtml += `
                    <div style="display: flex; padding: 10px 12px; border-bottom: 1px solid #f8f9fa;">
                        <div style="flex: 1; font-weight: 600; font-size: 0.85rem; color: #6c757d;">${spec.icon} ${spec.label}</div>
                        <div style="flex: 1; font-size: 0.9rem; text-align: right; color: #212529;">${spec.value}</div>
                    </div>
                `;
            });
        } else {
            specsHtml += '<p style="color: #6c757d; font-size: 0.9rem; padding: 10px;">Limited specification data available</p>';
        }
    } else if (data.danfoss_equivalents[0]) {
        // Fallback: show reference specs from first Danfoss match
        const referenceProduct = data.danfoss_equivalents[0].product;
        const allSpecs = generateAllProductSpecs(referenceProduct);

        specsHtml = `
            <div style="background: #fff3cd; padding: 10px; border-radius: 4px; margin-bottom: 10px; font-size: 0.85rem;">
                <strong>ℹ️ Reference Specifications</strong><br>
                Based on top Danfoss match: ${escapeHtml(referenceProduct.model_number)}
            </div>
        `;

        allSpecs.forEach(spec => {
            specsHtml += `
                <div style="display: flex; padding: 10px 12px; border-bottom: 1px solid #f8f9fa;">
                    <div style="flex: 1; font-weight: 600; font-size: 0.85rem; color: #6c757d;">${spec.icon} ${spec.label}</div>
                    <div style="flex: 1; font-size: 0.9rem; text-align: right; color: #212529;">${spec.value}</div>
                </div>
            `;
        });
    } else {
        specsHtml = '<p style="color: #6c757d; font-size: 0.9rem; padding: 10px;">No specification data available</p>';
    }

    specs.innerHTML = specsHtml;

    // Build comparison table
    buildComparisonTable(data);
}

function buildComparisonTable(data) {
    if (!data || !data.danfoss_equivalents || data.danfoss_equivalents.length === 0) {
        return;
    }

    const comparisonSection = document.getElementById('comparisonSection');
    const comparisonTable = document.getElementById('comparisonTable');

    const topMatches = data.danfoss_equivalents.slice(0, 3);

    let html = '<table style="width: 100%; font-size: 0.85rem; border-collapse: collapse;">';
    html += '<thead><tr style="background: #f8f9fa;">';
    html += '<th style="padding: 8px; text-align: left;">Specification</th>';
    topMatches.forEach((match, idx) => {
        html += `<th style="padding: 8px; text-align: left;">Match ${idx + 1}<br><small>${match.product.model_number}</small></th>`;
    });
    html += '</tr></thead><tbody>';

    const specs = [
        { label: 'Match Score', key: 'match_score', format: (v) => `${v}%` },
        { label: 'Connection', key: 'inlet_connection_type' },
        { label: 'Size', key: 'inlet_size_in', format: (v) => v ? `${v.toFixed(3)}"` : 'N/A' },
        { label: 'Pressure', key: 'max_working_pressure_psi', format: (v) => v ? `${v.toFixed(0)} PSI` : 'N/A' }
    ];

    specs.forEach(spec => {
        html += '<tr>';
        html += `<td style="padding: 8px; font-weight: 600; border-bottom: 1px solid #f8f9fa;">${spec.label}</td>`;

        topMatches.forEach(match => {
            let value;
            if (spec.key === 'match_score') {
                value = spec.format(match.match_score);
            } else {
                const rawValue = match.product[spec.key];
                value = spec.format ? spec.format(rawValue) : (rawValue || 'N/A');
            }
            html += `<td style="padding: 8px; border-bottom: 1px solid #f8f9fa;">${value}</td>`;
        });

        html += '</tr>';
    });

    html += '</tbody></table>';

    comparisonTable.innerHTML = html;
    comparisonSection.style.display = 'block';
}

// Image Upload Handling
document.addEventListener('DOMContentLoaded', () => {
    const imageInput = document.getElementById('imageInput');
    const imagePreview = document.getElementById('imagePreview');
    const previewImg = document.getElementById('previewImg');
    const fileName = document.getElementById('fileName');
    const identifyBtn = document.getElementById('identifyBtn');
    const imageResult = document.getElementById('imageResult');
    const imageResultContent = document.getElementById('imageResultContent');

    if (imageInput) {
        imageInput.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                fileName.textContent = file.name;

                const reader = new FileReader();
                reader.onload = function(e) {
                    previewImg.src = e.target.result;
                    imagePreview.style.display = 'block';
                    imageResult.style.display = 'none';
                };
                reader.readAsDataURL(file);
            }
        });
    }

    if (identifyBtn) {
        identifyBtn.addEventListener('click', async function() {
            const file = imageInput.files[0];
            if (!file) {
                alert('Please select an image first');
                return;
            }

            identifyBtn.disabled = true;
            identifyBtn.textContent = '🔄 Identifying...';

            try {
                const formData = new FormData();
                formData.append('file', file);

                const response = await fetch(`http://localhost:8001/api/v1/products/identify-from-image`, {
                    method: 'POST',
                    body: formData
                });

                if (!response.ok) {
                    const errorData = await response.json();
                    throw new Error(errorData.detail || 'Failed to identify product');
                }

                const data = await response.json();

                // Display results
                let html = '<table style="width: 100%;">';
                const fields = [
                    { key: 'model_number', label: 'Model Number' },
                    { key: 'brand', label: 'Brand/Manufacturer' },
                    { key: 'product_name', label: 'Product Name' }
                ];

                fields.forEach(field => {
                    const value = data[field.key];
                    if (value !== null && value !== undefined && value !== '') {
                        const displayValue = field.format ? field.format(value) : escapeHtml(value);
                        html += `
                            <tr style="border-bottom: 1px solid #dee2e6;">
                                <td style="padding: 10px; font-weight: 600;">${field.label}:</td>
                                <td style="padding: 10px;">${displayValue}</td>
                            </tr>
                        `;
                    }
                });

                html += '</table>';

                // Add search button if model number is available
                if (data.model_number) {
                    html += `
                        <button onclick="searchFromImage('${escapeHtml(data.model_number)}')"
                                class="btn-search" style="width: 100%; margin-top: 15px;">
                            🔍 Find Danfoss Equivalent for ${escapeHtml(data.model_number)}
                        </button>
                    `;
                }

                imageResultContent.innerHTML = html;
                imageResult.style.display = 'block';

            } catch (error) {
                imageResultContent.innerHTML = `<div style="color: #dc3545;"><strong>Error:</strong> ${escapeHtml(error.message)}</div>`;
                imageResult.style.display = 'block';
            } finally {
                identifyBtn.disabled = false;
                identifyBtn.textContent = '🔍 Identify Product';
            }
        });
    }
});

function searchFromImage(modelNumber) {
    // Switch to advanced tab
    switchTab('advanced');

    // Populate model number
    document.getElementById('modelNumber').value = modelNumber;

    // Scroll to top
    window.scrollTo({ top: 0, behavior: 'smooth' });

    // Submit search after a short delay
    setTimeout(() => {
        document.getElementById('specForm').dispatchEvent(new Event('submit'));
    }, 500);
}
