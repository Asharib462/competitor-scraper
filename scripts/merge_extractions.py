"""
Merge Extractions - Combine Individual XLSX Files
Merges extracted data at company, component, and master levels.
Supports deduplication by model_number.
"""

import os
import sys
import argparse
from pathlib import Path
from datetime import datetime
from typing import List, Optional

import pandas as pd
from openpyxl.utils import get_column_letter


class ExtractionMerger:
    """Merge extracted XLSX files at various levels."""

    def __init__(self, data_dir: str = "data", deduplicate: bool = False):
        self.data_dir = Path(data_dir)
        self.deduplicate = deduplicate
        self.merge_stats = {
            "companies_merged": 0,
            "components_merged": 0,
            "total_files_processed": 0,
            "total_rows": 0,
            "duplicates_removed": 0,
            "rows_after_dedup": 0
        }

    def _read_xlsx_files(self, xlsx_files: List[Path]) -> pd.DataFrame:
        """Read and concatenate multiple XLSX files."""
        dfs = []

        for xlsx_path in xlsx_files:
            try:
                df = pd.read_excel(xlsx_path)
                if not df.empty:
                    # Add source file if not present
                    if 'source_xlsx' not in df.columns:
                        df['source_xlsx'] = xlsx_path.name
                    dfs.append(df)
                    print(f"      + {xlsx_path.name}: {len(df)} rows")
            except Exception as e:
                print(f"      ! Error reading {xlsx_path.name}: {e}")

        if not dfs:
            return pd.DataFrame()

        # Concatenate all dataframes
        merged = pd.concat(dfs, ignore_index=True, sort=False)
        return merged

    def _deduplicate(self, df: pd.DataFrame, context: str = "") -> pd.DataFrame:
        """
        Remove duplicate records based on ALL columns.
        A record is only considered a duplicate if ALL columns are identical.
        Keeps the first occurrence (from earlier source file).

        Args:
            df: DataFrame to deduplicate
            context: Context string for logging (e.g., company name)

        Returns:
            Deduplicated DataFrame
        """
        if not self.deduplicate or df.empty:
            return df

        original_count = len(df)

        # Get all columns except metadata columns (source_xlsx, source_file, source_page)
        # These should not affect uniqueness determination
        metadata_cols = ['source_xlsx', 'source_file', 'source_page', '_merge_date']
        dedup_cols = [col for col in df.columns if col not in metadata_cols]

        if not dedup_cols:
            print(f"      ! No columns available for deduplication in {context}")
            return df

        # Deduplicate by ALL non-metadata columns, keeping first occurrence
        df_deduped = df.drop_duplicates(subset=dedup_cols, keep='first')

        duplicates_removed = original_count - len(df_deduped)
        if duplicates_removed > 0:
            print(f"      - Deduplication (all columns): {original_count} → {len(df_deduped)} ({duplicates_removed} exact duplicates removed)")
            self.merge_stats["duplicates_removed"] += duplicates_removed

        return df_deduped

    def _export_to_excel(self, df: pd.DataFrame, output_path: str, sheet_name: str = "Data"):
        """Export DataFrame to Excel with formatting."""
        if df.empty:
            print(f"      No data to export")
            return

        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name=sheet_name, index=False)

            # Auto-adjust column widths
            worksheet = writer.sheets[sheet_name]
            for idx, col in enumerate(df.columns):
                try:
                    max_len = df[col].astype(str).apply(len).max()
                    if pd.isna(max_len):
                        max_len = len(str(col))
                    max_len = min(max(max_len, len(str(col))) + 2, 50)
                    col_letter = get_column_letter(idx + 1)
                    worksheet.column_dimensions[col_letter].width = max_len
                except:
                    pass

        print(f"      Saved: {output_path} ({len(df)} rows, {len(df.columns)} cols)")

    def merge_company(self, company_dir: Path, component: str = None) -> Optional[pd.DataFrame]:
        """
        Merge all extracted files for a single company.

        Args:
            company_dir: Path to company directory
            component: Component name (optional, for metadata)

        Returns:
            Merged DataFrame or None
        """
        scrapped_dir = company_dir / "Scrapped"
        if not scrapped_dir.exists():
            return None

        # Find all extracted XLSX files (exclude merged files)
        xlsx_files = [f for f in scrapped_dir.glob("*_extracted.xlsx")
                      if not f.name.startswith("_")]

        if not xlsx_files:
            return None

        company = company_dir.name
        print(f"\n    {company}: {len(xlsx_files)} files")

        # Read and merge
        merged = self._read_xlsx_files(xlsx_files)

        if merged.empty:
            return None

        # Add company metadata as first column
        if 'company' not in merged.columns:
            merged.insert(0, 'company', company)
        else:
            merged['company'] = company

        # Add component metadata if provided
        if component and 'component' not in merged.columns:
            merged.insert(1, 'component', component)

        # Apply deduplication if enabled
        merged = self._deduplicate(merged, context=company)

        # Save merged file
        output_suffix = "_merged_dedup.xlsx" if self.deduplicate else "_merged_raw.xlsx"
        output_path = scrapped_dir / output_suffix
        self._export_to_excel(merged, str(output_path), sheet_name=f"{company}_Data")

        self.merge_stats["companies_merged"] += 1
        self.merge_stats["total_files_processed"] += len(xlsx_files)
        self.merge_stats["total_rows"] += len(merged)
        self.merge_stats["rows_after_dedup"] += len(merged)

        return merged

    def merge_component(self, component: str) -> Optional[pd.DataFrame]:
        """
        Merge all company data for a component.

        Args:
            component: Component name

        Returns:
            Merged DataFrame or None
        """
        component_dir = self.data_dir / component
        if not component_dir.exists():
            print(f"Component not found: {component}")
            return None

        print(f"\n{'='*70}")
        print(f"MERGING COMPONENT: {component}")
        if self.deduplicate:
            print(f"(Deduplication enabled)")
        print(f"{'='*70}")

        company_dfs = []

        # Process each company
        for company_dir in sorted(component_dir.iterdir()):
            if not company_dir.is_dir():
                continue

            df = self.merge_company(company_dir, component=component)
            if df is not None and not df.empty:
                company_dfs.append(df)

        if not company_dfs:
            print(f"  No data found for component: {component}")
            return None

        # Merge all companies
        component_merged = pd.concat(company_dfs, ignore_index=True, sort=False)

        # Ensure component column is present
        if 'component' not in component_merged.columns:
            component_merged.insert(1, 'component', component)

        # Save component-level merged file
        output_suffix = "_component_merged_dedup.xlsx" if self.deduplicate else "_component_merged.xlsx"
        output_path = component_dir / output_suffix
        self._export_to_excel(component_merged, str(output_path), sheet_name=f"{component}_All")

        self.merge_stats["components_merged"] += 1

        print(f"\n  Component total: {len(component_merged)} rows from {len(company_dfs)} companies")

        return component_merged

    def merge_all(self, output_master: str = "_master_catalog.xlsx") -> pd.DataFrame:
        """
        Merge all components into a master catalog.

        Args:
            output_master: Output filename for master catalog

        Returns:
            Master DataFrame
        """
        print(f"\n{'='*70}")
        print("MERGING ALL COMPONENTS")
        print(f"{'='*70}")

        # Find all components
        components = [d.name for d in sorted(self.data_dir.iterdir())
                      if d.is_dir() and not d.name.startswith("_")]

        print(f"Components found: {components}")

        component_dfs = []

        for component in components:
            df = self.merge_component(component)
            if df is not None and not df.empty:
                component_dfs.append(df)

        if not component_dfs:
            print("No data found in any component")
            return pd.DataFrame()

        # Merge all components
        master = pd.concat(component_dfs, ignore_index=True, sort=False)

        # Add merge metadata
        master['_merge_date'] = datetime.now().isoformat()

        # Save master catalog
        output_path = self.data_dir / output_master
        self._export_to_excel(master, str(output_path), sheet_name="Master_Catalog")

        return master

    def print_summary(self):
        """Print merge summary."""
        print(f"\n{'='*70}")
        print("MERGE SUMMARY")
        print(f"{'='*70}")
        print(f"Companies merged: {self.merge_stats['companies_merged']}")
        print(f"Components merged: {self.merge_stats['components_merged']}")
        print(f"Files processed: {self.merge_stats['total_files_processed']}")
        print(f"Total rows (after dedup): {self.merge_stats['rows_after_dedup']}")
        if self.deduplicate:
            print(f"Duplicates removed: {self.merge_stats['duplicates_removed']}")


