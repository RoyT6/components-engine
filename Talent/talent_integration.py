#!/usr/bin/env python3
"""
Talent Integration Script for Cranberry Star Schema
====================================================
GPU-ENABLED (RAPIDS/cuDF)

Master script that merges all data sources and produces final outputs:
- Cranberry_Persons_V1.00.parquet (dimension table)
- Cranberry_Title_Credits_V1.00.parquet (bridge table)

Data sources (priority order):
1. IMDB Datasets (most authoritative for IDs)
2. TMDB API (enrichment: photos, bios, social)
3. Parsed BFD cast_data (fallback for coverage)

Version: 1.01
Created: 2026-01-15
Updated: 2026-01-16 (GPU Enablement)
Author: Framecore Inc

USAGE (WSL GPU):
    wsl -e bash -c "cd /mnt/c/Users/RoyT6/Downloads/Talent && python talent_integration.py"
"""

# =============================================================================
# GPU ENVIRONMENT SETUP - MUST BE BEFORE ALL OTHER IMPORTS
# =============================================================================
import os
import sys

# GPU environment variables (set before CUDA imports)
os.environ['LD_LIBRARY_PATH'] = '/usr/lib/wsl/lib:' + os.environ.get('LD_LIBRARY_PATH', '')
os.environ['NUMBA_CUDA_USE_NVIDIA_BINDING'] = '1'
os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['CUDF_SPILL'] = 'on'
os.environ['PYTHONUNBUFFERED'] = '1'

# Global GPU state
GPU_AVAILABLE = False
cudf = None
cupy = None
pd = None  # Will be set to pandas or cudf depending on availability

def initialize_gpu():
    """Initialize GPU with CuPy FIRST, then cuDF (fixes CUDA context issues)

    CPU FALLBACK IS FORBIDDEN - WILL HALT ALL PROCESSES IF GPU UNAVAILABLE
    """
    global GPU_AVAILABLE, cudf, cupy, pd

    try:
        # CuPy FIRST - initializes CUDA context
        import cupy as cp
        cupy = cp
        _ = cp.cuda.Device(0).compute_capability  # Force context init

        # cuDF SECOND - uses existing context
        import cudf as cf
        cudf = cf

        # Verify GPU works
        test = cudf.Series([1, 2, 3]).sum()
        assert test == 6, "GPU verification failed"

        GPU_AVAILABLE = True
        print(f"[GPU] RAPIDS cuDF initialized successfully")
        try:
            device_name = cp.cuda.runtime.getDeviceProperties(0)['name'].decode()
            print(f"[GPU] Device: {device_name}")
        except:
            print(f"[GPU] Device: CUDA device 0")

        # Import pandas ONLY for JSON conversion (cudf handles parquet)
        import pandas
        pd = pandas

        return True

    except Exception as e:
        # CPU FALLBACK IS FORBIDDEN
        print("╔══════════════════════════════════════════════════════════════════════════════╗")
        print("║   I AM A DICKWAD AND STARTED USING A CPU LIKE A RETARD                       ║")
        print("╠══════════════════════════════════════════════════════════════════════════════╣")
        print(f"║   GPU INIT FAILED: {str(e)[:58]:<58} ║")
        print("║                                                                              ║")
        print("║   CPU FALLBACK IS FORBIDDEN. ALL OPERATIONS HALTED.                          ║")
        print("║   Fix the GPU issue first. Check:                                            ║")
        print("║     1. conda activate rapids-24.12                                           ║")
        print("║     2. nvidia-smi shows GPU                                                  ║")
        print("║     3. WSL2 is updated: wsl --update                                         ║")
        print("╚══════════════════════════════════════════════════════════════════════════════╝")

        GPU_AVAILABLE = False
        raise RuntimeError(f"GPU REQUIRED - CPU FALLBACK FORBIDDEN. Error: {e}")

# Initialize GPU on module load
initialize_gpu()

# =============================================================================
# STANDARD IMPORTS (AFTER GPU SETUP)
# =============================================================================
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from glob import glob
import time
import math
import numpy as np

try:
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
        logging.FileHandler('talent_integration.log')
    ]
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

