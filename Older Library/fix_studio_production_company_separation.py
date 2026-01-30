#!/usr/bin/env python3
"""
BFD Studio vs Production Company Separation Fix
================================================
CRITICAL: Studios and Production Companies are DISTINCT entities.

STUDIO = Large distributor/financier (Disney, Warner Bros., Netflix)
PRODUCTION COMPANY = Creative entity that makes content (21 Laps, Bad Robot)

This script:
1. Loads all studio classification reference data
2. Properly classifies studio vs production company
3. Populates production_companies from TMDB source
4. Cleans studio column to only contain parent studios
5. Saves corrected BFD

Author: FrameCore BFD Team
Version: 1.0.0
"""

import pandas as pd
import numpy as np
import json
import re
import sys
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# =============================================================================
# CONFIGURATION
# =============================================================================

BFD_INPUT = Path(r"C:\Users\RoyT6\Downloads\BFD_V26.01.parquet")
BFD_OUTPUT = Path(r"C:\Users\RoyT6\Downloads\BFD_V26.02.parquet")
TMDB_SOURCE = Path(r"C:\Users\RoyT6\Downloads\Ryff Email\Freckles\00_ACTIVE_SOURCES\TMDB\TMDB_TV_STUDIOS_GDHD.csv")

# Reference files
STUDIO_RULES = Path(r"C:\Users\RoyT6\Downloads\Components\Studios\studio_classification_rules.json")
PARENT_SUBS = Path(r"C:\Users\RoyT6\Downloads\Components\Studios\studio_parent_subsidiaries.json")
PROD_COMPANIES = Path(r"C:\Users\RoyT6\Downloads\Components\Studios\tv_film_production_companies.json")

# =============================================================================
# STUDIO CLASSIFICATION ENGINE
# =============================================================================

