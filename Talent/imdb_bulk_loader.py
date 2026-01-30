#!/usr/bin/env python3
"""
IMDB Datasets Bulk Loader for Cranberry Talent System
======================================================
Downloads and processes IMDB datasets to populate:
- Cranberry_Persons (from name.basics.tsv)
- Cranberry_Title_Credits (from title.principals.tsv + title.crew.tsv)

Data source: https://datasets.imdbws.com/

Version: 1.00
Created: 2026-01-15
Author: Framecore Inc
"""

import os
import sys
import gzip
import json
import logging
import requests
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, Iterator
from dataclasses import dataclass, field, asdict
from collections import defaultdict
import time
import csv

# Try to import optional dependencies
try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    print("WARNING: pandas not available. Install with: pip install pandas")

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    PARQUET_AVAILABLE = True
except ImportError:
    PARQUET_AVAILABLE = False
    print("WARNING: pyarrow not available. Install with: pip install pyarrow")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('imdb_bulk_loader.log')
    ]
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

@dataclass
class IMDBConfig:
    """IMDB loader configuration"""
    # Dataset URLs
    base_url: str = "https://datasets.imdbws.com"
    datasets: Dict[str, str] = field(default_factory=lambda: {
        "name.basics": "name.basics.tsv.gz",
        "title.principals": "title.principals.tsv.gz",
        "title.crew": "title.crew.tsv.gz",
        "title.basics": "title.basics.tsv.gz"  # For title metadata
    })

    # Paths
    download_dir: str = r"C:\Users\RoyT6\Downloads\Talent\imdb_downloads"
    output_dir: str = r"C:\Users\RoyT6\Downloads\Talent"
    bfd_path: str = r"C:\Users\RoyT6\Downloads\Cranberry_BFD_V18.02.parquet"

    # Processing options
    chunk_size: int = 100000  # Rows per chunk
    filter_to_bfd: bool = True  # Only include titles in BFD
    download_fresh: bool = False  # Re-download even if exists


# =============================================================================
# IMDB CATEGORY MAPPING
# =============================================================================

IMDB_CATEGORY_TO_ROLE = {
    "actor": "cast",
    "actress": "cast",
    "self": "cast",
    "archive_footage": "cast",
    "archive_sound": "cast",
    "director": "director",
    "writer": "writer",
    "producer": "producer",
    "composer": "composer",
    "cinematographer": "cinematographer",
    "editor": "editor",
    "production_designer": "production_designer",
    "casting_director": "casting_director",
    "costume_designer": "costume_designer"
}


def map_imdb_category(category: str) -> str:
    """Map IMDB category to our role_type"""
    return IMDB_CATEGORY_TO_ROLE.get(category, "other_crew")


# =============================================================================
# DOWNLOADER
# =============================================================================

