"""
SOCIAL_SIGNAL_COLLECTOR.py
FC-ALGO-80 Social Signal Collection Pipeline

Collects multi-platform social data from Instagram Statistics API (RapidAPI)
Covers: Instagram, Twitter/X, TikTok, YouTube, Facebook, Telegram

Run Schedule:
- Daily at 02:00 UTC for trending data
- Weekly (Sundays 03:00 UTC) for talent metrics

Author: Framecore Inc.
Version: 1.0.0
Date: 2026-01-12
"""

import http.client
import json
import ssl
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
import urllib.parse

# Try to import pandas/cudf for parquet handling
try:
    import cudf as pd
    GPU_MODE = True
except ImportError:
    import pandas as pd
    GPU_MODE = False

# =============================================================================
# CONFIGURATION
# =============================================================================

API_HOST = "instagram-statistics-api.p.rapidapi.com"
API_KEY = "2e5f1ffd8dmsh65f83d24ed46b1cp18bd77jsn16c55b9c022f"

HEADERS = {
    'x-rapidapi-key': API_KEY,
    'x-rapidapi-host': API_HOST
}

# Paths
SOCIAL_SIGNALS_DIR = Path(__file__).parent
COMPONENTS_DIR = SOCIAL_SIGNALS_DIR.parent
ABSTRACT_DATA_DIR = COMPONENTS_DIR.parent / "Abstract Data"

# Output files
OUTPUT_FILES = {
    'talent_metrics': SOCIAL_SIGNALS_DIR / 'social_talent_metrics.parquet',
    'title_metrics': SOCIAL_SIGNALS_DIR / 'social_title_metrics.parquet',
    'trending_daily': SOCIAL_SIGNALS_DIR / 'social_trending_daily.parquet',
    'sentiment_index': SOCIAL_SIGNALS_DIR / 'social_sentiment_index.parquet'
}

# Platform weights from config
PLATFORM_WEIGHTS = {
    'tiktok': 0.30,
    'instagram': 0.25,
    'twitter': 0.20,
    'youtube': 0.15,
    'facebook': 0.07,
    'telegram': 0.03
}

# Regions to track
PRIORITY_REGIONS = [
    'united-states', 'united-kingdom', 'canada', 'australia',
    'germany', 'france', 'india', 'brazil', 'japan', 'south-korea',
    'mexico', 'spain', 'italy', 'netherlands', 'sweden', 'singapore'
]

# Rate limiting
REQUESTS_PER_SECOND = 5
REQUEST_DELAY = 1.0 / REQUESTS_PER_SECOND


# =============================================================================
# API CLIENT
# =============================================================================

