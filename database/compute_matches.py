#!/usr/bin/env python3
"""
Product Matching Engine

Computes match scores between competitor products and Danfoss products.
Implements weighted scoring for valves and coils based on specifications.
"""

import sqlite3
import sys
import re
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


def normalize_connection_type(conn_type: Optional[str]) -> str:
    """
    Normalize connection type string to a canonical form.

    Handles variations like:
    - "ODF Solder" vs "Solder, ODF" vs "Solder ODF" -> "ODF_SOLDER"
    - "Extended ODF Solder" -> "ODF_SOLDER"
    - "['ODF Solder'" (list artifact) -> "ODF_SOLDER"
    - "ODM Solder" vs "Solder, ODM" -> "ODM_SOLDER"
    - "Flare" vs "SAE Flare" vs "External SAE" -> "FLARE"
    - "NPT" vs "NPT Female" vs "NPT Male" -> "NPT"
    - "Sweat" -> "SOLDER" (equivalent)
    - "ODF Solder Flange" -> "ODF_SOLDER_FLANGE"
    - "SAE Flare or ODF Solder" -> "ODF_SOLDER" (primary type)
    """
    if not conn_type:
        return ""

    # Uppercase and clean
    ct = conn_type.upper().strip()

    # Clean up list artifacts like "['ODF Solder'" or "'Flange']"
    for char in ["'", '"', '[', ']', '(', ')', '{', '}']:
        ct = ct.replace(char, '')

    # Remove common noise words and punctuation
    ct = ct.replace(',', ' ').replace(';', ' ').replace('-', ' ')

    # Remove words like "EXTENDED" that don't change the base type
    ct = ct.replace('EXTENDED', '')

    # Handle "or" alternatives - take the first/primary type
    if ' OR ' in ct:
        ct = ct.split(' OR ')[0].strip()

    # Split into tokens
    tokens = set(ct.split())

    # Check for Flange variants first (ODF Solder Flange is different)
    if 'FLANGE' in tokens:
        if 'ODF' in tokens or 'SOLDER' in tokens:
            return 'ODF_SOLDER_FLANGE'
        return 'FLANGE'

    # Check for ODF/Solder combinations (most common case)
    if 'ODF' in tokens and ('SOLDER' in tokens or 'SOLDE' in tokens):
        return 'ODF_SOLDER'
    if 'ODF' in tokens:
        return 'ODF_SOLDER'  # ODF implies solder

    # Check for ODM/Solder combinations
    if 'ODM' in tokens and ('SOLDER' in tokens or 'SOLDE' in tokens):
        return 'ODM_SOLDER'
    if 'ODM' in tokens:
        return 'ODM_SOLDER'

    # Check for just Solder (without ODF/ODM specified)
    # "Sweat" is the same as solder in HVAC context
    if 'SOLDER' in tokens or 'SOLDE' in tokens or 'SWEAT' in tokens:
        return 'SOLDER'

    # Check for Flare (includes SAE Flare, External SAE, etc.)
    if 'FLARE' in tokens:
        return 'FLARE'
    if 'SAE' in tokens:
        return 'FLARE'  # SAE, SAE Flare, External SAE all mean flare
    if 'EXTERNAL' in tokens:
        return 'FLARE'  # External SAE = Flare

    # Check for ORFS (O-Ring Face Seal)
    if 'ORFS' in tokens:
        return 'ORFS'

    # Check for NPT
    if 'NPT' in tokens:
        return 'NPT'

    # Check for BSP
    if 'BSP' in tokens or 'G' in tokens:
        return 'BSP'

    # Check for Chatleff/Rotalock
    if 'CHATLEFF' in tokens or 'ROTALOCK' in tokens:
        return 'CHATLEFF'

    # Check for Aeroquip
    if 'AEROQUIP' in tokens:
        return 'AEROQUIP'

    # Check for Mio
    if 'MIO' in tokens:
        return 'MIO'

    # Check for Face seal
    if 'FACE' in tokens and 'SEAL' in tokens:
        return 'FACE_SEAL'

    # Check for OEM variations
    if 'OEM' in tokens:
        if 'ELBOW' in tokens:
            return 'OEM_ELBOW'
        if 'STRAIGHT' in tokens:
            return 'OEM_STRAIGHT'
        return 'OEM'

    # Return cleaned string if no known type
    return ' '.join(sorted(tokens)) if tokens else ""


def extract_filter_drier_size_code(model_number: Optional[str]) -> Optional[str]:
    """
    Extract the size code from a filter drier model number.

    This extracts the numeric portion that indicates the size:
    - Sporlan: C-052 -> 052, C-052-S -> 052, C-084s -> 084
    - Danfoss: DCL 052 -> 052, DCL 084S -> 084, DAS 083VV -> 083

    Returns the numeric size code or None if not found.
    """
    if not model_number:
        return None

    model = str(model_number).upper().strip()

    # Pattern for Sporlan: C-XXX or C-XXX-S or C-XXXs
    # Examples: C-052, C-052-S, C-084s, C-163, C-163-S
    sporlan_match = re.match(r'^C[-\s]?(\d{2,3})(?:[-\s]?[A-Z])?$', model)
    if sporlan_match:
        return sporlan_match.group(1)

    # Pattern for Danfoss: DCL XXX, DAS XXX, DCB XXX, DMB XXX, etc.
    # Examples: DCL 052, DCL 084S, DAS 083VV, DCB 052, DMB 084S
    danfoss_match = re.match(r'^(?:DCL|DAS|DCB|DMB|DML|DCR|DMF|DFD)\s*(\d{2,3})(?:[A-Z]*)?$', model)
    if danfoss_match:
        return danfoss_match.group(1)

    return None


def compare_filter_drier_model_pattern(comp_model: Optional[str], df_type_des: Optional[str]) -> float:
    """
    Compare filter drier model number pattern with Danfoss type designation.

    This provides a bonus score when the size codes match:
    - Sporlan C-052 should match Danfoss DCL 052 (both have 052)
    - Sporlan C-084s should match Danfoss DCL 084S (both have 084)

    Returns:
        1.0 = size codes match exactly (052 == 052)
        0.0 = no match or patterns not found
    """
    comp_size = extract_filter_drier_size_code(comp_model)
    df_size = extract_filter_drier_size_code(df_type_des)

    if comp_size and df_size:
        # Direct match
        if comp_size == df_size:
            return 1.0
        # Check if they're numerically equal (052 == 52)
        try:
            if int(comp_size) == int(df_size):
                return 1.0
        except ValueError:
            pass

    return 0.0


def compare_type_designation(type1: Optional[str], type2: Optional[str]) -> float:
    """
    Compare filter drier type designations with intelligent normalization.

    Type designations include:
    - Liquid Line, Suction Line, Bi-flow
    - Shell/Replaceable types
    - HC (High Capacity) variants

    Returns:
        1.0 = exact match or equivalent
        0.8 = close variant (e.g., STD Liquid Line vs Liquid Line)
        0.5 = compatible types (both liquid or both suction)
        0.0 = different types or missing
    """
    if not type1 or not type2:
        return 0.0

    # Normalize to lowercase
    t1 = str(type1).lower().strip()
    t2 = str(type2).lower().strip()

    # Exact match
    if t1 == t2:
        return 1.0

    # Define type categories
    liquid_line_variants = ['liquid line', 'std liquid line', 'hc liquid line', 'liquid', 'standard liquid']
    suction_line_variants = ['suction line', 'suction', 'std suction line', 'hc suction line']
    biflow_variants = ['bi-flow', 'biflow', 'std bi-flow', 'hc bi-flow', 'bi flow', 'bidirectional']
    replaceable_variants = ['replaceable shell', 'replaceable core', 'shell', 'core']

    def is_in_category(val, category):
        return any(cat in val or val in cat for cat in category)

    # Check if same main category
    t1_liquid = is_in_category(t1, liquid_line_variants)
    t2_liquid = is_in_category(t2, liquid_line_variants)
    t1_suction = is_in_category(t1, suction_line_variants)
    t2_suction = is_in_category(t2, suction_line_variants)
    t1_biflow = is_in_category(t1, biflow_variants)
    t2_biflow = is_in_category(t2, biflow_variants)
    t1_replaceable = is_in_category(t1, replaceable_variants)
    t2_replaceable = is_in_category(t2, replaceable_variants)

    # Same category = good match
    if t1_liquid and t2_liquid:
        # Check if both are HC or both are STD
        t1_hc = 'hc' in t1
        t2_hc = 'hc' in t2
        return 1.0 if t1_hc == t2_hc else 0.8

    if t1_suction and t2_suction:
        t1_hc = 'hc' in t1
        t2_hc = 'hc' in t2
        return 1.0 if t1_hc == t2_hc else 0.8

    if t1_biflow and t2_biflow:
        t1_hc = 'hc' in t1
        t2_hc = 'hc' in t2
        return 1.0 if t1_hc == t2_hc else 0.8

    if t1_replaceable and t2_replaceable:
        return 0.9

    # Different categories = no match
    return 0.0


