-- Product Matching Database Schema
-- Created: 2025-10-26
-- Description: Database for matching competitor products to Danfoss equivalents

-- ============================================================================
-- MANUFACTURERS
-- ============================================================================

CREATE TABLE IF NOT EXISTS manufacturers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,              -- 'danfoss', 'parker', 'sporlan'
    display_name TEXT NOT NULL,             -- 'Danfoss A/S'
    is_primary BOOLEAN DEFAULT 0,           -- 1 for Danfoss
    website TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_mfr_primary ON manufacturers(is_primary);

-- Seed manufacturer data
INSERT OR IGNORE INTO manufacturers (name, display_name, is_primary, website) VALUES
    ('danfoss', 'Danfoss A/S', 1, 'https://www.danfoss.com'),
    ('parker', 'Parker Hannifin', 0, 'https://www.parker.com'),
    ('sporlan', 'Sporlan Division', 0, 'https://www.parker.com/sporlan'),
    ('sanhua', 'Sanhua Europe', 0, 'https://www.sanhuaeurope.com'),
    ('copeland', 'Copeland Alco Controls', 0, 'https://www.copeland.com');

-- ============================================================================
-- PRODUCTS - Core Product Catalog
-- ============================================================================

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    manufacturer_id INTEGER NOT NULL,

    -- Identification
    product_code TEXT,              -- Actual product/order code (e.g., '042N2208' for Danfoss)
    model_number TEXT NOT NULL,     -- PIM ID / order code (e.g., '068U3996', '023Z1004')
    type_designation TEXT,          -- Type designation (e.g., 'DCL 052', 'DAS 084SVV', 'T 2')
    product_name TEXT,
    series TEXT,                    -- Product series/family (e.g., 'DCL', 'DAS', 'T 2')
    product_type TEXT,              -- 'valve', 'coil', 'expansion_valve', 'filter_drier'

    -- Physical (normalized to inches/mm)
    -- For VALVES - inlet/outlet are critical and separate
    inlet_connection_type TEXT,     -- 'NPT', 'ODF', 'SAE', 'BSP'
    inlet_size_in REAL,             -- inches
    outlet_connection_type TEXT,    -- 'NPT', 'ODF', 'SAE', 'BSP'
    outlet_size_in REAL,            -- inches
    enclosure TEXT,

    -- Legacy/generic connection fields (for compatibility)
    connection_type TEXT,           -- Generic connection type (if inlet/outlet not specified)
    connection_size_in REAL,        -- Generic connection size

    port_size_in REAL,              -- inches (Sporlan uses this)
    orifice_size_mm REAL,           -- mm (Danfoss uses this - functionally equivalent to port_size)
    coil_compatibility TEXT,

    -- Electrical (normalized)
    voltage_ac REAL,                -- VAC
    voltage_dc REAL,                -- VDC
    frequency_hz REAL,              -- 50 or 60
    power_watts REAL,               -- watts
    frequency_range TEXT,
    voltage_range TEXT,

    -- Pressure (normalized to PSI)
    max_working_pressure_psi REAL,  -- MWP
    max_diff_pressure_psi REAL,     -- MOPD
    min_diff_pressure_psi REAL,     -- MinODP

    -- Temperature (normalized to Celsius)
    medium_temp_min_c REAL,
    medium_temp_max_c REAL,
    ambient_temp_min_c REAL,
    ambient_temp_max_c REAL,

    -- Flow
    cv_value REAL,                  -- US flow coefficient
    kv_value REAL,                  -- metric flow coefficient

    -- Materials
    body_material TEXT,
    seal_material TEXT,

    -- Application
    valve_operation TEXT,           -- 'NC', 'NO'

    -- Filter Drier specific fields
    outlet_size_mm REAL,            -- Outlet connection size in mm
    connection_size TEXT,           -- DN size (e.g., 'DN 40', 'DN 50')
    connection_solder_size_in REAL, -- Solder connection size in inches
    connection_weld_size_in REAL,   -- Weld connection size in inches
    filter_application TEXT,        -- Filter application type (e.g., 'High Moisture Capacity')

    -- TXV/Expansion Valve specific fields (based on Danfoss priority specs)
    capacity_kw REAL,               -- Priority 1: Orifice capacity in kW
    capacity_tr REAL,               -- Priority 1: Orifice capacity in Tons of Refrigeration
    bleed_percent REAL,             -- Priority 2: Bleed percentage (if applicable)
    equalization_size_in REAL,      -- Priority 5: External equalization size (inches)
    equalization_connection_type TEXT, -- Priority 5: Equalization connection type
    equalizer_tube_length_in REAL,  -- Priority 4: Equalizer capillary tube length (inches)
    direction TEXT,                 -- Priority 6: Straightway, Angleway, etc.
    check_valve TEXT,               -- Priority 7: Yes/No for built-in check valve
    capillary_tube_length_in REAL,  -- Priority 8: Capillary tube length (inches)
    mop_point_c REAL,               -- MOP (Maximum Operating Pressure) point in Celsius

    -- Quality & Status
    notes TEXT,
    data_completeness REAL,         -- 0-100 score
    is_active BOOLEAN DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (manufacturer_id) REFERENCES manufacturers(id),
    UNIQUE(manufacturer_id, model_number)
);