class SocialAPIClient:
    """Client for Instagram Statistics API (multi-platform)."""

    def __init__(self, api_key: str = API_KEY, api_host: str = API_HOST):
        self.api_key = api_key
        self.api_host = api_host
        self.headers = {
            'x-rapidapi-key': api_key,
            'x-rapidapi-host': api_host
        }
        self.request_count = 0
        self.last_request_time = 0

    def _rate_limit(self):
        """Enforce rate limiting."""
        elapsed = time.time() - self.last_request_time
        if elapsed < REQUEST_DELAY:
            time.sleep(REQUEST_DELAY - elapsed)
        self.last_request_time = time.time()

    def _make_request(self, path: str, max_retries: int = 3) -> Optional[dict]:
        """Make API request with retry logic."""
        self._rate_limit()

        for attempt in range(max_retries):
            try:
                # Create SSL context
                context = ssl.create_default_context()
                conn = http.client.HTTPSConnection(self.api_host, context=context)

                conn.request("GET", path, headers=self.headers)
                res = conn.getresponse()

                if res.status == 200:
                    data = json.loads(res.read().decode("utf-8"))
                    self.request_count += 1
                    conn.close()
                    return data

                elif res.status == 429:  # Rate limit
                    wait_time = 60 * (2 ** attempt)
                    print(f"Rate limited. Waiting {wait_time}s...")
                    time.sleep(wait_time)

                else:
                    print(f"API error: {res.status} - {res.read().decode('utf-8')[:200]}")
                    conn.close()
                    return None

            except Exception as e:
                print(f"Request error (attempt {attempt+1}): {e}")
                if attempt < max_retries - 1:
                    time.sleep(5)

        return None

    def search_accounts(self,
                       location: str = 'united-states',
                       social_types: str = 'INST,FB,TW,YTB,TIKTOK',
                       page: int = 1,
                       per_page: int = 50,
                       sort: str = '-score') -> Optional[dict]:
        """
        Search for accounts by location and platform.

        Args:
            location: Country slug (e.g., 'united-states')
            social_types: Comma-separated platform codes
            page: Page number
            per_page: Results per page (max 100)
            sort: Sort field (-score, -followers)

        Returns:
            API response dict or None
        """
        path = f"/search?page={page}&perPage={per_page}&sort={sort}"
        path += f"&locations={urllib.parse.quote(location)}"
        path += f"&socialTypes={urllib.parse.quote(social_types)}"
        path += "&trackTotal=true"

        return self._make_request(path)

    def get_account_statistics(self, platform: str, account_id: str) -> Optional[dict]:
        """
        Get detailed statistics for an account.

        Args:
            platform: Platform code (INST, TW, FB, YTB, TIKTOK)
            account_id: Platform-specific account ID

        Returns:
            Account statistics dict or None
        """
        cid = f"{platform}:{account_id}"
        path = f"/statistics/activity?cid={urllib.parse.quote(cid)}"

        return self._make_request(path)

    def get_audience_demographics(self, platform: str, account_id: str) -> Optional[dict]:
        """
        Get audience demographics for an account.

        Args:
            platform: Platform code
            account_id: Platform-specific account ID

        Returns:
            Demographics dict or None
        """
        cid = f"{platform}:{account_id}"
        path = f"/demographics?cid={urllib.parse.quote(cid)}"

        return self._make_request(path)

    def get_follower_history(self, platform: str, account_id: str, days: int = 30) -> Optional[dict]:
        """
        Get historical follower data.

        Args:
            platform: Platform code
            account_id: Platform-specific account ID
            days: Lookback period (7, 30, 90)

        Returns:
            History dict or None
        """
        cid = f"{platform}:{account_id}"
        path = f"/history/followers?cid={urllib.parse.quote(cid)}&days={days}"

        return self._make_request(path)


# =============================================================================
# DATA COLLECTORS
# =============================================================================

def collect_trending_by_region(client: SocialAPIClient,
                               regions: list = PRIORITY_REGIONS,
                               per_region: int = 50) -> list:
    """
    Collect trending topics/accounts across regions.

    Args:
        client: API client
        regions: List of region slugs
        per_region: Number of results per region

    Returns:
        List of trend dictionaries
    """
    results = []
    fetch_date = datetime.now().date().isoformat()

    for region in regions:
        print(f"  Fetching trends for {region}...")

        # Fetch from multiple platforms
        for platform, social_type in [
            ('instagram', 'INST'),
            ('twitter', 'TW'),
            ('tiktok', 'TIKTOK'),
            ('youtube', 'YTB'),
            ('facebook', 'FB')
        ]:
            data = client.search_accounts(
                location=region,
                social_types=social_type,
                per_page=min(per_region, 50)
            )

            if data and 'items' in data:
                for rank, item in enumerate(data['items'][:per_region], 1):
                    results.append({
                        'fetch_date': fetch_date,
                        'platform': platform,
                        'region': region,
                        'trend_rank': rank,
                        'trend_name': item.get('username') or item.get('title') or item.get('name'),
                        'volume': item.get('followers') or item.get('views') or 0,
                        'engagement_rate': item.get('engagement_rate') or 0,
                        'quality_score': item.get('quality_score') or 0,
                        'fc_uid': None,  # To be matched later
                        'is_streaming_related': False,
                        'streaming_relevance': 0.0
                    })

    print(f"  Collected {len(results)} trending items")
    return results