def compare_connection_type(type1: Optional[str], type2: Optional[str]) -> float:
    """
    Compare connection types with intelligent normalization.

    Returns:
        1.0 = exact match or equivalent
        0.9 = close variant (e.g., ODF_SOLDER_FLANGE vs ODF_SOLDER)
        0.7 = compatible types (NPT/BSP)
        0.0 = different types or missing

    Equivalences (all 100% match):
        - "ODF Solder" == "Solder, ODF" == "Solder or ODF" == "ODF" == "Solder"
        - "SAE Flare" == "Flare"
    """
    if not type1 or not type2:
        return 0.0

    # Normalize both types
    norm1 = normalize_connection_type(type1)
    norm2 = normalize_connection_type(type2)

    # Exact match after normalization
    if norm1 == norm2:
        return 1.0

    # Define equivalent groups - all types within a group are 100% equivalent
    solder_group = {'ODF_SOLDER', 'ODM_SOLDER', 'SOLDER'}
    flare_group = {'FLARE', 'SAE'}

    # Check if both are in the same equivalent group
    if norm1 in solder_group and norm2 in solder_group:
        return 1.0
    if norm1 in flare_group and norm2 in flare_group:
        return 1.0

    # ODF_SOLDER_FLANGE is close to solder types but not exact
    if norm1 == 'ODF_SOLDER_FLANGE' or norm2 == 'ODF_SOLDER_FLANGE':
        other = norm2 if norm1 == 'ODF_SOLDER_FLANGE' else norm1
        if other in solder_group:
            return 0.9

    # Compatible pairs (can be used with adapters or similar)
    compatible_pairs = [
        {'NPT', 'BSP'},           # Thread types, somewhat compatible
        {'FACE_SEAL', 'ORFS'},    # Similar sealing types
    ]

    for pair in compatible_pairs:
        if norm1 in pair and norm2 in pair:
            return 0.7

    return 0.0


def normalize_valve_operation(operation: Optional[str]) -> str:
    """
    Normalize valve operation strings to canonical form.

    Handles variations like:
    - "Normally Closed, With Manual Lift Stem" -> "NC"
    - "Normally Open, Without Manual Lift Stem" -> "NO"
    - "Normally Closed, Pilot Operated" -> "NC_PILOT"
    - "Direct Acting" -> "DIRECT"
    """
    if not operation:
        return ""

    op = operation.upper().strip()

    # Check for Normally Closed variations
    if 'NORMALLY CLOSED' in op or op == 'NC':
        if 'PILOT' in op:
            return 'NC_PILOT'
        return 'NC'

    # Check for Normally Open variations
    if 'NORMALLY OPEN' in op or op == 'NO':
        if 'PILOT' in op:
            return 'NO_PILOT'
        return 'NO'

    # Check for Direct Acting
    if 'DIRECT' in op:
        return 'DIRECT'

    # Check for Pilot Operated
    if 'PILOT' in op:
        return 'PILOT'

    return op


def compare_valve_operation(op1: Optional[str], op2: Optional[str]) -> float:
    """
    Compare valve operation modes.

    Returns:
        1.0 = exact match
        0.8 = same base operation (NC vs NC_PILOT)
        0.0 = different operations
    """
    if not op1 or not op2:
        return 0.0

    norm1 = normalize_valve_operation(op1)
    norm2 = normalize_valve_operation(op2)

    if norm1 == norm2:
        return 1.0

    # NC and NC_PILOT are similar (same base operation)
    if norm1.startswith('NC') and norm2.startswith('NC'):
        return 0.8
    if norm1.startswith('NO') and norm2.startswith('NO'):
        return 0.8

    return 0.0


def normalize_refrigerant_code(code: Optional[str]) -> str:
    """
    Normalize refrigerant code to a canonical form.

    Handles variations like:
    - "'404A'" or "['22'" -> "R404A" or "R22" (remove quotes/brackets)
    - "404A" or "R404A" -> "R404A" (standardize R prefix)
    - "r134a" -> "R134A" (uppercase)
    - "R-134a" -> "R134A" (remove dash)
    """
    if not code:
        return ""

    # Uppercase and strip
    c = code.upper().strip()

    # Remove quotes, brackets, and other noise characters
    for char in ["'", '"', '[', ']', '(', ')', '{', '}']:
        c = c.replace(char, '')

    # Strip again after removing characters
    c = c.strip()

    if not c:
        return ""

    # Remove dashes (R-134a -> R134A)
    c = c.replace('-', '')

    # Add R prefix if missing and starts with digit
    if c and c[0].isdigit():
        c = 'R' + c

    return c


def compare_refrigerants(competitor_refs: List[str], danfoss_refs: List[str]) -> float:
    """
    Compare refrigerant compatibility with normalization.

    Uses ANY-overlap matching: if ANY refrigerant from one product exists in
    the other product's list, it's a 100% match.

    Examples:
    - Competitor has R22, R134a, R404A and Danfoss has R22 -> 100% match (R22 overlaps)
    - Competitor has R22 and Danfoss has R22, R134a, R404A -> 100% match (R22 overlaps)
    - Competitor has R410A and Danfoss has R22, R404A -> 0% match (no overlap)

    Handles variations like:
    - "'404A'" vs "R404A" vs "404A" -> all treated as R404A
    - "['22'" -> R22

    Returns:
        1.0 = any refrigerant overlap between competitor and Danfoss
        0.0 = no overlap or missing data
    """
    if not competitor_refs or not danfoss_refs:
        return 0.0

    # Normalize all codes
    comp_set = set(normalize_refrigerant_code(r) for r in competitor_refs)
    df_set = set(normalize_refrigerant_code(r) for r in danfoss_refs)

    # Remove empty strings that may have resulted from normalization
    comp_set.discard("")
    df_set.discard("")

    if not comp_set or not df_set:
        return 0.0

    # Check for ANY overlap between the two sets
    overlap = comp_set & df_set

    # If ANY refrigerant overlaps, it's a 100% match for this field
    return 1.0 if overlap else 0.0


def normalize_body_material(material: Optional[str]) -> str:
    """
    Normalize body material to a canonical form.

    Handles variations like:
    - "Brass", "brass bar", "brass bar body", "forged brass", "Brass Forging" -> "BRASS"
    - "cast bronze", "Cast bronze" -> "BRONZE"
    - "Stainless steel", "stainless steel" -> "STAINLESS_STEEL"
    - "Steel", "Steel Casting", "Powder coated steel..." -> "STEEL"
    - "Copper", "All copper" -> "COPPER"
    """
    if not material:
        return ""

    # Uppercase and strip
    m = material.upper().strip()

    # Check for specific materials in order of specificity
    # Stainless steel (check first since it contains 'steel')
    if 'STAINLESS' in m:
        return 'STAINLESS_STEEL'

    # Brass variants
    if 'BRASS' in m:
        if 'DZR' in m:
            return 'DZR_BRASS'
        if 'ECO' in m:
            return 'ECO_BRASS'
        return 'BRASS'

    # Bronze
    if 'BRONZE' in m:
        return 'BRONZE'

    # Steel (after stainless check)
    if 'STEEL' in m:
        return 'STEEL'

    # Iron
    if 'IRON' in m:
        return 'IRON'

    # Copper
    if 'COPPER' in m:
        return 'COPPER'

    # Polymer/Plastic
    if 'POLYMER' in m or 'PLASTIC' in m:
        return 'POLYMER'

    return m


def compare_body_material(mat1: Optional[str], mat2: Optional[str]) -> float:
    """
    Compare body materials with intelligent normalization.

    Returns:
        1.0 = exact match after normalization
        0.8 = same material family (e.g., brass/bronze, steel variants)
        0.5 = compatible materials
        0.0 = different materials or missing
    """
    if not mat1 or not mat2:
        return 0.0

    # Normalize both materials
    norm1 = normalize_body_material(mat1)
    norm2 = normalize_body_material(mat2)

    # Exact match after normalization
    if norm1 == norm2:
        return 1.0

    # Same material family
    brass_family = {'BRASS', 'DZR_BRASS', 'ECO_BRASS', 'BRONZE'}
    steel_family = {'STEEL', 'STAINLESS_STEEL', 'IRON'}
    copper_family = {'COPPER', 'BRASS', 'BRONZE'}

    if norm1 in brass_family and norm2 in brass_family:
        return 0.8
    if norm1 in steel_family and norm2 in steel_family:
        return 0.8
    if norm1 in copper_family and norm2 in copper_family:
        return 0.7

    return 0.0


def compare_capacity(comp_kw: Optional[float], comp_tr: Optional[float],
                     df_kw: Optional[float], df_tr: Optional[float],
                     tolerance_percent: float = 15.0) -> float:
    """
    Compare TXV capacity values with unit conversion support.

    Can compare:
    - kW to kW
    - TR to TR
    - kW to TR (1 TR ≈ 3.517 kW)

    Returns:
        Match score 0.0 - 1.0
    """
    # Conversion factor: 1 TR = 3.517 kW
    TR_TO_KW = 3.517

    # Get competitor capacity in kW (prefer kW, convert from TR if needed)
    comp_capacity_kw = None
    if comp_kw is not None:
        comp_capacity_kw = comp_kw
    elif comp_tr is not None:
        comp_capacity_kw = comp_tr * TR_TO_KW

    # Get Danfoss capacity in kW (prefer kW, convert from TR if needed)
    df_capacity_kw = None
    if df_kw is not None:
        df_capacity_kw = df_kw
    elif df_tr is not None:
        df_capacity_kw = df_tr * TR_TO_KW

    # If we have both capacities, compare them
    if comp_capacity_kw is not None and df_capacity_kw is not None:
        return get_tolerance_match_score(comp_capacity_kw, df_capacity_kw, tolerance_percent)

    # Also try direct TR comparison if kW not available
    if comp_tr is not None and df_tr is not None:
        return get_tolerance_match_score(comp_tr, df_tr, tolerance_percent)

    return 0.0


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