def download_dataset(config: IMDBConfig, dataset_name: str) -> Optional[str]:
    """Download IMDB dataset if not exists"""
    filename = config.datasets.get(dataset_name)
    if not filename:
        logger.error(f"Unknown dataset: {dataset_name}")
        return None

    url = f"{config.base_url}/{filename}"
    local_path = os.path.join(config.download_dir, filename)

    # Create download directory
    Path(config.download_dir).mkdir(parents=True, exist_ok=True)

    # Check if already exists
    if os.path.exists(local_path) and not config.download_fresh:
        logger.info(f"Dataset already exists: {local_path}")
        return local_path

    logger.info(f"Downloading {url}...")
    start_time = time.time()

    try:
        response = requests.get(url, stream=True)
        response.raise_for_status()

        total_size = int(response.headers.get("content-length", 0))
        downloaded = 0

        with open(local_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
                downloaded += len(chunk)

                # Progress
                if total_size > 0 and downloaded % (10 * 1024 * 1024) == 0:
                    pct = (downloaded / total_size) * 100
                    logger.info(f"  {downloaded / (1024*1024):.1f} MB / {total_size / (1024*1024):.1f} MB ({pct:.1f}%)")

        elapsed = time.time() - start_time
        logger.info(f"Downloaded {filename} in {elapsed:.1f}s")
        return local_path

    except Exception as e:
        logger.error(f"Download failed: {e}")
        return None


def download_all_datasets(config: IMDBConfig) -> Dict[str, str]:
    """Download all required datasets"""
    paths = {}
    for name in config.datasets.keys():
        path = download_dataset(config, name)
        if path:
            paths[name] = path
    return paths


# =============================================================================
# TSV READER (Streaming)
# =============================================================================

def read_tsv_gz(filepath: str, chunk_size: int = 100000) -> Iterator[List[Dict]]:
    """Stream read gzipped TSV file in chunks"""
    logger.info(f"Reading {filepath}...")

    with gzip.open(filepath, "rt", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)

        chunk = []
        for row in reader:
            # Convert \\N to None
            row = {k: (None if v == "\\N" else v) for k, v in row.items()}
            chunk.append(row)

            if len(chunk) >= chunk_size:
                yield chunk
                chunk = []

        if chunk:
            yield chunk


# =============================================================================
# BFD TITLE INDEX
# =============================================================================

def load_bfd_title_index(bfd_path: str) -> Tuple[Set[str], Dict[str, str]]:
    """Load IMDB IDs and fc_uid mapping from BFD"""
    if not PANDAS_AVAILABLE:
        logger.error("pandas required to read BFD")
        return set(), {}

    logger.info(f"Loading BFD title index from {bfd_path}")

    try:
        df = pd.read_parquet(bfd_path, columns=["fc_uid", "imdb_id"])
        df = df[df["imdb_id"].notna()]

        # Clean imdb_ids (ensure tt prefix)
        def clean_imdb_id(x):
            if pd.isna(x):
                return None
            x = str(x).strip()
            if x.isdigit():
                return f"tt{x.zfill(7)}"
            if x.startswith("tt"):
                return x
            return None

        df["imdb_id"] = df["imdb_id"].apply(clean_imdb_id)
        df = df[df["imdb_id"].notna()]

        imdb_ids = set(df["imdb_id"].tolist())
        imdb_to_fc = dict(zip(df["imdb_id"], df["fc_uid"]))

        logger.info(f"Loaded {len(imdb_ids):,} title IMDB IDs from BFD")
        return imdb_ids, imdb_to_fc

    except Exception as e:
        logger.error(f"Error loading BFD: {e}")
        return set(), {}


# =============================================================================
# PERSONS LOADER
# =============================================================================

def load_persons(config: IMDBConfig, datasets: Dict[str, str], person_ids_filter: Optional[Set[str]] = None) -> List[Dict]:
    """Load persons from name.basics.tsv"""
    filepath = datasets.get("name.basics")
    if not filepath:
        logger.error("name.basics dataset not found")
        return []

    persons = []
    total_rows = 0
    filtered_rows = 0

    logger.info("Processing name.basics.tsv...")

    for chunk in read_tsv_gz(filepath, config.chunk_size):
        for row in chunk:
            total_rows += 1
            nconst = row.get("nconst", "")

            # Filter to requested persons if specified
            if person_ids_filter and nconst not in person_ids_filter:
                continue

            filtered_rows += 1

            # Parse fields
            birth_year = None
            if row.get("birthYear"):
                try:
                    birth_year = int(row["birthYear"])
                except ValueError:
                    pass

            death_year = None
            if row.get("deathYear"):
                try:
                    death_year = int(row["deathYear"])
                except ValueError:
                    pass

            professions = []
            if row.get("primaryProfession"):
                professions = row["primaryProfession"].split(",")

            known_for = []
            if row.get("knownForTitles"):
                known_for = row["knownForTitles"].split(",")

            person = {
                "person_id": nconst,
                "person_name": row.get("primaryName", ""),
                "birth_year": birth_year,
                "death_year": death_year,
                "primary_professions": professions,
                "known_for_department": professions[0] if professions else None,
                "known_for_titles": known_for,
                "source_priority": "imdb",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
            persons.append(person)

        # Progress
        if total_rows % 1000000 == 0:
            logger.info(f"  Processed {total_rows:,} rows, kept {filtered_rows:,}")

    logger.info(f"Loaded {len(persons):,} persons from {total_rows:,} total rows")
    return persons


# =============================================================================
# CREDITS LOADER (from title.principals)
# =============================================================================

def load_principals(
    config: IMDBConfig,
    datasets: Dict[str, str],
    title_ids_filter: Optional[Set[str]] = None,
    imdb_to_fc: Optional[Dict[str, str]] = None
) -> Tuple[List[Dict], Set[str]]:
    """Load credits from title.principals.tsv"""
    filepath = datasets.get("title.principals")
    if not filepath:
        logger.error("title.principals dataset not found")
        return [], set()

    credits = []
    person_ids = set()
    total_rows = 0
    filtered_rows = 0

    logger.info("Processing title.principals.tsv...")

    for chunk in read_tsv_gz(filepath, config.chunk_size):
        for row in chunk:
            total_rows += 1
            tconst = row.get("tconst", "")

            # Filter to BFD titles if specified
            if title_ids_filter and tconst not in title_ids_filter:
                continue

            filtered_rows += 1
            nconst = row.get("nconst", "")
            person_ids.add(nconst)

            # Parse ordering
            ordering = None
            if row.get("ordering"):
                try:
                    ordering = int(row["ordering"])
                except ValueError:
                    pass

            # Parse characters (JSON array string)
            character_name = None
            characters_list = []
            if row.get("characters"):
                try:
                    chars = row["characters"]
                    if chars.startswith("["):
                        characters_list = json.loads(chars)
                        character_name = characters_list[0] if characters_list else None
                    else:
                        character_name = chars
                except (json.JSONDecodeError, IndexError):
                    character_name = row.get("characters")

            category = row.get("category", "")
            job = row.get("job")

            # Determine credit type
            credit_type = category
            if category in ("actor", "actress"):
                credit_type = category

            # Map to fc_uid if available
            fc_uid = imdb_to_fc.get(tconst, "") if imdb_to_fc else ""

            credit = {
                "credit_id": f"{tconst}_{nconst}_{category}_{ordering or 0:02d}",
                "fc_uid": fc_uid,
                "imdb_id": tconst,
                "person_id": nconst,
                "person_name": "",  # Will be filled from persons
                "role_type": map_imdb_category(category),
                "billing_order": ordering,
                "is_lead": ordering is not None and ordering <= 3,
                "is_supporting": ordering is not None and 4 <= ordering <= 10,
                "character_name": character_name,
                "character_names_list": characters_list,
                "job_title": job,
                "credit_type": credit_type,
                "source_priority": "imdb",
                "created_at": datetime.now(timezone.utc).isoformat(),
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
            credits.append(credit)

        # Progress
        if total_rows % 5000000 == 0:
            logger.info(f"  Processed {total_rows:,} rows, kept {filtered_rows:,}")

    logger.info(f"Loaded {len(credits):,} credits from {total_rows:,} total rows")
    logger.info(f"Found {len(person_ids):,} unique person IDs")
    return credits, person_ids


# =============================================================================
# CREW LOADER (from title.crew - directors/writers)
# =============================================================================

def load_crew(
    config: IMDBConfig,
    datasets: Dict[str, str],
    title_ids_filter: Optional[Set[str]] = None,
    imdb_to_fc: Optional[Dict[str, str]] = None
) -> Tuple[List[Dict], Set[str]]:
    """Load director/writer credits from title.crew.tsv"""
    filepath = datasets.get("title.crew")
    if not filepath:
        logger.error("title.crew dataset not found")
        return [], set()

    credits = []
    person_ids = set()
    total_rows = 0
    filtered_rows = 0

    logger.info("Processing title.crew.tsv...")

    for chunk in read_tsv_gz(filepath, config.chunk_size):
        for row in chunk:
            total_rows += 1
            tconst = row.get("tconst", "")

            # Filter to BFD titles if specified
            if title_ids_filter and tconst not in title_ids_filter:
                continue

            filtered_rows += 1
            fc_uid = imdb_to_fc.get(tconst, "") if imdb_to_fc else ""

            # Directors
            if row.get("directors"):
                for i, nconst in enumerate(row["directors"].split(",")):
                    nconst = nconst.strip()
                    if not nconst:
                        continue
                    person_ids.add(nconst)
                    credit = {
                        "credit_id": f"{tconst}_{nconst}_director_{i + 1:02d}",
                        "fc_uid": fc_uid,
                        "imdb_id": tconst,
                        "person_id": nconst,
                        "person_name": "",
                        "role_type": "director",
                        "billing_order": i + 1,
                        "is_lead": i == 0,
                        "is_supporting": False,
                        "credit_type": "director",
                        "source_priority": "imdb",
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "updated_at": datetime.now(timezone.utc).isoformat()
                    }
                    credits.append(credit)

            # Writers
            if row.get("writers"):
                for i, nconst in enumerate(row["writers"].split(",")):
                    nconst = nconst.strip()
                    if not nconst:
                        continue
                    person_ids.add(nconst)
                    credit = {
                        "credit_id": f"{tconst}_{nconst}_writer_{i + 1:02d}",
                        "fc_uid": fc_uid,
                        "imdb_id": tconst,
                        "person_id": nconst,
                        "person_name": "",
                        "role_type": "writer",
                        "billing_order": i + 1,
                        "is_lead": False,
                        "is_supporting": False,
                        "credit_type": "writer",
                        "source_priority": "imdb",
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "updated_at": datetime.now(timezone.utc).isoformat()
                    }
                    credits.append(credit)

        # Progress
        if total_rows % 2000000 == 0:
            logger.info(f"  Processed {total_rows:,} rows, kept {filtered_rows:,}")

    logger.info(f"Loaded {len(credits):,} director/writer credits from {total_rows:,} rows")
    return credits, person_ids


# =============================================================================
# MERGE AND ENRICH
# =============================================================================

def merge_credits_with_persons(credits: List[Dict], persons_lookup: Dict[str, Dict]) -> List[Dict]:
    """Add person names to credits"""
    logger.info(f"Merging {len(credits):,} credits with {len(persons_lookup):,} persons...")

    for credit in credits:
        person_id = credit.get("person_id", "")
        if person_id in persons_lookup:
            credit["person_name"] = persons_lookup[person_id].get("person_name", "")

    return credits


# =============================================================================
# OUTPUT WRITERS
# =============================================================================

def save_to_parquet(data: List[Dict], output_path: str, schema_name: str):
    """Save data to parquet file"""
    if not PANDAS_AVAILABLE or not PARQUET_AVAILABLE:
        logger.error("pandas and pyarrow required for parquet output")
        return

    logger.info(f"Saving {len(data):,} {schema_name} to {output_path}")

    df = pd.DataFrame(data)

    # Type conversions
    int_cols = ["birth_year", "death_year", "billing_order", "episode_count", "title_year", "season_number"]
    for col in int_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int16")

    bool_cols = ["is_lead", "is_supporting", "voice_role", "uncredited", "is_active"]
    for col in bool_cols:
        if col in df.columns:
            df[col] = df[col].astype("boolean")

    df.to_parquet(output_path, index=False, compression="snappy")
    logger.info(f"Saved to {output_path}")


def save_to_json(data: List[Dict], output_path: str):
    """Save data to JSON file"""
    logger.info(f"Saving {len(data):,} records to {output_path}")

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)

    logger.info(f"Saved to {output_path}")


# =============================================================================
# MAIN LOADER FUNCTION
# =============================================================================

def run_imdb_loader(config: IMDBConfig) -> Tuple[List[Dict], List[Dict]]:
    """Main function to load all IMDB data"""

    # Ensure directories exist
    Path(config.download_dir).mkdir(parents=True, exist_ok=True)
    Path(config.output_dir).mkdir(parents=True, exist_ok=True)

    # Step 1: Download datasets
    logger.info("=" * 60)
    logger.info("STEP 1: DOWNLOADING DATASETS")
    logger.info("=" * 60)
    datasets = download_all_datasets(config)

    if not datasets:
        logger.error("No datasets downloaded!")
        return [], []

    # Step 2: Load BFD title index
    logger.info("=" * 60)
    logger.info("STEP 2: LOADING BFD TITLE INDEX")
    logger.info("=" * 60)

    title_ids_filter = None
    imdb_to_fc = None

    if config.filter_to_bfd:
        title_ids_filter, imdb_to_fc = load_bfd_title_index(config.bfd_path)
        if not title_ids_filter:
            logger.warning("No title IDs from BFD, loading ALL IMDB data")

    # Step 3: Load credits (principals + crew)
    logger.info("=" * 60)
    logger.info("STEP 3: LOADING CREDITS")
    logger.info("=" * 60)

    principals, person_ids_principals = load_principals(
        config, datasets, title_ids_filter, imdb_to_fc
    )

    crew, person_ids_crew = load_crew(
        config, datasets, title_ids_filter, imdb_to_fc
    )

    # Combine all credits
    all_credits = principals + crew
    all_person_ids = person_ids_principals | person_ids_crew

    logger.info(f"Total credits: {len(all_credits):,}")
    logger.info(f"Total unique persons: {len(all_person_ids):,}")

    # Step 4: Load persons (filtered to those appearing in credits)
    logger.info("=" * 60)
    logger.info("STEP 4: LOADING PERSONS")
    logger.info("=" * 60)

    persons = load_persons(config, datasets, all_person_ids)

    # Create lookup for merge
    persons_lookup = {p["person_id"]: p for p in persons}

    # Step 5: Merge credits with person names
    logger.info("=" * 60)
    logger.info("STEP 5: MERGING DATA")
    logger.info("=" * 60)

    all_credits = merge_credits_with_persons(all_credits, persons_lookup)

    # Step 6: Save outputs
    logger.info("=" * 60)
    logger.info("STEP 6: SAVING OUTPUTS")
    logger.info("=" * 60)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Save persons
    persons_parquet = os.path.join(config.output_dir, f"imdb_persons_{timestamp}.parquet")
    persons_json = os.path.join(config.output_dir, f"imdb_persons_{timestamp}.json")
    save_to_parquet(persons, persons_parquet, "persons")
    save_to_json(persons, persons_json)

    # Save credits
    credits_parquet = os.path.join(config.output_dir, f"imdb_credits_{timestamp}.parquet")
    credits_json = os.path.join(config.output_dir, f"imdb_credits_{timestamp}.json")
    save_to_parquet(all_credits, credits_parquet, "credits")
    save_to_json(all_credits, credits_json)

    # Summary
    logger.info("=" * 60)
    logger.info("IMDB BULK LOAD COMPLETE")
    logger.info("=" * 60)
    logger.info(f"Persons loaded: {len(persons):,}")
    logger.info(f"Credits loaded: {len(all_credits):,}")
    logger.info(f"Output directory: {config.output_dir}")
    logger.info("=" * 60)

    return persons, all_credits


# =============================================================================
# CLI ENTRY POINT
# =============================================================================

def main():
    """CLI entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="IMDB Datasets Bulk Loader")
    parser.add_argument("--bfd", default=r"C:\Users\RoyT6\Downloads\Cranberry_BFD_V18.02.parquet",
                        help="Path to BFD parquet file")
    parser.add_argument("--output", default=r"C:\Users\RoyT6\Downloads\Talent",
                        help="Output directory")
    parser.add_argument("--download-dir", default=r"C:\Users\RoyT6\Downloads\Talent\imdb_downloads",
                        help="Directory for downloaded IMDB files")
    parser.add_argument("--no-filter", action="store_true",
                        help="Don't filter to BFD titles (load ALL IMDB data)")
    parser.add_argument("--fresh", action="store_true",
                        help="Re-download datasets even if they exist")
    parser.add_argument("--chunk-size", type=int, default=100000,
                        help="Chunk size for processing")

    args = parser.parse_args()

    config = IMDBConfig(
        bfd_path=args.bfd,
        output_dir=args.output,
        download_dir=args.download_dir,
        filter_to_bfd=not args.no_filter,
        download_fresh=args.fresh,
        chunk_size=args.chunk_size
    )

    logger.info("IMDB Bulk Loader Configuration:")
    logger.info(f"  BFD Path: {config.bfd_path}")
    logger.info(f"  Output Dir: {config.output_dir}")
    logger.info(f"  Download Dir: {config.download_dir}")
    logger.info(f"  Filter to BFD: {config.filter_to_bfd}")
    logger.info(f"  Chunk Size: {config.chunk_size:,}")

    start_time = time.time()
    persons, credits = run_imdb_loader(config)
    elapsed = time.time() - start_time

    logger.info(f"Total runtime: {elapsed / 60:.1f} minutes")


if __name__ == "__main__":
    main()