class IntegrationConfig:
    """Integration configuration"""
    # Input paths
    talent_dir: str = r"C:\Users\RoyT6\Downloads\Talent"
    bfd_path: str = r"C:\Users\RoyT6\Downloads\Cranberry_BFD_V19.75.parquet"

    # Output paths
    persons_output: str = r"C:\Users\RoyT6\Downloads\Talent\Cranberry_Persons_V1.00.parquet"
    credits_output: str = r"C:\Users\RoyT6\Downloads\Talent\Cranberry_Title_Credits_V1.00.parquet"

    # Priority: lower = higher priority
    source_priority: Dict[str, int] = {
        "imdb": 1,
        "tmdb": 2,
        "parsed_bfd": 3,
        "manual": 0  # Highest priority for manual overrides
    }

    # Star power calculation
    social_weights: Dict[str, float] = {
        "instagram": 0.30,
        "twitter": 0.20,
        "tiktok": 0.35,
        "youtube": 0.15
    }

    # Awards points
    award_points: Dict[str, float] = {
        "oscar_win": 2.0,
        "oscar_nom": 0.5,
        "emmy_win": 1.0,
        "emmy_nom": 0.3,
        "golden_globe_win": 0.8,
        "bafta_win": 0.7,
        "sag_win": 0.6
    }


# =============================================================================
# DATA LOADING
# =============================================================================

def find_latest_file(directory: str, pattern: str) -> Optional[str]:
    """Find most recent file matching pattern"""
    files = glob(os.path.join(directory, pattern))
    if not files:
        return None
    return max(files, key=os.path.getmtime)


def load_parquet_or_json(path: str) -> Optional:
    """Load data from parquet or JSON (GPU-accelerated for parquet)"""
    if not path or not os.path.exists(path):
        return None

    try:
        if path.endswith(".parquet"):
            # Use cudf for GPU-accelerated parquet loading
            df = cudf.read_parquet(path)
            logger.info(f"[GPU] Loaded {path} using {'cuDF (GPU)' if GPU_AVAILABLE else 'pandas (CPU)'}")
            return df
        elif path.endswith(".json"):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # JSON -> pandas -> cudf if available
            df = pd.DataFrame(data)
            if GPU_AVAILABLE and cudf is not pd:
                df = cudf.from_pandas(df)
            return df
    except Exception as e:
        logger.warning(f"Could not load {path}: {e}")
    return None


def load_all_sources(config: IntegrationConfig) -> Tuple[List[pd.DataFrame], List[pd.DataFrame]]:
    """Load all persons and credits data from various sources"""

    persons_dfs = []
    credits_dfs = []

    # Find and load IMDB data
    imdb_persons = find_latest_file(config.talent_dir, "imdb_persons_*.parquet")
    imdb_credits = find_latest_file(config.talent_dir, "imdb_credits_*.parquet")

    if imdb_persons:
        df = load_parquet_or_json(imdb_persons)
        if df is not None:
            df["_source"] = "imdb"
            df["_priority"] = config.source_priority["imdb"]
            persons_dfs.append(df)
            logger.info(f"Loaded {len(df):,} persons from IMDB")

    if imdb_credits:
        df = load_parquet_or_json(imdb_credits)
        if df is not None:
            df["_source"] = "imdb"
            df["_priority"] = config.source_priority["imdb"]
            credits_dfs.append(df)
            logger.info(f"Loaded {len(df):,} credits from IMDB")

    # Find and load TMDB data
    tmdb_persons = find_latest_file(config.talent_dir, "tmdb_persons_*.parquet")
    tmdb_credits = find_latest_file(config.talent_dir, "tmdb_credits_*.parquet")

    if tmdb_persons:
        df = load_parquet_or_json(tmdb_persons)
        if df is not None:
            df["_source"] = "tmdb"
            df["_priority"] = config.source_priority["tmdb"]
            persons_dfs.append(df)
            logger.info(f"Loaded {len(df):,} persons from TMDB")

    if tmdb_credits:
        df = load_parquet_or_json(tmdb_credits)
        if df is not None:
            df["_source"] = "tmdb"
            df["_priority"] = config.source_priority["tmdb"]
            credits_dfs.append(df)
            logger.info(f"Loaded {len(df):,} credits from TMDB")

    # Find and load parsed BFD data
    parsed_credits = find_latest_file(config.talent_dir, "parsed_bfd_credits_*.parquet")
    if parsed_credits:
        df = load_parquet_or_json(parsed_credits)
        if df is not None:
            df["_source"] = "parsed_bfd"
            df["_priority"] = config.source_priority["parsed_bfd"]
            credits_dfs.append(df)
            logger.info(f"Loaded {len(df):,} credits from parsed BFD")

    return persons_dfs, credits_dfs