def main():
    parser = argparse.ArgumentParser(
        description='Merge extracted XLSX files'
    )
    parser.add_argument(
        '--data-dir',
        default='data',
        help='Base data directory (default: data)'
    )
    parser.add_argument(
        '--component',
        help='Merge specific component only'
    )
    parser.add_argument(
        '--company',
        help='Merge specific company only (requires --component)'
    )
    parser.add_argument(
        '--master',
        action='store_true',
        help='Create master catalog from all components'
    )
    parser.add_argument(
        '--output',
        default='_master_catalog.xlsx',
        help='Output filename for master catalog'
    )
    parser.add_argument(
        '--deduplicate',
        action='store_true',
        help='Remove duplicate products by model_number'
    )

    args = parser.parse_args()

    merger = ExtractionMerger(args.data_dir, deduplicate=args.deduplicate)

    if args.company and args.component:
        # Single company merge
        company_dir = Path(args.data_dir) / args.component / args.company
        if company_dir.exists():
            merger.merge_company(company_dir)
        else:
            print(f"Company directory not found: {company_dir}")
    elif args.component:
        # Component merge
        merger.merge_component(args.component)
    elif args.master:
        # Master merge
        merger.merge_all(args.output)
    else:
        # Default: merge all components (no master)
        components = [d.name for d in sorted(Path(args.data_dir).iterdir())
                      if d.is_dir() and not d.name.startswith("_")]
        for component in components:
            merger.merge_component(component)

    merger.print_summary()


if __name__ == "__main__":
    main()