def collect_talent_metrics(client: SocialAPIClient,
                          talent_list: list,
                          max_per_run: int = 1000) -> list:
    """
    Collect social metrics for cast/talent.

    Args:
        client: API client
        talent_list: List of dicts with person_id, name, instagram_handle, etc.
        max_per_run: Maximum people to process per run

    Returns:
        List of talent metric dictionaries
    """
    results = []
    fetch_date = datetime.now().date().isoformat()

    for i, person in enumerate(talent_list[:max_per_run]):
        if i % 100 == 0:
            print(f"  Processing talent {i+1}/{min(len(talent_list), max_per_run)}...")

        metrics = {
            'person_id': person.get('person_id') or person.get('imdb_id'),
            'person_name': person.get('name'),
            'fetch_date': fetch_date,
            'instagram_followers': 0,
            'instagram_engagement_rate': 0.0,
            'instagram_quality_score': 0.0,
            'twitter_followers': 0,
            'twitter_engagement_rate': 0.0,
            'tiktok_followers': 0,
            'tiktok_engagement_rate': 0.0,
            'youtube_subscribers': 0,
            'total_social_reach': 0,
            'fake_follower_pct': 0.0,
            'audience_age_primary': None,
            'audience_gender_m_pct': 50.0,
            'audience_top_countries': None
        }

        # Instagram
        if person.get('instagram_handle'):
            ig_data = client.get_account_statistics('INST', person['instagram_handle'])
            if ig_data:
                metrics['instagram_followers'] = ig_data.get('followers', 0)
                metrics['instagram_engagement_rate'] = ig_data.get('engagement_rate', 0)
                metrics['instagram_quality_score'] = ig_data.get('quality_score', 0)
                metrics['fake_follower_pct'] = ig_data.get('fake_followers_pct', 0)

        # Twitter
        if person.get('twitter_handle'):
            tw_data = client.get_account_statistics('TW', person['twitter_handle'])
            if tw_data:
                metrics['twitter_followers'] = tw_data.get('followers', 0)
                metrics['twitter_engagement_rate'] = tw_data.get('engagement_rate', 0)

        # TikTok
        if person.get('tiktok_handle'):
            tt_data = client.get_account_statistics('TIKTOK', person['tiktok_handle'])
            if tt_data:
                metrics['tiktok_followers'] = tt_data.get('followers', 0)
                metrics['tiktok_engagement_rate'] = tt_data.get('engagement_rate', 0)

        # YouTube
        if person.get('youtube_channel'):
            yt_data = client.get_account_statistics('YTB', person['youtube_channel'])
            if yt_data:
                metrics['youtube_subscribers'] = yt_data.get('subscribers', 0)

        # Calculate total reach
        metrics['total_social_reach'] = (
            metrics['instagram_followers'] +
            metrics['twitter_followers'] +
            metrics['tiktok_followers'] +
            metrics['youtube_subscribers']
        )

        results.append(metrics)

    print(f"  Collected metrics for {len(results)} talent")
    return results


def match_trends_to_titles(trends: list, title_lookup: dict) -> list:
    """
    Match trending topics to fc_uid titles.

    Args:
        trends: List of trend dictionaries
        title_lookup: Dict of {fc_uid: title_name}

    Returns:
        Updated trends with fc_uid matches
    """
    import re

    # Create lowercase lookup
    title_lower = {k: v.lower() for k, v in title_lookup.items()}

    # Common streaming keywords
    streaming_keywords = [
        'netflix', 'prime', 'disney', 'hbo', 'hulu', 'apple tv',
        'streaming', 'binge', 'watch', 'series', 'season', 'episode',
        'finale', 'premiere', 'trailer'
    ]

    for trend in trends:
        name = (trend.get('trend_name') or '').lower()

        # Check for streaming keywords
        has_streaming_keyword = any(kw in name for kw in streaming_keywords)

        # Try to match to a title
        best_match = None
        best_score = 0

        for fc_uid, title in title_lower.items():
            # Exact match
            if title in name or name in title:
                score = len(title) / max(len(name), 1)
                if score > best_score:
                    best_match = fc_uid
                    best_score = score

            # Partial match (first 3+ words)
            title_words = title.split()[:3]
            if len(title_words) >= 2:
                if all(w in name for w in title_words):
                    score = len(' '.join(title_words)) / max(len(name), 1)
                    if score > best_score:
                        best_match = fc_uid
                        best_score = score

        if best_match:
            trend['fc_uid'] = best_match
            trend['is_streaming_related'] = True
            trend['streaming_relevance'] = min(best_score * 1.2, 1.0)
        elif has_streaming_keyword:
            trend['is_streaming_related'] = True
            trend['streaming_relevance'] = 0.3

    matched = sum(1 for t in trends if t.get('fc_uid'))
    print(f"  Matched {matched}/{len(trends)} trends to titles")

    return trends