# =============================================================================
# PERSONS MERGE
# =============================================================================

def merge_persons(persons_dfs: List, config: IntegrationConfig):
    """Merge persons from multiple sources, keeping best data for each field (GPU-accelerated)"""

    if not persons_dfs:
        logger.warning("No persons data to merge")
        if GPU_AVAILABLE and cudf is not pd:
            return cudf.DataFrame()
        return pd.DataFrame()

    logger.info(f"Merging {len(persons_dfs)} persons sources...")
    logger.info(f"[GPU] Mode: {'cuDF (GPU)' if GPU_AVAILABLE else 'pandas (CPU)'}")

    # Concatenate all using cudf.concat if available
    if GPU_AVAILABLE and cudf is not pd:
        all_persons = cudf.concat(persons_dfs, ignore_index=True)
    else:
        all_persons = pd.concat(persons_dfs, ignore_index=True, sort=False)
    logger.info(f"Total persons before dedup: {len(all_persons):,}")

    # Sort by priority (lower = better)
    all_persons = all_persons.sort_values("_priority")

    # Define columns to keep from best source
    key_columns = [
        "person_id", "person_name", "birth_date", "birth_year", "death_date", "death_year",
        "place_of_birth", "gender", "known_for_department", "primary_professions",
        "known_for_titles", "biography", "profile_path", "homepage", "popularity_tmdb",
        "instagram_handle", "twitter_handle", "tiktok_handle", "youtube_channel",
        "social_followers_instagram", "social_followers_twitter", "social_followers_tiktok",
        "social_followers_total", "social_engagement_rate", "fake_follower_pct",
        "tmdb_id", "imdb_id_from_tmdb"
    ]

    # Group by person_id and take first (best priority) for each field
    def merge_person_records(group):
        """Merge multiple records for same person"""
        result = {}
        for col in key_columns:
            if col not in group.columns:
                continue
            # Take first non-null value (already sorted by priority)
            values = group[col].dropna()
            if len(values) > 0:
                result[col] = values.iloc[0]
            else:
                result[col] = None
        return pd.Series(result)

    # Normalize person_id (handle tmdb_ prefixes)
    def normalize_person_id(pid):
        if pd.isna(pid):
            return None
        pid = str(pid)
        # If it's an nm ID, use it
        if pid.startswith("nm"):
            return pid
        # If it starts with tmdb_, try to find imdb_id
        return pid

    all_persons["person_id_normalized"] = all_persons["person_id"].apply(normalize_person_id)

    # Group and merge
    merged = all_persons.groupby("person_id_normalized").apply(
        merge_person_records, include_groups=False
    ).reset_index()

    # Clean up
    merged = merged.rename(columns={"person_id_normalized": "person_id_key"})
    if "person_id" not in merged.columns and "person_id_key" in merged.columns:
        merged["person_id"] = merged["person_id_key"]

    logger.info(f"Merged persons: {len(merged):,}")
    return merged


# =============================================================================
# CREDITS MERGE
# =============================================================================

