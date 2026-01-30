#!/usr/bin/env python3
"""
================================================================================
                    TALENT TRACK RECORD COMPUTATION
                    ViewerDBX Framework - FC-ALGO-90.5
================================================================================

PURPOSE: Computes director_track and cast_track signals for Abstract Set 1 (C_i)
         using Exponentially Weighted Moving Average (EWMA) of past title performance.

FORMULA:
    director_track = EWMA(director's last 5 titles, decay=0.6)
    cast_track = EWMA(avg of top-billed cast's last 5 titles, decay=0.6)

OUTPUT:
    talent_track_cache.parquet - fc_uid, director_track, cast_track

USAGE:
    # From WSL with RAPIDS:
    cd /mnt/c/Users/RoyT6/Downloads/Talent
    ../GPU\ Enablement/run_gpu.sh compute_talent_tracks.py

================================================================================
"""

import os
import sys

# GPU environment setup
os.environ['LD_LIBRARY_PATH'] = '/usr/lib/wsl/lib:' + os.environ.get('LD_LIBRARY_PATH', '')
os.environ['NUMBA_CUDA_USE_NVIDIA_BINDING'] = '1'
os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['CUDF_SPILL'] = 'on'

import numpy as np
from datetime import datetime
from pathlib import Path

# Try GPU first
try:
    import cudf as cf
    import cupy as cp
    GPU_AVAILABLE = True
    print("[GPU] RAPIDS cuDF initialized")
except ImportError:
    import pandas as cf
    GPU_AVAILABLE = False
    print("[CPU] Falling back to pandas")

import pandas as pd


# =============================================================================
# CONFIGURATION
# =============================================================================

class TalentTrackConfig:
    """Configuration for talent track computation"""

    # Paths
    BFD_PATH = r"/mnt/c/Users/RoyT6/Downloads/Cranberry_BFD_V20.00.parquet"
    CREDITS_PATH = r"/mnt/c/Users/RoyT6/Downloads/Talent/Cranberry_Title_Credits_V1.00.parquet"
    OUTPUT_PATH = r"/mnt/c/Users/RoyT6/Downloads/Talent/talent_track_cache.parquet"

    # Windows paths (fallback)
    BFD_PATH_WIN = r"C:\Users\RoyT6\Downloads\Cranberry_BFD_V20.00.parquet"
    CREDITS_PATH_WIN = r"C:\Users\RoyT6\Downloads\Talent\Cranberry_Title_Credits_V1.00.parquet"
    OUTPUT_PATH_WIN = r"C:\Users\RoyT6\Downloads\Talent\talent_track_cache.parquet"

    # EWMA parameters
    DECAY_FACTOR = 0.6  # Weight decay for older titles
    MAX_TITLES = 5      # Consider last N titles
    MIN_TITLES = 1      # Minimum titles for valid track record

    # Cast parameters
    TOP_BILLED_COUNT = 3  # Consider top N billed cast members

    # Default values (when no track record)
    DEFAULT_DIRECTOR_TRACK = 0.5
    DEFAULT_CAST_TRACK = 0.5


# =============================================================================
# EWMA COMPUTATION
# =============================================================================

def compute_ewma(values: list, decay: float = 0.6) -> float:
    """
    Compute Exponentially Weighted Moving Average.

    Args:
        values: List of values (most recent first)
        decay: Decay factor (0.6 means 60% weight to most recent)

    Returns:
        EWMA score normalized to 0-1 range
    """
    if not values or len(values) == 0:
        return None

    weights = [decay ** i for i in range(len(values))]
    weight_sum = sum(weights)

    weighted_sum = sum(v * w for v, w in zip(values, weights))
    ewma = weighted_sum / weight_sum

    return ewma


def normalize_views(views: float, max_views: float = 10_000_000) -> float:
    """
    Normalize view count to 0-1 scale using log transformation.

    Args:
        views: Raw view count
        max_views: Maximum expected views for normalization

    Returns:
        Normalized score 0-1
    """
    if views is None or views <= 0:
        return 0.0

    # Log-scale normalization
    log_views = np.log10(max(views, 1))
    log_max = np.log10(max_views)

    normalized = min(1.0, max(0.0, log_views / log_max))
    return normalized


# =============================================================================
# DIRECTOR TRACK COMPUTATION
# =============================================================================

