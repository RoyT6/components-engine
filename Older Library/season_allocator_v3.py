#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                     SEASON ALLOCATOR ENGINE v3.1                              ║
║        Viewer Behavior Model + Ratingraph Trend Integration                  ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  Part of ALGO 65.2 Suite - TV Show Season View Allocation                    ║
║  Uses behavioral modeling + trend data to distribute views across seasons    ║
║  Created: 2026-01-08 | Updated: 2026-01-08 (Trend Integration)              ║
╚══════════════════════════════════════════════════════════════════════════════╝

SEASON ALLOCATOR Core Equations:
- Continuation = Base × Rating_Factor × Trend_Boost (newest season only)
- Acquired = Base × Flow_Rate^(seasons_from_S1) × Trend_Boost
- Rewatcher = Base × Decay^(seasons_back) × Rating_Boost × Trend_Boost
- Total_Allocation = (Continuation + Acquired + Rewatcher) / Σ(weights)

TREND INTEGRATION (from ratingraph.com):
- Trend scores range 1-25000 (higher = more trending)
- Trend_Boost = 1 + TREND_INFLUENCE × log10(trend_score)
- Trending shows get up to 2x weight boost
"""

import os
import sys
import re
import json
import warnings
from datetime import datetime

# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 1: CRITICAL ENVIRONMENT SETUP (DO NOT MODIFY)
# ═══════════════════════════════════════════════════════════════════════════════
os.environ['LD_LIBRARY_PATH'] = '/usr/lib/wsl/lib:' + os.environ.get('LD_LIBRARY_PATH', '')
os.environ['NUMBA_CUDA_USE_NVIDIA_BINDING'] = '1'
os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['CUDF_SPILL'] = 'on'

warnings.filterwarnings('ignore')

# Global state
GPU_ENABLED = False
cudf = None
cupy = None
pd = None
np = None

# Status file for dashboard integration
STATUS_FILE = "/mnt/c/Users/RoyT6/Downloads/ALGO Engine/season_allocator_status.json"


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 2: BEHAVIOR MODEL PARAMETERS
# ═══════════════════════════════════════════════════════════════════════════════

# Viewer Behavior Percentages (sum to 1.0)
CONTINUATION_BASE = 0.40  # 40% are loyal fans watching newest season
ACQUIRED_BASE = 0.35      # 35% are new viewers starting from S1
REWATCHER_BASE = 0.25     # 25% are rewatchers going back to earlier seasons

# Flow and Decay Rates
ACQUIRED_FLOW_RATE = 0.70  # 70% of S1 viewers continue to S2, etc.
REWATCHER_DECAY = 0.50     # Each older season gets 50% of previous

# Rating Influence
RATING_INFLUENCE = 0.30    # 30% influence from rating differential

# Trend Influence (from ratingraph.com)
TREND_INFLUENCE = 0.25     # How much trend score affects allocation (0.25 = up to 2x boost)
TREND_DATA_PATH = "/mnt/c/Users/RoyT6/Downloads/ALGO Engine/ratingraph_top1000_shows_20260108_130220.parquet"

# Platform suffixes to clean from titles
PLATFORM_SUFFIXES = [
    'HBO', 'HBO Max', 'Netflix', 'Amazon', 'Prime Video', 'Hulu', 'Disney+',
    'Apple TV+', 'Peacock', 'Paramount+', 'Fox', 'ABC', 'CBS', 'NBC', 'AMC',
    'Showtime', 'Acorn TV', 'Channel 4', 'Channel 5', 'BBC', 'ITV', 'Sky',
    'One', 'Two', 'Three', 'AXN', 'Syndication', 'FX', 'Starz', 'BritBox',
]

# Period year mapping
PERIOD_YEAR_MAP = {
    'q1_2023': 2023, 'q2_2023': 2023, 'q3_2023': 2023, 'q4_2023': 2023,
    'h1_2023': 2023, 'h2_2023': 2023,
    'q1_2024': 2024, 'q2_2024': 2024, 'q3_2024': 2024, 'q4_2024': 2024,
    'h1_2024': 2024, 'h2_2024': 2024,
    'q1_2025': 2025, 'q2_2025': 2025, 'q3_2025': 2025, 'q4_2025': 2025,
    'h1_2025': 2025, 'h2_2025': 2025,
}


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 3: GPU INITIALIZATION
# ═══════════════════════════════════════════════════════════════════════════════

def initialize_gpu():
    """Initialize GPU with strict verification"""
    global cudf, cupy, pd, np, GPU_ENABLED

    print("\n" + "═" * 70)
    print("║" + " " * 15 + "SEASON ALLOCATOR GPU INIT" + " " * 26 + "║")
    print("═" * 70)

    try:
        import pandas as _pd
        import numpy as _np
        pd = _pd
        np = _np

        # CuPy FIRST
        import cupy as cp
        cupy = cp
        _ = cp.cuda.Device(0).compute_capability

        # cuDF AFTER
        import cudf as cf
        cudf = cf

        mem_free, mem_total = cp.cuda.runtime.memGetInfo()
        print(f"  ✓ GPU: {mem_free/1e9:.1f}GB free / {mem_total/1e9:.1f}GB total")
        print(f"  ✓ cuDF: {cf.__version__}")
        print("═" * 70)

        GPU_ENABLED = True
        return True

    except Exception as e:
        print(f"  ✗ GPU INIT FAILED: {e}")
        print("  Falling back to CPU (pandas only)")
        import pandas as _pd
        import numpy as _np
        pd = _pd
        np = _np
        GPU_ENABLED = False
        return False


def check_gpu_memory():
    if GPU_ENABLED:
        mem_free, mem_total = cupy.cuda.runtime.memGetInfo()
        print(f"  GPU: {(mem_total-mem_free)/1e9:.2f}GB used / {mem_total/1e9:.1f}GB total")


def clear_gpu_memory():
    if GPU_ENABLED:
        import gc
        gc.collect()
        cupy.get_default_memory_pool().free_all_blocks()


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 4: STATUS REPORTING (Dashboard Integration)
# ═══════════════════════════════════════════════════════════════════════════════

def update_status(stage, progress=0, behavior_stats=None, log_message=None, complete=False, error=None):
    """Update status file for dashboard"""
    status = {
        "running": not complete and error is None,
        "complete": complete,
        "error": error,
        "stage": stage,
        "progress": progress,
        "timestamp": datetime.now().isoformat(),
        "behavior_params": {
            "continuation_base": CONTINUATION_BASE,
            "acquired_base": ACQUIRED_BASE,
            "rewatcher_base": REWATCHER_BASE,
            "acquired_flow_rate": ACQUIRED_FLOW_RATE,
            "rewatcher_decay": REWATCHER_DECAY
        }
    }

    if behavior_stats:
        status["behavior_stats"] = behavior_stats

    if log_message:
        # Append to existing log
        try:
            with open(STATUS_FILE, 'r') as f:
                existing = json.load(f)
                existing_log = existing.get("log", [])
        except:
            existing_log = []

        existing_log.append(f"[{datetime.now().strftime('%H:%M:%S')}] {log_message}")
        status["log"] = existing_log[-20:]  # Keep last 20 entries

    try:
        with open(STATUS_FILE, 'w') as f:
            json.dump(status, f, indent=2)
    except Exception as e:
        print(f"  Warning: Could not write status file: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 5: HELPER FUNCTIONS
# ═══════════════════════════════════════════════════════════════════════════════

def clean_title(title):
    """Clean ViewerDBX title by removing platform suffixes"""
    if pd.isna(title):
        return ''
    title = str(title).strip()
    for suffix in sorted(PLATFORM_SUFFIXES, key=len, reverse=True):
        pattern = r'\s*' + re.escape(suffix) + r'\s*$'
        title = re.sub(pattern, '', title, flags=re.IGNORECASE)
    return title.strip().lower()


def load_trend_data():
    """
    Load ratingraph trend data for trend-based allocation boosting.

    Returns:
        DataFrame with columns: title_normalized, trend, rg_rating, rg_votes
        or None if file not found
    """
    try:
        if not os.path.exists(TREND_DATA_PATH):
            print(f"  ⚠ Trend data not found: {TREND_DATA_PATH}")
            return None

        trend_df = pd.read_parquet(TREND_DATA_PATH)
        print(f"  ✓ Loaded {len(trend_df):,} shows from ratingraph")

        # Normalize titles for matching
        trend_df['title_normalized'] = trend_df['title'].apply(
            lambda x: str(x).strip().lower() if pd.notna(x) else ''
        )

        # Keep relevant columns
        trend_df = trend_df[['title_normalized', 'trend', 'rating', 'total_votes', 'genres']].copy()
        trend_df = trend_df.rename(columns={
            'rating': 'rg_rating',
            'total_votes': 'rg_votes'
        })

        # Log trend score for normalization (1-25000 → 0-4.4)
        trend_df['trend_log'] = np.log10(trend_df['trend'].clip(lower=1))

        # Calculate trend boost: 1 + TREND_INFLUENCE * log10(trend)
        # Max boost at trend=25000: 1 + 0.25 * 4.4 ≈ 2.1x
        trend_df['trend_boost'] = 1.0 + TREND_INFLUENCE * trend_df['trend_log']
        trend_df['trend_boost'] = trend_df['trend_boost'].clip(1.0, 2.5)  # Cap at 2.5x

        print(f"    Trend range: {trend_df['trend'].min():.0f} - {trend_df['trend'].max():.0f}")
        print(f"    Boost range: {trend_df['trend_boost'].min():.2f}x - {trend_df['trend_boost'].max():.2f}x")

        return trend_df

    except Exception as e:
        print(f"  ⚠ Error loading trend data: {e}")
        return None


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 6: BEHAVIOR MODEL (Core Algorithm)
# ═══════════════════════════════════════════════════════════════════════════════

def calculate_behavior_weights_vectorized(seasons_df, period_year, trend_df=None):
    """
    Calculate viewer behavior weights for all seasons.

    Args:
        seasons_df: DataFrame with TV season data
        period_year: Year for filtering eligible seasons
        trend_df: Optional DataFrame with trend boost data from ratingraph

    Returns DataFrame with columns:
    - continuation: Weight for loyal fans (newest season only)
    - acquired: Weight for new viewers (flows from S1)
    - rewatcher: Weight for viewers revisiting old seasons
    - trend_boost: Multiplier from ratingraph trend score
    - weight_pct: Normalized total weight
    """
    eligible = seasons_df[seasons_df['start_year'] <= period_year].copy()
    if len(eligible) == 0:
        return None, 0

    # Get newest season per title
    newest = eligible.groupby('title_normalized')['season_number'].transform('max')
    eligible['newest_season'] = newest
    eligible['seasons_from_newest'] = eligible['newest_season'] - eligible['season_number']
    eligible['seasons_from_first'] = eligible['season_number'] - 1

    # Season count per show
    season_counts = eligible.groupby('title_normalized')['season_number'].transform('count')
    eligible['n_seasons'] = season_counts

    # ─── TREND BOOST INTEGRATION ───
    # Merge trend data BEFORE calculating rating factor (to maintain index alignment)
    if trend_df is not None and len(trend_df) > 0:
        trend_cols = trend_df[['title_normalized', 'trend_boost', 'trend', 'rg_rating']].drop_duplicates('title_normalized')
        eligible = eligible.merge(trend_cols, on='title_normalized', how='left')
        eligible['trend_boost'] = eligible['trend_boost'].fillna(1.0)  # No boost for unmatched
        eligible['trend'] = eligible['trend'].fillna(0)
        eligible['rg_rating'] = eligible['rg_rating'].fillna(0)
        n_with_trend = (eligible['trend'] > 0).sum()
    else:
        eligible['trend_boost'] = 1.0
        eligible['trend'] = 0.0
        eligible['rg_rating'] = 0.0
        n_with_trend = 0

    # Rating factor (calculated AFTER merge to ensure alignment)
    show_avg = eligible.groupby('title_normalized')['imdb_rating'].transform('mean')
    show_avg = show_avg.replace(0, 8.0)
    eligible['show_avg_rating'] = show_avg
    rating_factor = 1.0 + RATING_INFLUENCE * ((show_avg - 8.0) / 2.0)
    rating_factor = rating_factor.clip(0.5, 1.5)
    eligible['rating_factor'] = rating_factor

    # CONTINUATION: Only newest season (with trend boost)
    eligible['continuation'] = np.where(
        eligible['seasons_from_newest'] == 0,
        CONTINUATION_BASE * eligible['rating_factor'] * eligible['trend_boost'],
        0.0
    )

    # ACQUIRED: Flow from S1 (with trend boost)
    eligible['acquired'] = np.where(
        eligible['n_seasons'] == 1,
        ACQUIRED_BASE * eligible['trend_boost'],
        ACQUIRED_BASE * (ACQUIRED_FLOW_RATE ** eligible['seasons_from_first']) * eligible['trend_boost']
    )

    # REWATCHER: Older seasons only (with trend boost)
    season_rating = eligible['imdb_rating'].copy()
    season_rating = np.where(season_rating == 0, eligible['show_avg_rating'], season_rating)
    rating_boost = season_rating / eligible['show_avg_rating']
    rating_boost = np.nan_to_num(rating_boost, nan=1.0)

    eligible['rewatcher'] = np.where(
        eligible['seasons_from_newest'] > 0,
        REWATCHER_BASE * (REWATCHER_DECAY ** (eligible['seasons_from_newest'] - 1)) * rating_boost * eligible['trend_boost'],
        0.0
    )

    # Total and normalize
    eligible['total_weight'] = eligible['continuation'] + eligible['acquired'] + eligible['rewatcher']

    # Group normalize
    weight_sums = eligible.groupby('title_normalized')['total_weight'].transform('sum')
    eligible['weight_pct'] = eligible['total_weight'] / weight_sums
    eligible['cont_pct'] = eligible['continuation'] / weight_sums
    eligible['acq_pct'] = eligible['acquired'] / weight_sums
    eligible['rew_pct'] = eligible['rewatcher'] / weight_sums

    return eligible, n_with_trend


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 7: MAIN PROCESSING
# ═══════════════════════════════════════════════════════════════════════════════

def allocate_views(seasons_path, views_path, output_path):
    """
    Main allocation function.

    Args:
        seasons_path: Path to TV seasons CSV
        views_path: Path to ViewerDBX parquet
        output_path: Path to save output parquet
    """
    print("\n" + "═" * 70)
    print("║" + " " * 15 + "SEASON ALLOCATOR v3 ENGINE" + " " * 25 + "║")
    print("║" + " " * 10 + "Continuation | Acquired | Rewatcher Model" + " " * 15 + "║")
    print("═" * 70)

    update_status("Initializing", progress=0, log_message="Starting Season Allocator v3")

    # ─── LOAD SEASONS ───
    print("\n[1/5] Loading seasons data...")
    update_status("Loading seasons", progress=10, log_message="Loading TV seasons database")

    seasons_df = pd.read_csv(seasons_path, usecols=[
        'fc_uid', 'imdb_id', 'title', 'season_number',
        'max_seasons', 'start_year', 'season_episodes', 'imdb_rating'
    ])
    seasons_df = seasons_df.rename(columns={'fc_uid': 'season_id'})
    print(f"  ✓ Loaded {len(seasons_df):,} seasons")

    seasons_df['title_normalized'] = seasons_df['title'].apply(lambda x: str(x).strip().lower() if pd.notna(x) else '')
    seasons_df['start_year'] = pd.to_numeric(seasons_df['start_year'], errors='coerce').fillna(1900).astype('int32')
    seasons_df['season_number'] = pd.to_numeric(seasons_df['season_number'], errors='coerce').fillna(1).astype('int32')
    seasons_df['imdb_rating'] = pd.to_numeric(seasons_df['imdb_rating'], errors='coerce').fillna(0)
    seasons_df = seasons_df[seasons_df['start_year'] > 1900]
    print(f"  ✓ Valid seasons: {len(seasons_df):,}")

    # ─── LOAD VIEWS ───
    print("\n[2/5] Loading views data...")
    update_status("Loading views", progress=20, log_message="Loading ViewerDBX views data")

    if GPU_ENABLED:
        views_df = cudf.read_parquet(views_path).to_pandas()
        print("  ✓ Loaded with GPU")
    else:
        import pyarrow.parquet as pq
        views_df = pq.read_table(views_path).to_pandas()
        print("  ✓ Loaded with CPU")
    print(f"  ✓ {len(views_df):,} view records")

    # ─── CLEAN TITLES ───
    print("\n[3/6] Cleaning titles...")
    update_status("Processing", progress=25, log_message="Cleaning and normalizing titles")
    views_df['title_cleaned'] = views_df['title'].apply(clean_title)

    # Get view columns
    view_cols = [c for c in views_df.columns if ('views_' in c or 'viewed_hours_' in c) and '_global' in c]
    period_cols = []
    for col in view_cols:
        period_key = col.replace('views_', '').replace('viewed_hours_', '').replace('_global', '')
        if period_key in PERIOD_YEAR_MAP:
            period_cols.append((col, period_key, PERIOD_YEAR_MAP[period_key]))
    print(f"  ✓ {len(period_cols)} period columns to process")

    # ─── LOAD TREND DATA ───
    print("\n[4/6] Loading ratingraph trend data...")
    update_status("Loading trends", progress=30, log_message="Loading ratingraph trend data")
    trend_df = load_trend_data()
    if trend_df is not None:
        print(f"  ✓ Trend data ready ({len(trend_df):,} shows)")
    else:
        print("  ⚠ Proceeding without trend data")

    # ─── ALLOCATE ───
    print("\n[5/6] Allocating views with behavior + trend model...")
    all_results = []
    total_periods = len(period_cols)
    total_trend_matches = 0

    for i, (col, period_key, period_year) in enumerate(period_cols):
        progress = 35 + int((i / total_periods) * 45)
        update_status(f"Allocating {period_key}", progress=progress,
                      log_message=f"Processing {col}")
        print(f"\n  {col}:")

        # Get views by title
        period_views = views_df[['title_cleaned', col]].copy()
        period_views = period_views[period_views[col].notna() & (period_views[col] > 0)]
        period_views = period_views.groupby('title_cleaned')[col].sum().reset_index()
        period_views.columns = ['title_normalized', 'period_views']

        if len(period_views) == 0:
            print(f"    ⚠ No views")
            continue

        # Calculate weights (with trend boost)
        result = calculate_behavior_weights_vectorized(seasons_df, period_year, trend_df)
        if result is None:
            continue
        weights, n_trend = result
        total_trend_matches += n_trend

        # Join with views
        merged = weights.merge(period_views, on='title_normalized', how='inner')

        if len(merged) == 0:
            print(f"    ⚠ No matches")
            continue

        # Calculate allocations
        merged[f'allocated_{col}'] = merged['period_views'] * merged['weight_pct']
        merged[f'continuation_{col}'] = merged['period_views'] * merged['cont_pct']
        merged[f'acquired_{col}'] = merged['period_views'] * merged['acq_pct']
        merged[f'rewatcher_{col}'] = merged['period_views'] * merged['rew_pct']

        # Stats
        total_in = period_views['period_views'].sum()
        total_out = merged[f'allocated_{col}'].sum()
        n_shows = merged['title_normalized'].nunique()
        n_trending = (merged['trend'] > 0).sum()

        print(f"    ✓ Shows: {n_shows:,} | Trending: {n_trending:,} | Views: {total_in:,.0f} → {total_out:,.0f}")

        # Keep results (include trend columns)
        result_cols = ['season_id', 'imdb_id', 'title', 'season_number', 'max_seasons',
                       'start_year', 'imdb_rating', 'trend', 'trend_boost', 'rg_rating',
                       f'allocated_{col}', f'continuation_{col}', f'acquired_{col}', f'rewatcher_{col}']
        all_results.append(merged[result_cols])

    # ─── MERGE ───
    print("\n[6/6] Merging results...")
    update_status("Merging", progress=85, log_message="Combining all period allocations")

    if not all_results:
        update_status("Error", error="No allocations generated")
        return None

    final = all_results[0]
    for df in all_results[1:]:
        new_cols = [c for c in df.columns if c.startswith('allocated_') or
                    c.startswith('continuation_') or c.startswith('acquired_') or
                    c.startswith('rewatcher_')]
        final = final.merge(df[['season_id'] + new_cols], on='season_id', how='outer')

    # Keep max trend values (in case of duplicates)
    if 'trend' in final.columns:
        final['trend'] = final.groupby('season_id')['trend'].transform('max')
        final['trend_boost'] = final.groupby('season_id')['trend_boost'].transform('max')
        final['rg_rating'] = final.groupby('season_id')['rg_rating'].transform('max')

    # Fill NaN with 0
    num_cols = final.select_dtypes(include=[np.number]).columns
    final[num_cols] = final[num_cols].fillna(0)

    # Calculate totals
    alloc_cols = [c for c in final.columns if c.startswith('allocated_')]
    cont_cols = [c for c in final.columns if c.startswith('continuation_')]
    acqu_cols = [c for c in final.columns if c.startswith('acquired_')]
    rewt_cols = [c for c in final.columns if c.startswith('rewatcher_')]

    final['total_allocated'] = final[alloc_cols].sum(axis=1)
    final['total_continuation'] = final[cont_cols].sum(axis=1)
    final['total_acquired'] = final[acqu_cols].sum(axis=1)
    final['total_rewatcher'] = final[rewt_cols].sum(axis=1)

    final = final.sort_values('total_allocated', ascending=False)

    print(f"  ✓ Final: {len(final):,} seasons")

    # ─── SAVE ───
    final.to_parquet(output_path, compression='snappy', index=False)
    print(f"  ✓ Saved: {output_path}")

    # ─── STATS ───
    tc = final['total_continuation'].sum()
    ta = final['total_acquired'].sum()
    tr = final['total_rewatcher'].sum()
    total = tc + ta + tr

    # Trend stats
    n_with_trend = (final['trend'] > 0).sum() if 'trend' in final.columns else 0
    avg_boost = final[final['trend'] > 0]['trend_boost'].mean() if n_with_trend > 0 else 1.0

    behavior_stats = {
        "total_seasons": len(final),
        "total_shows": int(final['title'].nunique()),
        "total_views_allocated": float(total),
        "continuation_views": float(tc),
        "continuation_pct": float(tc/total*100),
        "acquired_views": float(ta),
        "acquired_pct": float(ta/total*100),
        "rewatcher_views": float(tr),
        "rewatcher_pct": float(tr/total*100),
        "trending_seasons": int(n_with_trend),
        "avg_trend_boost": float(avg_boost)
    }

    print("\n" + "═" * 70)
    print("║" + " " * 12 + "ALLOCATION COMPLETE (v3.1 + Trend)" + " " * 19 + "║")
    print("═" * 70)
    print(f"\n  Continuation: {tc:,.0f} ({tc/total*100:.1f}%)")
    print(f"  Acquired:     {ta:,.0f} ({ta/total*100:.1f}%)")
    print(f"  Rewatcher:    {tr:,.0f} ({tr/total*100:.1f}%)")
    print(f"  TOTAL:        {total:,.0f}")
    print(f"\n  Trending seasons: {n_with_trend:,} (avg boost: {avg_boost:.2f}x)")

    update_status("Complete", progress=100, behavior_stats=behavior_stats,
                  log_message=f"Allocated {total:,.0f} views to {len(final):,} seasons",
                  complete=True)

    return final


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 8: ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    """Main entry point"""
    # Default paths
    seasons_path = '/mnt/c/Users/RoyT6/Downloads/Master IMDB TV Database with Seasons.csv'
    views_path = '/mnt/c/Users/RoyT6/Downloads/ViewerDBX_TrueViews_v1.parquet'
    output_path = '/mnt/c/Users/RoyT6/Downloads/SeasonAllocated_Views_v3.parquet'

    return allocate_views(seasons_path, views_path, output_path)


if __name__ == "__main__":
    initialize_gpu()

    try:
        result = main()
        if result is not None:
            print("\n  ✓ Season Allocator completed successfully")
            sys.exit(0)
        else:
            print("\n  ✗ Season Allocator failed")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ FATAL ERROR: {e}")
        update_status("Error", error=str(e))
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        clear_gpu_memory()
        print("\n  ✓ GPU memory cleared")