def merge_credits(credits_dfs: List, config: IntegrationConfig):
    """Merge credits from multiple sources (GPU-accelerated)"""

    if not credits_dfs:
        logger.warning("No credits data to merge")
        if GPU_AVAILABLE and cudf is not pd:
            return cudf.DataFrame()
        return pd.DataFrame()

    logger.info(f"Merging {len(credits_dfs)} credits sources...")
    logger.info(f"[GPU] Mode: {'cuDF (GPU)' if GPU_AVAILABLE else 'pandas (CPU)'}")

    # Concatenate all using cudf.concat if available
    if GPU_AVAILABLE and cudf is not pd:
        all_credits = cudf.concat(credits_dfs, ignore_index=True)
    else:
        all_credits = pd.concat(credits_dfs, ignore_index=True, sort=False)
    logger.info(f"Total credits before dedup: {len(all_credits):,}")

    # Sort by priority
    all_credits = all_credits.sort_values("_priority")

    # Create composite key for dedup
    def make_credit_key(row):
        fc_uid = str(row.get("fc_uid", ""))
        person_id = str(row.get("person_id", ""))
        role_type = str(row.get("role_type", ""))
        return f"{fc_uid}|{person_id}|{role_type}"

    all_credits["_credit_key"] = all_credits.apply(make_credit_key, axis=1)

    # Deduplicate by key, keeping first (best priority)
    deduped = all_credits.drop_duplicates(subset=["_credit_key"], keep="first")
    deduped = deduped.drop(columns=["_credit_key", "_source", "_priority"], errors="ignore")

    logger.info(f"Merged credits: {len(deduped):,}")
    return deduped


# =============================================================================
# STAR POWER CALCULATION
# =============================================================================

def compute_star_power(persons: pd.DataFrame, config: IntegrationConfig) -> pd.DataFrame:
    """Compute star_power_score for all persons"""

    logger.info("Computing star power scores...")

    def calc_star_power(row):
        # Get social followers
        instagram = row.get("social_followers_instagram", 0) or 0
        twitter = row.get("social_followers_twitter", 0) or 0
        tiktok = row.get("social_followers_tiktok", 0) or 0
        youtube = 0  # YouTube subscribers would go here

        total_social = instagram + twitter + tiktok + youtube

        # Get engagement and fake follower %
        engagement = row.get("social_engagement_rate", 1.0) or 1.0
        fake_pct = row.get("fake_follower_pct", 0) or 0

        # Base score from social reach
        if total_social > 0:
            adjusted_reach = total_social * (1 - fake_pct / 100) * max(engagement / 100, 0.01)
            base_score = math.log10(max(adjusted_reach, 1)) / 3
        else:
            base_score = 0

        # Awards bonus
        awards_bonus = 0
        emmy_wins = row.get("emmy_wins", 0) or 0
        oscar_wins = row.get("oscar_wins", 0) or 0
        award_wins = row.get("award_wins", 0) or 0
        award_noms = row.get("award_nominations", 0) or 0

        awards_bonus += oscar_wins * config.award_points.get("oscar_win", 2.0)
        awards_bonus += emmy_wins * config.award_points.get("emmy_win", 1.0)
        awards_bonus += (award_wins - oscar_wins - emmy_wins) * 0.5
        awards_bonus += award_noms * 0.1

        # TMDB popularity boost
        tmdb_pop = row.get("popularity_tmdb", 0) or 0
        if tmdb_pop > 0:
            pop_bonus = math.log10(max(tmdb_pop, 1)) / 5
        else:
            pop_bonus = 0

        # Final score (capped at 10)
        final_score = min(10, max(0, base_score + awards_bonus + pop_bonus))
        return round(final_score, 2)

    persons["star_power_score"] = persons.apply(calc_star_power, axis=1)

    # Log distribution
    score_dist = persons["star_power_score"].describe()
    logger.info(f"Star power distribution:\n{score_dist}")

    return persons


# =============================================================================
# BFD ENRICHMENT
# =============================================================================

def load_bfd_metadata(bfd_path: str):
    """Load title metadata from BFD for enrichment (GPU-accelerated)"""
    try:
        columns = ["fc_uid", "imdb_id", "title", "title_type", "start_year", "season_number", "views_computed"]
        # Use cudf for GPU-accelerated loading
        df = cudf.read_parquet(bfd_path, columns=columns)
        logger.info(f"[GPU] BFD metadata loaded using {'cuDF (GPU)' if GPU_AVAILABLE else 'pandas (CPU)'}")
        return df
    except Exception as e:
        logger.warning(f"Could not load BFD metadata: {e}")
        if GPU_AVAILABLE and cudf is not pd:
            return cudf.DataFrame()
        return pd.DataFrame()