def compute_director_tracks(bfd_df, credits_df, config: TalentTrackConfig) -> dict:
    """
    Compute director track record for each title.

    Returns:
        Dict mapping fc_uid -> director_track score (0-1)
    """
    print("Computing director track records...")

    # Convert to pandas for groupby operations
    if GPU_AVAILABLE:
        bfd_pd = bfd_df.to_pandas()
        credits_pd = credits_df.to_pandas() if hasattr(credits_df, 'to_pandas') else credits_df
    else:
        bfd_pd = bfd_df
        credits_pd = credits_df

    # Get directors from credits
    directors = credits_pd[credits_pd['role_type'] == 'director'][['fc_uid', 'person_id']].copy()

    if directors.empty:
        print("  WARNING: No director credits found, using defaults")
        return {fc_uid: config.DEFAULT_DIRECTOR_TRACK for fc_uid in bfd_pd['fc_uid']}

    # Get title views and release dates
    title_data = bfd_pd[['fc_uid', 'views_computed', 'premiere_date']].copy()
    title_data['premiere_date'] = pd.to_datetime(title_data['premiere_date'], errors='coerce')

    # Merge directors with title data
    director_titles = directors.merge(title_data, on='fc_uid', how='left')

    # Group by director and compute track record
    director_track_records = {}

    for person_id, group in director_titles.groupby('person_id'):
        # Sort by premiere date (most recent first)
        sorted_group = group.sort_values('premiere_date', ascending=False)

        # Get views for last N titles
        views_list = sorted_group['views_computed'].dropna().head(config.MAX_TITLES).tolist()

        if len(views_list) >= config.MIN_TITLES:
            # Normalize views and compute EWMA
            normalized_views = [normalize_views(v) for v in views_list]
            track_score = compute_ewma(normalized_views, config.DECAY_FACTOR)
            director_track_records[person_id] = track_score

    # Map back to fc_uids
    fc_uid_tracks = {}

    for fc_uid in bfd_pd['fc_uid'].unique():
        title_directors = directors[directors['fc_uid'] == fc_uid]['person_id'].tolist()

        if not title_directors:
            fc_uid_tracks[fc_uid] = config.DEFAULT_DIRECTOR_TRACK
            continue

        # Average track record of all directors
        track_scores = [director_track_records.get(d, config.DEFAULT_DIRECTOR_TRACK)
                       for d in title_directors]
        fc_uid_tracks[fc_uid] = np.mean(track_scores)

    print(f"  Computed tracks for {len(director_track_records)} directors")
    print(f"  Mapped to {len(fc_uid_tracks)} titles")

    return fc_uid_tracks


# =============================================================================
# CAST TRACK COMPUTATION
# =============================================================================

def compute_cast_tracks(bfd_df, credits_df, config: TalentTrackConfig) -> dict:
    """
    Compute cast track record for each title (average of top-billed cast).

    Returns:
        Dict mapping fc_uid -> cast_track score (0-1)
    """
    print("Computing cast track records...")

    # Convert to pandas for groupby operations
    if GPU_AVAILABLE:
        bfd_pd = bfd_df.to_pandas()
        credits_pd = credits_df.to_pandas() if hasattr(credits_df, 'to_pandas') else credits_df
    else:
        bfd_pd = bfd_df
        credits_pd = credits_df

    # Get cast from credits (top billed only)
    cast = credits_pd[credits_pd['role_type'] == 'cast'].copy()

    if cast.empty:
        print("  WARNING: No cast credits found, using defaults")
        return {fc_uid: config.DEFAULT_CAST_TRACK for fc_uid in bfd_pd['fc_uid']}

    # Sort by billing order and take top N per title
    if 'billing_order' in cast.columns:
        cast = cast.sort_values('billing_order')
        cast = cast.groupby('fc_uid').head(config.TOP_BILLED_COUNT)
    else:
        cast = cast.groupby('fc_uid').head(config.TOP_BILLED_COUNT)

    # Get title views and release dates
    title_data = bfd_pd[['fc_uid', 'views_computed', 'premiere_date']].copy()
    title_data['premiere_date'] = pd.to_datetime(title_data['premiere_date'], errors='coerce')

    # Merge cast with title data
    cast_titles = cast[['fc_uid', 'person_id']].merge(title_data, on='fc_uid', how='left')

    # Group by cast member and compute track record
    cast_track_records = {}

    for person_id, group in cast_titles.groupby('person_id'):
        # Sort by premiere date (most recent first)
        sorted_group = group.sort_values('premiere_date', ascending=False)

        # Get views for last N titles
        views_list = sorted_group['views_computed'].dropna().head(config.MAX_TITLES).tolist()

        if len(views_list) >= config.MIN_TITLES:
            # Normalize views and compute EWMA
            normalized_views = [normalize_views(v) for v in views_list]
            track_score = compute_ewma(normalized_views, config.DECAY_FACTOR)
            cast_track_records[person_id] = track_score

    # Map back to fc_uids (average of top-billed cast)
    fc_uid_tracks = {}

    for fc_uid in bfd_pd['fc_uid'].unique():
        title_cast = cast[cast['fc_uid'] == fc_uid]['person_id'].tolist()

        if not title_cast:
            fc_uid_tracks[fc_uid] = config.DEFAULT_CAST_TRACK
            continue

        # Average track record of top-billed cast
        track_scores = [cast_track_records.get(c, config.DEFAULT_CAST_TRACK)
                       for c in title_cast]
        fc_uid_tracks[fc_uid] = np.mean(track_scores)

    print(f"  Computed tracks for {len(cast_track_records)} cast members")
    print(f"  Mapped to {len(fc_uid_tracks)} titles")

    return fc_uid_tracks


