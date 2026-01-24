#!/usr/bin/env python3
"""
Database Status Tool

Shows current status of the product matching database.
"""

import sqlite3
import sys

def show_database_status(db_path='database/products.db'):
    """Show database statistics"""

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    print(f"\n{'='*70}")
    print(f"DATABASE STATUS")
    print(f"{'='*70}")
    print(f"Database: {db_path}\n")

    # Total products by manufacturer
    cursor.execute("""
        SELECT m.display_name, m.is_primary, COUNT(p.id) as count
        FROM manufacturers m
        LEFT JOIN products p ON m.id = p.manufacturer_id
        GROUP BY m.id
        ORDER BY m.is_primary DESC, count DESC
    """)

    print("Products by Manufacturer:")
    total_products = 0
    for display_name, is_primary, count in cursor.fetchall():
        marker = " *" if is_primary else ""
        print(f"  - {display_name:30s}: {count:5d} products{marker}")
        total_products += count

    print(f"\n  TOTAL: {total_products} products")

    # Products by type
    print(f"\nProducts by Type:")
    cursor.execute("""
        SELECT product_type, COUNT(*) as count
        FROM products
        GROUP BY product_type
        ORDER BY count DESC
    """)
    for product_type, count in cursor.fetchall():
        print(f"  - {(product_type or 'unknown'):15s}: {count:5d} products")

    # Danfoss details
    print(f"\n{'='*70}")
    print(f"DANFOSS PRODUCTS (Primary)")
    print(f"{'='*70}")

    cursor.execute("""
        SELECT product_type, COUNT(*) as count
        FROM products
        WHERE manufacturer_id = (SELECT id FROM manufacturers WHERE name = 'danfoss')
        GROUP BY product_type
    """)
    for product_type, count in cursor.fetchall():
        print(f"  - {(product_type or 'unknown'):15s}: {count:5d}")

    # Sample Danfoss valves
    print(f"\nSample Danfoss Valves:")
    cursor.execute("""
        SELECT model_number, inlet_connection_type, inlet_size_in, max_working_pressure_psi, orifice_size_mm
        FROM products
        WHERE manufacturer_id = (SELECT id FROM manufacturers WHERE name = 'danfoss')
          AND product_type = 'valve'
        LIMIT 3
    """)
    for model, conn_type, size, pressure, orifice in cursor.fetchall():
        print(f"  {model:15s} | Conn: {conn_type or 'N/A':6s} {size or 0:.3f}\" | Pressure: {pressure or 0:.0f} PSI | Orifice: {orifice or 0:.1f}mm")

    # Competitor details
    print(f"\n{'='*70}")
    print(f"COMPETITOR PRODUCTS")
    print(f"{'='*70}")

    cursor.execute("""
        SELECT m.display_name, p.product_type, COUNT(*) as count
        FROM products p
        JOIN manufacturers m ON p.manufacturer_id = m.id
        WHERE m.is_primary = 0
        GROUP BY m.display_name, p.product_type
        ORDER BY m.display_name, count DESC
    """)

    current_mfr = None
    for mfr, ptype, count in cursor.fetchall():
        if mfr != current_mfr:
            print(f"\n{mfr}:")
            current_mfr = mfr
        print(f"  - {(ptype or 'unknown'):15s}: {count:5d}")

    # Sample competitor products
    print(f"\nSample Competitor Products:")
    cursor.execute("""
        SELECT m.name, p.model_number, p.inlet_connection_type, p.port_size_in
        FROM products p
        JOIN manufacturers m ON p.manufacturer_id = m.id
        WHERE m.is_primary = 0
        LIMIT 5
    """)
    for mfr, model, conn_type, port in cursor.fetchall():
        print(f"  [{mfr:8s}] {model:20s} | Conn: {conn_type or 'N/A':6s} | Port: {port or 0:.3f}\"")

    # Refrigerants
    print(f"\n{'='*70}")
    print(f"REFRIGERANTS")
    print(f"{'='*70}")

    cursor.execute("SELECT COUNT(*) FROM refrigerants")
    total_refs = cursor.fetchone()[0]
    print(f"Total refrigerant types: {total_refs}")

    cursor.execute("""
        SELECT r.code, COUNT(DISTINCT pr.product_id) as product_count
        FROM refrigerants r
        LEFT JOIN product_refrigerants pr ON r.id = pr.refrigerant_id
        GROUP BY r.code
        ORDER BY product_count DESC
        LIMIT 10
    """)
    print(f"\nTop refrigerants by product count:")
    for code, count in cursor.fetchall():
        print(f"  - {code:10s}: {count:5d} products")

    # Data quality
    print(f"\n{'='*70}")
    print(f"DATA QUALITY")
    print(f"{'='*70}")

    cursor.execute("""
        SELECT
            CASE
                WHEN data_completeness >= 80 THEN 'High (80-100%)'
                WHEN data_completeness >= 50 THEN 'Medium (50-79%)'
                ELSE 'Low (<50%)'
            END as quality,
            COUNT(*) as count
        FROM products
        GROUP BY quality
    """)
    print(f"Data completeness:")
    for quality, count in cursor.fetchall():
        print(f"  - {quality:20s}: {count:5d} products")

    # Pre-computed matches
    print(f"\n{'='*70}")
    print(f"MATCHING STATUS")
    print(f"{'='*70}")

    cursor.execute("SELECT COUNT(*) FROM product_matches")
    match_count = cursor.fetchone()[0]
    print(f"Pre-computed matches: {match_count}")

    if match_count > 0:
        cursor.execute("""
            SELECT match_type, COUNT(*) as count
            FROM product_matches
            GROUP BY match_type
            ORDER BY count DESC
        """)
        print(f"\nMatches by type:")
        for match_type, count in cursor.fetchall():
            print(f"  - {match_type:15s}: {count:5d}")
    else:
        print(f"\n[WARN] No matches computed yet. Run: python database/compute_matches.py")

    print(f"\n{'='*70}\n")

    conn.close()


if __name__ == '__main__':
    db_path = sys.argv[1] if len(sys.argv) > 1 else 'database/products.db'
    show_database_status(db_path)