def enrich_credits_with_bfd(credits: pd.DataFrame, bfd: pd.DataFrame) -> pd.DataFrame:
    """Add title metadata to credits"""
    if bfd.empty or credits.empty:
        return credits

    logger.info("Enriching credits with BFD metadata...")

    # Rename BFD columns to avoid conflicts
    bfd_rename = {
        "title": "title_name",
        "title_type": "title_type",
        "start_year": "title_year",
        "season_number": "season_number"
    }
    bfd_cols = bfd[["fc_uid"] + list(bfd_rename.keys())].rename(columns=bfd_rename)

    # Merge
    credits = credits.merge(bfd_cols, on="fc_uid", how="left", suffixes=("", "_bfd"))

    # Fill missing with BFD values
    for col in bfd_rename.values():
        bfd_col = f"{col}_bfd"
        if bfd_col in credits.columns:
            credits[col] = credits[col].fillna(credits[bfd_col])
            credits = credits.drop(columns=[bfd_col])

    return credits


def compute_person_aggregates(persons: pd.DataFrame, credits: pd.DataFrame, bfd: pd.DataFrame) -> pd.DataFrame:
    """Compute aggregate statistics for each person"""

    logger.info("Computing person aggregates from credits...")

    if credits.empty:
        return persons

    # Get views from BFD
    if not bfd.empty and "views_computed" in bfd.columns:
        credits_with_views = credits.merge(
            bfd[["fc_uid", "views_computed"]],
            on="fc_uid",
            how="left"
        )
    else:
        credits_with_views = credits.copy()
        credits_with_views["views_computed"] = 0

    # Aggregate per person
    person_aggs = credits_with_views.groupby("person_id").agg(
        total_title_appearances=("fc_uid", "nunique"),
        total_views_contributed=("views_computed", "sum"),
        career_start_year=("title_year", "min"),
        last_active_year=("title_year", "max")
    ).reset_index()

    # Compute averages
    person_aggs["avg_title_views"] = (
        person_aggs["total_views_contributed"] / person_aggs["total_title_appearances"].replace(0, 1)
    )

    # Is active (appeared in last 3 years)
    current_year = datetime.now().year
    person_aggs["is_active"] = person_aggs["last_active_year"] >= (current_year - 3)

    # Merge back to persons
    persons = persons.merge(person_aggs, on="person_id", how="left", suffixes=("", "_agg"))

    # Fill aggregates
    for col in ["total_title_appearances", "total_views_contributed", "career_start_year",
                "last_active_year", "avg_title_views", "is_active"]:
        agg_col = f"{col}_agg"
        if agg_col in persons.columns:
            persons[col] = persons[col].fillna(persons[agg_col])
            persons = persons.drop(columns=[agg_col], errors="ignore")

    return persons


# =============================================================================
# VALIDATION
# =============================================================================

def validate_persons(persons: pd.DataFrame) -> bool:
    """Validate persons data quality"""
    logger.info("Validating persons...")

    issues = []

    # Check required columns
    required = ["person_id", "person_name"]
    for col in required:
        if col not in persons.columns:
            issues.append(f"Missing required column: {col}")

    # Check person_id format
    if "person_id" in persons.columns:
        invalid_ids = persons[~persons["person_id"].str.match(r"^(nm\d+|tmdb_\d+)", na=False)]
        if len(invalid_ids) > 0:
            issues.append(f"{len(invalid_ids)} invalid person_ids")

    # Check for duplicates
    if "person_id" in persons.columns:
        dupes = persons["person_id"].duplicated().sum()
        if dupes > 0:
            issues.append(f"{dupes} duplicate person_ids")

    # Check star_power range
    if "star_power_score" in persons.columns:
        out_of_range = ((persons["star_power_score"] < 0) | (persons["star_power_score"] > 10)).sum()
        if out_of_range > 0:
            issues.append(f"{out_of_range} star_power_score out of range")

    if issues:
        for issue in issues:
            logger.warning(f"  Validation issue: {issue}")
        return False

    logger.info("  Persons validation passed")
    return True


