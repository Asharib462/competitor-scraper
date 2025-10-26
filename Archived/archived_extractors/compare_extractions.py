"""
Compare Claude Vision vs Gemini Vision extraction results
Analyze differences in product count, columns, data completeness, and accuracy
"""

import pandas as pd
import json

def analyze_extraction(file_path, model_name):
    """Analyze a single extraction result."""
    print(f"\n{'='*70}")
    print(f"{model_name} EXTRACTION ANALYSIS")
    print(f"{'='*70}")

    df = pd.read_excel(file_path)

    print(f"\nFile: {file_path}")
    print(f"File size: {file_path}")
    print(f"\nBASIC STATS:")
    print(f"  Total rows: {len(df)}")
    print(f"  Total columns: {len(df.columns)}")
    print(f"  Total data points: {df.size}")
    print(f"  Non-null values: {df.notna().sum().sum()}")
    print(f"  Null values: {df.isna().sum().sum()}")
    print(f"  Data completeness: {(df.notna().sum().sum() / df.size * 100):.2f}%")

    # Column analysis
    print(f"\nCOLUMN BREAKDOWN:")
    print(f"  Columns with >80% data: {(df.notna().sum() / len(df) > 0.8).sum()}")
    print(f"  Columns with >50% data: {(df.notna().sum() / len(df) > 0.5).sum()}")
    print(f"  Columns with <10% data: {(df.notna().sum() / len(df) < 0.1).sum()}")

    # Top columns by data completeness
    completeness = df.notna().sum() / len(df) * 100
    top_cols = completeness.nlargest(10)
    print(f"\n  Top 10 columns by completeness:")
    for col, pct in top_cols.items():
        print(f"    - {col}: {pct:.1f}%")

    # Model number analysis
    if 'model_number' in df.columns:
        models = df['model_number'].dropna()
        print(f"\nMODEL ANALYSIS:")
        print(f"  Total model entries: {len(models)}")
        print(f"  Unique models: {models.nunique()}")
        print(f"  Sample models: {list(models.head(10))[:5]}")

    # Product type analysis
    if 'product_type' in df.columns:
        print(f"\nPRODUCT TYPE BREAKDOWN:")
        print(df['product_type'].value_counts().to_string())

    # Capacity column analysis
    capacity_cols = [col for col in df.columns if 'capacity' in col.lower()]
    print(f"\nCAPACITY DATA:")
    print(f"  Total capacity columns: {len(capacity_cols)}")
    print(f"  Sample capacity columns: {capacity_cols[:5]}")

    # Refrigerant analysis
    refrigerant_cols = [col for col in df.columns if any(r in col.upper() for r in ['R22', 'R134', 'R404', 'R407', 'R502', 'R507'])]
    print(f"  Refrigerant-specific columns: {len(refrigerant_cols)}")

    return df


def compare_extractions(claude_df, gemini_df):
    """Compare the two extraction results."""
    print(f"\n{'='*70}")
    print(f"COMPARATIVE ANALYSIS")
    print(f"{'='*70}")

    print(f"\nROW COUNT COMPARISON:")
    print(f"  Claude: {len(claude_df)} rows")
    print(f"  Gemini: {len(gemini_df)} rows")
    print(f"  Difference: {abs(len(claude_df) - len(gemini_df))} rows ({((len(gemini_df) - len(claude_df)) / len(claude_df) * 100):.1f}%)")

    print(f"\nCOLUMN COUNT COMPARISON:")
    print(f"  Claude: {len(claude_df.columns)} columns")
    print(f"  Gemini: {len(gemini_df.columns)} columns")
    print(f"  Difference: {abs(len(claude_df.columns) - len(gemini_df.columns))} columns")

    print(f"\nDATA COMPLETENESS:")
    claude_completeness = claude_df.notna().sum().sum() / claude_df.size * 100
    gemini_completeness = gemini_df.notna().sum().sum() / gemini_df.size * 100
    print(f"  Claude: {claude_completeness:.2f}%")
    print(f"  Gemini: {gemini_completeness:.2f}%")

    # Column overlap
    claude_cols = set(claude_df.columns)
    gemini_cols = set(gemini_df.columns)
    common_cols = claude_cols & gemini_cols
    claude_only = claude_cols - gemini_cols
    gemini_only = gemini_cols - claude_cols

    print(f"\nCOLUMN OVERLAP:")
    print(f"  Common columns: {len(common_cols)}")
    print(f"  Claude-only columns: {len(claude_only)}")
    print(f"  Gemini-only columns: {len(gemini_only)}")

    if claude_only:
        print(f"\n  Sample Claude-only columns: {list(claude_only)[:10]}")
    if gemini_only:
        print(f"\n  Sample Gemini-only columns: {list(gemini_only)[:10]}")

    # Model overlap if available
    if 'model_number' in claude_df.columns and 'model_number' in gemini_df.columns:
        claude_models = set(claude_df['model_number'].dropna())
        gemini_models = set(gemini_df['model_number'].dropna())
        common_models = claude_models & gemini_models

        print(f"\nMODEL OVERLAP:")
        print(f"  Common models: {len(common_models)}")
        print(f"  Claude-only models: {len(claude_models - gemini_models)}")
        print(f"  Gemini-only models: {len(gemini_models - claude_models)}")


def main():
    print(f"\n{'='*70}")
    print(f"CLAUDE VS GEMINI VISION EXTRACTION COMPARISON")
    print(f"{'='*70}")
    print(f"\nSource: catalogs/Sporlan/30-10-Solenoid-Valves.pdf (32 pages)")

    # Analyze Claude extraction
    claude_df = analyze_extraction("sporlan_extraction_claude_vision.xlsx", "CLAUDE SONNET 4")

    # Analyze Gemini extraction
    gemini_df = analyze_extraction("sporlan_extraction_gemini_vision.xlsx", "GEMINI 2.5 FLASH")

    # Compare both
    compare_extractions(claude_df, gemini_df)

    print(f"\n{'='*70}")
    print(f"RECOMMENDATION")
    print(f"{'='*70}")

    if len(gemini_df) > len(claude_df):
        print(f"\nGemini extracted {len(gemini_df) - len(claude_df)} MORE products than Claude.")
        print("This suggests Gemini is more granular in breaking down table data.")
    else:
        print(f"\nClaude extracted {len(claude_df) - len(gemini_df)} MORE products than Gemini.")

    if len(claude_df.columns) > len(gemini_df.columns):
        print(f"\nClaude captured {len(claude_df.columns) - len(gemini_df.columns)} MORE specification columns.")
        print("This suggests Claude extracted more detailed specifications.")
    else:
        print(f"\nGemini captured {len(gemini_df.columns) - len(claude_df.columns)} MORE specification columns.")

    print(f"\nTo validate accuracy, you should:")
    print(f"1. Manually inspect a sample page from the PDF")
    print(f"2. Compare the extracted data from both models against the source")
    print(f"3. Check if capacity values, refrigerant types, and model numbers are correct")
    print(f"4. Verify table structure preservation")
    print()


if __name__ == "__main__":
    main()