-- Performance indexes
CREATE INDEX IF NOT EXISTS idx_prod_mfr ON products(manufacturer_id, is_active);
CREATE INDEX IF NOT EXISTS idx_prod_model ON products(model_number);
CREATE INDEX IF NOT EXISTS idx_prod_type ON products(product_type);

-- Valve-specific indexes (critical for matching)
CREATE INDEX IF NOT EXISTS idx_prod_inlet ON products(inlet_connection_type, inlet_size_in);
CREATE INDEX IF NOT EXISTS idx_prod_outlet ON products(outlet_connection_type, outlet_size_in);
CREATE INDEX IF NOT EXISTS idx_prod_pressure ON products(max_working_pressure_psi);
CREATE INDEX IF NOT EXISTS idx_prod_temp ON products(medium_temp_min_c, medium_temp_max_c);
CREATE INDEX IF NOT EXISTS idx_prod_flow ON products(cv_value, kv_value);

-- Coil-specific indexes (critical for matching)
CREATE INDEX IF NOT EXISTS idx_prod_voltage ON products(voltage_ac, voltage_dc);
CREATE INDEX IF NOT EXISTS idx_prod_freq ON products(frequency_hz);
CREATE INDEX IF NOT EXISTS idx_prod_power ON products(power_watts);

-- TXV/Expansion valve indexes (based on Danfoss priority specs)
CREATE INDEX IF NOT EXISTS idx_prod_capacity ON products(capacity_kw, capacity_tr);
CREATE INDEX IF NOT EXISTS idx_prod_direction ON products(direction);
CREATE INDEX IF NOT EXISTS idx_prod_equalization ON products(equalization_size_in, equalization_connection_type);

-- Full-text search on model numbers and names
CREATE VIRTUAL TABLE IF NOT EXISTS products_fts USING fts5(
    model_number,
    product_name,
    series,
    content=products,
    content_rowid=id
);

-- Triggers to keep FTS updated
CREATE TRIGGER IF NOT EXISTS products_fts_insert AFTER INSERT ON products BEGIN
    INSERT INTO products_fts(rowid, model_number, product_name, series)
    VALUES (new.id, new.model_number, new.product_name, new.series);
END;

CREATE TRIGGER IF NOT EXISTS products_fts_update AFTER UPDATE ON products BEGIN
    UPDATE products_fts SET
        model_number = new.model_number,
        product_name = new.product_name,
        series = new.series
    WHERE rowid = new.id;
END;

CREATE TRIGGER IF NOT EXISTS products_fts_delete AFTER DELETE ON products BEGIN
    DELETE FROM products_fts WHERE rowid = old.id;
END;

-- ============================================================================
-- PRODUCT ATTRIBUTES - Extended Attributes (EAV Pattern)
-- ============================================================================

CREATE TABLE IF NOT EXISTS product_attributes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    attr_name TEXT NOT NULL,
    attr_value TEXT,
    attr_numeric REAL,              -- for numeric values
    attr_unit TEXT,                 -- 'mm', 'bar', '°C', etc.

    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_attr_product ON product_attributes(product_id);