def validate_credits(credits: pd.DataFrame) -> bool:
    """Validate credits data quality"""
    logger.info("Validating credits...")

    issues = []

    # Check required columns
    required = ["fc_uid", "person_id", "role_type"]
    for col in required:
        if col not in credits.columns:
            issues.append(f"Missing required column: {col}")

    # Check role_type values
    valid_roles = {"cast", "director", "writer", "producer", "executive_producer",
                   "creator", "showrunner", "composer", "cinematographer", "editor",
                   "production_designer", "costume_designer", "casting_director",
                   "stunt_coordinator", "other_crew"}
    if "role_type" in credits.columns:
        invalid_roles = credits[~credits["role_type"].isin(valid_roles)]
        if len(invalid_roles) > 0:
            issues.append(f"{len(invalid_roles)} invalid role_types")

    # Check billing_order range
    if "billing_order" in credits.columns:
        invalid_order = credits[
            (credits["billing_order"].notna()) &
            ((credits["billing_order"] < 1) | (credits["billing_order"] > 1000))
        ]
        if len(invalid_order) > 0:
            issues.append(f"{len(invalid_order)} invalid billing_orders")

    if issues:
        for issue in issues:
            logger.warning(f"  Validation issue: {issue}")
        return False

    logger.info("  Credits validation passed")
    return True


# =============================================================================
# OUTPUT
# =============================================================================

def save_final_outputs(
    persons: pd.DataFrame,
    credits: pd.DataFrame,
    config: IntegrationConfig
):
    """Save final output files"""

    timestamp = datetime.now(timezone.utc).isoformat()

    # Add timestamps
    persons["updated_at"] = timestamp
    credits["updated_at"] = timestamp

    # Save persons
    logger.info(f"Saving {len(persons):,} persons to {config.persons_output}")

    # Type conversions for persons
    int16_cols = ["birth_year", "death_year", "career_start_year", "last_active_year",
                  "emmy_wins", "oscar_wins", "award_wins", "award_nominations"]
    int32_cols = ["total_title_appearances"]
    int64_cols = ["tmdb_id", "social_followers_instagram", "social_followers_twitter",
                  "social_followers_tiktok", "social_followers_total", "total_views_contributed"]
    float_cols = ["popularity_tmdb", "social_engagement_rate", "fake_follower_pct",
                  "star_power_score", "avg_title_views", "data_quality_score"]
    bool_cols = ["is_active"]

    for col in int16_cols:
        if col in persons.columns:
            persons[col] = pd.to_numeric(persons[col], errors="coerce").astype("Int16")
    for col in int32_cols:
        if col in persons.columns:
            persons[col] = pd.to_numeric(persons[col], errors="coerce").astype("Int32")
    for col in int64_cols:
        if col in persons.columns:
            persons[col] = pd.to_numeric(persons[col], errors="coerce").astype("Int64")
    for col in float_cols:
        if col in persons.columns:
            persons[col] = pd.to_numeric(persons[col], errors="coerce").astype("float32")
    for col in bool_cols:
        if col in persons.columns:
            persons[col] = persons[col].astype("boolean")

    persons.to_parquet(config.persons_output, index=False, compression="snappy")

    # Save credits
    logger.info(f"Saving {len(credits):,} credits to {config.credits_output}")

    # Type conversions for credits
    int16_cols = ["billing_order", "episode_count", "title_year", "season_number", "match_score"]
    int64_cols = ["tmdb_person_id"]
    bool_cols = ["is_lead", "is_supporting", "voice_role", "uncredited", "season_regular"]

    for col in int16_cols:
        if col in credits.columns:
            credits[col] = pd.to_numeric(credits[col], errors="coerce").astype("Int16")
    for col in int64_cols:
        if col in credits.columns:
            credits[col] = pd.to_numeric(credits[col], errors="coerce").astype("Int64")
    for col in bool_cols:
        if col in credits.columns:
            credits[col] = credits[col].astype("boolean")

    credits.to_parquet(config.credits_output, index=False, compression="snappy")

    # Also save JSON for inspection
    persons_json = config.persons_output.replace(".parquet", ".json")
    credits_json = config.credits_output.replace(".parquet", ".json")

    # Sample for JSON (full would be too large)
    persons.head(1000).to_json(persons_json, orient="records", indent=2)
    credits.head(10000).to_json(credits_json, orient="records", indent=2)

    logger.info(f"Saved JSON samples to {persons_json} and {credits_json}")