class StudioClassifier:
    """Classifies entities as STUDIO or PRODUCTION_COMPANY"""

    def __init__(self):
        self.major_studios = set()
        self.tv_studios = set()
        self.streamer_studios = set()
        self.production_companies = set()
        self.parent_lookup = {}  # subsidiary -> parent
        self.all_studios = set()

        self._load_rules()
        self._load_parent_subsidiaries()
        self._load_production_companies()

    def _load_rules(self):
        """Load studio classification rules"""
        print("[1/4] Loading studio classification rules...")
        with open(STUDIO_RULES, 'r', encoding='utf-8') as f:
            rules = json.load(f)

        self.major_studios = set(rules['classification_rules']['major_studio_exact_matches'])
        self.tv_studios = set(rules['classification_rules']['tv_studio_exact_matches'])
        self.streamer_studios = set(rules['classification_rules']['streamer_studio_exact_matches'])

        # Add ownership chain parents
        for key, chain in rules['ownership_chains'].items():
            self.all_studios.add(chain['parent'])
            for owned in chain.get('owns', []):
                self.all_studios.add(owned)

        self.all_studios.update(self.major_studios)
        self.all_studios.update(self.tv_studios)
        self.all_studios.update(self.streamer_studios)

        print(f"     Loaded {len(self.all_studios)} recognized studios")

    def _load_parent_subsidiaries(self):
        """Load parent-subsidiary relationships"""
        print("[2/4] Loading parent-subsidiary relationships...")
        with open(PARENT_SUBS, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Build subsidiary -> parent lookup
        for key, group in data['parent_subsidiary_map'].items():
            parent = group['parent_canonical']
            self.all_studios.add(parent)
            for sub in group.get('subsidiaries', []):
                self.parent_lookup[sub['name'].lower()] = parent
                self.all_studios.add(sub['name'])

        # Add direct alias lookup
        for alias, parent in data.get('alias_to_parent_lookup', {}).items():
            self.parent_lookup[alias.lower()] = parent
            self.all_studios.add(parent)

        print(f"     Loaded {len(self.parent_lookup)} subsidiary->parent mappings")

    def _load_production_companies(self):
        """Load known production companies"""
        print("[3/4] Loading production companies list...")
        with open(PROD_COMPANIES, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for company in data.get('production_companies', []):
            name = company.get('name', '')
            # Only add if NOT already a recognized studio
            if not self._is_studio(name):
                self.production_companies.add(name)

        print(f"     Loaded {len(self.production_companies)} production companies")

    def _is_studio(self, name):
        """Check if name matches a known studio"""
        if not name or pd.isna(name):
            return False

        name_lower = str(name).lower().strip()

        # Exact match
        for studio in self.all_studios:
            if studio.lower() == name_lower:
                return True
            if studio.lower() in name_lower or name_lower in studio.lower():
                return True

        return False

    def _is_production_company_pattern(self, name):
        """Check if name matches production company patterns"""
        if not name or pd.isna(name):
            return False

        name_str = str(name)

        # Patterns that indicate production company
        prod_patterns = [
            r'.*Productions?$',
            r'.*Entertainment$',
            r'.*Films?$',
            r'.*Media$',
            r'.*Pictures$',
            r".*'s Company$",
            r'.*Studio$',
            r'.*Television$',
        ]

        for pattern in prod_patterns:
            if re.match(pattern, name_str, re.IGNORECASE):
                return True

        return False

    def get_parent_studio(self, name):
        """Get parent studio for a subsidiary, or None"""
        if not name or pd.isna(name):
            return None

        name_lower = str(name).lower().strip()
        return self.parent_lookup.get(name_lower)

    def classify(self, name):
        """
        Classify an entity as STUDIO or PRODUCTION_COMPANY

        Returns: ('studio', parent_name) or ('production_company', name)
        """
        if not name or pd.isna(name):
            return (None, None)

        name_str = str(name).strip()

        # Check if it's a known studio
        if self._is_studio(name_str):
            # Check if subsidiary -> return parent
            parent = self.get_parent_studio(name_str)
            if parent:
                return ('studio', parent)
            return ('studio', name_str)

        # Check if it's a known production company
        if name_str in self.production_companies:
            return ('production_company', name_str)

        # Use pattern matching for production companies
        if self._is_production_company_pattern(name_str):
            return ('production_company', name_str)

        # Default: if it doesn't match studio patterns, assume production company
        return ('production_company', name_str)


# =============================================================================
# MAIN FIX PROCESS
# =============================================================================

def normalize_title(title):
    """Normalize title for matching"""
    if pd.isna(title):
        return ''
    title = str(title).lower().strip()
    title = re.sub(r'\s*[\(\[]?\s*s(eason)?\s*\d+\s*[\)\]]?\s*$', '', title, flags=re.IGNORECASE)
    title = re.sub(r'\s*\(\d{4}\)\s*$', '', title)
    title = re.sub(r'[^\w\s]', '', title)
    title = re.sub(r'\s+', ' ', title).strip()
    return title


def main():
    print("=" * 70)
    print("  BFD STUDIO vs PRODUCTION COMPANY SEPARATION FIX")
    print("  Version 1.0.0 | " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 70)

    # Initialize classifier
    classifier = StudioClassifier()

    # =========================================================================
    # STEP 1: Load BFD
    # =========================================================================
    print("\n" + "-" * 70)
    print("[4/4] Loading BFD database...")
    print("-" * 70)

    df = pd.read_parquet(BFD_INPUT)
    print(f"     Loaded: {len(df):,} rows, {len(df.columns)} columns")
    print(f"     studio non-null: {df['studio'].notna().sum():,}")
    print(f"     production_companies non-null: {df['production_companies'].notna().sum():,}")
    print(f"     producers non-null: {df['producers'].notna().sum():,}")

    # =========================================================================
    # STEP 2: Load TMDB Source (has production companies in "studio" column)
    # =========================================================================
    print("\n" + "-" * 70)
    print("Loading TMDB source data...")
    print("-" * 70)

    tmdb = pd.read_csv(TMDB_SOURCE, encoding='latin-1', low_memory=False)
    print(f"     TMDB rows: {len(tmdb):,}")
    print(f"     TMDB studio non-null: {tmdb['studio'].notna().sum():,}")
    print(f"     TMDB producers non-null: {tmdb['producers'].notna().sum():,}")

    # Create title lookup
    tmdb['title_norm'] = tmdb['title'].apply(normalize_title)
    tmdb_lookup = {}
    for idx, row in tmdb.iterrows():
        if pd.notna(row['title_norm']) and row['title_norm']:
            tmdb_lookup[row['title_norm']] = {
                'tmdb_id': row.get('tmdb_id'),
                'studio': row.get('studio'),  # This is actually production companies!
                'producers': row.get('producers'),
                'platform': row.get('platform'),
            }
    print(f"     TMDB lookup entries: {len(tmdb_lookup):,}")

    # =========================================================================
    # STEP 3: Process Each Row - Separate Studios from Production Companies
    # =========================================================================
    print("\n" + "-" * 70)
    print("Processing rows - separating studios from production companies...")
    print("-" * 70)

    # Normalize BFD titles for matching
    df['title_norm'] = df['title'].apply(normalize_title)

    # Track statistics
    stats = {
        'studio_kept': 0,
        'studio_corrected_to_parent': 0,
        'studio_moved_to_prod_co': 0,
        'prod_co_from_tmdb': 0,
        'prod_co_from_studio_col': 0,
        'producers_enriched': 0,
    }

    # Process in batches for performance
    batch_size = 10000
    total = len(df)

    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)

        for idx in range(start, end):
            row = df.iloc[idx]
            current_studio = row['studio']
            current_prod_co = row['production_companies']
            title_norm = row['title_norm']

            # Get TMDB data if available
            tmdb_data = tmdb_lookup.get(title_norm, {})
            tmdb_studio = tmdb_data.get('studio')  # Actually production companies!
            tmdb_producers = tmdb_data.get('producers')

            # -----------------------------------------------------------------
            # CLASSIFY CURRENT STUDIO VALUE
            # -----------------------------------------------------------------
            if pd.notna(current_studio) and current_studio:
                entity_type, classified_name = classifier.classify(current_studio)

                if entity_type == 'studio':
                    # It's a valid studio - keep it (possibly corrected to parent)
                    if classified_name != current_studio:
                        df.at[df.index[idx], 'studio'] = classified_name
                        stats['studio_corrected_to_parent'] += 1
                    else:
                        stats['studio_kept'] += 1

                elif entity_type == 'production_company':
                    # It's a production company - move it!
                    if pd.isna(current_prod_co) or not current_prod_co:
                        df.at[df.index[idx], 'production_companies'] = current_studio
                        stats['prod_co_from_studio_col'] += 1
                    # Clear from studio column
                    df.at[df.index[idx], 'studio'] = None
                    stats['studio_moved_to_prod_co'] += 1

            # -----------------------------------------------------------------
            # ENRICH PRODUCTION COMPANIES FROM TMDB
            # -----------------------------------------------------------------
            if pd.isna(df.at[df.index[idx], 'production_companies']) or not df.at[df.index[idx], 'production_companies']:
                if pd.notna(tmdb_studio) and tmdb_studio:
                    # TMDB "studio" column contains production companies
                    df.at[df.index[idx], 'production_companies'] = tmdb_studio
                    stats['prod_co_from_tmdb'] += 1

            # -----------------------------------------------------------------
            # ENRICH PRODUCERS FROM TMDB
            # -----------------------------------------------------------------
            if pd.isna(row['producers']) or not row['producers']:
                if pd.notna(tmdb_producers) and tmdb_producers:
                    df.at[df.index[idx], 'producers'] = tmdb_producers
                    stats['producers_enriched'] += 1

        # Progress
        pct = 100 * end / total
        print(f"     Processed {end:,} / {total:,} ({pct:.1f}%)", end='\r')

    print(f"\n     Processing complete!")

    # =========================================================================
    # STEP 4: Summary Statistics
    # =========================================================================
    print("\n" + "-" * 70)
    print("PROCESSING STATISTICS")
    print("-" * 70)
    print(f"  Studios kept (valid):              {stats['studio_kept']:>10,}")
    print(f"  Studios corrected to parent:       {stats['studio_corrected_to_parent']:>10,}")
    print(f"  Studios moved to prod_companies:   {stats['studio_moved_to_prod_co']:>10,}")
    print(f"  Prod companies from TMDB:          {stats['prod_co_from_tmdb']:>10,}")
    print(f"  Prod companies from studio col:    {stats['prod_co_from_studio_col']:>10,}")
    print(f"  Producers enriched from TMDB:      {stats['producers_enriched']:>10,}")

    # =========================================================================
    # STEP 5: Validate Results
    # =========================================================================
    print("\n" + "-" * 70)
    print("VALIDATION")
    print("-" * 70)

    # Drop temp column
    df = df.drop(columns=['title_norm'], errors='ignore')

    print(f"  BEFORE:")
    print(f"    studio non-null:              {pd.read_parquet(BFD_INPUT)['studio'].notna().sum():>10,}")
    print(f"    production_companies non-null: {pd.read_parquet(BFD_INPUT)['production_companies'].notna().sum():>10,}")
    print(f"    producers non-null:           {pd.read_parquet(BFD_INPUT)['producers'].notna().sum():>10,}")

    print(f"\n  AFTER:")
    print(f"    studio non-null:              {df['studio'].notna().sum():>10,}")
    print(f"    production_companies non-null: {df['production_companies'].notna().sum():>10,}")
    print(f"    producers non-null:           {df['producers'].notna().sum():>10,}")

    # Sample validation
    print("\n  SAMPLE STUDIO VALUES (should be parent companies):")
    sample_studios = df['studio'].dropna().value_counts().head(10)
    for studio, count in sample_studios.items():
        print(f"    {str(studio)[:45]:45} {count:>6,}")

    print("\n  SAMPLE PRODUCTION COMPANIES:")
    sample_prod = df['production_companies'].dropna().value_counts().head(10)
    for prod, count in sample_prod.items():
        print(f"    {str(prod)[:45]:45} {count:>6,}")

    # =========================================================================
    # STEP 6: Save
    # =========================================================================
    print("\n" + "-" * 70)
    print("SAVING OUTPUT")
    print("-" * 70)

    df.to_parquet(BFD_OUTPUT, index=False)
    size_gb = BFD_OUTPUT.stat().st_size / (1024**3)

    print(f"  Saved: {BFD_OUTPUT}")
    print(f"  Rows: {len(df):,}")
    print(f"  Columns: {len(df.columns)}")
    print(f"  Size: {size_gb:.2f} GB")

    # =========================================================================
    # AUDIT LOG
    # =========================================================================
    audit = {
        'timestamp': datetime.now().isoformat(),
        'input_file': str(BFD_INPUT),
        'output_file': str(BFD_OUTPUT),
        'rows_processed': len(df),
        'statistics': stats,
        'before': {
            'studio_non_null': int(pd.read_parquet(BFD_INPUT)['studio'].notna().sum()),
            'production_companies_non_null': 0,
            'producers_non_null': int(pd.read_parquet(BFD_INPUT)['producers'].notna().sum()),
        },
        'after': {
            'studio_non_null': int(df['studio'].notna().sum()),
            'production_companies_non_null': int(df['production_companies'].notna().sum()),
            'producers_non_null': int(df['producers'].notna().sum()),
        }
    }

    audit_path = Path(r"C:\Users\RoyT6\Downloads\STUDIO_SEPARATION_AUDIT.json")
    with open(audit_path, 'w', encoding='utf-8') as f:
        json.dump(audit, f, indent=2)
    print(f"\n  Audit log: {audit_path}")

    print("\n" + "=" * 70)
    print("  COMPLETE - BFD_V26.02.parquet created")
    print("=" * 70)


if __name__ == "__main__":
    main()
