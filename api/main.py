#!/usr/bin/env python3
"""
Product Matching API

FastAPI backend for finding Danfoss equivalents to competitor products.
"""

from fastapi import FastAPI, HTTPException, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional, Tuple
import sqlite3
import json
import os
from pathlib import Path
from contextlib import contextmanager
import tempfile
import logging

from api.models import (
    SearchResponse,
    AutocompleteResponse,
    ProductDetailResponse,
    ErrorResponse,
    DanfossEquivalent,
    Product,
    KeySpec,
    CompatibleCoil,
    FieldMatch,
    ImageIdentificationResponse,
    ProductCategory,
    ProductMatch,
    MatchRequest,
    ScanMatchResponse,
    CategoriesResponse,
    Category,
    CategoryKeySpec
)

# Import the product identifier
try:
    from gemini_extractor.product_identifier import GeminiProductIdentifier
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    logging.warning("Gemini product identifier not available")

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Product Matching API",
    description="Find Danfoss equivalents to competitor HVAC products",
    version="1.0.0"
)

# CORS configuration for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure properly for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database path - resolve relative to project root
PROJECT_ROOT = Path(__file__).parent.parent
DB_PATH = str(PROJECT_ROOT / "database" / "products.db")

@contextmanager
def get_db():
    """Database connection context manager"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def get_manufacturer_id(cursor, manufacturer_name: str) -> Optional[int]:
    """Get manufacturer ID by name"""
    if not manufacturer_name:
        return None
    cursor.execute(
        "SELECT id FROM manufacturers WHERE name = ? OR display_name = ?",
        (manufacturer_name.lower(), manufacturer_name)
    )
    result = cursor.fetchone()
    return result[0] if result else None


def get_product_by_manufacturer_and_model(cursor, manufacturer_id: int, model_number: str) -> Optional[dict]:
    """Get product by manufacturer and model number.

    When multiple products have the same model number, prefer the one with:
    1. Most complete spec data (inlet_size, outlet_size, pressure)
    2. Highest pre-computed match score
    """
    # First, try to get the product with the best specs and match scores
    cursor.execute("""
        SELECT p.*,
               COALESCE(MAX(pm.match_score), 0) as best_match_score,
               (CASE WHEN p.inlet_size_in IS NOT NULL THEN 1 ELSE 0 END +
                CASE WHEN p.outlet_size_in IS NOT NULL THEN 1 ELSE 0 END +
                CASE WHEN p.max_working_pressure_psi IS NOT NULL THEN 1 ELSE 0 END +
                CASE WHEN p.inlet_connection_type IS NOT NULL THEN 1 ELSE 0 END) as spec_completeness
        FROM products p
        LEFT JOIN product_matches pm ON p.id = pm.source_product_id
        WHERE p.manufacturer_id = ? AND p.model_number = ?
        GROUP BY p.id
        ORDER BY spec_completeness DESC, best_match_score DESC
        LIMIT 1
    """, (manufacturer_id, model_number))

    result = cursor.fetchone()
    if result:
        # Convert to dict and remove the computed columns
        product_dict = dict(result)
        product_dict.pop('best_match_score', None)
        product_dict.pop('spec_completeness', None)
        return product_dict
    return None


def search_competitor_product_by_model(cursor, model_number: str) -> Optional[dict]:
    """Search for a competitor product by model number across all non-Danfoss manufacturers.

    Tries multiple matching strategies:
    1. Exact match (prefer products with best specs and match scores)
    2. Partial match (contains)
    3. Hyphen-separated parts matching (if model_number contains '-')
    """
    # Strategy 1: Exact match across all competitor manufacturers
    # Prefer products with most complete specs and best match scores
    cursor.execute("""
        SELECT p.*, m.name as manufacturer_name, m.display_name as manufacturer_display_name,
               COALESCE(MAX(pm.match_score), 0) as best_match_score,
               (CASE WHEN p.inlet_size_in IS NOT NULL THEN 1 ELSE 0 END +
                CASE WHEN p.outlet_size_in IS NOT NULL THEN 1 ELSE 0 END +
                CASE WHEN p.max_working_pressure_psi IS NOT NULL THEN 1 ELSE 0 END +
                CASE WHEN p.inlet_connection_type IS NOT NULL THEN 1 ELSE 0 END) as spec_completeness
        FROM products p
        JOIN manufacturers m ON p.manufacturer_id = m.id
        LEFT JOIN product_matches pm ON p.id = pm.source_product_id
        WHERE p.model_number = ? AND m.is_primary = 0
        GROUP BY p.id
        ORDER BY spec_completeness DESC, best_match_score DESC
        LIMIT 1
    """, (model_number,))

    result = cursor.fetchone()
    if result:
        product_dict = dict(result)
        product_dict.pop('best_match_score', None)
        product_dict.pop('spec_completeness', None)
        return product_dict

    # Strategy 2: Partial match (contains)
    cursor.execute("""
        SELECT p.*, m.name as manufacturer_name, m.display_name as manufacturer_display_name
        FROM products p
        JOIN manufacturers m ON p.manufacturer_id = m.id
        WHERE p.model_number LIKE ? AND m.is_primary = 0
        LIMIT 1
    """, (f"%{model_number}%",))

    result = cursor.fetchone()
    if result:
        return dict(result)

    # Strategy 3: Hyphen-separated parts matching
    # First part = series/product family (e.g., "BBIZE")
    # Remaining parts = specifications (capacity, charge type, connection, etc.)
    if '-' in model_number:
        query_parts = [p.strip() for p in model_number.split('-') if p.strip()]

        if query_parts:
            first_part = query_parts[0]  # Series/family identifier (e.g., "BBIZE")
            remaining_parts = query_parts[1:] if len(query_parts) > 1 else []

            like_first = f"%{first_part}%"

            # Build match score for ranking - weight first part match higher
            # First part match = 10 points, each remaining part = 1-2 points
            match_score_parts = [
                "(CASE WHEN p.series LIKE ? OR p.product_name LIKE ? THEN 10 ELSE 0 END)"
            ]
            all_params = [like_first, like_first]

            # Remaining parts match against various specification columns (for scoring only)
            for part in remaining_parts:
                like_part = f"%{part}%"
                # Match against model_number, connection type, body_material, product_name
                match_score_parts.append(f"""
                    (CASE WHEN p.model_number LIKE ? THEN 2
                     WHEN p.inlet_connection_type LIKE ? OR p.outlet_connection_type LIKE ? THEN 1
                     WHEN p.body_material LIKE ? THEN 1
                     WHEN p.product_name LIKE ? THEN 1
                     ELSE 0 END)
                """)
                all_params.extend([like_part, like_part, like_part, like_part, like_part])

            match_score_sql = " + ".join(match_score_parts)

            # WHERE clause: first part MUST match series/product_name/model_number
            # Add params for WHERE clause
            all_params.extend([like_first, like_first, like_first, 0])

            query = f"""
                SELECT p.*, m.name as manufacturer_name, m.display_name as manufacturer_display_name,
                       ({match_score_sql}) as match_score
                FROM products p
                JOIN manufacturers m ON p.manufacturer_id = m.id
                WHERE (p.series LIKE ? OR p.product_name LIKE ? OR p.model_number LIKE ?)
                  AND m.is_primary = ?
                ORDER BY match_score DESC
                LIMIT 1
            """

            cursor.execute(query, all_params)
            result = cursor.fetchone()
            if result:
                return dict(result)

    return None


def get_refrigerants(cursor, product_id: int) -> List[str]:
    """Get refrigerants for a product"""
    cursor.execute("""
        SELECT r.code
        FROM refrigerants r
        JOIN product_refrigerants pr ON r.id = pr.refrigerant_id
        WHERE pr.product_id = ?
    """, (product_id,))

    refrigerants_raw = [row[0] for row in cursor.fetchall()]
    # todo: remove this after db is fixed
    refrigerants = []
    for r in refrigerants_raw:
        if ';' in r:
            refrigerants.extend(r.split(';'))
        else:
            refrigerants.append(r)
    return refrigerants


def get_matches(cursor, source_product_id: int, limit: int = 10) -> List[dict]:
    """Get pre-computed matches for a product"""
    cursor.execute("""
        SELECT
            pm.target_product_id,
            pm.match_score,
            pm.match_type,
            pm.key_differences,
            p.product_code,
            p.model_number,
            p.type_designation,
            p.product_name,
            p.series,
            p.product_type,
            p.inlet_connection_type,
            p.inlet_size_in,
            p.outlet_connection_type,
            p.outlet_size_in,
            p.connection_type,
            p.max_working_pressure_psi,
            p.max_diff_pressure_psi,
            p.medium_temp_min_c,
            p.medium_temp_max_c,
            p.voltage_ac,
            p.voltage_dc,
            p.frequency_hz,
            p.power_watts,
            p.cv_value,
            p.kv_value,
            p.orifice_size_mm,
            p.outlet_size_mm,
            p.connection_size,
            p.connection_solder_size_in,
            p.connection_weld_size_in,
            p.filter_application,
            p.capacity_kw,
            p.capacity_tr,
            p.bleed_percent,
            p.equalization_size_in,
            p.equalization_connection_type,
            p.equalizer_tube_length_in,
            p.direction,
            p.check_valve,
            p.capillary_tube_length_in,
            p.mop_point_c
        FROM product_matches pm
        JOIN products p ON pm.target_product_id = p.id
        WHERE pm.source_product_id = ?
        ORDER BY pm.match_score DESC,
                 CASE WHEN p.series LIKE 'DCL%' THEN 0 ELSE 1 END,
                 LENGTH(p.model_number),
                 p.model_number
        LIMIT ?
    """, (source_product_id, limit))

    matches = []
    for row in cursor.fetchall():
        match = dict(row)

        # Parse key_differences JSON
        if match['key_differences']:
            try:
                match['key_differences'] = json.loads(match['key_differences'])
            except:
                match['key_differences'] = []
        else:
            match['key_differences'] = []

        # Get refrigerants for this Danfoss product
        match['refrigerants'] = get_refrigerants(cursor, match['target_product_id'])

        matches.append(match)

    return matches


def format_key_specs(product: dict, source_product: dict, differences: List[dict]) -> List[KeySpec]:
    """Format key specifications with match status.

    Returns ALL key specs for the product type, with '-' for missing values.
    This ensures the frontend can display a complete spec sheet.
    """
    specs = []
    product_type = product.get('product_type')

    # Filter drier specific key specs (priority order from CATEGORY_KEY_SPECS)
    if product_type == 'filter_drier':
        # Priority 1 - Type designation
        type_designation = product.get('type_designation')
        specs.append(KeySpec(
            key="Type Designation",
            value=str(type_designation) if type_designation else "-"
        ))

        # Priority 2 - Outlet connection type
        outlet_conn_type = product.get('outlet_connection_type')
        specs.append(KeySpec(
            key="Outlet Connection Type",
            value=str(outlet_conn_type) if outlet_conn_type else "-"
        ))

        # Priority 3 - Outlet connection size (in)
        outlet_size = product.get('outlet_size_in')
        specs.append(KeySpec(
            key="Outlet Size",
            value=f"{outlet_size}\"" if outlet_size else "-"
        ))

        # Priority 4 - Inlet connection type
        inlet_conn_type = product.get('inlet_connection_type')
        specs.append(KeySpec(
            key="Inlet Connection Type",
            value=str(inlet_conn_type) if inlet_conn_type else "-"
        ))

        # Priority 5 - Inlet size (in)
        inlet_size = product.get('inlet_size_in')
        specs.append(KeySpec(
            key="Inlet Size",
            value=f"{inlet_size}\"" if inlet_size else "-"
        ))

        # Priority 6 - Connection type
        conn_type = product.get('connection_type')
        specs.append(KeySpec(
            key="Connection Type",
            value=str(conn_type) if conn_type else "-"
        ))

        # Priority 7 - Connection size (DN)
        conn_size = product.get('connection_size')
        specs.append(KeySpec(
            key="Connection Size",
            value=str(conn_size) if conn_size else "-"
        ))

        # Priority 8 - Connection Solder size
        solder_size = product.get('connection_solder_size_in')
        specs.append(KeySpec(
            key="Solder Size",
            value=f"{solder_size}\"" if solder_size else "-"
        ))

        # Priority 9 - Connection Weld size
        weld_size = product.get('connection_weld_size_in')
        specs.append(KeySpec(
            key="Weld Size",
            value=f"{weld_size}\"" if weld_size else "-"
        ))

        # Priority 10 - Filter application
        filter_app = product.get('filter_application')
        specs.append(KeySpec(
            key="Filter Application",
            value=str(filter_app) if filter_app else "-"
        ))

        return specs

    # TXV / Expansion valve specific key specs (priority order from CATEGORY_KEY_SPECS)
    if product_type == 'expansion_valve':
        # Priority 1 - Capacity kW
        capacity_kw = product.get('capacity_kw')
        specs.append(KeySpec(
            key="Capacity (kW)",
            value=f"{capacity_kw} kW" if capacity_kw else "-"
        ))

        # Priority 1 - Capacity TR
        capacity_tr = product.get('capacity_tr')
        specs.append(KeySpec(
            key="Capacity (TR)",
            value=f"{capacity_tr} TR" if capacity_tr else "-"
        ))

        # Priority 2 - Bleed percentage
        bleed_percent = product.get('bleed_percent')
        specs.append(KeySpec(
            key="Bleed",
            value=f"{bleed_percent}%" if bleed_percent else "-"
        ))

        # Priority 2 - Inlet connection
        inlet_conn_type = product.get('inlet_connection_type')
        inlet_size = product.get('inlet_size_in')
        inlet_value = "-"
        if inlet_size and inlet_conn_type:
            inlet_value = f"{inlet_size}\" {inlet_conn_type}"
        elif inlet_size:
            inlet_value = f"{inlet_size}\""
        elif inlet_conn_type:
            inlet_value = inlet_conn_type
        specs.append(KeySpec(
            key="Inlet Connection",
            value=inlet_value
        ))

        # Priority 3 - Outlet connection
        outlet_conn_type = product.get('outlet_connection_type')
        outlet_size = product.get('outlet_size_in')
        outlet_value = "-"
        if outlet_size and outlet_conn_type:
            outlet_value = f"{outlet_size}\" {outlet_conn_type}"
        elif outlet_size:
            outlet_value = f"{outlet_size}\""
        elif outlet_conn_type:
            outlet_value = outlet_conn_type
        specs.append(KeySpec(
            key="Outlet Connection",
            value=outlet_value
        ))

        # Priority 4 - Equalizer tube length
        equalizer_tube_length = product.get('equalizer_tube_length_in')
        specs.append(KeySpec(
            key="Equalizer Tube Length",
            value=f"{equalizer_tube_length}\"" if equalizer_tube_length else "-"
        ))

        # Priority 5 - Equalization connection
        equalization_conn_type = product.get('equalization_connection_type')
        equalization_size = product.get('equalization_size_in')
        equalization_value = "-"
        if equalization_size and equalization_conn_type:
            equalization_value = f"{equalization_size}\" {equalization_conn_type}"
        elif equalization_size:
            equalization_value = f"{equalization_size}\""
        elif equalization_conn_type:
            equalization_value = equalization_conn_type
        specs.append(KeySpec(
            key="Equalization",
            value=equalization_value
        ))

        # Priority 6 - Direction
        direction = product.get('direction')
        specs.append(KeySpec(
            key="Direction",
            value=str(direction) if direction else "-"
        ))

        # Priority 7 - Check valve
        check_valve = product.get('check_valve')
        specs.append(KeySpec(
            key="Check Valve",
            value=str(check_valve) if check_valve else "-"
        ))

        # Priority 8 - Capillary tube length
        capillary_tube_length = product.get('capillary_tube_length_in')
        specs.append(KeySpec(
            key="Capillary Tube Length",
            value=f"{capillary_tube_length}\"" if capillary_tube_length else "-"
        ))

        # Additional useful fields
        # Max pressure
        pressure = product.get('max_working_pressure_psi')
        specs.append(KeySpec(
            key="Max Pressure",
            value=f"{pressure:.0f} PSI" if pressure else "-"
        ))

        # Temperature range
        temp_min = product.get('medium_temp_min_c')
        temp_max = product.get('medium_temp_max_c')
        if temp_min is not None and temp_max is not None:
            temp_value = f"{temp_min}°C to {temp_max}°C"
        elif temp_min is not None:
            temp_value = f"Min: {temp_min}°C"
        elif temp_max is not None:
            temp_value = f"Max: {temp_max}°C"
        else:
            temp_value = "-"
        specs.append(KeySpec(
            key="Temperature Range",
            value=temp_value
        ))

        # MOP point
        mop_point = product.get('mop_point_c')
        specs.append(KeySpec(
            key="MOP Point",
            value=f"{mop_point}°C" if mop_point else "-"
        ))

        return specs

    # Generic key specs for other product types
    # Connection type
    inlet_type = product.get('inlet_connection_type')
    if inlet_type:
        source_inlet = source_product.get('inlet_connection_type')
        status = 'match' if inlet_type == source_inlet else 'different'
        icon = '✅' if status == 'match' else '⚠️'

        size_str = f"{product.get('inlet_size_in', 0):.3f}\"" if product.get('inlet_size_in') else 'N/A'
        specs.append(KeySpec(
            key="Connection",
            value=f"{size_str} {inlet_type} inlet/outlet"
        ))

    # Pressure
    pressure = product.get('max_working_pressure_psi')
    if pressure:
        specs.append(KeySpec(
            key="Max Pressure",
            value=f"{pressure:.0f} PSI"
        ))

    # Temperature range
    temp_min = product.get('medium_temp_min_c')
    temp_max = product.get('medium_temp_max_c')
    if temp_min is not None and temp_max is not None:
        specs.append(KeySpec(
            key="Temperature",
            value=f"{temp_min}°C to {temp_max}°C"
        ))

    # Voltage
    voltage_ac = product.get('voltage_ac')
    voltage_dc = product.get('voltage_dc')
    if voltage_ac:
        specs.append(KeySpec(
            key="Voltage",
            value=f"{voltage_ac:.0f}V AC"
        ))
    elif voltage_dc:
        specs.append(KeySpec(
            key="Voltage",
            value=f"{voltage_dc:.0f}V DC"
        ))

    # Flow coefficient
    cv = product.get('cv_value')
    kv = product.get('kv_value')
    if cv:
        specs.append(KeySpec(
            key="Flow (Cv)",
            value=f"{cv:.2f}"
        ))
    elif kv:
        specs.append(KeySpec(
            key="Flow (Kv)",
            value=f"{kv:.2f}"
        ))

    return specs


def get_compatible_coils(cursor, valve_id: int) -> List[CompatibleCoil]:
    """Get compatible coils for a valve"""
    cursor.execute("""
        SELECT
            p.id,
            p.model_number,
            p.voltage_ac,
            p.voltage_dc,
            p.frequency_hz,
            p.power_watts
        FROM products p
        JOIN valve_coil_compatibility vcc ON p.id = vcc.coil_id
        WHERE vcc.valve_id = ?
        ORDER BY p.model_number
    """, (valve_id,))

    coils = []
    for row in cursor.fetchall():
        voltage = f"{row['voltage_ac']:.0f}V AC" if row['voltage_ac'] else f"{row['voltage_dc']:.0f}V DC" if row['voltage_dc'] else "N/A"
        power = f"{row['power_watts']:.0f}W" if row['power_watts'] else "N/A"

        coils.append(CompatibleCoil(
            model_number=row['model_number'],
            voltage=voltage,
            frequency=f"{row['frequency_hz']:.0f}Hz" if row['frequency_hz'] else "N/A",
            power=power
        ))

    return coils


@app.get("/", tags=["Health"])
async def root():
    """API health check"""
    return {
        "status": "ok",
        "service": "Product Matching API",
        "version": "1.0.0"
    }


@app.get("/api/v1/products/search", response_model=SearchResponse, tags=["Search"])
async def search_products(
    model_number: str = Query(..., description="Competitor product model number"),
    manufacturer: Optional[str] = Query(None, description="Competitor manufacturer name (optional, e.g., 'sporlan', 'parker')"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of results")
):
    """
    Search for Danfoss equivalents to a competitor product.

    Returns a list of matching Danfoss products with similarity scores.
    """
    with get_db() as conn:
        cursor = conn.cursor()

        source_product = None
        detected_manufacturer = manufacturer

        if manufacturer:
            # Manufacturer provided - search within that manufacturer
            mfr_id = get_manufacturer_id(cursor, manufacturer)
            if not mfr_id:
                raise HTTPException(
                    status_code=404,
                    detail=f"Manufacturer '{manufacturer}' not found"
                )

            # Get source product
            source_product = get_product_by_manufacturer_and_model(cursor, mfr_id, model_number)
            if not source_product:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product '{model_number}' not found for manufacturer '{manufacturer}'"
                )
        else:
            # No manufacturer provided - search across all competitors using multi-strategy matching
            source_product = search_competitor_product_by_model(cursor, model_number)
            if source_product:
                detected_manufacturer = source_product.get('manufacturer_display_name') or source_product.get('manufacturer_name')
            else:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product '{model_number}' not found in any competitor catalog. Try providing a manufacturer name."
                )

        # Get matches
        matches = get_matches(cursor, source_product['id'], limit)

        if not matches:
            return SearchResponse(
                query={
                    "model_number": model_number,
                    "manufacturer": detected_manufacturer
                },
                total_results=0,
                danfoss_equivalents=[]
            )

        # Format response
        equivalents = []
        for match in matches:
            # Get compatible coils
            compatible_coils = get_compatible_coils(cursor, match['target_product_id'])

            # Format key specs
            key_specs = format_key_specs(match, source_product, match['key_differences'])

            # Create product object
            product = Product(
                id=match['target_product_id'],
                product_code=match.get('product_code'),
                model_number=match['model_number'],
                type_designation=match.get('type_designation'),
                product_name=match['product_name'],
                series=match['series'],
                manufacturer="Danfoss A/S",
                product_type=match.get('product_type'),

                # Connections
                inlet_connection_type=match.get('inlet_connection_type'),
                inlet_size_in=match.get('inlet_size_in'),
                outlet_connection_type=match.get('outlet_connection_type'),
                outlet_size_in=match.get('outlet_size_in'),
                connection_type=match.get('connection_type'),
                connection_size_in=match.get('connection_size_in'),
                port_size_in=match.get('port_size_in'),

                # Filter drier specific fields
                outlet_size_mm=match.get('outlet_size_mm'),
                connection_size=match.get('connection_size'),
                connection_solder_size_in=match.get('connection_solder_size_in'),
                connection_weld_size_in=match.get('connection_weld_size_in'),
                filter_application=match.get('filter_application'),

                # Pressure
                max_working_pressure_psi=match.get('max_working_pressure_psi'),
                max_diff_pressure_psi=match.get('max_diff_pressure_psi'),
                min_diff_pressure_psi=match.get('min_diff_pressure_psi'),

                # Temperature
                medium_temp_min_c=match.get('medium_temp_min_c'),
                medium_temp_max_c=match.get('medium_temp_max_c'),
                ambient_temp_min_c=match.get('ambient_temp_min_c'),
                ambient_temp_max_c=match.get('ambient_temp_max_c'),

                # Electrical
                voltage_ac=match.get('voltage_ac'),
                voltage_dc=match.get('voltage_dc'),
                voltage_range=match.get('voltage_range'),
                frequency_hz=match.get('frequency_hz'),
                frequency_range=match.get('frequency_range'),
                power_watts=match.get('power_watts'),

                # Flow
                cv_value=match.get('cv_value'),
                kv_value=match.get('kv_value'),
                orifice_size_mm=match.get('orifice_size_mm'),

                # Materials
                body_material=match.get('body_material'),
                seal_material=match.get('seal_material'),

                # Operation
                valve_operation=match.get('valve_operation'),

                # Additional
                enclosure=match.get('enclosure'),
                coil_compatibility=match.get('coil_compatibility'),
                notes=match.get('notes'),

                # Refrigerants
                refrigerants=match['refrigerants']
            )

            equivalent = DanfossEquivalent(
                match_score=round(match['match_score'], 1),
                match_type=match['match_type'],
                product=product,
                key_specs=key_specs,
                compatible_coils=compatible_coils,
                differences=match['key_differences']
            )

            equivalents.append(equivalent)

        return SearchResponse(
            query={
                "model_number": model_number,
                "manufacturer": detected_manufacturer
            },
            total_results=len(equivalents),
            danfoss_equivalents=equivalents
        )


@app.get("/api/v1/products/autocomplete", response_model=AutocompleteResponse, tags=["Search"])
async def autocomplete(
    q: str = Query(..., min_length=1, description="Search query"),
    manufacturer: Optional[str] = Query(None, description="Filter by manufacturer"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of suggestions")
):
    """
    Autocomplete product model numbers.

    Returns suggestions as the user types.
    Supports:
    - Prefix matching (e.g., "BBIZE" matches "BBIZE-6-GA")
    - Contains matching (e.g., "6-GA" matches "BBIZE-6-GA-B15")
    - Part matching with "-" separator (e.g., "BBIZE-6" searches for series=BBIZE with size/capacity=6)
    """
    with get_db() as conn:
        cursor = conn.cursor()

        # Split query by "-" to search parts
        query_parts = [p.strip() for p in q.split('-') if p.strip()]

        # Build search conditions
        # 1. Exact prefix match on model_number
        # 2. Contains match on model_number
        # 3. Match parts against series, model_number

        if manufacturer:
            mfr_id = get_manufacturer_id(cursor, manufacturer)
            if not mfr_id:
                raise HTTPException(
                    status_code=404,
                    detail=f"Manufacturer '{manufacturer}' not found"
                )

            # Search with multiple strategies
            cursor.execute("""
                SELECT DISTINCT
                    p.model_number,
                    m.display_name as manufacturer,
                    p.product_name,
                    p.series,
                    CASE
                        WHEN p.model_number LIKE ? THEN 1  -- Exact prefix match
                        WHEN p.model_number LIKE ? THEN 2  -- Contains match
                        WHEN p.series LIKE ? THEN 3        -- Series match
                        ELSE 4
                    END as match_rank
                FROM products p
                JOIN manufacturers m ON p.manufacturer_id = m.id
                WHERE p.manufacturer_id = ?
                  AND (
                    p.model_number LIKE ?
                    OR p.model_number LIKE ?
                    OR p.series LIKE ?
                  )
                ORDER BY match_rank, p.model_number
                LIMIT ?
            """, (f"{q}%", f"%{q}%", f"%{query_parts[0]}%",
                  mfr_id, f"{q}%", f"%{q}%", f"%{query_parts[0]}%", limit))
        else:
            # Search across all competitor manufacturers (not Danfoss)
            cursor.execute("""
                SELECT DISTINCT
                    p.model_number,
                    m.display_name as manufacturer,
                    p.product_name,
                    p.series,
                    CASE
                        WHEN p.model_number LIKE ? THEN 1  -- Exact prefix match
                        WHEN p.model_number LIKE ? THEN 2  -- Contains match
                        WHEN p.series LIKE ? THEN 3        -- Series match
                        ELSE 4
                    END as match_rank
                FROM products p
                JOIN manufacturers m ON p.manufacturer_id = m.id
                WHERE m.is_primary = 0
                  AND (
                    p.model_number LIKE ?
                    OR p.model_number LIKE ?
                    OR p.series LIKE ?
                  )
                ORDER BY match_rank, p.model_number
                LIMIT ?
            """, (f"{q}%", f"%{q}%", f"%{query_parts[0]}%",
                  f"{q}%", f"%{q}%", f"%{query_parts[0]}%", limit))

        suggestions = [
            {
                "model_number": row[0],
                "manufacturer": row[1],
                "product_name": row[2],
                "series": row[3]
            }
            for row in cursor.fetchall()
        ]

        return AutocompleteResponse(suggestions=suggestions)


@app.get("/api/v1/products/search-by-specs", response_model=SearchResponse, tags=["Search"])
async def search_by_specifications(
    model_number: Optional[str] = Query(None, description="Competitor model number (e.g., A3P1)"),
    competitor_name: Optional[str] = Query(None, description="Competitor or product name (optional)"),
    orifice_size_mm: Optional[float] = Query(None, description="Orifice size in mm"),
    supply_voltage_v: Optional[float] = Query(None, description="Supply voltage in volts"),
    frequency_hz: Optional[float] = Query(None, description="Frequency in Hz"),
    inlet_connection_size: Optional[float] = Query(None, description="Inlet connection size"),
    inlet_unit: Optional[str] = Query("mm", description="Inlet size unit: 'mm' or 'in'"),
    outlet_connection_size: Optional[float] = Query(None, description="Outlet connection size"),
    outlet_unit: Optional[str] = Query("mm", description="Outlet size unit: 'mm' or 'in'"),
    connection_size: Optional[float] = Query(None, description="General connection size"),
    connection_unit: Optional[str] = Query("mm", description="Connection size unit: 'mm' or 'in'"),
    power_consumption_w: Optional[float] = Query(None, description="Power consumption in watts"),
    flow_value: Optional[float] = Query(None, description="Flow coefficient value"),
    flow_unit: Optional[str] = Query("Kv", description="Flow unit: 'Kv' or 'Cv'"),
    pressure_unit: Optional[str] = Query("bar", description="Pressure unit: 'bar' or 'psi'"),
    max_working_pressure: Optional[float] = Query(None, description="Max working pressure"),
    min_medium_temp_c: Optional[float] = Query(None, description="Minimum medium temperature in °C"),
    max_medium_temp_c: Optional[float] = Query(None, description="Maximum medium temperature in °C")
):
    """
    Search for Danfoss products by specifications or competitor model number.

    At least one parameter must be provided.

    If model_number is provided, it will look up the competitor product and use its specs.
    Returns ALL Danfoss products that match, with dynamic result count based on match quality:
    - If best match >= 80%: returns all products >= 80%
    - Otherwise: returns products >= 30%
    """
    with get_db() as conn:
        cursor = conn.cursor()

        # If model_number is provided, first check if it's a Danfoss product
        is_danfoss_product = False
        source_product_type = None  # Track product type for filtering Danfoss results
        if model_number:
            # Check if this is a Danfoss product
            cursor.execute("""
                SELECT * FROM products
                WHERE model_number = ?
                AND manufacturer_id = (SELECT id FROM manufacturers WHERE name = 'danfoss')
                LIMIT 1
            """, (model_number,))

            danfoss_product = cursor.fetchone()

            if danfoss_product:
                # This is a Danfoss product
                is_danfoss_product = True
                product_dict = dict(danfoss_product)

                # Check if any specifications were provided (beyond just model_number)
                specs_provided = any([
                    orifice_size_mm, supply_voltage_v, frequency_hz, inlet_connection_size,
                    outlet_connection_size, connection_size, power_consumption_w, flow_value,
                    max_working_pressure, min_medium_temp_c is not None, max_medium_temp_c is not None
                ])

                # If no specs provided, return as 100% exact match (just model lookup)
                if not specs_provided:
                    # Get refrigerants
                    cursor.execute("""
                        SELECT r.code FROM refrigerants r
                        JOIN product_refrigerants pr ON r.id = pr.refrigerant_id
                        WHERE pr.product_id = ?
                    """, (product_dict['id'],))
                    refrigerants = [row[0] for row in cursor.fetchall()]

                    # Build product response
                    product = Product(
                        id=product_dict['id'],
                        product_code=product_dict.get('product_code'),
                        model_number=product_dict['model_number'],
                        type_designation=product_dict.get('type_designation'),
                        product_name=product_dict['product_name'],
                        series=product_dict['series'],
                        manufacturer="Danfoss A/S",
                        product_type=product_dict.get('product_type'),
                        inlet_connection_type=product_dict.get('inlet_connection_type'),
                        inlet_size_in=product_dict.get('inlet_size_in'),
                        outlet_connection_type=product_dict.get('outlet_connection_type'),
                        outlet_size_in=product_dict.get('outlet_size_in'),
                        connection_type=product_dict.get('connection_type'),
                        connection_size_in=product_dict.get('connection_size_in'),
                        port_size_in=product_dict.get('port_size_in'),
                        outlet_size_mm=product_dict.get('outlet_size_mm'),
                        connection_size=product_dict.get('connection_size'),
                        connection_solder_size_in=product_dict.get('connection_solder_size_in'),
                        connection_weld_size_in=product_dict.get('connection_weld_size_in'),
                        filter_application=product_dict.get('filter_application'),
                        max_working_pressure_psi=product_dict.get('max_working_pressure_psi'),
                        max_diff_pressure_psi=product_dict.get('max_diff_pressure_psi'),
                        min_diff_pressure_psi=product_dict.get('min_diff_pressure_psi'),
                        medium_temp_min_c=product_dict.get('medium_temp_min_c'),
                        medium_temp_max_c=product_dict.get('medium_temp_max_c'),
                        ambient_temp_min_c=product_dict.get('ambient_temp_min_c'),
                        ambient_temp_max_c=product_dict.get('ambient_temp_max_c'),
                        voltage_ac=product_dict.get('voltage_ac'),
                        voltage_dc=product_dict.get('voltage_dc'),
                        voltage_range=product_dict.get('voltage_range'),
                        frequency_hz=product_dict.get('frequency_hz'),
                        frequency_range=product_dict.get('frequency_range'),
                        power_watts=product_dict.get('power_watts'),
                        cv_value=product_dict.get('cv_value'),
                        kv_value=product_dict.get('kv_value'),
                        orifice_size_mm=product_dict.get('orifice_size_mm'),
                        body_material=product_dict.get('body_material'),
                        seal_material=product_dict.get('seal_material'),
                        valve_operation=product_dict.get('valve_operation'),
                        enclosure=product_dict.get('enclosure'),
                        coil_compatibility=product_dict.get('coil_compatibility'),
                        notes=product_dict.get('notes'),
                        refrigerants=refrigerants
                    )

                    # Return as exact match (100%) - model number lookup only
                    danfoss_match = DanfossEquivalent(
                        match_score=100.0,
                        match_type="exact",
                        product=product,
                        key_specs=[],
                        compatible_coils=[],
                        differences=[],
                        field_matches=[]
                    )

                    return SearchResponse(
                        query={"model_number": model_number, "source": "Danfoss direct search"},
                        total_results=1,
                        danfoss_equivalents=[danfoss_match]
                    )

                # If specs were provided, use this Danfoss product's specs as the search criteria
                # Extract specs from the found Danfoss product and use them for matching
                if not orifice_size_mm and product_dict.get('orifice_size_mm'):
                    orifice_size_mm = product_dict['orifice_size_mm']
                # IMPORTANT: port_size and orifice_size are the same concept!
                # If no orifice_size, check port_size and convert to mm
                if not orifice_size_mm and product_dict.get('port_size_in'):
                    orifice_size_mm = product_dict['port_size_in'] * 25.4  # Convert inches to mm
                if not supply_voltage_v and (product_dict.get('voltage_ac') or product_dict.get('voltage_dc')):
                    supply_voltage_v = product_dict.get('voltage_ac') or product_dict.get('voltage_dc')
                if not frequency_hz and product_dict.get('frequency_hz'):
                    frequency_hz = product_dict['frequency_hz']
                if not inlet_connection_size and product_dict.get('inlet_size_in'):
                    inlet_connection_size = product_dict['inlet_size_in']
                    inlet_unit = 'in'
                if not outlet_connection_size and product_dict.get('outlet_size_in'):
                    outlet_connection_size = product_dict['outlet_size_in']
                    outlet_unit = 'in'
                if not connection_size and product_dict.get('connection_size_in'):
                    connection_size = product_dict['connection_size_in']
                    connection_unit = 'in'
                if not power_consumption_w and product_dict.get('power_watts'):
                    power_consumption_w = product_dict['power_watts']
                if not flow_value and (product_dict.get('kv_value') or product_dict.get('cv_value')):
                    if product_dict.get('kv_value'):
                        flow_value = product_dict['kv_value']
                        flow_unit = 'Kv'
                    elif product_dict.get('cv_value'):
                        flow_value = product_dict['cv_value']
                        flow_unit = 'Cv'
                if not max_working_pressure and product_dict.get('max_working_pressure_psi'):
                    max_working_pressure = product_dict['max_working_pressure_psi']
                    pressure_unit = 'psi'
                # Continue with the normal matching flow below...

            # Not a Danfoss product - look for competitor product
            # Try exact match first, then contains match, then series match
            # This supports model numbers like "BBIZE-6-GA-B15" where parts are separated by "-"
            query_parts = [p.strip() for p in model_number.split('-') if p.strip()]

            cursor.execute("""
                SELECT * FROM products
                WHERE model_number = ?
                AND manufacturer_id != (SELECT id FROM manufacturers WHERE name = 'danfoss')
                LIMIT 1
            """, (model_number,))

            competitor_product = cursor.fetchone()

            # If no exact match or exact match has no useful specs, try partial match
            if not competitor_product or not any([
                dict(competitor_product).get('orifice_size_mm'),
                dict(competitor_product).get('port_size_in'),  # Also check port_size
                dict(competitor_product).get('voltage_ac'),
                dict(competitor_product).get('voltage_dc'),
                dict(competitor_product).get('power_watts'),
                dict(competitor_product).get('kv_value'),
                dict(competitor_product).get('cv_value')
            ]):
                # Strategy 1: Standard partial match (contains in model_number)
                cursor.execute("""
                    SELECT * FROM products
                    WHERE model_number LIKE ?
                    AND manufacturer_id != (SELECT id FROM manufacturers WHERE name = 'danfoss')
                    ORDER BY
                        CASE WHEN model_number = ? THEN 0 ELSE 1 END,
                        (CASE WHEN orifice_size_mm IS NOT NULL OR port_size_in IS NOT NULL THEN 1 ELSE 0 END +
                         CASE WHEN voltage_ac IS NOT NULL OR voltage_dc IS NOT NULL THEN 1 ELSE 0 END +
                         CASE WHEN power_watts IS NOT NULL THEN 1 ELSE 0 END +
                         CASE WHEN kv_value IS NOT NULL OR cv_value IS NOT NULL THEN 1 ELSE 0 END +
                         CASE WHEN inlet_size_in IS NOT NULL THEN 1 ELSE 0 END) DESC
                    LIMIT 1
                """, (f"%{model_number}%", model_number))

                competitor_product = cursor.fetchone()

            # Strategy 1.5: Hyphen-insensitive matching
            # Match C-163S to C-163-S by stripping hyphens for comparison
            if not competitor_product:
                # Create normalized version without hyphens
                normalized_model = model_number.replace('-', '')
                cursor.execute("""
                    SELECT * FROM products
                    WHERE REPLACE(model_number, '-', '') LIKE ?
                    AND manufacturer_id != (SELECT id FROM manufacturers WHERE name = 'danfoss')
                    ORDER BY
                        CASE WHEN REPLACE(model_number, '-', '') = ? THEN 0 ELSE 1 END,
                        (CASE WHEN orifice_size_mm IS NOT NULL OR port_size_in IS NOT NULL THEN 1 ELSE 0 END +
                         CASE WHEN voltage_ac IS NOT NULL OR voltage_dc IS NOT NULL THEN 1 ELSE 0 END +
                         CASE WHEN power_watts IS NOT NULL THEN 1 ELSE 0 END +
                         CASE WHEN kv_value IS NOT NULL OR cv_value IS NOT NULL THEN 1 ELSE 0 END +
                         CASE WHEN inlet_size_in IS NOT NULL THEN 1 ELSE 0 END) DESC
                    LIMIT 1
                """, (f"%{normalized_model}%", normalized_model))
                competitor_product = cursor.fetchone()

            # Strategy 2: Hyphen-separated parts matching
            # If still no match and model_number contains "-", split and match each part
            if not competitor_product and '-' in model_number:
                # Split by "-" and try to match parts against multiple columns
                # e.g., "BBIZE-6-GA-B15" -> parts = ["BBIZE", "6", "GA", "B15"]
                # Match: series LIKE "%BBIZE%", inlet_size contains "6", etc.

                # Build dynamic WHERE clause matching any part against key columns
                conditions = []
                params = []
                for part in query_parts:
                    if part:  # Skip empty parts
                        conditions.append("""
                            (model_number LIKE ? OR series LIKE ? OR product_name LIKE ?
                             OR inlet_connection_type LIKE ? OR outlet_connection_type LIKE ?)
                        """)
                        like_part = f"%{part}%"
                        params.extend([like_part, like_part, like_part, like_part, like_part])

                if conditions:
                    # Count how many parts match for ranking
                    match_score_sql = " + ".join([
                        f"(CASE WHEN model_number LIKE ? OR series LIKE ? OR product_name LIKE ? THEN 1 ELSE 0 END)"
                        for _ in query_parts if _
                    ])
                    score_params = []
                    for part in query_parts:
                        if part:
                            like_part = f"%{part}%"
                            score_params.extend([like_part, like_part, like_part])

                    query = f"""
                        SELECT *, ({match_score_sql}) as part_matches
                        FROM products
                        WHERE ({" OR ".join(conditions)})
                        AND manufacturer_id != (SELECT id FROM manufacturers WHERE name = 'danfoss')
                        ORDER BY part_matches DESC,
                            (CASE WHEN orifice_size_mm IS NOT NULL OR port_size_in IS NOT NULL THEN 1 ELSE 0 END +
                             CASE WHEN voltage_ac IS NOT NULL OR voltage_dc IS NOT NULL THEN 1 ELSE 0 END +
                             CASE WHEN power_watts IS NOT NULL THEN 1 ELSE 0 END +
                             CASE WHEN inlet_size_in IS NOT NULL THEN 1 ELSE 0 END) DESC
                        LIMIT 1
                    """

                    cursor.execute(query, score_params + params)
                    competitor_product = cursor.fetchone()

            if competitor_product:
                product_dict = dict(competitor_product)
                # Capture product_type for filtering Danfoss results
                source_product_type = product_dict.get('product_type')

                # Check for precomputed matches first - this is much faster and more accurate
                cursor.execute("""
                    SELECT pm.match_score, pm.match_type, pm.key_differences, p.*
                    FROM product_matches pm
                    JOIN products p ON pm.target_product_id = p.id
                    WHERE pm.source_product_id = ?
                    ORDER BY pm.match_score DESC,
                             CASE WHEN p.series LIKE 'DCL%' THEN 0 ELSE 1 END,
                             LENGTH(p.model_number),
                             p.model_number
                """, (product_dict['id'],))
                precomputed_matches = cursor.fetchall()

                if precomputed_matches:
                    # Use precomputed matches - return them directly
                    danfoss_equivalents = []
                    for row in precomputed_matches:
                        row_dict = dict(row)
                        match_score = row_dict.pop('match_score')
                        match_type = row_dict.pop('match_type')
                        key_differences = row_dict.pop('key_differences', None)

                        differences = []
                        if key_differences:
                            try:
                                differences = json.loads(key_differences)
                            except:
                                pass

                        # Get refrigerants
                        cursor.execute("""
                            SELECT r.code FROM refrigerants r
                            JOIN product_refrigerants pr ON r.id = pr.refrigerant_id
                            WHERE pr.product_id = ?
                        """, (row_dict['id'],))
                        refrigerants = [r[0] for r in cursor.fetchall()]

                        # Build key specs using the comprehensive format_key_specs function
                        key_specs = format_key_specs(row_dict, product_dict, differences if isinstance(differences, list) else [])

                        product = Product(
                            id=row_dict['id'],
                            product_code=row_dict.get('product_code'),
                            model_number=row_dict['model_number'],
                            type_designation=row_dict.get('type_designation'),
                            product_name=row_dict.get('product_name'),
                            series=row_dict.get('series'),
                            manufacturer="Danfoss A/S",
                            product_type=row_dict.get('product_type'),
                            inlet_connection_type=row_dict.get('inlet_connection_type'),
                            inlet_size_in=row_dict.get('inlet_size_in'),
                            outlet_connection_type=row_dict.get('outlet_connection_type'),
                            outlet_size_in=row_dict.get('outlet_size_in'),
                            connection_type=row_dict.get('connection_type'),
                            connection_size_in=row_dict.get('connection_size_in'),
                            port_size_in=row_dict.get('port_size_in'),
                            outlet_size_mm=row_dict.get('outlet_size_mm'),
                            connection_size=row_dict.get('connection_size'),
                            connection_solder_size_in=row_dict.get('connection_solder_size_in'),
                            connection_weld_size_in=row_dict.get('connection_weld_size_in'),
                            filter_application=row_dict.get('filter_application'),
                            max_working_pressure_psi=row_dict.get('max_working_pressure_psi'),
                            max_diff_pressure_psi=row_dict.get('max_diff_pressure_psi'),
                            min_diff_pressure_psi=row_dict.get('min_diff_pressure_psi'),
                            medium_temp_min_c=row_dict.get('medium_temp_min_c'),
                            medium_temp_max_c=row_dict.get('medium_temp_max_c'),
                            ambient_temp_min_c=row_dict.get('ambient_temp_min_c'),
                            ambient_temp_max_c=row_dict.get('ambient_temp_max_c'),
                            voltage_ac=row_dict.get('voltage_ac'),
                            voltage_dc=row_dict.get('voltage_dc'),
                            voltage_range=row_dict.get('voltage_range'),
                            frequency_hz=row_dict.get('frequency_hz'),
                            frequency_range=row_dict.get('frequency_range'),
                            power_watts=row_dict.get('power_watts'),
                            cv_value=row_dict.get('cv_value'),
                            kv_value=row_dict.get('kv_value'),
                            orifice_size_mm=row_dict.get('orifice_size_mm'),
                            body_material=row_dict.get('body_material'),
                            seal_material=row_dict.get('seal_material'),
                            valve_operation=row_dict.get('valve_operation'),
                            enclosure=row_dict.get('enclosure'),
                            coil_compatibility=row_dict.get('coil_compatibility'),
                            notes=row_dict.get('notes'),
                            refrigerants=refrigerants
                        )

                        danfoss_equivalents.append(DanfossEquivalent(
                            match_score=round(match_score, 1),
                            match_type=match_type,
                            product=product,
                            key_specs=key_specs,
                            compatible_coils=[],
                            differences=differences if isinstance(differences, list) else [],
                            field_matches=[]
                        ))

                    return SearchResponse(
                        query={"model_number": model_number, "source": "precomputed matches"},
                        total_results=len(danfoss_equivalents),
                        danfoss_equivalents=danfoss_equivalents
                    )

                # No precomputed matches found, fall back to live matching
                # Use competitor product specs to search
                if not orifice_size_mm and product_dict.get('orifice_size_mm'):
                    orifice_size_mm = product_dict['orifice_size_mm']
                # IMPORTANT: port_size and orifice_size are the same concept!
                # If no orifice_size, check port_size and convert to mm
                if not orifice_size_mm and product_dict.get('port_size_in'):
                    orifice_size_mm = product_dict['port_size_in'] * 25.4  # Convert inches to mm
                if not supply_voltage_v and (product_dict.get('voltage_ac') or product_dict.get('voltage_dc')):
                    supply_voltage_v = product_dict.get('voltage_ac') or product_dict.get('voltage_dc')
                if not frequency_hz and product_dict.get('frequency_hz'):
                    frequency_hz = product_dict['frequency_hz']
                if not inlet_connection_size and product_dict.get('inlet_size_in'):
                    inlet_connection_size = product_dict['inlet_size_in']
                    inlet_unit = 'in'
                if not outlet_connection_size and product_dict.get('outlet_size_in'):
                    outlet_connection_size = product_dict['outlet_size_in']
                    outlet_unit = 'in'
                if not connection_size and product_dict.get('connection_size_in'):
                    connection_size = product_dict['connection_size_in']
                    connection_unit = 'in'
                if not power_consumption_w and product_dict.get('power_watts'):
                    power_consumption_w = product_dict['power_watts']
                if not flow_value and (product_dict.get('kv_value') or product_dict.get('cv_value')):
                    if product_dict.get('kv_value'):
                        flow_value = product_dict['kv_value']
                        flow_unit = 'Kv'
                    elif product_dict.get('cv_value'):
                        flow_value = product_dict['cv_value']
                        flow_unit = 'Cv'
                if not max_working_pressure and product_dict.get('max_working_pressure_psi'):
                    max_working_pressure = product_dict['max_working_pressure_psi']
                    pressure_unit = 'psi'
                if min_medium_temp_c is None and product_dict.get('medium_temp_min_c') is not None:
                    min_medium_temp_c = product_dict['medium_temp_min_c']
                if max_medium_temp_c is None and product_dict.get('medium_temp_max_c') is not None:
                    max_medium_temp_c = product_dict['medium_temp_max_c']

        # Check if at least one parameter is provided
        has_params = any([
            orifice_size_mm, supply_voltage_v, frequency_hz, inlet_connection_size,
            outlet_connection_size, connection_size, power_consumption_w, flow_value,
            max_working_pressure, min_medium_temp_c is not None, max_medium_temp_c is not None
        ])

        if not has_params:
            raise HTTPException(
                status_code=400,
                detail="At least one specification parameter must be provided (or valid model_number)"
            )

        # Convert units if needed
        inlet_size_in = None
        if inlet_connection_size:
            if inlet_unit == "mm":
                inlet_size_in = inlet_connection_size / 25.4
            else:
                inlet_size_in = inlet_connection_size

        outlet_size_in = None
        if outlet_connection_size:
            if outlet_unit == "mm":
                outlet_size_in = outlet_connection_size / 25.4
            else:
                outlet_size_in = outlet_connection_size

        connection_size_in = None
        if connection_size:
            if connection_unit == "mm":
                connection_size_in = connection_size / 25.4
            else:
                connection_size_in = connection_size

        max_pressure_psi = None
        if max_working_pressure:
            if pressure_unit == "bar":
                max_pressure_psi = max_working_pressure * 14.5038
            else:
                max_pressure_psi = max_working_pressure

        # Get Danfoss products - filter by product_type if we have a source product type
        # This ensures filter driers match filter driers, valves match valves, etc.
        if source_product_type:
            query = """
                SELECT *
                FROM products
                WHERE manufacturer_id = (SELECT id FROM manufacturers WHERE name = 'danfoss')
                AND product_type = ?
            """
            cursor.execute(query, (source_product_type,))
        else:
            query = """
                SELECT *
                FROM products
                WHERE manufacturer_id = (SELECT id FROM manufacturers WHERE name = 'danfoss')
            """
            cursor.execute(query)
        results = cursor.fetchall()

        if not results:
            return SearchResponse(
                query={"specifications": "custom search"},
                total_results=0,
                danfoss_equivalents=[]
            )

        # Score ALL products
        scored_results = []
        for product in results:
            score = 0
            params_checked = 0
            differences = []
            field_matches_list = []  # Track individual field matches

            product_dict = dict(product)

            # Calculate match score with more generous scoring
            if orifice_size_mm and product_dict.get('orifice_size_mm'):
                params_checked += 1
                diff_ratio = abs(product_dict['orifice_size_mm'] - orifice_size_mm) / orifice_size_mm
                # More generous: 100 points if exact, decay gradually
                param_score = max(0, 100 * (1 - diff_ratio))
                score += param_score
                field_matches_list.append({
                    'field_name': 'Orifice Size',
                    'competitor_value': f"{orifice_size_mm:.2f} mm",
                    'danfoss_value': f"{product_dict['orifice_size_mm']:.2f} mm",
                    'match_score': param_score,
                    'icon': '⚙️'
                })
                if diff_ratio > 0.05:
                    differences.append(f"Orifice: {product_dict['orifice_size_mm']:.2f}mm vs {orifice_size_mm:.2f}mm")

            if inlet_size_in and product_dict.get('inlet_size_in'):
                params_checked += 1
                diff_ratio = abs(product_dict['inlet_size_in'] - inlet_size_in) / inlet_size_in
                param_score = max(0, 100 * (1 - diff_ratio))
                score += param_score
                field_matches_list.append({
                    'field_name': 'Inlet Size',
                    'competitor_value': f"{inlet_size_in:.3f}\"",
                    'danfoss_value': f"{product_dict['inlet_size_in']:.3f}\"",
                    'match_score': param_score,
                    'icon': '📏'
                })
                if diff_ratio > 0.05:
                    differences.append(f"Inlet size: {product_dict['inlet_size_in']:.3f}\" vs {inlet_size_in:.3f}\"")

            if outlet_size_in and product_dict.get('outlet_size_in'):
                params_checked += 1
                diff_ratio = abs(product_dict['outlet_size_in'] - outlet_size_in) / outlet_size_in
                param_score = max(0, 100 * (1 - diff_ratio))
                score += param_score
                field_matches_list.append({
                    'field_name': 'Outlet Size',
                    'competitor_value': f"{outlet_size_in:.3f}\"",
                    'danfoss_value': f"{product_dict['outlet_size_in']:.3f}\"",
                    'match_score': param_score,
                    'icon': '📏'
                })
                if diff_ratio > 0.05:
                    differences.append(f"Outlet size: {product_dict['outlet_size_in']:.3f}\" vs {outlet_size_in:.3f}\"")

            if connection_size_in and product_dict.get('connection_size_in'):
                params_checked += 1
                diff_ratio = abs(product_dict['connection_size_in'] - connection_size_in) / connection_size_in
                param_score = max(0, 100 * (1 - diff_ratio))
                score += param_score
                field_matches_list.append({
                    'field_name': 'Connection Size',
                    'competitor_value': f"{connection_size_in:.3f}\"",
                    'danfoss_value': f"{product_dict['connection_size_in']:.3f}\"",
                    'match_score': param_score,
                    'icon': '📏'
                })
                if diff_ratio > 0.05:
                    differences.append(f"Connection size: {product_dict['connection_size_in']:.3f}\" vs {connection_size_in:.3f}\"")

            if supply_voltage_v:
                voltage = product_dict.get('voltage_ac') or product_dict.get('voltage_dc')
                if voltage:
                    params_checked += 1
                    diff_ratio = abs(voltage - supply_voltage_v) / supply_voltage_v
                    param_score = max(0, 100 * (1 - diff_ratio))
                    score += param_score
                    voltage_type = "AC" if product_dict.get('voltage_ac') else "DC"
                    field_matches_list.append({
                        'field_name': 'Voltage',
                        'competitor_value': f"{supply_voltage_v:.0f}V",
                        'danfoss_value': f"{voltage:.0f}V {voltage_type}",
                        'match_score': param_score,
                        'icon': '🔌'
                    })
                    if diff_ratio > 0.05:
                        differences.append(f"Voltage: {voltage:.0f}V vs {supply_voltage_v:.0f}V")

            # Frequency - CRITICAL for coils (high weight)
            if frequency_hz and product_dict.get('frequency_hz'):
                params_checked += 1
                diff_ratio = abs(product_dict['frequency_hz'] - frequency_hz) / frequency_hz
                param_score = max(0, 100 * (1 - diff_ratio))
                score += param_score
                field_matches_list.append({
                    'field_name': 'Frequency',
                    'competitor_value': f"{frequency_hz:.0f} Hz",
                    'danfoss_value': f"{product_dict['frequency_hz']:.0f} Hz",
                    'match_score': param_score,
                    'icon': '⚡'
                })
                if diff_ratio > 0.05:
                    differences.append(f"Frequency: {product_dict['frequency_hz']:.0f}Hz vs {frequency_hz:.0f}Hz")

            if max_pressure_psi and product_dict.get('max_working_pressure_psi'):
                params_checked += 1
                if product_dict['max_working_pressure_psi'] >= max_pressure_psi:
                    # Product meets or exceeds requirement - good
                    diff_ratio = abs(product_dict['max_working_pressure_psi'] - max_pressure_psi) / max_pressure_psi
                    param_score = max(0, 100 * (1 - diff_ratio * 0.5))  # Less penalty for higher pressure
                else:
                    # Product below requirement
                    diff_ratio = (max_pressure_psi - product_dict['max_working_pressure_psi']) / max_pressure_psi
                    param_score = max(0, 100 * (1 - diff_ratio * 2))  # More penalty for lower pressure
                score += param_score
                field_matches_list.append({
                    'field_name': 'Max Pressure',
                    'competitor_value': f"{max_pressure_psi:.0f} PSI",
                    'danfoss_value': f"{product_dict['max_working_pressure_psi']:.0f} PSI",
                    'match_score': param_score,
                    'icon': '📊'
                })
                if abs(product_dict['max_working_pressure_psi'] - max_pressure_psi) / max_pressure_psi > 0.1:
                    differences.append(f"Pressure: {product_dict['max_working_pressure_psi']:.0f} PSI vs {max_pressure_psi:.0f} PSI")

            if power_consumption_w and product_dict.get('power_watts'):
                params_checked += 1
                diff_ratio = abs(product_dict['power_watts'] - power_consumption_w) / power_consumption_w
                param_score = max(0, 100 * (1 - diff_ratio))
                score += param_score
                field_matches_list.append({
                    'field_name': 'Power',
                    'competitor_value': f"{power_consumption_w:.0f} W",
                    'danfoss_value': f"{product_dict['power_watts']:.0f} W",
                    'match_score': param_score,
                    'icon': '⚙️'
                })
                if diff_ratio > 0.1:
                    differences.append(f"Power: {product_dict['power_watts']:.0f}W vs {power_consumption_w:.0f}W")

            if flow_value:
                flow_actual = product_dict.get('kv_value') if flow_unit == "Kv" else product_dict.get('cv_value')
                if flow_actual:
                    params_checked += 1
                    diff_ratio = abs(flow_actual - flow_value) / flow_value
                    param_score = max(0, 100 * (1 - diff_ratio))
                    score += param_score
                    field_matches_list.append({
                        'field_name': f'Flow ({flow_unit})',
                        'competitor_value': f"{flow_value:.2f}",
                        'danfoss_value': f"{flow_actual:.2f}",
                        'match_score': param_score,
                        'icon': '💧'
                    })
                    if diff_ratio > 0.1:
                        differences.append(f"{flow_unit}: {flow_actual:.2f} vs {flow_value:.2f}")

            if min_medium_temp_c is not None and product_dict.get('medium_temp_min_c') is not None:
                params_checked += 1
                if product_dict['medium_temp_min_c'] <= min_medium_temp_c:
                    param_score = 100  # Perfect match
                    score += 100
                else:
                    # Partial credit
                    temp_diff = product_dict['medium_temp_min_c'] - min_medium_temp_c
                    param_score = max(0, 100 * (1 - temp_diff / 50))  # Degrade over 50°C range
                    score += param_score
                    differences.append(f"Min temp: {product_dict['medium_temp_min_c']}°C vs {min_medium_temp_c}°C")
                field_matches_list.append({
                    'field_name': 'Min Temp',
                    'competitor_value': f"{min_medium_temp_c}°C",
                    'danfoss_value': f"{product_dict['medium_temp_min_c']}°C",
                    'match_score': param_score,
                    'icon': '🌡️'
                })

            if max_medium_temp_c is not None and product_dict.get('medium_temp_max_c') is not None:
                params_checked += 1
                if product_dict['medium_temp_max_c'] >= max_medium_temp_c:
                    param_score = 100  # Perfect match
                    score += 100
                else:
                    # Partial credit
                    temp_diff = max_medium_temp_c - product_dict['medium_temp_max_c']
                    param_score = max(0, 100 * (1 - temp_diff / 50))  # Degrade over 50°C range
                    score += param_score
                    differences.append(f"Max temp: {product_dict['medium_temp_max_c']}°C vs {max_medium_temp_c}°C")
                field_matches_list.append({
                    'field_name': 'Max Temp',
                    'competitor_value': f"{max_medium_temp_c}°C",
                    'danfoss_value': f"{product_dict['medium_temp_max_c']}°C",
                    'match_score': param_score,
                    'icon': '🌡️'
                })

            # Connection type matching (exact match for string fields)
            # Get source connection types from the competitor product if available
            source_inlet_conn_type = None
            source_outlet_conn_type = None
            if model_number and 'competitor_product' in dir() and competitor_product:
                cp = dict(competitor_product)
                source_inlet_conn_type = cp.get('inlet_connection_type')
                source_outlet_conn_type = cp.get('outlet_connection_type')

            if source_inlet_conn_type and product_dict.get('inlet_connection_type'):
                params_checked += 1
                # Normalize for comparison (case-insensitive, strip whitespace)
                src_type = str(source_inlet_conn_type).strip().upper()
                prod_type = str(product_dict['inlet_connection_type']).strip().upper()
                if src_type == prod_type:
                    param_score = 100
                elif src_type in prod_type or prod_type in src_type:
                    param_score = 70  # Partial match (e.g., "ODF" in "ODF Solder")
                else:
                    param_score = 0
                score += param_score
                field_matches_list.append({
                    'field_name': 'Inlet Connection Type',
                    'competitor_value': source_inlet_conn_type,
                    'danfoss_value': product_dict['inlet_connection_type'],
                    'match_score': param_score,
                    'icon': '🔧'
                })
                if param_score < 100:
                    differences.append(f"Inlet type: {product_dict['inlet_connection_type']} vs {source_inlet_conn_type}")

            if source_outlet_conn_type and product_dict.get('outlet_connection_type'):
                params_checked += 1
                src_type = str(source_outlet_conn_type).strip().upper()
                prod_type = str(product_dict['outlet_connection_type']).strip().upper()
                if src_type == prod_type:
                    param_score = 100
                elif src_type in prod_type or prod_type in src_type:
                    param_score = 70
                else:
                    param_score = 0
                score += param_score
                field_matches_list.append({
                    'field_name': 'Outlet Connection Type',
                    'competitor_value': source_outlet_conn_type,
                    'danfoss_value': product_dict['outlet_connection_type'],
                    'match_score': param_score,
                    'icon': '🔧'
                })
                if param_score < 100:
                    differences.append(f"Outlet type: {product_dict['outlet_connection_type']} vs {source_outlet_conn_type}")

            # Refrigerant compatibility matching
            # Get source refrigerants from competitor product
            source_refrigerants = []
            if model_number and 'competitor_product' in dir() and competitor_product:
                cp = dict(competitor_product)
                source_refrigerants = get_refrigerants(cursor, cp.get('id', 0))

            if source_refrigerants:
                product_refrigerants = get_refrigerants(cursor, product_dict['id'])
                if product_refrigerants:
                    params_checked += 1
                    # Check overlap - any common refrigerant = good match
                    source_set = set(r.upper() for r in source_refrigerants)
                    product_set = set(r.upper() for r in product_refrigerants)
                    common = source_set & product_set
                    if common:
                        # At least one refrigerant matches - full score
                        param_score = 100
                    else:
                        param_score = 0
                    score += param_score
                    field_matches_list.append({
                        'field_name': 'Refrigerants',
                        'competitor_value': ', '.join(sorted(source_refrigerants)[:5]),
                        'danfoss_value': ', '.join(sorted(product_refrigerants)[:5]),
                        'match_score': param_score,
                        'icon': '❄️'
                    })
                    if param_score < 100:
                        differences.append(f"Refrigerants: no overlap")

            # Calculate final score as percentage
            if params_checked > 0:
                final_score = score / params_checked
            else:
                final_score = 0

            # Only include products with some match
            if final_score >= 30:  # Minimum 30% match to include
                scored_results.append({
                    'product': product_dict,
                    'score': final_score,
                    'differences': differences,
                    'field_matches': field_matches_list
                })

        # Sort by score descending
        scored_results.sort(key=lambda x: x['score'], reverse=True)

        # Dynamic threshold based on best match
        if not scored_results:
            return SearchResponse(
                query={"specifications": "custom search"},
                total_results=0,
                danfoss_equivalents=[]
            )

        best_score = scored_results[0]['score']

        # Apply dynamic threshold
        if best_score >= 80:
            # If we have high-quality matches, show all >= 80%
            filtered_results = [r for r in scored_results if r['score'] >= 80]
        else:
            # Otherwise show all >= 30%
            filtered_results = [r for r in scored_results if r['score'] >= 30]

        # Format results
        equivalents = []
        for result in filtered_results:
            product_dict = result['product']
            score = result['score']

            # Determine match type
            if score >= 95:
                match_type = 'exact'
            elif score >= 85:
                match_type = 'equivalent'
            elif score >= 70:
                match_type = 'similar'
            elif score >= 50:
                match_type = 'alternative'
            elif score >= 30:
                match_type = 'weak'
            elif score >= 10:
                match_type = 'minimal'
            else:
                match_type = 'poor'

            # Get refrigerants
            refrigerants = get_refrigerants(cursor, product_dict['id'])

            # Create product object with ALL fields
            product = Product(
                id=product_dict['id'],
                product_code=product_dict.get('product_code'),
                model_number=product_dict['model_number'],
                type_designation=product_dict.get('type_designation'),
                product_name=product_dict['product_name'],
                series=product_dict['series'],
                manufacturer="Danfoss A/S",
                product_type=product_dict.get('product_type'),

                # Connections
                inlet_connection_type=product_dict.get('inlet_connection_type'),
                inlet_size_in=product_dict.get('inlet_size_in'),
                outlet_connection_type=product_dict.get('outlet_connection_type'),
                outlet_size_in=product_dict.get('outlet_size_in'),
                connection_type=product_dict.get('connection_type'),
                connection_size_in=product_dict.get('connection_size_in'),
                port_size_in=product_dict.get('port_size_in'),

                # Filter drier specific fields
                outlet_size_mm=product_dict.get('outlet_size_mm'),
                connection_size=product_dict.get('connection_size'),
                connection_solder_size_in=product_dict.get('connection_solder_size_in'),
                connection_weld_size_in=product_dict.get('connection_weld_size_in'),
                filter_application=product_dict.get('filter_application'),

                # Pressure
                max_working_pressure_psi=product_dict.get('max_working_pressure_psi'),
                max_diff_pressure_psi=product_dict.get('max_diff_pressure_psi'),
                min_diff_pressure_psi=product_dict.get('min_diff_pressure_psi'),

                # Temperature
                medium_temp_min_c=product_dict.get('medium_temp_min_c'),
                medium_temp_max_c=product_dict.get('medium_temp_max_c'),
                ambient_temp_min_c=product_dict.get('ambient_temp_min_c'),
                ambient_temp_max_c=product_dict.get('ambient_temp_max_c'),

                # Electrical
                voltage_ac=product_dict.get('voltage_ac'),
                voltage_dc=product_dict.get('voltage_dc'),
                voltage_range=product_dict.get('voltage_range'),
                frequency_hz=product_dict.get('frequency_hz'),
                frequency_range=product_dict.get('frequency_range'),
                power_watts=product_dict.get('power_watts'),

                # Flow
                cv_value=product_dict.get('cv_value'),
                kv_value=product_dict.get('kv_value'),
                orifice_size_mm=product_dict.get('orifice_size_mm'),

                # Materials
                body_material=product_dict.get('body_material'),
                seal_material=product_dict.get('seal_material'),

                # Operation
                valve_operation=product_dict.get('valve_operation'),

                # Additional
                enclosure=product_dict.get('enclosure'),
                coil_compatibility=product_dict.get('coil_compatibility'),
                notes=product_dict.get('notes'),

                # Refrigerants
                refrigerants=refrigerants
            )

            # Format key specs using the format_key_specs function
            key_specs = format_key_specs(product_dict, {}, result['differences'])

            # Get compatible coils
            compatible_coils = get_compatible_coils(cursor, product_dict['id'])

            # Convert field_matches dict to FieldMatch objects
            field_match_objects = [
                FieldMatch(**fm) for fm in result['field_matches']
            ]

            equivalent = DanfossEquivalent(
                match_score=round(score, 1),
                match_type=match_type,
                product=product,
                key_specs=key_specs,
                compatible_coils=compatible_coils,
                differences=result['differences'],
                field_matches=field_match_objects
            )

            equivalents.append(equivalent)

        return SearchResponse(
            query={"specifications": "custom search"},
            total_results=len(equivalents),
            danfoss_equivalents=equivalents
        )


@app.get("/api/v1/products/{product_id}", response_model=ProductDetailResponse, tags=["Products"])
async def get_product_details(product_id: int):
    """
    Get detailed information about a specific product.

    Returns complete product specifications.
    """
    with get_db() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM products WHERE id = ?", (product_id,))
        result = cursor.fetchone()

        if not result:
            raise HTTPException(
                status_code=404,
                detail=f"Product with ID {product_id} not found"
            )

        product_dict = dict(result)

        # Get manufacturer name
        cursor.execute(
            "SELECT display_name FROM manufacturers WHERE id = ?",
            (product_dict['manufacturer_id'],)
        )
        manufacturer = cursor.fetchone()[0]

        # Get refrigerants
        refrigerants = get_refrigerants(cursor, product_id)

        # Get compatible coils if this is a valve
        compatible_coils = []
        if product_dict.get('product_type') == 'valve':
            compatible_coils = get_compatible_coils(cursor, product_id)

        # Create product object with ALL fields
        product = Product(
            id=product_dict['id'],
            product_code=product_dict.get('product_code'),
            model_number=product_dict['model_number'],
            type_designation=product_dict.get('type_designation'),
            product_name=product_dict['product_name'],
            series=product_dict['series'],
            manufacturer=manufacturer,
            product_type=product_dict.get('product_type'),

            # Connections
            inlet_connection_type=product_dict.get('inlet_connection_type'),
            inlet_size_in=product_dict.get('inlet_size_in'),
            outlet_connection_type=product_dict.get('outlet_connection_type'),
            outlet_size_in=product_dict.get('outlet_size_in'),
            connection_type=product_dict.get('connection_type'),
            connection_size_in=product_dict.get('connection_size_in'),
            port_size_in=product_dict.get('port_size_in'),

            # Filter drier specific
            outlet_size_mm=product_dict.get('outlet_size_mm'),
            connection_size=product_dict.get('connection_size'),
            connection_solder_size_in=product_dict.get('connection_solder_size_in'),
            connection_weld_size_in=product_dict.get('connection_weld_size_in'),
            filter_application=product_dict.get('filter_application'),

            # Pressure
            max_working_pressure_psi=product_dict.get('max_working_pressure_psi'),
            max_diff_pressure_psi=product_dict.get('max_diff_pressure_psi'),
            min_diff_pressure_psi=product_dict.get('min_diff_pressure_psi'),

            # Temperature
            medium_temp_min_c=product_dict.get('medium_temp_min_c'),
            medium_temp_max_c=product_dict.get('medium_temp_max_c'),
            ambient_temp_min_c=product_dict.get('ambient_temp_min_c'),
            ambient_temp_max_c=product_dict.get('ambient_temp_max_c'),

            # Electrical
            voltage_ac=product_dict.get('voltage_ac'),
            voltage_dc=product_dict.get('voltage_dc'),
            voltage_range=product_dict.get('voltage_range'),
            frequency_hz=product_dict.get('frequency_hz'),
            frequency_range=product_dict.get('frequency_range'),
            power_watts=product_dict.get('power_watts'),

            # Flow
            cv_value=product_dict.get('cv_value'),
            kv_value=product_dict.get('kv_value'),
            orifice_size_mm=product_dict.get('orifice_size_mm'),

            # Materials
            body_material=product_dict.get('body_material'),
            seal_material=product_dict.get('seal_material'),

            # Operation
            valve_operation=product_dict.get('valve_operation'),

            # Additional
            enclosure=product_dict.get('enclosure'),
            coil_compatibility=product_dict.get('coil_compatibility'),
            notes=product_dict.get('notes'),

            # Refrigerants
            refrigerants=refrigerants
        )

        return ProductDetailResponse(
            product=product,
            compatible_coils=compatible_coils
        )


@app.get("/api/v1/products/by-model/{model_number}", tags=["Products"])
async def get_product_by_model(model_number: str):
    """
    Get product information by model number.

    Returns the product with all its specifications.
    """
    with get_db() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM products WHERE model_number = ?", (model_number,))
        result = cursor.fetchone()

        if not result:
            raise HTTPException(
                status_code=404,
                detail=f"Product with model number {model_number} not found"
            )

        # Convert row to dictionary with all fields
        product_dict = dict(result)

        # Return as-is with all database fields
        return product_dict


@app.post("/api/v1/products/identify-from-image", response_model=ImageIdentificationResponse, tags=["Image"])
async def identify_product_from_image(
    file: UploadFile = File(..., description="Image file (JPG, PNG, etc.)")
):
    """
    Extract product identification information from an uploaded image using AI vision.

    Extracts:
    - Model number
    - Product name
    - Brand/manufacturer
    - Series
    - Catalog/serial numbers

    Returns confidence score and extracted text.
    """
    if not GEMINI_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Image identification service not available. Gemini API not configured."
        )

    # Check API key
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="GEMINI_API_KEY not configured on server"
        )

    # Validate file type
    if not file.content_type or not file.content_type.startswith('image/'):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Expected image, got {file.content_type}"
        )

    # Create temporary file
    temp_file = None
    try:
        # Read uploaded file
        contents = await file.read()

        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            temp_file.write(contents)
            temp_path = temp_file.name

        logger.info(f"Processing image: {file.filename} ({len(contents)} bytes)")

        # Initialize identifier
        identifier = GeminiProductIdentifier(api_key=api_key)

        # Extract product info
        product_id = identifier.identify_from_file(temp_path, validate=True)

        logger.info(
            f"Extracted: model={product_id.model_number}, "
            f"brand={product_id.brand}, confidence={product_id.confidence}"
        )

        # Return response
        return ImageIdentificationResponse(
            model_number=product_id.model_number,
            product_name=product_id.product_name,
            series=product_id.series,
            brand=product_id.brand,
            catalog_number=product_id.catalog_number,
            serial_number=product_id.serial_number,
            confidence=product_id.confidence,
            source_text=product_id.source_text
        )

    except Exception as e:
        logger.error(f"Image identification failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process image: {str(e)}"
        )

    finally:
        # Clean up temporary file
        if temp_file and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except Exception:
                pass


def search_danfoss_matches(cursor, model_number: str = None, brand: str = None, category: str = None, limit: int = 10) -> Tuple[Product, List[ProductMatch]]:
    """
    Search for Danfoss product matches based on extracted info.
    Returns list of ProductMatch objects with full product details.
    """
    matches = []

    # Map category to product_type
    category_to_type = {
        "solenoid_valve": "valve",
        "solenoid_coil": "coil",
        "expansion_valve": "valve",
        "filter_drier": "valve",
        "check_valve": "valve",
        "ball_valve": "valve"
    }
    product_type = category_to_type.get(category, "valve")

    # First, try to find the competitor product by model number
    if model_number:
        # Try exact match first
        cursor.execute("""
            SELECT p.*, m.display_name as manufacturer_name
            FROM products p
            JOIN manufacturers m ON p.manufacturer_id = m.id
            WHERE p.model_number = ?
            AND m.is_primary = 0
            LIMIT 1
        """, (model_number,))

        competitor = cursor.fetchone()

        if not competitor:
            # Try partial match
            cursor.execute("""
                SELECT p.*, m.display_name as manufacturer_name
                FROM products p
                JOIN manufacturers m ON p.manufacturer_id = m.id
                WHERE p.model_number LIKE ?
                AND m.is_primary = 0
                ORDER BY LENGTH(p.model_number) ASC
                LIMIT 1
            """, (f"%{model_number}%",))
            competitor = cursor.fetchone()

        # TODO: DEMO-SPECIFIC - Added hyphen-insensitive matching (mirrors search-by-specs)
        # Match AACE1-1/2ZW195 to AACE11/2ZW195 or similar variants
        if not competitor:
            normalized_model = model_number.replace('-', '').replace('/', '')
            cursor.execute("""
                SELECT p.*, m.display_name as manufacturer_name
                FROM products p
                JOIN manufacturers m ON p.manufacturer_id = m.id
                WHERE REPLACE(REPLACE(p.model_number, '-', ''), '/', '') LIKE ?
                AND m.is_primary = 0
                ORDER BY
                    CASE WHEN REPLACE(REPLACE(p.model_number, '-', ''), '/', '') = ? THEN 0 ELSE 1 END,
                    (CASE WHEN p.orifice_size_mm IS NOT NULL OR p.port_size_in IS NOT NULL THEN 1 ELSE 0 END +
                     CASE WHEN p.voltage_ac IS NOT NULL OR p.voltage_dc IS NOT NULL THEN 1 ELSE 0 END +
                     CASE WHEN p.power_watts IS NOT NULL THEN 1 ELSE 0 END) DESC
                LIMIT 1
            """, (f"%{normalized_model}%", normalized_model))
            competitor = cursor.fetchone()

        # TODO: DEMO-SPECIFIC - Added hyphen-separated parts matching (mirrors search-by-specs)
        # Match parts of model numbers like "AACE1-1/2ZW195" by splitting on "-" and "/"
        if not competitor and ('-' in model_number or '/' in model_number):
            import re
            query_parts = [p.strip() for p in re.split(r'[-/]', model_number) if p.strip()]

            if query_parts:
                conditions = []
                params = []
                for part in query_parts:
                    if part and len(part) >= 2:  # Skip very short parts
                        conditions.append("(p.model_number LIKE ? OR p.series LIKE ?)")
                        like_part = f"%{part}%"
                        params.extend([like_part, like_part])

                if conditions:
                    query = f"""
                        SELECT p.*, m.display_name as manufacturer_name
                        FROM products p
                        JOIN manufacturers m ON p.manufacturer_id = m.id
                        WHERE ({" OR ".join(conditions)})
                        AND m.is_primary = 0
                        ORDER BY
                            (CASE WHEN p.orifice_size_mm IS NOT NULL OR p.port_size_in IS NOT NULL THEN 1 ELSE 0 END +
                             CASE WHEN p.voltage_ac IS NOT NULL OR p.voltage_dc IS NOT NULL THEN 1 ELSE 0 END +
                             CASE WHEN p.power_watts IS NOT NULL THEN 1 ELSE 0 END +
                             CASE WHEN p.inlet_size_in IS NOT NULL THEN 1 ELSE 0 END) DESC
                        LIMIT 1
                    """
                    cursor.execute(query, params)
                    competitor = cursor.fetchone()

        if competitor:
            competitor_dict = dict(competitor)

            # Get pre-computed matches with ALL product fields
            cursor.execute("""
                SELECT
                    pm.match_score,
                    pm.match_type,
                    pm.key_differences,
                    p.*
                FROM product_matches pm
                JOIN products p ON pm.target_product_id = p.id
                WHERE pm.source_product_id = ?
                ORDER BY pm.match_score DESC,
                         CASE WHEN p.series LIKE 'DCL%' THEN 0 ELSE 1 END,
                         LENGTH(p.model_number),
                         p.model_number
                LIMIT ?
            """, (competitor_dict['id'], limit))

            for row in cursor.fetchall():
                row_dict = dict(row)
                differences = []
                if row_dict.get('key_differences'):
                    try:
                        differences = json.loads(row_dict['key_differences'])
                        row_dict.pop('key_differences', None)
                    except:
                        pass

                # Get refrigerants for this product
                refrigerants = get_refrigerants(cursor, row_dict['id'])
                row_dict['refrigerants'] = refrigerants

                # Build key specs
                key_specs = []
                if row_dict.get('orifice_size_mm'):
                    key_specs.append(KeySpec(
                        key="orifice_size_mm",
                        value=f"{row_dict['orifice_size_mm']:.2f} mm"
                    ))
                if row_dict.get('max_working_pressure_psi'):
                    key_specs.append(KeySpec(
                        key="max_working_pressure_psi",
                        value=f"{row_dict['max_working_pressure_psi']:.0f} PSI"
                    ))
                voltage = row_dict.get('voltage_ac') or row_dict.get('voltage_dc')
                if voltage:
                    v_type = "AC" if row_dict.get('voltage_ac') else "DC"
                    key_specs.append(KeySpec(
                        key="voltage",
                        value=f"{voltage:.0f}V {v_type}"
                    ))
                if row_dict.get('frequency_hz'):
                    key_specs.append(KeySpec(
                        key="frequency_hz",
                        value=f"{row_dict['frequency_hz']:.0f} Hz"
                    ))
                if row_dict.get('power_watts'):
                    key_specs.append(KeySpec(
                        key="power_watts",
                        value=f"{row_dict['power_watts']:.0f} W",
                    ))

                matches.append(ProductMatch(
                    danfoss_product=row_dict,
                    match_score=round(row_dict['match_score'], 1),
                    match_type=row_dict['match_type'],
                    key_specs=key_specs,
                    differences=differences if isinstance(differences, list) else [],
                ))

            refrigerants = get_refrigerants(cursor, competitor_dict['id'])
            competitor_dict['refrigerants'] = refrigerants

            if matches:
                return (competitor_dict, matches)

    return (None, [])


def parse_label_text(text: str) -> dict:
    """
    Parse product label text to extract key information.
    Uses simple pattern matching for common label formats.
    """
    import re

    result = {
        "model_number": None,
        "brand": None,
        "voltage": None,
        "frequency": None,
        "power": None,
        "pressure": None
    }

    lines = text.upper().split('\n')
    text_upper = text.upper()

    # Known brands
    brands = ["SPORLAN", "PARKER", "DANFOSS", "SANHUA", "EMERSON", "ALCO", "COPELAND"]
    for brand in brands:
        if brand in text_upper:
            result["brand"] = brand
            break

    # Model number patterns (alphanumeric with common prefixes)
    # NOTE: Order matters! More specific patterns should come first.
    model_patterns = [
        # TODO: DEMO-SPECIFIC - Sporlan TXV codes with fractions (must be first - most specific)
        # e.g., AACE1-1/2ZW195, HCA-3-ZX200, HFES5-1/2HCA
        r'^([A-Z]{2,5}\d*[-/\d]*[A-Z]*\d*)$',  # Full string match for codes with fractions/dashes
        r'^([A-Z]{2,4}-\d+-[A-Z]+\d*)$',  # e.g., HCA-3-ZX200 (letters-digits-letters-digits)
        r'\bMODEL[:\s]+([A-Z0-9\-/]+)',
        r'\bTYPE[:\s]+([A-Z0-9\-/]+)',
        r'\bP/N[:\s]+([A-Z0-9\-/]+)',
        # TODO: DEMO-SPECIFIC - Added patterns for TXV model numbers like "EBFN CC", "SBFN AAC"
        r'\b([A-Z]{3,4}[A-Z]?\s+[A-Z]{2,3})\b',  # e.g., EBFN CC, SBFN AAC (letters + space + letters)
        r'\b(C-\d{2,4}[A-Z]?)\b',  # e.g., C-052, C-304, C-084s (filter drier codes)
        r'\b([A-Z]{4,6}[A-Z]{2,3})\b',  # e.g., BFSECC, EBFJEAC (concatenated codes)
        r'\b([A-Z]{1,4}\d{1,3}[A-Z]?\d*[A-Z]?\d*)\b',  # e.g., OE14S250, B6F1
    ]
    for pattern in model_patterns:
        match = re.search(pattern, text_upper)
        if match:
            result["model_number"] = match.group(1)
            break

    # TODO: DEMO-SPECIFIC - Fallback: if no model found, use entire text as model number (if it looks like one)
    if not result["model_number"]:
        # If text is short and alphanumeric (possibly with spaces/dashes/slashes), treat it as model number
        clean_text = text.strip()
        if len(clean_text) <= 25 and re.match(r'^[A-Za-z0-9\s\-/]+$', clean_text):
            result["model_number"] = clean_text.upper()

    # Voltage pattern
    voltage_match = re.search(r'(\d+)\s*V(?:AC|DC)?', text_upper)
    if voltage_match:
        result["voltage"] = voltage_match.group(1) + "V"

    # Frequency pattern
    freq_match = re.search(r'(\d+)\s*HZ', text_upper)
    if freq_match:
        result["frequency"] = freq_match.group(1) + "Hz"

    # Power pattern
    power_match = re.search(r'(\d+)\s*W(?:ATT)?', text_upper)
    if power_match:
        result["power"] = power_match.group(1) + "W"

    # Pressure pattern
    pressure_match = re.search(r'(\d+)\s*(?:PSI|BAR)', text_upper)
    if pressure_match:
        result["pressure"] = pressure_match.group(0)

    return result


@app.post("/api/v1/scan", response_model=ScanMatchResponse, tags=["Matching"])
async def scan_product_image(
    category: ProductCategory,
    file: UploadFile = File(..., description="Image file (JPG, PNG, etc.)")
):
    """
    Scan a product image to identify and find Danfoss equivalents.

    1. Upload an image of a competitor product label
    2. Choose a product category
    3. Returns extracted product info and matching Danfoss products
    """
    if not GEMINI_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Image scanning service not available. Gemini API not configured."
        )

    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="GEMINI_API_KEY not configured on server"
        )

    # Validate file type
    if not file.content_type or not file.content_type.startswith('image/'):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Expected image, got {file.content_type}"
        )

    temp_path = None
    try:
        # Read and save to temp file
        contents = await file.read()
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as temp_file:
            temp_file.write(contents)
            temp_path = temp_file.name

        logger.info(f"Scanning image: {file.filename} ({len(contents)} bytes), category: {category.value}")

        # Extract product info from image
        identifier = GeminiProductIdentifier(api_key=api_key)
        product_id = identifier.identify_from_file(temp_path, validate=True)

        extracted_info = ImageIdentificationResponse(
            model_number=product_id.model_number,
            product_name=product_id.product_name,
            series=product_id.series,
            brand=product_id.brand,
            catalog_number=product_id.catalog_number,
            serial_number=product_id.serial_number,
            confidence=product_id.confidence,
            source_text=product_id.source_text
        )

        logger.info(f"Extracted: model={product_id.model_number}, brand={product_id.brand}")

        # Search for Danfoss matches
        with get_db() as conn:
            cursor = conn.cursor()
            (competitor_product, matches) = search_danfoss_matches(
                cursor,
                model_number=product_id.model_number,
                brand=product_id.brand,
                category=category.value
            )

        return ScanMatchResponse(
            parsed_info=extracted_info,
            competitor_product=competitor_product,
            matches=matches
        )

    except Exception as e:
        logger.error(f"Scan failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to scan image: {str(e)}"
        )

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.unlink(temp_path)
            except:
                pass


@app.post("/api/v1/match", response_model=ScanMatchResponse, tags=["Matching"])
async def match_from_label_text(request: MatchRequest):
    """
    Find Danfoss product matches from label text.

    1. Provide the text from a product label
    2. Choose a product category
    3. Returns parsed info and matching Danfoss products

    Example label text:
    "SPORLAN OE14S250 240V 50Hz 15W"
    """
    try:
        logger.info(f"Matching text: {request.label_text[:50]}..., category: {request.category.value}")

        # Parse the label text
        parsed_info = parse_label_text(request.label_text)

        logger.info(f"Parsed: model={parsed_info.get('model_number')}, brand={parsed_info.get('brand')}")

        # Search for Danfoss matches
        with get_db() as conn:
            cursor = conn.cursor()
            (competitor_product, matches) = search_danfoss_matches(
                cursor,
                model_number=parsed_info.get('model_number'),
                brand=parsed_info.get('brand'),
                category=request.category.value
            )

        return ScanMatchResponse(
            parsed_info=parsed_info,
            competitor_product=competitor_product,
            matches=matches,
        )

    except Exception as e:
        logger.error(f"Match failed: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process label text: {str(e)}"
        )


# Key specs configuration per category (based on matching algorithm weights)
# Each entry has: key (display name), id (database column or PIM attribute ID), order (priority - 0 is highest)
# These specs are ALL scored in the matching algorithm with 100 pts each
CATEGORY_KEY_SPECS = {
    "solenoid_valve": [
        {"key": "Inlet Connection Type", "id": "inlet_connection_type", "order": 0},
        {"key": "Inlet Size", "id": "inlet_size_in", "order": 1},
        {"key": "Outlet Connection Type", "id": "outlet_connection_type", "order": 2},
        {"key": "Outlet Size", "id": "outlet_size_in", "order": 3},
        {"key": "Max Pressure", "id": "max_working_pressure_psi", "order": 4},
        {"key": "Temp Min", "id": "medium_temp_min_c", "order": 5},
        {"key": "Temp Max", "id": "medium_temp_max_c", "order": 6},
        {"key": "Cv Value", "id": "cv_value", "order": 7},
        {"key": "Kv Value", "id": "kv_value", "order": 8},
        {"key": "Refrigerants", "id": "refrigerants", "order": 9},
    ],
    "solenoid_coil": [
        {"key": "Voltage AC", "id": "voltage_ac", "order": 0},
        {"key": "Voltage DC", "id": "voltage_dc", "order": 1},
        {"key": "Frequency", "id": "frequency_hz", "order": 2},
        {"key": "Power", "id": "power_watts", "order": 3},
    ],
    # thermostatic_expansion_valve: Based on Danfoss official TXV priority specs from TXVData (3).xlsx
    # Order values match exact Danfoss priority numbers
    "expansion_valve": [
        # Priority 0
        {"key": "refrigerants", "id": "A918_339730", "order": 0},
        # Priority 1 - Capacity
        {"key": "capacity_kw", "id": "A327_339240.NOMINAL", "order": 1},
        {"key": "capacity_tr", "id": "A210_339143.NOMINAL", "order": 2},
        # Priority 2 - Inlet + Bleed
        {"key": "bleed_percent", "id": "A335_339248.NOMINAL", "order": 3},
        {"key": "inlet_connection_type", "id": "A214_339147", "order": 4},
        {"key": "inlet_size_in", "id": "A199_339133", "order": 5},
        # Priority 3 - Outlet
        {"key": "outlet_connection_type", "id": "A213_339146", "order": 6},
        {"key": "outlet_size_in", "id": "A194_339128", "order": 7},
        # Priority 4 - Equalizer tube length
        {"key": "equalizer_tube_length_in", "id": "A376_339287.NOMINAL", "order": 8},
        # Priority 5 - Equalization
        {"key": "equalization_connection_type", "id": "A220_339152", "order": 9},
        {"key": "equalization_size_in", "id": "A326_339239", "order": 10},
        # Priority 6 - Direction
        {"key": "direction", "id": "A331_339244", "order": 11},
        # Priority 7 - Check valve
        {"key": "check_valve", "id": "A198_339132", "order": 12},
        # Priority 8 - Capillary tube length
        {"key": "capillary_tube_length_in", "id": "A384_339295.NOMINAL", "order": 13},
    ],
    # filter_drier: Based on Danfoss official Filter Drier priority specs from FilterDrierData.xlsx
    # Order values match exact Danfoss priority numbers (1-10)
    "filter_drier": [
        # Priority 1 - Type designation
        {"key": "type_designation", "id": "A1588_748991", "order": 1},
        # Priority 2 - Outlet connection type
        {"key": "outlet_connection_type", "id": "A213_339146", "order": 2},
        # Priority 3 - Outlet connection size
        {"key": "outlet_size_in", "id": "A1373_339791.NOMINAL", "order": 3},
        # Priority 4 - Inlet connection type
        {"key": "inlet_connection_type", "id": "A214_339147", "order": 4},
        # Priority 5 - Inlet size
        {"key": "inlet_size_in", "id": "A199_339133", "order": 5},
        # Priority 6 - Connection type
        {"key": "connection_type", "id": "A149_319", "order": 6},
        # Priority 7 - Connection size
        {"key": "connection_size_in", "id": "A1195_338584", "order": 7},
        # Priority 8 - Connection Solder size
        {"key": "connection_solder_size_in", "id": "A754_339569", "order": 8},
        # Priority 9 - Connection Weld size
        {"key": "connection_weld_size_in", "id": "A917_339729", "order": 9},
        # Priority 10 - Filter application
        {"key": "filter_application", "id": "ATT_14109263", "order": 10},
    ],
}


@app.get("/api/v1/categories", response_model=CategoriesResponse, tags=["Matching"])
async def list_categories():
    """
    List all available product categories with their key specifications for matching.

    Returns categories with key_specs that define which specifications are used
    in the matching algorithm for each product type.
    """
    categories = []

    # Categories with their key specs - using proper enum names
    category_list = [
        # "solenoid_valve",
        # "solenoid_coil",
        "expansion_valve",
        "filter_drier",
    ]

    for category_name in category_list:
        key_specs = CATEGORY_KEY_SPECS.get(category_name, [])
        categories.append(
            Category(
                value=category_name,
                key_specs=[CategoryKeySpec(**spec) for spec in key_specs]
            )
        )

    return CategoriesResponse(categories=categories)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