def _has_data(val1, val2) -> bool:
    """Check if both values have data (not None/empty)."""
    if val1 is None or val2 is None:
        return False
    # Also check for empty strings/lists
    if isinstance(val1, (str, list)) and not val1:
        return False
    if isinstance(val2, (str, list)) and not val2:
        return False
    return True


def calculate_valve_match(competitor: Dict, danfoss: Dict,
                          competitor_refs: List[str], danfoss_refs: List[str]) -> Tuple[float, Dict, List[str]]:
    """
    Calculate match score for valve products using PARTIAL SCORING.

    When data is missing on either side, that field is excluded from scoring
    and the final score is normalized based on fields that WERE compared.
    This prevents products with sparse data from being unfairly penalized.

    Scoring weights (total 100 points when all data present):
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
    comparison = {}
    differences = []

    # Track weighted scores and total weight of compared fields
    weighted_score = 0.0
    total_weight = 0.0

    # Inlet connection type (15 points)
    inlet_type_weight = 15
    comp_inlet_type = competitor.get('inlet_connection_type')
    df_inlet_type = danfoss.get('inlet_connection_type')
    if _has_data(comp_inlet_type, df_inlet_type):
        inlet_type_score = compare_connection_type(comp_inlet_type, df_inlet_type)
        weighted_score += inlet_type_score * inlet_type_weight
        total_weight += inlet_type_weight
        comparison['inlet_connection_type'] = {
            'status': 'match' if inlet_type_score >= 0.9 else ('close' if inlet_type_score >= 0.5 else 'no_match'),
            'competitor': comp_inlet_type,
            'danfoss': df_inlet_type,
            'score': inlet_type_score
        }
        if inlet_type_score < 0.9:
            differences.append(f"Inlet connection: {comp_inlet_type} vs {df_inlet_type}")
    else:
        comparison['inlet_connection_type'] = {
            'status': 'missing_data',
            'competitor': comp_inlet_type,
            'danfoss': df_inlet_type,
            'score': None
        }

    # Inlet size (15 points)
    inlet_size_weight = 15
    comp_inlet_size = competitor.get('inlet_size_in')
    df_inlet_size = danfoss.get('inlet_size_in')
    if _has_data(comp_inlet_size, df_inlet_size):
        inlet_size_score = get_tolerance_match_score(comp_inlet_size, df_inlet_size, tolerance_percent=5.0)
        weighted_score += inlet_size_score * inlet_size_weight
        total_weight += inlet_size_weight
        comparison['inlet_size'] = {
            'status': 'match' if inlet_size_score >= 0.9 else ('close' if inlet_size_score >= 0.5 else 'no_match'),
            'competitor': comp_inlet_size,
            'danfoss': df_inlet_size,
            'score': inlet_size_score
        }
        if inlet_size_score < 0.9:
            diff_pct = abs(comp_inlet_size - df_inlet_size) / df_inlet_size * 100
            differences.append(f"Inlet size differs by {diff_pct:.1f}%")
    else:
        comparison['inlet_size'] = {
            'status': 'missing_data',
            'competitor': comp_inlet_size,
            'danfoss': df_inlet_size,
            'score': None
        }

    # Outlet connection type (15 points)
    outlet_type_weight = 15
    comp_outlet_type = competitor.get('outlet_connection_type')
    df_outlet_type = danfoss.get('outlet_connection_type')
    if _has_data(comp_outlet_type, df_outlet_type):
        outlet_type_score = compare_connection_type(comp_outlet_type, df_outlet_type)
        weighted_score += outlet_type_score * outlet_type_weight
        total_weight += outlet_type_weight
        comparison['outlet_connection_type'] = {
            'status': 'match' if outlet_type_score >= 0.9 else ('close' if outlet_type_score >= 0.5 else 'no_match'),
            'competitor': comp_outlet_type,
            'danfoss': df_outlet_type,
            'score': outlet_type_score
        }
        if outlet_type_score < 0.9:
            differences.append(f"Outlet connection: {comp_outlet_type} vs {df_outlet_type}")
    else:
        comparison['outlet_connection_type'] = {
            'status': 'missing_data',
            'competitor': comp_outlet_type,
            'danfoss': df_outlet_type,
            'score': None
        }

    # Outlet size (15 points)
    outlet_size_weight = 15
    comp_outlet_size = competitor.get('outlet_size_in')
    df_outlet_size = danfoss.get('outlet_size_in')
    if _has_data(comp_outlet_size, df_outlet_size):
        outlet_size_score = get_tolerance_match_score(comp_outlet_size, df_outlet_size, tolerance_percent=5.0)
        weighted_score += outlet_size_score * outlet_size_weight
        total_weight += outlet_size_weight
        comparison['outlet_size'] = {
            'status': 'match' if outlet_size_score >= 0.9 else ('close' if outlet_size_score >= 0.5 else 'no_match'),
            'competitor': comp_outlet_size,
            'danfoss': df_outlet_size,
            'score': outlet_size_score
        }
        if outlet_size_score < 0.9:
            diff_pct = abs(comp_outlet_size - df_outlet_size) / df_outlet_size * 100
            differences.append(f"Outlet size differs by {diff_pct:.1f}%")
    else:
        comparison['outlet_size'] = {
            'status': 'missing_data',
            'competitor': comp_outlet_size,
            'danfoss': df_outlet_size,
            'score': None
        }

    # Port/Orifice size comparison (additional context, not scored separately)
    comp_port = competitor.get('port_size_in')
    df_orifice = danfoss.get('orifice_size_mm')
    if _has_data(comp_port, df_orifice):
        port_orifice_score = compare_port_orifice_size(comp_port, df_orifice)
        comparison['port_orifice'] = {
            'status': 'match' if port_orifice_score >= 0.9 else ('close' if port_orifice_score >= 0.5 else 'no_match'),
            'competitor_port_in': comp_port,
            'danfoss_orifice_mm': df_orifice,
            'danfoss_orifice_in': df_orifice / 25.4 if df_orifice else None,
            'score': port_orifice_score
        }
        if port_orifice_score < 0.9:
            differences.append(f"Port/Orifice size: {comp_port:.3f}\" vs {df_orifice:.1f}mm")
    else:
        comparison['port_orifice'] = {
            'status': 'missing_data',
            'competitor_port_in': comp_port,
            'danfoss_orifice_mm': df_orifice,
            'danfoss_orifice_in': None,
            'score': None
        }

    # Max working pressure (15 points)
    pressure_weight = 15
    comp_pressure = competitor.get('max_working_pressure_psi')
    df_pressure = danfoss.get('max_working_pressure_psi')
    if _has_data(comp_pressure, df_pressure):
        pressure_score = get_tolerance_match_score(comp_pressure, df_pressure, tolerance_percent=10.0)
        weighted_score += pressure_score * pressure_weight
        total_weight += pressure_weight
        comparison['pressure'] = {
            'status': 'match' if pressure_score >= 0.9 else ('close' if pressure_score >= 0.5 else 'no_match'),
            'competitor': comp_pressure,
            'danfoss': df_pressure,
            'score': pressure_score
        }
        if pressure_score < 0.9:
            differences.append(f"Pressure: {comp_pressure:.0f} vs {df_pressure:.0f} PSI")
    else:
        comparison['pressure'] = {
            'status': 'missing_data',
            'competitor': comp_pressure,
            'danfoss': df_pressure,
            'score': None
        }

    # Medium temperature range (10 points)
    temp_weight = 10
    comp_temp_min = competitor.get('medium_temp_min_c')
    comp_temp_max = competitor.get('medium_temp_max_c')
    df_temp_min = danfoss.get('medium_temp_min_c')
    df_temp_max = danfoss.get('medium_temp_max_c')
    # Need at least one temp comparison available
    has_temp_min = _has_data(comp_temp_min, df_temp_min)
    has_temp_max = _has_data(comp_temp_max, df_temp_max)
    if has_temp_min or has_temp_max:
        temp_scores = []
        if has_temp_min:
            temp_scores.append(get_tolerance_match_score(comp_temp_min, df_temp_min, tolerance_percent=10.0))
        if has_temp_max:
            temp_scores.append(get_tolerance_match_score(comp_temp_max, df_temp_max, tolerance_percent=10.0))
        temp_score = sum(temp_scores) / len(temp_scores)
        weighted_score += temp_score * temp_weight
        total_weight += temp_weight
        comparison['temperature'] = {
            'status': 'match' if temp_score >= 0.9 else ('close' if temp_score >= 0.5 else 'no_match'),
            'competitor_range': f"{comp_temp_min} to {comp_temp_max} °C" if comp_temp_min else None,
            'danfoss_range': f"{df_temp_min} to {df_temp_max} °C" if df_temp_min else None,
            'score': temp_score
        }
        if temp_score < 0.9:
            differences.append(f"Temperature range differs")
    else:
        comparison['temperature'] = {
            'status': 'missing_data',
            'competitor_range': None,
            'danfoss_range': None,
            'score': None
        }

    # CV/KV value (10 points) - Try CV first, fall back to KV
    flow_weight = 10
    comp_cv = competitor.get('cv_value')
    df_cv = danfoss.get('cv_value')
    comp_kv = competitor.get('kv_value')
    df_kv = danfoss.get('kv_value')
    has_cv = _has_data(comp_cv, df_cv)
    has_kv = _has_data(comp_kv, df_kv)
    if has_cv or has_kv:
        flow_scores = []
        if has_cv:
            flow_scores.append(get_tolerance_match_score(comp_cv, df_cv, tolerance_percent=15.0))
        if has_kv:
            flow_scores.append(get_tolerance_match_score(comp_kv, df_kv, tolerance_percent=15.0))
        flow_score = max(flow_scores)
        weighted_score += flow_score * flow_weight
        total_weight += flow_weight
        comparison['flow'] = {
            'status': 'match' if flow_score >= 0.9 else ('close' if flow_score >= 0.5 else 'no_match'),
            'competitor_cv': comp_cv,
            'danfoss_cv': df_cv,
            'competitor_kv': comp_kv,
            'danfoss_kv': df_kv,
            'score': flow_score
        }
        if flow_score < 0.9:
            differences.append(f"Flow coefficient differs")
    else:
        comparison['flow'] = {
            'status': 'missing_data',
            'competitor_cv': comp_cv,
            'danfoss_cv': df_cv,
            'competitor_kv': comp_kv,
            'danfoss_kv': df_kv,
            'score': None
        }

    # Refrigerant compatibility (5 points)
    ref_weight = 5
    if competitor_refs and danfoss_refs:
        ref_score = compare_refrigerants(competitor_refs, danfoss_refs)
        weighted_score += ref_score * ref_weight
        total_weight += ref_weight
        # Calculate overlap for refrigerant matching
        overlap = set(normalize_refrigerant_code(r) for r in competitor_refs) & set(normalize_refrigerant_code(r) for r in danfoss_refs)
        has_any_overlap = len(overlap) > 0
        comparison['refrigerants'] = {
            # If ANY refrigerant overlaps, consider it a match
            'status': 'match' if has_any_overlap else 'no_match',
            'competitor': competitor_refs,
            'danfoss': danfoss_refs,
            'overlap': list(set(competitor_refs) & set(danfoss_refs)),
            'score': ref_score
        }
        # Only flag as issue if there's NO overlap at all
        if not has_any_overlap:
            differences.append(f"No refrigerant overlap")
    else:
        comparison['refrigerants'] = {
            'status': 'missing_data',
            'competitor': competitor_refs,
            'danfoss': danfoss_refs,
            'overlap': [],
            'score': None
        }

    # Normalize score: scale to 100 based on fields that were actually compared
    # Apply a confidence penalty for sparse data (fewer fields = lower max score)
    if total_weight > 0:
        # Raw normalized score (0-100 based on compared fields)
        normalized_score = (weighted_score / total_weight) * 100

        # Confidence factor: penalize if we compared too few fields
        # Full confidence at 60+ weight, scaling down to 0.5x confidence at 0 weight
        confidence = min(1.0, total_weight / 60.0)
        # Apply a gentler confidence penalty (0.7 base + 0.3 * confidence)
        final_score = normalized_score * (0.7 + 0.3 * confidence)
    else:
        # No fields could be compared - return 0
        final_score = 0.0

    # Store metadata about comparison completeness
    comparison['_metadata'] = {
        'total_weight_possible': 100,
        'total_weight_compared': total_weight,
        'completeness_pct': (total_weight / 100) * 100
    }

    return final_score, comparison, differences


def calculate_expansion_valve_match(competitor: Dict, danfoss: Dict,
                                      competitor_refs: List[str], danfoss_refs: List[str]) -> Tuple[float, Dict, List[str]]:
    """
    Calculate match score for expansion valve (TXV) products using PARTIAL SCORING.

    When data is missing on either side, that field is excluded from scoring
    and the final score is normalized based on fields that WERE compared.

    Based on CATEGORY_KEY_SPECS for expansion_valve (matches API exactly):
    Priority 0: Refrigerants
    Priority 1: Capacity kW
    Priority 2: Capacity TR
    Priority 3: Bleed percent
    Priority 4: Inlet connection type
    Priority 5: Inlet size (in)
    Priority 6: Outlet connection type
    Priority 7: Outlet size (in)
    Priority 8: Equalizer tube length (in)
    Priority 9: Equalization connection type
    Priority 10: Equalization size (in)
    Priority 11: Direction
    Priority 12: Check valve
    Priority 13: Capillary tube length (in)

    Scoring weights (total 100 points when all data present):
    - Refrigerants (Priority 0): 10 points
    - Capacity kW/TR (Priority 1-2): 15 points
    - Bleed percent (Priority 3): 5 points
    - Inlet connection type (Priority 4): 8 points
    - Inlet size (Priority 5): 10 points
    - Outlet connection type (Priority 6): 8 points
    - Outlet size (Priority 7): 10 points
    - Equalizer tube length (Priority 8): 5 points
    - Equalization connection type (Priority 9): 5 points
    - Equalization size (Priority 10): 5 points
    - Direction (Priority 11): 7 points
    - Check valve (Priority 12): 7 points
    - Capillary tube length (Priority 13): 5 points

    Returns:
        (score, comparison_dict, key_differences)
    """
    comparison = {}
    differences = []

    # Track weighted scores and total weight of compared fields
    weighted_score = 0.0
    total_weight = 0.0

    # Priority 0: Refrigerant compatibility (10 points)
    ref_weight = 10
    if competitor_refs and danfoss_refs:
        ref_score = compare_refrigerants(competitor_refs, danfoss_refs)
        weighted_score += ref_score * ref_weight
        total_weight += ref_weight
        overlap = set(normalize_refrigerant_code(r) for r in competitor_refs) & set(normalize_refrigerant_code(r) for r in danfoss_refs)
        has_any_overlap = len(overlap) > 0
        comparison['refrigerants'] = {
            'status': 'match' if has_any_overlap else 'no_match',
            'competitor': competitor_refs,
            'danfoss': danfoss_refs,
            'overlap': list(set(competitor_refs) & set(danfoss_refs)),
            'score': ref_score
        }
        if not has_any_overlap:
            differences.append(f"No refrigerant overlap")
    else:
        comparison['refrigerants'] = {
            'status': 'missing_data',
            'competitor': competitor_refs,
            'danfoss': danfoss_refs,
            'overlap': [],
            'score': None
        }

    # Priority 1-2: Capacity kW/TR (15 points combined)
    capacity_weight = 15
    comp_kw = competitor.get('capacity_kw')
    comp_tr = competitor.get('capacity_tr')
    df_kw = danfoss.get('capacity_kw')
    df_tr = danfoss.get('capacity_tr')
    has_comp_capacity = comp_kw is not None or comp_tr is not None
    has_df_capacity = df_kw is not None or df_tr is not None

    if has_comp_capacity and has_df_capacity:
        capacity_score = compare_capacity(comp_kw, comp_tr, df_kw, df_tr, tolerance_percent=15.0)
        weighted_score += capacity_score * capacity_weight
        total_weight += capacity_weight
        comparison['capacity'] = {
            'status': 'match' if capacity_score >= 0.9 else ('close' if capacity_score >= 0.5 else 'no_match'),
            'competitor_kw': comp_kw,
            'competitor_tr': comp_tr,
            'danfoss_kw': df_kw,
            'danfoss_tr': df_tr,
            'score': capacity_score
        }
        if capacity_score < 0.9:
            comp_cap = comp_tr or comp_kw
            df_cap = df_tr or df_kw
            if comp_cap and df_cap:
                unit = 'TR' if comp_tr else 'kW'
                differences.append(f"Capacity: {comp_cap:.2f} vs {df_cap:.2f} {unit}")
    elif has_comp_capacity and not has_df_capacity:
        # Competitor has capacity but Danfoss is missing - apply penalty
        weighted_score += 0.3 * capacity_weight
        total_weight += capacity_weight
        comparison['capacity'] = {
            'status': 'danfoss_missing',
            'competitor_kw': comp_kw,
            'competitor_tr': comp_tr,
            'danfoss_kw': df_kw,
            'danfoss_tr': df_tr,
            'score': 0.3
        }
        comp_cap = comp_tr or comp_kw
        unit = 'TR' if comp_tr else 'kW'
        differences.append(f"Capacity: {comp_cap:.2f} {unit} (Danfoss missing)")
    else:
        comparison['capacity'] = {
            'status': 'missing_data',
            'competitor_kw': comp_kw,
            'competitor_tr': comp_tr,
            'danfoss_kw': df_kw,
            'danfoss_tr': df_tr,
            'score': None
        }

    # Priority 3: Bleed percent (5 points)
    bleed_weight = 5
    comp_bleed = competitor.get('bleed_percent')
    df_bleed = danfoss.get('bleed_percent')
    if _has_data(comp_bleed, df_bleed):
        bleed_score = get_tolerance_match_score(comp_bleed, df_bleed, tolerance_percent=20.0)
        weighted_score += bleed_score * bleed_weight
        total_weight += bleed_weight
        comparison['bleed_percent'] = {
            'status': 'match' if bleed_score >= 0.9 else ('close' if bleed_score >= 0.5 else 'no_match'),
            'competitor': comp_bleed,
            'danfoss': df_bleed,
            'score': bleed_score
        }
        if bleed_score < 0.9:
            differences.append(f"Bleed: {comp_bleed}% vs {df_bleed}%")
    elif comp_bleed is None and df_bleed is None:
        # Both have no bleed - give a small bonus for matching "no bleed" characteristic
        weighted_score += 1.0 * bleed_weight
        total_weight += bleed_weight
        comparison['bleed_percent'] = {
            'status': 'both_null',
            'competitor': comp_bleed,
            'danfoss': df_bleed,
            'score': 1.0
        }
    elif comp_bleed is None and df_bleed is not None:
        # Competitor has no bleed spec but Danfoss does - slight penalty
        weighted_score += 0.5 * bleed_weight
        total_weight += bleed_weight
        comparison['bleed_percent'] = {
            'status': 'competitor_missing',
            'competitor': comp_bleed,
            'danfoss': df_bleed,
            'score': 0.5
        }
    else:
        comparison['bleed_percent'] = {
            'status': 'missing_data',
            'competitor': comp_bleed,
            'danfoss': df_bleed,
            'score': None
        }

    # Priority 4: Inlet connection type (8 points)
    inlet_type_weight = 8
    comp_inlet_type = competitor.get('inlet_connection_type')
    df_inlet_type = danfoss.get('inlet_connection_type')
    if _has_data(comp_inlet_type, df_inlet_type):
        inlet_type_score = compare_connection_type(comp_inlet_type, df_inlet_type)
        weighted_score += inlet_type_score * inlet_type_weight
        total_weight += inlet_type_weight
        comparison['inlet_connection_type'] = {
            'status': 'match' if inlet_type_score >= 0.9 else ('close' if inlet_type_score >= 0.5 else 'no_match'),
            'competitor': comp_inlet_type,
            'danfoss': df_inlet_type,
            'score': inlet_type_score
        }
        if inlet_type_score < 0.9:
            differences.append(f"Inlet connection: {comp_inlet_type} vs {df_inlet_type}")
    else:
        comparison['inlet_connection_type'] = {
            'status': 'missing_data',
            'competitor': comp_inlet_type,
            'danfoss': df_inlet_type,
            'score': None
        }

    # Priority 5: Inlet size (10 points)
    inlet_size_weight = 10
    comp_inlet_size = competitor.get('inlet_size_in')
    df_inlet_size = danfoss.get('inlet_size_in')
    if _has_data(comp_inlet_size, df_inlet_size):
        inlet_size_score = get_tolerance_match_score(comp_inlet_size, df_inlet_size, tolerance_percent=5.0)
        weighted_score += inlet_size_score * inlet_size_weight
        total_weight += inlet_size_weight
        comparison['inlet_size'] = {
            'status': 'match' if inlet_size_score >= 0.9 else ('close' if inlet_size_score >= 0.5 else 'no_match'),
            'competitor': comp_inlet_size,
            'danfoss': df_inlet_size,
            'score': inlet_size_score
        }
        if inlet_size_score < 0.9:
            differences.append(f"Inlet size: {comp_inlet_size:.3f}\" vs {df_inlet_size:.3f}\"")
    elif comp_inlet_size is not None and df_inlet_size is None:
        # Competitor has data but Danfoss is missing - apply penalty
        weighted_score += 0.3 * inlet_size_weight
        total_weight += inlet_size_weight
        comparison['inlet_size'] = {
            'status': 'danfoss_missing',
            'competitor': comp_inlet_size,
            'danfoss': df_inlet_size,
            'score': 0.3
        }
        differences.append(f"Inlet size: {comp_inlet_size:.3f}\" (Danfoss missing)")
    else:
        comparison['inlet_size'] = {
            'status': 'missing_data',
            'competitor': comp_inlet_size,
            'danfoss': df_inlet_size,
            'score': None
        }

    # Priority 6: Outlet connection type (8 points)
    outlet_type_weight = 8
    comp_outlet_type = competitor.get('outlet_connection_type')
    df_outlet_type = danfoss.get('outlet_connection_type')
    if _has_data(comp_outlet_type, df_outlet_type):
        outlet_type_score = compare_connection_type(comp_outlet_type, df_outlet_type)
        weighted_score += outlet_type_score * outlet_type_weight
        total_weight += outlet_type_weight
        comparison['outlet_connection_type'] = {
            'status': 'match' if outlet_type_score >= 0.9 else ('close' if outlet_type_score >= 0.5 else 'no_match'),
            'competitor': comp_outlet_type,
            'danfoss': df_outlet_type,
            'score': outlet_type_score
        }
        if outlet_type_score < 0.9:
            differences.append(f"Outlet connection: {comp_outlet_type} vs {df_outlet_type}")
    else:
        comparison['outlet_connection_type'] = {
            'status': 'missing_data',
            'competitor': comp_outlet_type,
            'danfoss': df_outlet_type,
            'score': None
        }

    # Priority 7: Outlet size (10 points)
    outlet_size_weight = 10
    comp_outlet_size = competitor.get('outlet_size_in')
    df_outlet_size = danfoss.get('outlet_size_in')
    if _has_data(comp_outlet_size, df_outlet_size):
        outlet_size_score = get_tolerance_match_score(comp_outlet_size, df_outlet_size, tolerance_percent=5.0)
        weighted_score += outlet_size_score * outlet_size_weight
        total_weight += outlet_size_weight
        comparison['outlet_size'] = {
            'status': 'match' if outlet_size_score >= 0.9 else ('close' if outlet_size_score >= 0.5 else 'no_match'),
            'competitor': comp_outlet_size,
            'danfoss': df_outlet_size,
            'score': outlet_size_score
        }
        if outlet_size_score < 0.9:
            differences.append(f"Outlet size: {comp_outlet_size:.3f}\" vs {df_outlet_size:.3f}\"")
    elif comp_outlet_size is not None and df_outlet_size is None:
        # Competitor has data but Danfoss is missing - apply penalty
        weighted_score += 0.3 * outlet_size_weight
        total_weight += outlet_size_weight
        comparison['outlet_size'] = {
            'status': 'danfoss_missing',
            'competitor': comp_outlet_size,
            'danfoss': df_outlet_size,
            'score': 0.3
        }
        differences.append(f"Outlet size: {comp_outlet_size:.3f}\" (Danfoss missing)")
    else:
        comparison['outlet_size'] = {
            'status': 'missing_data',
            'competitor': comp_outlet_size,
            'danfoss': df_outlet_size,
            'score': None
        }

    # Priority 8: Equalizer tube length (5 points)
    eq_tube_weight = 5
    comp_eq_tube = competitor.get('equalizer_tube_length_in')
    df_eq_tube = danfoss.get('equalizer_tube_length_in')
    if _has_data(comp_eq_tube, df_eq_tube):
        eq_tube_score = get_tolerance_match_score(comp_eq_tube, df_eq_tube, tolerance_percent=10.0)
        weighted_score += eq_tube_score * eq_tube_weight
        total_weight += eq_tube_weight
        comparison['equalizer_tube_length'] = {
            'status': 'match' if eq_tube_score >= 0.9 else ('close' if eq_tube_score >= 0.5 else 'no_match'),
            'competitor': comp_eq_tube,
            'danfoss': df_eq_tube,
            'score': eq_tube_score
        }
        if eq_tube_score < 0.9:
            differences.append(f"Equalizer tube: {comp_eq_tube}\" vs {df_eq_tube}\"")
    else:
        comparison['equalizer_tube_length'] = {
            'status': 'missing_data',
            'competitor': comp_eq_tube,
            'danfoss': df_eq_tube,
            'score': None
        }

    # Priority 9: Equalization connection type (5 points)
    eq_conn_weight = 5
    comp_eq_conn = competitor.get('equalization_connection_type')
    df_eq_conn = danfoss.get('equalization_connection_type')
    if _has_data(comp_eq_conn, df_eq_conn):
        # Text comparison - External vs Internal
        comp_eq_norm = str(comp_eq_conn).upper().strip()
        df_eq_norm = str(df_eq_conn).upper().strip()
        eq_conn_score = 1.0 if comp_eq_norm == df_eq_norm else 0.0
        weighted_score += eq_conn_score * eq_conn_weight
        total_weight += eq_conn_weight
        comparison['equalization_connection_type'] = {
            'status': 'match' if eq_conn_score >= 0.9 else 'no_match',
            'competitor': comp_eq_conn,
            'danfoss': df_eq_conn,
            'score': eq_conn_score
        }
        if eq_conn_score < 0.9:
            differences.append(f"Equalization: {comp_eq_conn} vs {df_eq_conn}")
    else:
        comparison['equalization_connection_type'] = {
            'status': 'missing_data',
            'competitor': comp_eq_conn,
            'danfoss': df_eq_conn,
            'score': None
        }

    # Priority 10: Equalization size (5 points)
    eq_size_weight = 5
    comp_eq_size = competitor.get('equalization_size_in')
    df_eq_size = danfoss.get('equalization_size_in')
    if _has_data(comp_eq_size, df_eq_size):
        eq_size_score = get_tolerance_match_score(comp_eq_size, df_eq_size, tolerance_percent=10.0)
        weighted_score += eq_size_score * eq_size_weight
        total_weight += eq_size_weight
        comparison['equalization_size'] = {
            'status': 'match' if eq_size_score >= 0.9 else ('close' if eq_size_score >= 0.5 else 'no_match'),
            'competitor': comp_eq_size,
            'danfoss': df_eq_size,
            'score': eq_size_score
        }
        if eq_size_score < 0.9:
            differences.append(f"Equalization size: {comp_eq_size}\" vs {df_eq_size}\"")
    else:
        comparison['equalization_size'] = {
            'status': 'missing_data',
            'competitor': comp_eq_size,
            'danfoss': df_eq_size,
            'score': None
        }

    # Priority 11: Direction (7 points)
    direction_weight = 7
    comp_direction = competitor.get('direction')
    df_direction = danfoss.get('direction')
    if _has_data(comp_direction, df_direction):
        # Text comparison - normalize direction values
        comp_dir_norm = str(comp_direction).upper().strip()
        df_dir_norm = str(df_direction).upper().strip()
        direction_score = 1.0 if comp_dir_norm == df_dir_norm else 0.0
        weighted_score += direction_score * direction_weight
        total_weight += direction_weight
        comparison['direction'] = {
            'status': 'match' if direction_score >= 0.9 else 'no_match',
            'competitor': comp_direction,
            'danfoss': df_direction,
            'score': direction_score
        }
        if direction_score < 0.9:
            differences.append(f"Direction: {comp_direction} vs {df_direction}")
    else:
        comparison['direction'] = {
            'status': 'missing_data',
            'competitor': comp_direction,
            'danfoss': df_direction,
            'score': None
        }

    # Priority 12: Check valve (7 points)
    check_valve_weight = 7
    comp_check = competitor.get('check_valve')
    df_check = danfoss.get('check_valve')
    if _has_data(comp_check, df_check):
        # Text/bool comparison - Yes/No, True/False, etc.
        comp_check_norm = str(comp_check).upper().strip()
        df_check_norm = str(df_check).upper().strip()
        # Normalize Yes/No/True/False
        comp_has_check = comp_check_norm in ('YES', 'TRUE', '1', 'Y')
        df_has_check = df_check_norm in ('YES', 'TRUE', '1', 'Y')
        check_score = 1.0 if comp_has_check == df_has_check else 0.0
        weighted_score += check_score * check_valve_weight
        total_weight += check_valve_weight
        comparison['check_valve'] = {
            'status': 'match' if check_score >= 0.9 else 'no_match',
            'competitor': comp_check,
            'danfoss': df_check,
            'score': check_score
        }
        if check_score < 0.9:
            differences.append(f"Check valve: {comp_check} vs {df_check}")
    else:
        comparison['check_valve'] = {
            'status': 'missing_data',
            'competitor': comp_check,
            'danfoss': df_check,
            'score': None
        }

    # Priority 13: Capillary tube length (5 points)
    cap_tube_weight = 5
    comp_cap_tube = competitor.get('capillary_tube_length_in')
    df_cap_tube = danfoss.get('capillary_tube_length_in')
    if _has_data(comp_cap_tube, df_cap_tube):
        cap_tube_score = get_tolerance_match_score(comp_cap_tube, df_cap_tube, tolerance_percent=10.0)
        weighted_score += cap_tube_score * cap_tube_weight
        total_weight += cap_tube_weight
        comparison['capillary_tube_length'] = {
            'status': 'match' if cap_tube_score >= 0.9 else ('close' if cap_tube_score >= 0.5 else 'no_match'),
            'competitor': comp_cap_tube,
            'danfoss': df_cap_tube,
            'score': cap_tube_score
        }
        if cap_tube_score < 0.9:
            differences.append(f"Capillary tube: {comp_cap_tube}\" vs {df_cap_tube}\"")
    else:
        comparison['capillary_tube_length'] = {
            'status': 'missing_data',
            'competitor': comp_cap_tube,
            'danfoss': df_cap_tube,
            'score': None
        }

    # Normalize score: scale to 100 based on fields that were actually compared
    # Apply a confidence penalty for sparse data
    if total_weight > 0:
        # Raw normalized score (0-100 based on compared fields)
        normalized_score = (weighted_score / total_weight) * 100

        # Confidence factor: penalize if we compared too few fields
        # Full confidence at 60+ weight, scaling down
        confidence = min(1.0, total_weight / 60.0)
        # Apply a gentler confidence penalty (0.7 base + 0.3 * confidence)
        final_score = normalized_score * (0.7 + 0.3 * confidence)
    else:
        # No fields could be compared - return 0
        final_score = 0.0

    # Store metadata about comparison completeness
    comparison['_metadata'] = {
        'total_weight_possible': 100,
        'total_weight_compared': total_weight,
        'completeness_pct': (total_weight / 100) * 100
    }

    return final_score, comparison, differences


def calculate_coil_match(competitor: Dict, danfoss: Dict) -> Tuple[float, Dict, List[str]]:
    """
    Calculate match score for coil products using PARTIAL SCORING.

    When data is missing on either side, that field is excluded from scoring
    and the final score is normalized based on fields that WERE compared.

    Scoring weights (total 100 points when all data present):
    - Voltage: 40 points
    - Frequency: 40 points
    - Power: 20 points

    Returns:
        (score, comparison_dict, key_differences)
    """
    comparison = {}
    differences = []

    # Track weighted scores and total weight of compared fields
    weighted_score = 0.0
    total_weight = 0.0

    # Voltage (40 points) - check both AC and DC
    voltage_weight = 40
    comp_vac = competitor.get('voltage_ac')
    comp_vdc = competitor.get('voltage_dc')
    df_vac = danfoss.get('voltage_ac')
    df_vdc = danfoss.get('voltage_dc')
    has_ac = _has_data(comp_vac, df_vac)
    has_dc = _has_data(comp_vdc, df_vdc)

    if has_ac or has_dc:
        voltage_scores = []
        if has_ac:
            voltage_scores.append(get_tolerance_match_score(comp_vac, df_vac, tolerance_percent=5.0))
        if has_dc:
            voltage_scores.append(get_tolerance_match_score(comp_vdc, df_vdc, tolerance_percent=5.0))
        voltage_score = max(voltage_scores)
        weighted_score += voltage_score * voltage_weight
        total_weight += voltage_weight
        comparison['voltage'] = {
            'status': 'match' if voltage_score >= 0.9 else ('close' if voltage_score >= 0.5 else 'no_match'),
            'competitor_ac': comp_vac,
            'danfoss_ac': df_vac,
            'competitor_dc': comp_vdc,
            'danfoss_dc': df_vdc,
            'score': voltage_score
        }
        if voltage_score < 0.9:
            differences.append(f"Voltage: {comp_vac or comp_vdc}V vs {df_vac or df_vdc}V")
    else:
        comparison['voltage'] = {
            'status': 'missing_data',
            'competitor_ac': comp_vac,
            'danfoss_ac': df_vac,
            'competitor_dc': comp_vdc,
            'danfoss_dc': df_vdc,
            'score': None
        }

    # Frequency (40 points)
    freq_weight = 40
    comp_freq = competitor.get('frequency_hz')
    df_freq = danfoss.get('frequency_hz')
    if _has_data(comp_freq, df_freq):
        freq_score = get_tolerance_match_score(comp_freq, df_freq, tolerance_percent=1.0)
        weighted_score += freq_score * freq_weight
        total_weight += freq_weight
        comparison['frequency'] = {
            'status': 'match' if freq_score >= 0.9 else ('close' if freq_score >= 0.5 else 'no_match'),
            'competitor': comp_freq,
            'danfoss': df_freq,
            'score': freq_score
        }
        if freq_score < 0.9:
            differences.append(f"Frequency: {comp_freq}Hz vs {df_freq}Hz")
    else:
        comparison['frequency'] = {
            'status': 'missing_data',
            'competitor': comp_freq,
            'danfoss': df_freq,
            'score': None
        }

    # Power (20 points)
    power_weight = 20
    comp_power = competitor.get('power_watts')
    df_power = danfoss.get('power_watts')
    if _has_data(comp_power, df_power):
        power_score = get_tolerance_match_score(comp_power, df_power, tolerance_percent=15.0)
        weighted_score += power_score * power_weight
        total_weight += power_weight
        comparison['power'] = {
            'status': 'match' if power_score >= 0.9 else ('close' if power_score >= 0.5 else 'no_match'),
            'competitor': comp_power,
            'danfoss': df_power,
            'score': power_score
        }
        if power_score < 0.9:
            differences.append(f"Power: {comp_power:.1f}W vs {df_power:.1f}W")
    else:
        comparison['power'] = {
            'status': 'missing_data',
            'competitor': comp_power,
            'danfoss': df_power,
            'score': None
        }

    # Normalize score based on compared fields
    if total_weight > 0:
        normalized_score = (weighted_score / total_weight) * 100
        # Confidence factor for coils (simpler products, need less data)
        confidence = min(1.0, total_weight / 60.0)
        final_score = normalized_score * (0.7 + 0.3 * confidence)
    else:
        final_score = 0.0

    comparison['_metadata'] = {
        'total_weight_possible': 100,
        'total_weight_compared': total_weight,
        'completeness_pct': (total_weight / 100) * 100
    }

    return final_score, comparison, differences


def calculate_filter_drier_match(competitor: Dict, danfoss: Dict,
                                  competitor_refs: List[str], danfoss_refs: List[str]) -> Tuple[float, Dict, List[str]]:
    """
    Calculate match score for filter drier products using PARTIAL SCORING.

    When data is missing on either side, that field is excluded from scoring
    and the final score is normalized based on fields that WERE compared.

    Based on Danfoss official priority specs from CATEGORY_KEY_SPECS:
    Priority 1: Type designation
    Priority 2: Outlet connection type
    Priority 3: Outlet connection size [mm] / Outlet size [in]
    Priority 4: Inlet connection type
    Priority 5: Inlet size [in]
    Priority 6: Connection type
    Priority 7: Connection size
    Priority 8: Connection solder size
    Priority 9: Connection weld size
    Priority 10: Filter application

    Scoring weights (total 100 points when all data present):
    - Type designation (Priority 1): 12 points
    - Outlet connection type (Priority 2): 12 points
    - Outlet size (Priority 3): 12 points
    - Inlet connection type (Priority 4): 10 points
    - Inlet size (Priority 5): 10 points
    - Connection type (Priority 6): 8 points
    - Connection size (Priority 7): 6 points
    - Connection solder size (Priority 8): 5 points
    - Connection weld size (Priority 9): 5 points
    - Filter application (Priority 10): 8 points
    - Max working pressure: 7 points
    - Refrigerant compatibility: 5 points

    Returns:
        (score, comparison_dict, key_differences)
    """
    comparison = {}
    differences = []

    # Track weighted scores and total weight of compared fields
    weighted_score = 0.0
    total_weight = 0.0

    # MODEL PATTERN MATCHING BONUS (15 points) - highest priority
    # This compares Sporlan model numbers (C-052) with Danfoss type designations (DCL 052)
    # to boost matches where the size code matches
    model_pattern_weight = 15
    comp_model = competitor.get('model_number')
    df_type_des = danfoss.get('type_designation')
    model_pattern_score = compare_filter_drier_model_pattern(comp_model, df_type_des)
    if model_pattern_score > 0:
        weighted_score += model_pattern_score * model_pattern_weight
        total_weight += model_pattern_weight
        comparison['model_pattern'] = {
            'status': 'match',
            'competitor_model': comp_model,
            'danfoss_type': df_type_des,
            'competitor_size_code': extract_filter_drier_size_code(comp_model),
            'danfoss_size_code': extract_filter_drier_size_code(df_type_des),
            'score': model_pattern_score
        }
    else:
        comparison['model_pattern'] = {
            'status': 'no_match' if comp_model and df_type_des else 'missing_data',
            'competitor_model': comp_model,
            'danfoss_type': df_type_des,
            'competitor_size_code': extract_filter_drier_size_code(comp_model),
            'danfoss_size_code': extract_filter_drier_size_code(df_type_des),
            'score': 0.0
        }

    # Priority 1: Type designation (12 points) - highest priority
    # NOTE: Skip scoring when comparing different formats:
    # - Sporlan uses "STD Liquid Line" (application type)
    # - Danfoss uses "DCL 052" (model series code)
    # The model_pattern comparison already handles size code matching
    type_des_weight = 12
    comp_type_des = competitor.get('type_designation')

    # Check if Danfoss type_designation is a model code (DCL, DML, DMB, etc.)
    is_danfoss_model_code = df_type_des and any(
        code in str(df_type_des).upper()
        for code in ['DCL', 'DML', 'DMB', 'DAS', 'DCR', 'DMC', 'DMS']
    )
    # Check if competitor type_designation is an application description
    is_comp_app_desc = comp_type_des and any(
        desc in str(comp_type_des).lower()
        for desc in ['liquid', 'suction', 'line', 'bi-flow', 'biflow']
    )

    # Skip scoring if formats are incompatible (model code vs application description)
    if is_danfoss_model_code and is_comp_app_desc:
        comparison['type_designation'] = {
            'status': 'info_only',
            'competitor': comp_type_des,
            'danfoss': df_type_des,
            'score': None,
            'note': 'Different formats - size matching handled by model_pattern'
        }
    elif _has_data(comp_type_des, df_type_des):
        type_des_score = compare_type_designation(comp_type_des, df_type_des)
        weighted_score += type_des_score * type_des_weight
        total_weight += type_des_weight
        comparison['type_designation'] = {
            'status': 'match' if type_des_score >= 0.9 else ('close' if type_des_score >= 0.5 else 'no_match'),
            'competitor': comp_type_des,
            'danfoss': df_type_des,
            'score': type_des_score
        }
        if type_des_score < 0.9:
            differences.append(f"Type: {comp_type_des} vs {df_type_des}")
    else:
        comparison['type_designation'] = {
            'status': 'missing_data',
            'competitor': comp_type_des,
            'danfoss': df_type_des,
            'score': None
        }

    # Priority 2: Outlet connection type (12 points)
    outlet_type_weight = 12
    comp_outlet_type = competitor.get('outlet_connection_type')
    df_outlet_type = danfoss.get('outlet_connection_type')
    if _has_data(comp_outlet_type, df_outlet_type):
        outlet_type_score = compare_connection_type(comp_outlet_type, df_outlet_type)
        weighted_score += outlet_type_score * outlet_type_weight
        total_weight += outlet_type_weight
        comparison['outlet_connection_type'] = {
            'status': 'match' if outlet_type_score >= 0.9 else ('close' if outlet_type_score >= 0.5 else 'no_match'),
            'competitor': comp_outlet_type,
            'danfoss': df_outlet_type,
            'score': outlet_type_score
        }
        if outlet_type_score < 0.9:
            differences.append(f"Outlet connection: {comp_outlet_type} vs {df_outlet_type}")
    else:
        comparison['outlet_connection_type'] = {
            'status': 'missing_data',
            'competitor': comp_outlet_type,
            'danfoss': df_outlet_type,
            'score': None
        }

    # Priority 3: Outlet size (12 points)
    outlet_size_weight = 12
    comp_outlet_size = competitor.get('outlet_size_in')
    df_outlet_size = danfoss.get('outlet_size_in')
    if _has_data(comp_outlet_size, df_outlet_size):
        outlet_size_score = get_tolerance_match_score(comp_outlet_size, df_outlet_size, tolerance_percent=5.0)
        weighted_score += outlet_size_score * outlet_size_weight
        total_weight += outlet_size_weight
        comparison['outlet_size'] = {
            'status': 'match' if outlet_size_score >= 0.9 else ('close' if outlet_size_score >= 0.5 else 'no_match'),
            'competitor': comp_outlet_size,
            'danfoss': df_outlet_size,
            'score': outlet_size_score
        }
        if outlet_size_score < 0.9:
            differences.append(f"Outlet size: {comp_outlet_size:.3f}\" vs {df_outlet_size:.3f}\"")
    else:
        comparison['outlet_size'] = {
            'status': 'missing_data',
            'competitor': comp_outlet_size,
            'danfoss': df_outlet_size,
            'score': None
        }

    # Priority 4: Inlet connection type (10 points)
    inlet_type_weight = 10
    comp_inlet_type = competitor.get('inlet_connection_type')
    df_inlet_type = danfoss.get('inlet_connection_type')
    if _has_data(comp_inlet_type, df_inlet_type):
        inlet_type_score = compare_connection_type(comp_inlet_type, df_inlet_type)
        weighted_score += inlet_type_score * inlet_type_weight
        total_weight += inlet_type_weight
        comparison['inlet_connection_type'] = {
            'status': 'match' if inlet_type_score >= 0.9 else ('close' if inlet_type_score >= 0.5 else 'no_match'),
            'competitor': comp_inlet_type,
            'danfoss': df_inlet_type,
            'score': inlet_type_score
        }
        if inlet_type_score < 0.9:
            differences.append(f"Inlet connection: {comp_inlet_type} vs {df_inlet_type}")
    else:
        comparison['inlet_connection_type'] = {
            'status': 'missing_data',
            'competitor': comp_inlet_type,
            'danfoss': df_inlet_type,
            'score': None
        }

    # Priority 5: Inlet size (10 points)
    inlet_size_weight = 10
    comp_inlet_size = competitor.get('inlet_size_in')
    df_inlet_size = danfoss.get('inlet_size_in')
    if _has_data(comp_inlet_size, df_inlet_size):
        inlet_size_score = get_tolerance_match_score(comp_inlet_size, df_inlet_size, tolerance_percent=5.0)
        weighted_score += inlet_size_score * inlet_size_weight
        total_weight += inlet_size_weight
        comparison['inlet_size'] = {
            'status': 'match' if inlet_size_score >= 0.9 else ('close' if inlet_size_score >= 0.5 else 'no_match'),
            'competitor': comp_inlet_size,
            'danfoss': df_inlet_size,
            'score': inlet_size_score
        }
        if inlet_size_score < 0.9:
            differences.append(f"Inlet size: {comp_inlet_size:.3f}\" vs {df_inlet_size:.3f}\"")
    else:
        comparison['inlet_size'] = {
            'status': 'missing_data',
            'competitor': comp_inlet_size,
            'danfoss': df_inlet_size,
            'score': None
        }

    # Priority 6: Connection type (8 points) - generic connection field
    conn_type_weight = 8
    comp_conn_type = competitor.get('connection_type')
    df_conn_type = danfoss.get('connection_type')
    if _has_data(comp_conn_type, df_conn_type):
        conn_type_score = compare_connection_type(comp_conn_type, df_conn_type)
        weighted_score += conn_type_score * conn_type_weight
        total_weight += conn_type_weight
        comparison['connection_type'] = {
            'status': 'match' if conn_type_score >= 0.9 else ('close' if conn_type_score >= 0.5 else 'no_match'),
            'competitor': comp_conn_type,
            'danfoss': df_conn_type,
            'score': conn_type_score
        }
        if conn_type_score < 0.9:
            differences.append(f"Connection type: {comp_conn_type} vs {df_conn_type}")
    else:
        comparison['connection_type'] = {
            'status': 'missing_data',
            'competitor': comp_conn_type,
            'danfoss': df_conn_type,
            'score': None
        }

    # Priority 8: Connection solder size (5 points)
    solder_size_weight = 5
    comp_solder_size = competitor.get('connection_solder_size_in')
    df_solder_size = danfoss.get('connection_solder_size_in')
    if _has_data(comp_solder_size, df_solder_size):
        solder_size_score = get_tolerance_match_score(comp_solder_size, df_solder_size, tolerance_percent=5.0)
        weighted_score += solder_size_score * solder_size_weight
        total_weight += solder_size_weight
        comparison['connection_solder_size'] = {
            'status': 'match' if solder_size_score >= 0.9 else ('close' if solder_size_score >= 0.5 else 'no_match'),
            'competitor': comp_solder_size,
            'danfoss': df_solder_size,
            'score': solder_size_score
        }
        if solder_size_score < 0.9:
            differences.append(f"Solder size: {comp_solder_size:.3f}\" vs {df_solder_size:.3f}\"")
    else:
        comparison['connection_solder_size'] = {
            'status': 'missing_data',
            'competitor': comp_solder_size,
            'danfoss': df_solder_size,
            'score': None
        }

    # Priority 9: Connection weld size (5 points)
    weld_size_weight = 5
    comp_weld_size = competitor.get('connection_weld_size_in')
    df_weld_size = danfoss.get('connection_weld_size_in')
    if _has_data(comp_weld_size, df_weld_size):
        weld_size_score = get_tolerance_match_score(comp_weld_size, df_weld_size, tolerance_percent=5.0)
        weighted_score += weld_size_score * weld_size_weight
        total_weight += weld_size_weight
        comparison['connection_weld_size'] = {
            'status': 'match' if weld_size_score >= 0.9 else ('close' if weld_size_score >= 0.5 else 'no_match'),
            'competitor': comp_weld_size,
            'danfoss': df_weld_size,
            'score': weld_size_score
        }
        if weld_size_score < 0.9:
            differences.append(f"Weld size: {comp_weld_size:.3f}\" vs {df_weld_size:.3f}\"")
    else:
        comparison['connection_weld_size'] = {
            'status': 'missing_data',
            'competitor': comp_weld_size,
            'danfoss': df_weld_size,
            'score': None
        }

    # Priority 7: Connection size / DN size (6 points)
    conn_size_weight = 6
    comp_conn_size = competitor.get('connection_size')
    df_conn_size = danfoss.get('connection_size')
    if _has_data(comp_conn_size, df_conn_size):
        # Text comparison - exact match or partial
        comp_lower = str(comp_conn_size).lower().strip()
        df_lower = str(df_conn_size).lower().strip()
        if comp_lower == df_lower:
            conn_size_score = 1.0
        elif comp_lower in df_lower or df_lower in comp_lower:
            conn_size_score = 0.8
        else:
            conn_size_score = 0.0
        weighted_score += conn_size_score * conn_size_weight
        total_weight += conn_size_weight
        comparison['connection_size'] = {
            'status': 'match' if conn_size_score >= 0.9 else ('close' if conn_size_score >= 0.5 else 'no_match'),
            'competitor': comp_conn_size,
            'danfoss': df_conn_size,
            'score': conn_size_score
        }
        if conn_size_score < 0.9:
            differences.append(f"Connection size: {comp_conn_size} vs {df_conn_size}")
    else:
        comparison['connection_size'] = {
            'status': 'missing_data',
            'competitor': comp_conn_size,
            'danfoss': df_conn_size,
            'score': None
        }

    # Priority 10: Filter application - NOT included in scoring
    # Filter application descriptions vary between manufacturers but don't affect compatibility
    # (e.g., "Liquid line" vs "Std Moisture & Acid Capacity" are functionally equivalent)
    comp_filter_app = competitor.get('filter_application')
    df_filter_app = danfoss.get('filter_application')
    comparison['filter_application'] = {
        'status': 'info_only',
        'competitor': comp_filter_app,
        'danfoss': df_filter_app,
        'score': None,
        'note': 'Not included in scoring - descriptions vary by manufacturer'
    }

    # Max working pressure (7 points) - important for safety/compatibility
    pressure_weight = 7
    comp_pressure = competitor.get('max_working_pressure_psi')
    df_pressure = danfoss.get('max_working_pressure_psi')
    if _has_data(comp_pressure, df_pressure):
        pressure_score = get_tolerance_match_score(comp_pressure, df_pressure, tolerance_percent=10.0)
        weighted_score += pressure_score * pressure_weight
        total_weight += pressure_weight
        comparison['pressure'] = {
            'status': 'match' if pressure_score >= 0.9 else ('close' if pressure_score >= 0.5 else 'no_match'),
            'competitor': comp_pressure,
            'danfoss': df_pressure,
            'score': pressure_score
        }
        if pressure_score < 0.9:
            differences.append(f"Pressure: {comp_pressure:.0f} vs {df_pressure:.0f} PSI")
    else:
        comparison['pressure'] = {
            'status': 'missing_data',
            'competitor': comp_pressure,
            'danfoss': df_pressure,
            'score': None
        }

    # Refrigerant compatibility (5 points)
    ref_weight = 5
    if competitor_refs and danfoss_refs:
        ref_score = compare_refrigerants(competitor_refs, danfoss_refs)
        weighted_score += ref_score * ref_weight
        total_weight += ref_weight
        # Calculate overlap for refrigerant matching
        overlap = set(normalize_refrigerant_code(r) for r in competitor_refs) & set(normalize_refrigerant_code(r) for r in danfoss_refs)
        has_any_overlap = len(overlap) > 0
        comparison['refrigerants'] = {
            # If ANY refrigerant overlaps, consider it a match
            'status': 'match' if has_any_overlap else 'no_match',
            'competitor': competitor_refs,
            'danfoss': danfoss_refs,
            'overlap': list(set(competitor_refs) & set(danfoss_refs)),
            'score': ref_score
        }
        # Only flag as issue if there's NO overlap at all
        if not has_any_overlap:
            differences.append(f"No refrigerant overlap")
    else:
        comparison['refrigerants'] = {
            'status': 'missing_data',
            'competitor': competitor_refs,
            'danfoss': danfoss_refs,
            'overlap': [],
            'score': None
        }

    # Normalize score: scale to 100 based on fields that were actually compared
    # Apply a confidence penalty for sparse data
    if total_weight > 0:
        # Raw normalized score (0-100 based on compared fields)
        normalized_score = (weighted_score / total_weight) * 100

        # Confidence factor: penalize if we compared too few fields
        # Full confidence at 60+ weight, scaling down
        confidence = min(1.0, total_weight / 60.0)
        # Apply a gentler confidence penalty (0.7 base + 0.3 * confidence)
        final_score = normalized_score * (0.7 + 0.3 * confidence)
    else:
        # No fields could be compared - return 0
        final_score = 0.0

    # Store metadata about comparison completeness
    # Total weight = 115 (100 original + 15 for model pattern matching)
    comparison['_metadata'] = {
        'total_weight_possible': 115,
        'total_weight_compared': total_weight,
        'completeness_pct': (total_weight / 115) * 100
    }

    return final_score, comparison, differences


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
            elif comp_type == 'filter_drier':
                score, comparison, differences = calculate_filter_drier_match(
                    dict(comp_product), dict(df_product), comp_refs, df_refs
                )
            else:
                continue

            # Collect all matches (we'll filter to top 10 later)
            match_type = determine_match_type(score)

            matches_for_product.append({
                'danfoss_id': df_id,
                'model_number': df_product['model_number'],
                'series': df_product['series'] if df_product['series'] else '',
                'score': score,
                'match_type': match_type,
                'comparison': comparison,
                'differences': differences
            })

        # Store top matches for this competitor product
        if matches_for_product:
            # Sort by score descending, then prioritize DCL series, then by model_number length
            matches_for_product.sort(key=lambda x: (
                -x['score'],  # Higher score first
                0 if x.get('series', '').startswith('DCL') else 1,  # DCL series first
                len(x.get('model_number', '')),  # Shorter model numbers first
                x.get('model_number', '')  # Alphabetical as final tiebreaker
            ))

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
            print(f"  [OK] [{comp_mfr:8s}] {comp_model:20s} - {len(top_matches)} matches stored (best: {top_score:.1f} {top_type})")
        else:
            print(f"  [WARN] [{comp_mfr:8s}] {comp_model:20s} - No Danfoss {comp_type}s to match")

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
    if processed > 0:
        print(f"  Average matches per product: {total_matches/processed:.1f}")
    else:
        print(f"  Average matches per product: N/A (no competitor products)")
    print(f"{'='*70}\n")

    return processed, total_matches


if __name__ == '__main__':
    db_path = sys.argv[1] if len(sys.argv) > 1 else 'database/products.db'
    min_score = int(sys.argv[2]) if len(sys.argv) > 2 else 10

    if not Path(db_path).exists():
        print(f"[ERROR] Database not found: {db_path}")
        sys.exit(1)

    compute_all_matches(db_path, min_score)