def calculate_title_social_scores(trends: list,
                                  existing_metrics: Optional[pd.DataFrame] = None) -> list:
    """
    Aggregate trends into per-title social scores.

    Args:
        trends: List of matched trend dictionaries
        existing_metrics: Previous metrics for velocity calculation

    Returns:
        List of title metric dictionaries
    """
    from collections import defaultdict

    fetch_date = datetime.now().date().isoformat()

    # Aggregate by fc_uid
    title_data = defaultdict(lambda: {
        'instagram_mentions': 0,
        'twitter_mentions': 0,
        'tiktok_mentions': 0,
        'youtube_mentions': 0,
        'facebook_mentions': 0,
        'total_volume': 0
    })

    for trend in trends:
        fc_uid = trend.get('fc_uid')
        if not fc_uid:
            continue

        platform = trend.get('platform')
        volume = trend.get('volume', 0)

        if platform == 'instagram':
            title_data[fc_uid]['instagram_mentions'] += volume
        elif platform == 'twitter':
            title_data[fc_uid]['twitter_mentions'] += volume
        elif platform == 'tiktok':
            title_data[fc_uid]['tiktok_mentions'] += volume
        elif platform == 'youtube':
            title_data[fc_uid]['youtube_mentions'] += volume
        elif platform == 'facebook':
            title_data[fc_uid]['facebook_mentions'] += volume

        title_data[fc_uid]['total_volume'] += volume

    # Calculate scores
    results = []
    for fc_uid, data in title_data.items():
        # Weighted social score
        total_score = (
            data['tiktok_mentions'] * PLATFORM_WEIGHTS['tiktok'] +
            data['instagram_mentions'] * PLATFORM_WEIGHTS['instagram'] +
            data['twitter_mentions'] * PLATFORM_WEIGHTS['twitter'] +
            data['youtube_mentions'] * PLATFORM_WEIGHTS['youtube'] +
            data['facebook_mentions'] * PLATFORM_WEIGHTS['facebook']
        )

        # Normalize to 0-100
        normalized_score = min(100, total_score / 10000)

        # Calculate velocity if we have historical data
        velocity_7d = 0.0
        velocity_30d = 0.0

        if existing_metrics is not None:
            try:
                prev = existing_metrics[existing_metrics['fc_uid'] == fc_uid]
                if len(prev) > 0:
                    prev_score = prev.iloc[0].get('total_social_score', 0)
                    if prev_score > 0:
                        velocity_7d = (normalized_score - prev_score) / prev_score
            except:
                pass

        results.append({
            'fc_uid': fc_uid,
            'fetch_date': fetch_date,
            'instagram_mentions': data['instagram_mentions'],
            'instagram_hashtag_views': 0,  # Requires separate API call
            'twitter_mentions': data['twitter_mentions'],
            'tiktok_hashtag_views': data['tiktok_mentions'],
            'tiktok_video_count': 0,
            'youtube_mentions': data['youtube_mentions'],
            'facebook_mentions': data['facebook_mentions'],
            'total_social_score': normalized_score,
            'sentiment_positive_pct': 50.0,  # Default neutral
            'sentiment_negative_pct': 20.0,
            'velocity_7d': velocity_7d,
            'velocity_30d': velocity_30d
        })

    print(f"  Calculated scores for {len(results)} titles")
    return results


# =============================================================================
# MAIN COLLECTION JOBS
# =============================================================================