# =============================================================================
# MAIN INTEGRATION
# =============================================================================

def run_integration(config: IntegrationConfig):
    """Main integration pipeline (GPU-accelerated)"""

    start_time = time.time()

    logger.info("=" * 60)
    logger.info("TALENT INTEGRATION PIPELINE")
    logger.info(f"[GPU] Mode: {'cuDF (GPU)' if GPU_AVAILABLE else 'pandas (CPU)'}")
    logger.info("=" * 60)

    # Step 1: Load all sources
    logger.info("\n--- STEP 1: Loading data sources ---")
    persons_dfs, credits_dfs = load_all_sources(config)

    if not persons_dfs and not credits_dfs:
        logger.error("No data sources found! Run imdb_bulk_loader.py or tmdb_credits_collector.py first.")
        return

    # Step 2: Merge persons
    logger.info("\n--- STEP 2: Merging persons ---")
    persons = merge_persons(persons_dfs, config)

    # Step 3: Merge credits
    logger.info("\n--- STEP 3: Merging credits ---")
    credits = merge_credits(credits_dfs, config)

    # Step 4: Load BFD for enrichment
    logger.info("\n--- STEP 4: Loading BFD metadata ---")
    bfd = load_bfd_metadata(config.bfd_path)
    logger.info(f"Loaded {len(bfd):,} titles from BFD")

    # Step 5: Enrich credits with BFD
    logger.info("\n--- STEP 5: Enriching credits ---")
    credits = enrich_credits_with_bfd(credits, bfd)

    # Step 6: Compute person aggregates
    logger.info("\n--- STEP 6: Computing person aggregates ---")
    persons = compute_person_aggregates(persons, credits, bfd)

    # Step 7: Compute star power
    logger.info("\n--- STEP 7: Computing star power ---")
    persons = compute_star_power(persons, config)

    # Step 8: Validate
    logger.info("\n--- STEP 8: Validating data ---")
    persons_valid = validate_persons(persons)
    credits_valid = validate_credits(credits)

    # Step 9: Save outputs
    logger.info("\n--- STEP 9: Saving outputs ---")
    save_final_outputs(persons, credits, config)

    # Summary
    elapsed = time.time() - start_time

    logger.info("\n" + "=" * 60)
    logger.info("INTEGRATION COMPLETE")
    logger.info("=" * 60)
    logger.info(f"Persons: {len(persons):,}")
    logger.info(f"Credits: {len(credits):,}")
    logger.info(f"Validation: Persons={persons_valid}, Credits={credits_valid}")
    logger.info(f"Runtime: {elapsed:.1f} seconds")
    logger.info(f"Output: {config.persons_output}")
    logger.info(f"Output: {config.credits_output}")
    logger.info("=" * 60)


# =============================================================================
# CLI ENTRY POINT
# =============================================================================

def main():
    """CLI entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="Talent Integration Pipeline")
    parser.add_argument("--talent-dir", default=r"C:\Users\RoyT6\Downloads\Talent",
                        help="Directory containing talent data files")
    parser.add_argument("--bfd", default=r"C:\Users\RoyT6\Downloads\Cranberry_BFD_V18.02.parquet",
                        help="Path to BFD parquet file")
    parser.add_argument("--output-persons", default=r"C:\Users\RoyT6\Downloads\Talent\Cranberry_Persons_V1.00.parquet",
                        help="Output path for persons")
    parser.add_argument("--output-credits", default=r"C:\Users\RoyT6\Downloads\Talent\Cranberry_Title_Credits_V1.00.parquet",
                        help="Output path for credits")

    args = parser.parse_args()

    config = IntegrationConfig()
    config.talent_dir = args.talent_dir
    config.bfd_path = args.bfd
    config.persons_output = args.output_persons
    config.credits_output = args.output_credits

    logger.info("Integration Configuration:")
    logger.info(f"  Talent Dir: {config.talent_dir}")
    logger.info(f"  BFD Path: {config.bfd_path}")
    logger.info(f"  Output Persons: {config.persons_output}")
    logger.info(f"  Output Credits: {config.credits_output}")

    run_integration(config)


if __name__ == "__main__":
    main()