# =============================================================================
# MAIN COMPUTATION
# =============================================================================

def compute_all_tracks(config: TalentTrackConfig = None) -> pd.DataFrame:
    """
    Compute all talent track records and save to cache.

    Returns:
        DataFrame with fc_uid, director_track, cast_track
    """
    if config is None:
        config = TalentTrackConfig()

    print("=" * 70)
    print("        TALENT TRACK RECORD COMPUTATION")
    print("        ViewerDBX Framework - FC-ALGO-90.5")
    print("=" * 70)
    print(f"  Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"  GPU: {'Enabled' if GPU_AVAILABLE else 'Disabled'}")
    print("=" * 70)

    # Determine paths based on environment
    if os.path.exists(config.BFD_PATH):
        bfd_path = config.BFD_PATH
        credits_path = config.CREDITS_PATH
        output_path = config.OUTPUT_PATH
    else:
        bfd_path = config.BFD_PATH_WIN
        credits_path = config.CREDITS_PATH_WIN
        output_path = config.OUTPUT_PATH_WIN

    # Load BFD
    print(f"\nLoading BFD from {bfd_path}...")
    try:
        bfd_cols = ['fc_uid', 'views_computed', 'premiere_date', 'title']
        if GPU_AVAILABLE:
            bfd_df = cf.read_parquet(bfd_path, columns=bfd_cols)
        else:
            bfd_df = pd.read_parquet(bfd_path, columns=bfd_cols)
        print(f"  Loaded {len(bfd_df):,} titles")
    except Exception as e:
        print(f"  ERROR loading BFD: {e}")
        return None

    # Load Credits
    print(f"\nLoading Credits from {credits_path}...")
    try:
        if os.path.exists(credits_path) or os.path.exists(credits_path.replace('/mnt/c', 'C:')):
            credits_df = pd.read_parquet(credits_path if os.path.exists(credits_path)
                                         else credits_path.replace('/mnt/c', 'C:'))
            print(f"  Loaded {len(credits_df):,} credits")
        else:
            print("  WARNING: Credits file not found, creating from BFD cast_data")
            credits_df = create_credits_from_bfd(bfd_df, config)
    except Exception as e:
        print(f"  ERROR loading credits: {e}")
        print("  Creating synthetic credits from BFD...")
        credits_df = create_credits_from_bfd(bfd_df, config)

    # Compute director tracks
    print("\n" + "-" * 70)
    director_tracks = compute_director_tracks(bfd_df, credits_df, config)

    # Compute cast tracks
    print("\n" + "-" * 70)
    cast_tracks = compute_cast_tracks(bfd_df, credits_df, config)

    # Build output DataFrame
    print("\n" + "-" * 70)
    print("Building output DataFrame...")

    if GPU_AVAILABLE:
        fc_uids = bfd_df['fc_uid'].to_pandas().tolist()
    else:
        fc_uids = bfd_df['fc_uid'].tolist()

    output_df = pd.DataFrame({
        'fc_uid': fc_uids,
        'director_track': [director_tracks.get(uid, config.DEFAULT_DIRECTOR_TRACK) for uid in fc_uids],
        'cast_track': [cast_tracks.get(uid, config.DEFAULT_CAST_TRACK) for uid in fc_uids],
    })

    # Add combined track score (weighted average)
    output_df['talent_track_combined'] = (
        output_df['director_track'] * 0.4 +
        output_df['cast_track'] * 0.6
    )

    # Save output
    print(f"\nSaving to {output_path}...")
    output_df.to_parquet(output_path, index=False)

    # Summary
    print("\n" + "=" * 70)
    print("        COMPUTATION COMPLETE")
    print("=" * 70)
    print(f"  Total titles:     {len(output_df):,}")
    print(f"  Director tracks:  mean={output_df['director_track'].mean():.3f}, "
          f"std={output_df['director_track'].std():.3f}")
    print(f"  Cast tracks:      mean={output_df['cast_track'].mean():.3f}, "
          f"std={output_df['cast_track'].std():.3f}")
    print(f"  Combined tracks:  mean={output_df['talent_track_combined'].mean():.3f}")
    print(f"  Output:           {output_path}")
    print("=" * 70)

    return output_df


def create_credits_from_bfd(bfd_df, config: TalentTrackConfig) -> pd.DataFrame:
    """
    Create synthetic credits from BFD cast_data column if no credits file exists.
    This is a fallback for when Talent integration hasn't been run.
    """
    print("  Creating synthetic credits from BFD cast_data...")

    # Convert to pandas
    if GPU_AVAILABLE:
        bfd_pd = bfd_df.to_pandas()
    else:
        bfd_pd = bfd_df

    credits_records = []

    # Check if cast_data column exists
    if 'cast_data' not in bfd_pd.columns:
        print("    WARNING: No cast_data column in BFD, returning empty credits")
        return pd.DataFrame(columns=['fc_uid', 'person_id', 'role_type', 'billing_order'])

    for _, row in bfd_pd.iterrows():
        fc_uid = row['fc_uid']
        cast_data = row.get('cast_data', None)

        if pd.isna(cast_data) or not cast_data:
            continue

        try:
            # Parse cast_data (assuming it's JSON or comma-separated)
            if isinstance(cast_data, str):
                if cast_data.startswith('['):
                    import json
                    cast_list = json.loads(cast_data)
                else:
                    cast_list = [c.strip() for c in cast_data.split(',')]
            else:
                continue

            # Create credit records
            for i, cast_member in enumerate(cast_list[:10]):  # Top 10 only
                if isinstance(cast_member, dict):
                    person_name = cast_member.get('name', cast_member.get('actor', ''))
                    person_id = cast_member.get('id', f"synthetic_{hash(person_name) % 10000000}")
                else:
                    person_name = str(cast_member)
                    person_id = f"synthetic_{hash(person_name) % 10000000}"

                credits_records.append({
                    'fc_uid': fc_uid,
                    'person_id': str(person_id),
                    'person_name': person_name,
                    'role_type': 'cast',
                    'billing_order': i + 1,
                })
        except Exception as e:
            continue

    credits_df = pd.DataFrame(credits_records)
    print(f"    Created {len(credits_df):,} synthetic credits")

    return credits_df


# =============================================================================
# CLI ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Compute Talent Track Records')
    parser.add_argument('--bfd', help='Path to BFD parquet')
    parser.add_argument('--credits', help='Path to credits parquet')
    parser.add_argument('--output', help='Output path for cache')
    parser.add_argument('--decay', type=float, default=0.6, help='EWMA decay factor')

    args = parser.parse_args()

    config = TalentTrackConfig()

    if args.bfd:
        config.BFD_PATH = args.bfd
        config.BFD_PATH_WIN = args.bfd
    if args.credits:
        config.CREDITS_PATH = args.credits
        config.CREDITS_PATH_WIN = args.credits
    if args.output:
        config.OUTPUT_PATH = args.output
        config.OUTPUT_PATH_WIN = args.output
    if args.decay:
        config.DECAY_FACTOR = args.decay

    result = compute_all_tracks(config)

    if result is not None:
        print(f"\nSuccess! Talent track cache saved.")
    else:
        print("\nFailed to compute talent tracks.")
        sys.exit(1)