def run_daily_trending_collection(title_lookup: dict = None):
    """
    Daily job: Collect trending data across regions.

    Args:
        title_lookup: Optional dict of {fc_uid: title} for matching
    """
    print(f"\n{'='*60}")
    print(f"SOCIAL SIGNAL COLLECTION - DAILY TRENDING")
    print(f"Started: {datetime.now().isoformat()}")
    print(f"{'='*60}\n")

    client = SocialAPIClient()

    # Step 1: Collect trending
    print("Step 1: Collecting trending topics by region...")
    trends = collect_trending_by_region(client, PRIORITY_REGIONS, per_region=30)

    # Step 2: Match to titles
    if title_lookup:
        print("\nStep 2: Matching trends to titles...")
        trends = match_trends_to_titles(trends, title_lookup)

    # Step 3: Save trending data
    print("\nStep 3: Saving trending data...")
    df_trending = pd.DataFrame(trends)
    df_trending.to_parquet(OUTPUT_FILES['trending_daily'], index=False)
    print(f"  Saved {len(df_trending)} records to {OUTPUT_FILES['trending_daily']}")

    # Step 4: Calculate title scores
    if title_lookup:
        print("\nStep 4: Calculating title social scores...")

        # Load existing metrics for velocity
        existing = None
        if OUTPUT_FILES['title_metrics'].exists():
            existing = pd.read_parquet(OUTPUT_FILES['title_metrics'])

        title_scores = calculate_title_social_scores(trends, existing)

        df_titles = pd.DataFrame(title_scores)
        df_titles.to_parquet(OUTPUT_FILES['title_metrics'], index=False)
        print(f"  Saved {len(df_titles)} title scores to {OUTPUT_FILES['title_metrics']}")

    print(f"\n{'='*60}")
    print(f"COLLECTION COMPLETE")
    print(f"Total API requests: {client.request_count}")
    print(f"Finished: {datetime.now().isoformat()}")
    print(f"{'='*60}\n")

    return trends


def run_weekly_talent_collection(talent_list: list, max_per_run: int = 1000):
    """
    Weekly job: Collect talent social metrics.

    Args:
        talent_list: List of talent dicts with social handles
        max_per_run: Maximum to process per run
    """
    print(f"\n{'='*60}")
    print(f"SOCIAL SIGNAL COLLECTION - WEEKLY TALENT")
    print(f"Started: {datetime.now().isoformat()}")
    print(f"{'='*60}\n")

    client = SocialAPIClient()

    # Collect talent metrics
    print(f"Collecting metrics for up to {max_per_run} talent...")
    talent_metrics = collect_talent_metrics(client, talent_list, max_per_run)

    # Save
    df_talent = pd.DataFrame(talent_metrics)
    df_talent.to_parquet(OUTPUT_FILES['talent_metrics'], index=False)
    print(f"Saved {len(df_talent)} talent records to {OUTPUT_FILES['talent_metrics']}")

    print(f"\n{'='*60}")
    print(f"COLLECTION COMPLETE")
    print(f"Total API requests: {client.request_count}")
    print(f"Finished: {datetime.now().isoformat()}")
    print(f"{'='*60}\n")

    return talent_metrics


# =============================================================================
# INTEGRATION WITH ALGO-80
# =============================================================================

