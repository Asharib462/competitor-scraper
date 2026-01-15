#!/usr/bin/env python3
"""
Product Matching Engine

Computes match scores between competitor products and Danfoss products.
Implements weighted scoring for valves and coils based on specifications.
"""

import sqlite3
import sys
from pathlib import Path
import json
from typing import Dict, List, Tuple, Optional


def get_tolerance_match_score(value1: Optional[float], value2: Optional[float],
                               tolerance_percent: float = 10.0) -> float:
    """
    Calculate match score for numeric values within tolerance.

    Returns:
        1.0 = exact match or within tolerance
        0.5-0.9 = close but outside tolerance (scaled by distance)
        0.0 = very different or one value missing
    """
    if value1 is None or value2 is None:
        return 0.0

    # Convert to float if string (handle bad data)
    try:
        value1 = float(value1)
        value2 = float(value2)
    except (ValueError, TypeError):
        return 0.0

    if value1 == 0 and value2 == 0:
        return 1.0

    # Handle zero values
    if value1 == 0 or value2 == 0:
        return 0.0

    # Calculate percentage difference
    diff_percent = abs(value1 - value2) / max(value1, value2) * 100

    if diff_percent <= tolerance_percent:
        return 1.0  # Within tolerance
    elif diff_percent <= tolerance_percent * 2:
        # Close but outside tolerance - scale from 0.9 to 0.5
        excess = diff_percent - tolerance_percent
        return 0.9 - (excess / tolerance_percent * 0.4)
    elif diff_percent <= tolerance_percent * 5:
        # Far but not too far - scale from 0.5 to 0.2
        return 0.5 - ((diff_percent - tolerance_percent * 2) / (tolerance_percent * 3) * 0.3)
    else:
        return 0.0


def compare_connection_type(type1: Optional[str], type2: Optional[str]) -> float:
    """
    Compare connection types.

    Returns:
        1.0 = exact match
        0.7 = compatible types (NPT/BSP)
        0.0 = different types or missing
    """
    if not type1 or not type2:
        return 0.0

    type1 = type1.upper()
    type2 = type2.upper()

    if type1 == type2:
        return 1.0

    # NPT and BSP are somewhat compatible
    compatible_pairs = [
        {'NPT', 'BSP'},
        {'ODF', 'FLARE'},
        {'SOLDER', 'SWEAT'}
    ]

    for pair in compatible_pairs:
        if type1 in pair and type2 in pair:
            return 0.7

    return 0.0


def compare_refrigerants(ref1_list: List[str], ref2_list: List[str]) -> float:
    """
    Compare refrigerant compatibility.

    Returns:
        1.0 = all refrigerants match
        0.5-0.9 = partial overlap
        0.0 = no overlap or missing data
    """
    if not ref1_list or not ref2_list:
        return 0.0

    set1 = set(ref1_list)
    set2 = set(ref2_list)

    if not set1 or not set2:
        return 0.0

    overlap = set1 & set2
    union = set1 | set2

    if not overlap:
        return 0.0

    # Jaccard similarity
    return len(overlap) / len(union)


def compare_port_orifice_size(port_in: Optional[float], orifice_mm: Optional[float]) -> float:
    """
    Compare port size (inches) with orifice size (mm).
    Port size (Sporlan, inches) = Orifice size (Danfoss, mm) functionally.

    Returns match score with 10% tolerance.
    """
    if port_in is None or orifice_mm is None:
        return 0.0

    # Convert orifice mm to inches for comparison
    orifice_in = orifice_mm / 25.4

    return get_tolerance_match_score(port_in, orifice_in, tolerance_percent=10.0)