CREATE INDEX IF NOT EXISTS idx_attr_name ON product_attributes(attr_name);
CREATE INDEX IF NOT EXISTS idx_attr_numeric ON product_attributes(attr_numeric) WHERE attr_numeric IS NOT NULL;

-- ============================================================================
-- REFRIGERANTS
-- ============================================================================

CREATE TABLE IF NOT EXISTS refrigerants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,      -- 'R22', 'R134a', 'R404A'
    name TEXT,
    type TEXT                       -- 'HFC', 'HCFC', 'Natural'
);

CREATE TABLE IF NOT EXISTS product_refrigerants (
    product_id INTEGER NOT NULL,
    refrigerant_id INTEGER NOT NULL,
    capacity_tons REAL,
    notes TEXT,

    PRIMARY KEY (product_id, refrigerant_id),
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (refrigerant_id) REFERENCES refrigerants(id)
);

CREATE INDEX IF NOT EXISTS idx_pr_product ON product_refrigerants(product_id);
CREATE INDEX IF NOT EXISTS idx_pr_refrig ON product_refrigerants(refrigerant_id);

-- Seed common refrigerants
INSERT OR IGNORE INTO refrigerants (code, name, type) VALUES
    ('R22', 'Chlorodifluoromethane', 'HCFC'),
    ('R134a', 'Tetrafluoroethane', 'HFC'),
    ('R404A', 'R-404A', 'HFC'),
    ('R407C', 'R-407C', 'HFC'),
    ('R410A', 'R-410A', 'HFC'),
    ('R507', 'R-507', 'HFC'),
    ('R717', 'Ammonia', 'Natural'),
    ('R744', 'CO2', 'Natural');

-- ============================================================================
-- VALVE-COIL COMPATIBILITY
-- ============================================================================

CREATE TABLE IF NOT EXISTS valve_coil_compatibility (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    valve_id INTEGER NOT NULL,
    coil_id INTEGER NOT NULL,
    compatibility_type TEXT DEFAULT 'compatible',  -- 'recommended', 'compatible', 'alternative'
    notes TEXT,

    FOREIGN KEY (valve_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (coil_id) REFERENCES products(id) ON DELETE CASCADE,
    UNIQUE(valve_id, coil_id)
);

CREATE INDEX IF NOT EXISTS idx_vc_valve ON valve_coil_compatibility(valve_id);
CREATE INDEX IF NOT EXISTS idx_vc_coil ON valve_coil_compatibility(coil_id);

-- ============================================================================
-- PRODUCT MATCHES - Pre-computed Matches
-- ============================================================================

CREATE TABLE IF NOT EXISTS product_matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_product_id INTEGER NOT NULL,     -- Competitor product
    target_product_id INTEGER NOT NULL,     -- Danfoss product

    match_score REAL NOT NULL,              -- 0-100
    match_type TEXT NOT NULL,               -- 'exact', 'equivalent', 'similar', 'alternative'

    -- Match criteria flags
    connection_match BOOLEAN,
    electrical_match BOOLEAN,
    pressure_match BOOLEAN,
    temperature_match BOOLEAN,
    refrigerant_match BOOLEAN,

    -- Differences for display
    key_differences TEXT,                   -- JSON array

    computed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (source_product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (target_product_id) REFERENCES products(id) ON DELETE CASCADE,
    UNIQUE(source_product_id, target_product_id)
);

CREATE INDEX IF NOT EXISTS idx_match_source ON product_matches(source_product_id, match_score DESC);
CREATE INDEX IF NOT EXISTS idx_match_target ON product_matches(target_product_id);
CREATE INDEX IF NOT EXISTS idx_match_score ON product_matches(match_score DESC);
CREATE INDEX IF NOT EXISTS idx_match_type ON product_matches(match_type);

-- ============================================================================
-- SEARCH LOGS - Analytics
-- ============================================================================

CREATE TABLE IF NOT EXISTS search_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT,
    search_type TEXT,               -- 'model', 'spec', 'fuzzy'
    results_count INTEGER,
    top_result_id INTEGER,
    user_selected_id INTEGER,
    response_time_ms INTEGER,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (top_result_id) REFERENCES products(id),
    FOREIGN KEY (user_selected_id) REFERENCES products(id)
);

CREATE INDEX IF NOT EXISTS idx_search_time ON search_logs(timestamp);