def create_enhanced_social_features(df, social_dir: Path = SOCIAL_SIGNALS_DIR):
    """
    Create enhanced social X-features for ALGO-80 Phase 3.

    Args:
        df: Main DataFrame (cuDF or pandas)
        social_dir: Path to Social Signals directory

    Returns:
        DataFrame with new social features added
    """
    print("Creating enhanced social features...")

    # Load social data
    title_metrics_path = social_dir / 'social_title_metrics.parquet'
    talent_metrics_path = social_dir / 'social_talent_metrics.parquet'

    if title_metrics_path.exists():
        title_social = pd.read_parquet(title_metrics_path)

        # Merge title-level social metrics
        merge_cols = ['fc_uid', 'total_social_score', 'sentiment_positive_pct',
                      'velocity_7d', 'velocity_30d', 'tiktok_hashtag_views',
                      'youtube_mentions']

        available_cols = [c for c in merge_cols if c in title_social.columns]
        df = df.merge(title_social[available_cols], on='fc_uid', how='left')

        # Create enhanced features
        df['abs_social_buzz_v2'] = df['total_social_score'].fillna(0)
        df['abs_tiktok_engagement'] = (df['tiktok_hashtag_views'].fillna(0) / 10000).clip(0, 100)
        df['abs_youtube_buzz'] = (df['youtube_mentions'].fillna(0) / 10000).clip(0, 100)
        df['abs_sentiment_score'] = df['sentiment_positive_pct'].fillna(50) / 100
        df['abs_social_velocity_7d'] = df['velocity_7d'].fillna(0)
        df['abs_social_velocity_30d'] = df['velocity_30d'].fillna(0)

        # Combine with existing social buzz (backward compatibility)
        if 'abs_social_buzz' in df.columns:
            df['abs_social_buzz'] = (df['abs_social_buzz'] + df['abs_social_buzz_v2']) / 2
        else:
            df['abs_social_buzz'] = df['abs_social_buzz_v2']

        print(f"  Added social features from {len(title_social)} title records")
    else:
        print(f"  WARNING: Title metrics not found at {title_metrics_path}")
        # Set defaults
        df['abs_social_buzz_v2'] = 0.0
        df['abs_tiktok_engagement'] = 0.0
        df['abs_youtube_buzz'] = 0.0
        df['abs_sentiment_score'] = 0.5
        df['abs_social_velocity_7d'] = 0.0
        df['abs_social_velocity_30d'] = 0.0

    # Talent social power (requires join with cast data)
    df['abs_talent_social_power'] = 5.0  # Default mid-range
    df['abs_audience_demo_match'] = 0.5  # Default neutral

    if talent_metrics_path.exists():
        # TODO: Join talent metrics with lead_cast column
        # This requires parsing the cast data and matching to talent_metrics
        print(f"  Talent metrics available for future enhancement")

    print(f"  Created 8 enhanced social features")
    return df


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def load_title_lookup_from_cranberry(cranberry_path: Path) -> dict:
    """
    Load title lookup from Cranberry parquet.

    Args:
        cranberry_path: Path to Cranberry parquet file

    Returns:
        Dict of {fc_uid: title}
    """
    df = pd.read_parquet(cranberry_path, columns=['fc_uid', 'title'])
    return dict(zip(df['fc_uid'].tolist(), df['title'].tolist()))


def test_api_connection() -> bool:
    """Test API connection with a simple request."""
    print("Testing API connection...")

    client = SocialAPIClient()
    result = client.search_accounts(
        location='united-states',
        social_types='INST',
        per_page=5
    )

    if result:
        print(f"  SUCCESS: Got {len(result.get('items', []))} results")
        return True
    else:
        print("  FAILED: Could not connect to API")
        return False


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == 'test':
            test_api_connection()

        elif command == 'trending':
            # Load title lookup if Cranberry exists
            cranberry_path = COMPONENTS_DIR.parent / "Cranberry_V3.2_with_xfeatures.parquet"
            title_lookup = None
            if cranberry_path.exists():
                title_lookup = load_title_lookup_from_cranberry(cranberry_path)
                print(f"Loaded {len(title_lookup)} titles for matching")

            run_daily_trending_collection(title_lookup)

        elif command == 'talent':
            # Example talent list (would come from Cranberry cast data)
            sample_talent = [
                {'person_id': 'nm0000102', 'name': 'Kevin Bacon', 'instagram_handle': 'kevinbacon'},
                {'person_id': 'nm0000354', 'name': 'Matt Damon', 'instagram_handle': 'mattdamon'},
            ]
            run_weekly_talent_collection(sample_talent, max_per_run=10)

        else:
            print(f"Unknown command: {command}")
            print("Usage: python social_signal_collector.py [test|trending|talent]")
    else:
        print("Social Signal Collector for FC-ALGO-80")
        print("Usage: python social_signal_collector.py [test|trending|talent]")
        print("\nCommands:")
        print("  test     - Test API connection")
        print("  trending - Run daily trending collection")
        print("  talent   - Run weekly talent collection")