def calculate_valve_match(competitor: Dict, danfoss: Dict,
                          competitor_refs: List[str], danfoss_refs: List[str]) -> Tuple[float, Dict, List[str]]:
    """
    Calculate match score for valve products.

    Scoring weights (total 100 points):
    - Inlet connection type: 15 points
    - Inlet size: 15 points
    - Outlet connection type: 15 points
    - Outlet size: 15 points
    - Max working pressure: 15 points
    - Medium temperature range: 10 points
    - CV/KV value: 10 points
    - Refrigerant compatibility: 5 points

    Returns:
        (score, comparison_dict, key_differences)
    """
    score = 0.0
    comparison = {}
    differences = []

    # Inlet connection type (15 points)
    inlet_type_score = compare_connection_type(
        competitor.get('inlet_connection_type'),
        danfoss.get('inlet_connection_type')
    )
    score += inlet_type_score * 15
    comparison['inlet_connection_type'] = {
        'status': 'match' if inlet_type_score >= 0.9 else ('close' if inlet_type_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('inlet_connection_type'),
        'danfoss': danfoss.get('inlet_connection_type'),
        'score': inlet_type_score
    }
    if inlet_type_score < 0.9:
        differences.append(f"Inlet connection: {competitor.get('inlet_connection_type')} vs {danfoss.get('inlet_connection_type')}")

    # Inlet size (15 points)
    inlet_size_score = get_tolerance_match_score(
        competitor.get('inlet_size_in'),
        danfoss.get('inlet_size_in'),
        tolerance_percent=5.0
    )
    score += inlet_size_score * 15
    comparison['inlet_size'] = {
        'status': 'match' if inlet_size_score >= 0.9 else ('close' if inlet_size_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('inlet_size_in'),
        'danfoss': danfoss.get('inlet_size_in'),
        'score': inlet_size_score
    }
    if inlet_size_score < 0.9 and competitor.get('inlet_size_in') and danfoss.get('inlet_size_in'):
        diff_pct = abs(competitor.get('inlet_size_in') - danfoss.get('inlet_size_in')) / danfoss.get('inlet_size_in') * 100
        differences.append(f"Inlet size differs by {diff_pct:.1f}%")

    # Outlet connection type (15 points)
    outlet_type_score = compare_connection_type(
        competitor.get('outlet_connection_type'),
        danfoss.get('outlet_connection_type')
    )
    score += outlet_type_score * 15
    comparison['outlet_connection_type'] = {
        'status': 'match' if outlet_type_score >= 0.9 else ('close' if outlet_type_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('outlet_connection_type'),
        'danfoss': danfoss.get('outlet_connection_type'),
        'score': outlet_type_score
    }
    if outlet_type_score < 0.9:
        differences.append(f"Outlet connection: {competitor.get('outlet_connection_type')} vs {danfoss.get('outlet_connection_type')}")

    # Outlet size (15 points)
    outlet_size_score = get_tolerance_match_score(
        competitor.get('outlet_size_in'),
        danfoss.get('outlet_size_in'),
        tolerance_percent=5.0
    )
    score += outlet_size_score * 15
    comparison['outlet_size'] = {
        'status': 'match' if outlet_size_score >= 0.9 else ('close' if outlet_size_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('outlet_size_in'),
        'danfoss': danfoss.get('outlet_size_in'),
        'score': outlet_size_score
    }
    if outlet_size_score < 0.9 and competitor.get('outlet_size_in') and danfoss.get('outlet_size_in'):
        diff_pct = abs(competitor.get('outlet_size_in') - danfoss.get('outlet_size_in')) / danfoss.get('outlet_size_in') * 100
        differences.append(f"Outlet size differs by {diff_pct:.1f}%")

    # Port/Orifice size comparison (additional context, not scored separately)
    # Port size (Sporlan) = Orifice size (Danfoss)
    port_orifice_score = compare_port_orifice_size(
        competitor.get('port_size_in'),
        danfoss.get('orifice_size_mm')
    )
    comparison['port_orifice'] = {
        'status': 'match' if port_orifice_score >= 0.9 else ('close' if port_orifice_score >= 0.5 else 'no_match'),
        'competitor_port_in': competitor.get('port_size_in'),
        'danfoss_orifice_mm': danfoss.get('orifice_size_mm'),
        'danfoss_orifice_in': danfoss.get('orifice_size_mm') / 25.4 if danfoss.get('orifice_size_mm') else None,
        'score': port_orifice_score
    }
    if port_orifice_score < 0.9 and competitor.get('port_size_in') and danfoss.get('orifice_size_mm'):
        differences.append(f"Port/Orifice size: {competitor.get('port_size_in'):.3f}\" vs {danfoss.get('orifice_size_mm'):.1f}mm")

    # Max working pressure (15 points)
    pressure_score = get_tolerance_match_score(
        competitor.get('max_working_pressure_psi'),
        danfoss.get('max_working_pressure_psi'),
        tolerance_percent=10.0
    )
    score += pressure_score * 15
    comparison['pressure'] = {
        'status': 'match' if pressure_score >= 0.9 else ('close' if pressure_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('max_working_pressure_psi'),
        'danfoss': danfoss.get('max_working_pressure_psi'),
        'score': pressure_score
    }
    if pressure_score < 0.9 and competitor.get('max_working_pressure_psi') and danfoss.get('max_working_pressure_psi'):
        differences.append(f"Pressure: {competitor.get('max_working_pressure_psi'):.0f} vs {danfoss.get('max_working_pressure_psi'):.0f} PSI")

    # Medium temperature range (10 points)
    # Compare both min and max, take average
    temp_min_score = get_tolerance_match_score(
        competitor.get('medium_temp_min_c'),
        danfoss.get('medium_temp_min_c'),
        tolerance_percent=10.0
    )
    temp_max_score = get_tolerance_match_score(
        competitor.get('medium_temp_max_c'),
        danfoss.get('medium_temp_max_c'),
        tolerance_percent=10.0
    )
    temp_score = (temp_min_score + temp_max_score) / 2
    score += temp_score * 10
    comparison['temperature'] = {
        'status': 'match' if temp_score >= 0.9 else ('close' if temp_score >= 0.5 else 'no_match'),
        'competitor_range': f"{competitor.get('medium_temp_min_c')} to {competitor.get('medium_temp_max_c')} °C" if competitor.get('medium_temp_min_c') else None,
        'danfoss_range': f"{danfoss.get('medium_temp_min_c')} to {danfoss.get('medium_temp_max_c')} °C" if danfoss.get('medium_temp_min_c') else None,
        'score': temp_score
    }
    if temp_score < 0.9:
        differences.append(f"Temperature range differs")

    # CV/KV value (10 points)
    # Try CV first, fall back to KV
    cv_score = get_tolerance_match_score(
        competitor.get('cv_value'),
        danfoss.get('cv_value'),
        tolerance_percent=15.0
    )
    kv_score = get_tolerance_match_score(
        competitor.get('kv_value'),
        danfoss.get('kv_value'),
        tolerance_percent=15.0
    )
    flow_score = max(cv_score, kv_score)
    score += flow_score * 10
    comparison['flow'] = {
        'status': 'match' if flow_score >= 0.9 else ('close' if flow_score >= 0.5 else 'no_match'),
        'competitor_cv': competitor.get('cv_value'),
        'danfoss_cv': danfoss.get('cv_value'),
        'competitor_kv': competitor.get('kv_value'),
        'danfoss_kv': danfoss.get('kv_value'),
        'score': flow_score
    }
    if flow_score < 0.9:
        differences.append(f"Flow coefficient differs")

    # Refrigerant compatibility (5 points)
    ref_score = compare_refrigerants(competitor_refs, danfoss_refs)
    score += ref_score * 5
    comparison['refrigerants'] = {
        'status': 'match' if ref_score >= 0.9 else ('close' if ref_score >= 0.5 else 'no_match'),
        'competitor': competitor_refs,
        'danfoss': danfoss_refs,
        'overlap': list(set(competitor_refs) & set(danfoss_refs)) if competitor_refs and danfoss_refs else [],
        'score': ref_score
    }
    if ref_score < 0.9:
        differences.append(f"Limited refrigerant overlap")

    return score, comparison, differences


def calculate_expansion_valve_match(competitor: Dict, danfoss: Dict,
                                      competitor_refs: List[str], danfoss_refs: List[str]) -> Tuple[float, Dict, List[str]]:
    """
    Calculate match score for expansion valve (TXV) products.

    Scoring weights (total 100 points):
    - Inlet connection type: 15 points
    - Inlet size: 20 points
    - Outlet connection type: 15 points
    - Outlet size: 20 points
    - Max working pressure: 15 points
    - Temperature range: 10 points
    - Refrigerant compatibility: 5 points

    Returns:
        (score, comparison_dict, key_differences)
    """
    score = 0.0
    comparison = {}
    differences = []

    # Inlet connection type (15 points)
    inlet_type_score = compare_connection_type(
        competitor.get('inlet_connection_type'),
        danfoss.get('inlet_connection_type')
    )
    score += inlet_type_score * 15
    comparison['inlet_connection_type'] = {
        'status': 'match' if inlet_type_score >= 0.9 else ('close' if inlet_type_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('inlet_connection_type'),
        'danfoss': danfoss.get('inlet_connection_type'),
        'score': inlet_type_score
    }
    if inlet_type_score < 0.9 and competitor.get('inlet_connection_type') and danfoss.get('inlet_connection_type'):
        differences.append(f"Inlet connection: {competitor.get('inlet_connection_type')} vs {danfoss.get('inlet_connection_type')}")

    # Inlet size (20 points)
    inlet_size_score = get_tolerance_match_score(
        competitor.get('inlet_size_in'),
        danfoss.get('inlet_size_in'),
        tolerance_percent=10.0
    )
    score += inlet_size_score * 20
    comparison['inlet_size'] = {
        'status': 'match' if inlet_size_score >= 0.9 else ('close' if inlet_size_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('inlet_size_in'),
        'danfoss': danfoss.get('inlet_size_in'),
        'score': inlet_size_score
    }
    if inlet_size_score < 0.9 and competitor.get('inlet_size_in') and danfoss.get('inlet_size_in'):
        differences.append(f"Inlet size: {competitor.get('inlet_size_in'):.3f}\" vs {danfoss.get('inlet_size_in'):.3f}\"")

    # Outlet connection type (15 points)
    outlet_type_score = compare_connection_type(
        competitor.get('outlet_connection_type'),
        danfoss.get('outlet_connection_type')
    )
    score += outlet_type_score * 15
    comparison['outlet_connection_type'] = {
        'status': 'match' if outlet_type_score >= 0.9 else ('close' if outlet_type_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('outlet_connection_type'),
        'danfoss': danfoss.get('outlet_connection_type'),
        'score': outlet_type_score
    }
    if outlet_type_score < 0.9 and competitor.get('outlet_connection_type') and danfoss.get('outlet_connection_type'):
        differences.append(f"Outlet connection: {competitor.get('outlet_connection_type')} vs {danfoss.get('outlet_connection_type')}")

    # Outlet size (20 points)
    outlet_size_score = get_tolerance_match_score(
        competitor.get('outlet_size_in'),
        danfoss.get('outlet_size_in'),
        tolerance_percent=10.0
    )
    score += outlet_size_score * 20
    comparison['outlet_size'] = {
        'status': 'match' if outlet_size_score >= 0.9 else ('close' if outlet_size_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('outlet_size_in'),
        'danfoss': danfoss.get('outlet_size_in'),
        'score': outlet_size_score
    }
    if outlet_size_score < 0.9 and competitor.get('outlet_size_in') and danfoss.get('outlet_size_in'):
        differences.append(f"Outlet size: {competitor.get('outlet_size_in'):.3f}\" vs {danfoss.get('outlet_size_in'):.3f}\"")

    # Max working pressure (15 points)
    pressure_score = get_tolerance_match_score(
        competitor.get('max_working_pressure_psi'),
        danfoss.get('max_working_pressure_psi'),
        tolerance_percent=15.0
    )
    score += pressure_score * 15
    comparison['pressure'] = {
        'status': 'match' if pressure_score >= 0.9 else ('close' if pressure_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('max_working_pressure_psi'),
        'danfoss': danfoss.get('max_working_pressure_psi'),
        'score': pressure_score
    }
    if pressure_score < 0.9 and competitor.get('max_working_pressure_psi') and danfoss.get('max_working_pressure_psi'):
        differences.append(f"Pressure: {competitor.get('max_working_pressure_psi'):.0f} vs {danfoss.get('max_working_pressure_psi'):.0f} PSI")

    # Temperature range (10 points)
    temp_min_score = get_tolerance_match_score(
        competitor.get('medium_temp_min_c'),
        danfoss.get('medium_temp_min_c'),
        tolerance_percent=15.0
    )
    temp_max_score = get_tolerance_match_score(
        competitor.get('medium_temp_max_c'),
        danfoss.get('medium_temp_max_c'),
        tolerance_percent=15.0
    )
    temp_score = (temp_min_score + temp_max_score) / 2
    score += temp_score * 10
    comparison['temperature'] = {
        'status': 'match' if temp_score >= 0.9 else ('close' if temp_score >= 0.5 else 'no_match'),
        'competitor_range': f"{competitor.get('medium_temp_min_c')} to {competitor.get('medium_temp_max_c')} °C" if competitor.get('medium_temp_min_c') else None,
        'danfoss_range': f"{danfoss.get('medium_temp_min_c')} to {danfoss.get('medium_temp_max_c')} °C" if danfoss.get('medium_temp_min_c') else None,
        'score': temp_score
    }
    if temp_score < 0.9:
        differences.append(f"Temperature range differs")

    # Refrigerant compatibility (5 points)
    ref_score = compare_refrigerants(competitor_refs, danfoss_refs)
    score += ref_score * 5
    comparison['refrigerants'] = {
        'status': 'match' if ref_score >= 0.9 else ('close' if ref_score >= 0.5 else 'no_match'),
        'competitor': competitor_refs,
        'danfoss': danfoss_refs,
        'overlap': list(set(competitor_refs) & set(danfoss_refs)) if competitor_refs and danfoss_refs else [],
        'score': ref_score
    }
    if ref_score < 0.9:
        differences.append(f"Limited refrigerant overlap")

    return score, comparison, differences


def calculate_coil_match(competitor: Dict, danfoss: Dict) -> Tuple[float, Dict, List[str]]:
    """
    Calculate match score for coil products.

    Scoring weights (total 100 points):
    - Voltage: 40 points
    - Frequency: 40 points
    - Power: 20 points

    Returns:
        (score, comparison_dict, key_differences)
    """
    score = 0.0
    comparison = {}
    differences = []

    # Voltage (40 points) - check both AC and DC
    voltage_ac_score = get_tolerance_match_score(
        competitor.get('voltage_ac'),
        danfoss.get('voltage_ac'),
        tolerance_percent=5.0
    )
    voltage_dc_score = get_tolerance_match_score(
        competitor.get('voltage_dc'),
        danfoss.get('voltage_dc'),
        tolerance_percent=5.0
    )
    voltage_score = max(voltage_ac_score, voltage_dc_score)
    score += voltage_score * 40
    comparison['voltage'] = {
        'status': 'match' if voltage_score >= 0.9 else ('close' if voltage_score >= 0.5 else 'no_match'),
        'competitor_ac': competitor.get('voltage_ac'),
        'danfoss_ac': danfoss.get('voltage_ac'),
        'competitor_dc': competitor.get('voltage_dc'),
        'danfoss_dc': danfoss.get('voltage_dc'),
        'score': voltage_score
    }
    if voltage_score < 0.9:
        differences.append(f"Voltage: {competitor.get('voltage_ac') or competitor.get('voltage_dc')}V vs {danfoss.get('voltage_ac') or danfoss.get('voltage_dc')}V")

    # Frequency (40 points)
    freq_score = get_tolerance_match_score(
        competitor.get('frequency_hz'),
        danfoss.get('frequency_hz'),
        tolerance_percent=1.0  # Frequency must be very close
    )
    score += freq_score * 40
    comparison['frequency'] = {
        'status': 'match' if freq_score >= 0.9 else ('close' if freq_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('frequency_hz'),
        'danfoss': danfoss.get('frequency_hz'),
        'score': freq_score
    }
    if freq_score < 0.9:
        differences.append(f"Frequency: {competitor.get('frequency_hz')}Hz vs {danfoss.get('frequency_hz')}Hz")

    # Power (20 points)
    power_score = get_tolerance_match_score(
        competitor.get('power_watts'),
        danfoss.get('power_watts'),
        tolerance_percent=15.0
    )
    score += power_score * 20
    comparison['power'] = {
        'status': 'match' if power_score >= 0.9 else ('close' if power_score >= 0.5 else 'no_match'),
        'competitor': competitor.get('power_watts'),
        'danfoss': danfoss.get('power_watts'),
        'score': power_score
    }
    if power_score < 0.9 and competitor.get('power_watts') and danfoss.get('power_watts'):
        differences.append(f"Power: {competitor.get('power_watts'):.1f}W vs {danfoss.get('power_watts'):.1f}W")

    return score, comparison, differences


def determine_match_type(score: float) -> str:
    """
    Determine match type based on score.

    Returns:
        'exact': 95-100 points
        'equivalent': 85-94 points
        'similar': 70-84 points
        'alternative': 50-69 points
        'weak': 30-49 points
        'minimal': 10-29 points
        'poor': <10 points
    """
    if score >= 95:
        return 'exact'
    elif score >= 85:
        return 'equivalent'
    elif score >= 70:
        return 'similar'
    elif score >= 50:
        return 'alternative'
    elif score >= 30:
        return 'weak'
    elif score >= 10:
        return 'minimal'
    else:
        return 'poor'


def get_product_refrigerants(cursor, product_id: int) -> List[str]:
    """Get refrigerant codes for a product"""
    cursor.execute("""
        SELECT r.code
        FROM refrigerants r
        JOIN product_refrigerants pr ON r.id = pr.refrigerant_id
        WHERE pr.product_id = ?
        ORDER BY r.code
    """, (product_id,))
    return [row[0] for row in cursor.fetchall()]


def compute_all_matches(db_path='database/products.db', min_score=10):
    """
    Compute matches for all competitor products against Danfoss products.
    Stores results in product_matches table.

    Args:
        db_path: Path to database
        min_score: Minimum score to store (default: 10, shows top 10 matches regardless)
    """
    print(f"\n{'='*70}")
    print(f"COMPUTING PRODUCT MATCHES")
    print(f"{'='*70}")
    print(f"Database: {db_path}")
    print(f"Minimum score: {min_score} (top 10 matches will be stored)\n")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Get Danfoss manufacturer ID
    cursor.execute("SELECT id FROM manufacturers WHERE name = 'danfoss'")
    danfoss_id = cursor.fetchone()[0]

    # Get all competitor products
    cursor.execute("""
        SELECT p.*, m.name as manufacturer_name
        FROM products p
        JOIN manufacturers m ON p.manufacturer_id = m.id
        WHERE m.is_primary = 0
        ORDER BY p.id
    """)
    competitor_products = cursor.fetchall()

    print(f"Found {len(competitor_products)} competitor products to match\n")

    total_matches = 0
    processed = 0

    for comp_product in competitor_products:
        comp_id = comp_product['id']
        comp_type = comp_product['product_type']
        comp_model = comp_product['model_number']
        comp_mfr = comp_product['manufacturer_name']

        # Get competitor refrigerants
        comp_refs = get_product_refrigerants(cursor, comp_id)

        # Get Danfoss products of same type
        cursor.execute("""
            SELECT *
            FROM products
            WHERE manufacturer_id = ?
              AND product_type = ?
        """, (danfoss_id, comp_type))
        danfoss_products = cursor.fetchall()

        if not danfoss_products:
            print(f"  ⏭️  [{comp_mfr:8s}] {comp_model:20s} - No Danfoss {comp_type}s found")
            processed += 1
            continue

        # Calculate matches
        matches_for_product = []

        for df_product in danfoss_products:
            df_id = df_product['id']

            # Get Danfoss refrigerants
            df_refs = get_product_refrigerants(cursor, df_id)

            # Calculate match score based on product type
            if comp_type == 'valve':
                score, comparison, differences = calculate_valve_match(
                    dict(comp_product), dict(df_product), comp_refs, df_refs
                )
            elif comp_type == 'coil':
                score, comparison, differences = calculate_coil_match(
                    dict(comp_product), dict(df_product)
                )
            elif comp_type == 'expansion_valve':
                score, comparison, differences = calculate_expansion_valve_match(
                    dict(comp_product), dict(df_product), comp_refs, df_refs
                )
            else:
                continue

            # Collect all matches (we'll filter to top 10 later)
            match_type = determine_match_type(score)

            matches_for_product.append({
                'danfoss_id': df_id,
                'danfoss_model': df_product['model_number'],
                'score': score,
                'match_type': match_type,
                'comparison': comparison,
                'differences': differences
            })

        # Store top matches for this competitor product
        if matches_for_product:
            # Sort by score descending
            matches_for_product.sort(key=lambda x: x['score'], reverse=True)

            # Delete existing matches
            cursor.execute("DELETE FROM product_matches WHERE source_product_id = ?", (comp_id,))

            # Store top 10 matches (regardless of score)
            top_matches = matches_for_product[:10]
            for rank, match in enumerate(top_matches, 1):
                cursor.execute("""
                    INSERT INTO product_matches (
                        source_product_id,
                        target_product_id,
                        match_score,
                        match_type,
                        key_differences
                    ) VALUES (?, ?, ?, ?, ?)
                """, (
                    comp_id,
                    match['danfoss_id'],
                    match['score'],
                    match['match_type'],
                    json.dumps(match['differences'])
                ))
                total_matches += 1

            top_score = matches_for_product[0]['score']
            top_type = matches_for_product[0]['match_type']
            print(f"  ✅ [{comp_mfr:8s}] {comp_model:20s} - {len(top_matches)} matches stored (best: {top_score:.1f} {top_type})")
        else:
            print(f"  ⚠️  [{comp_mfr:8s}] {comp_model:20s} - No Danfoss {comp_type}s to match")

        processed += 1

        # Commit every 50 products
        if processed % 50 == 0:
            conn.commit()
            print(f"\n  Progress: {processed}/{len(competitor_products)} products processed\n")

    conn.commit()
    conn.close()

    print(f"\n{'='*70}")
    print(f"MATCHING COMPLETE")
    print(f"{'='*70}")
    print(f"  Processed: {processed} competitor products")
    print(f"  Total matches stored: {total_matches}")
    print(f"  Average matches per product: {total_matches/processed:.1f}")
    print(f"{'='*70}\n")

    return processed, total_matches


if __name__ == '__main__':
    db_path = sys.argv[1] if len(sys.argv) > 1 else 'database/products.db'
    min_score = int(sys.argv[2]) if len(sys.argv) > 2 else 10

    if not Path(db_path).exists():
        print(f"❌ Error: Database not found: {db_path}")
        sys.exit(1)

    compute_all_matches(db_path, min_score)
