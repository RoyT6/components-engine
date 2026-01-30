"""
FC-ALGO-80 Social Signal Parquet Template Creator
Version: 1.0.0
Created: 2026-01-12

Creates empty parquet files with correct schemas for social signal data storage.
These templates ensure consistent schema across all collection runs.

Schemas defined in: social_api_collection_config.json
"""

import pyarrow as pa
import pyarrow.parquet as pq
import os
from datetime import date

# Output directory
OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))


def create_social_talent_metrics_schema():
    """
    Schema for talent/cast social metrics.
    Collected weekly from Instagram Statistics API.
    """
    return pa.schema([
        pa.field('person_id', pa.string(), nullable=False),  # IMDB nm ID
        pa.field('person_name', pa.string(), nullable=False),
        pa.field('fetch_date', pa.date32(), nullable=False),

        # Instagram metrics
        pa.field('instagram_followers', pa.int64(), nullable=True),
        pa.field('instagram_engagement_rate', pa.float32(), nullable=True),
        pa.field('instagram_quality_score', pa.float32(), nullable=True),

        # Twitter metrics
        pa.field('twitter_followers', pa.int64(), nullable=True),
        pa.field('twitter_engagement_rate', pa.float32(), nullable=True),

        # TikTok metrics
        pa.field('tiktok_followers', pa.int64(), nullable=True),
        pa.field('tiktok_engagement_rate', pa.float32(), nullable=True),

        # YouTube metrics
        pa.field('youtube_subscribers', pa.int64(), nullable=True),

        # Aggregated metrics
        pa.field('total_social_reach', pa.int64(), nullable=True),
        pa.field('fake_follower_pct', pa.float32(), nullable=True),

        # Demographics
        pa.field('audience_age_primary', pa.string(), nullable=True),
        pa.field('audience_gender_m_pct', pa.float32(), nullable=True),
        pa.field('audience_top_countries', pa.string(), nullable=True),  # JSON array
    ])


def create_social_title_metrics_schema():
    """
    Schema for title-level social metrics.
    Collected daily for top active titles.
    """
    return pa.schema([
        pa.field('fc_uid', pa.string(), nullable=False),
        pa.field('fetch_date', pa.date32(), nullable=False),

        # Platform-specific mentions/engagement
        pa.field('instagram_mentions', pa.int64(), nullable=True),
        pa.field('instagram_hashtag_views', pa.int64(), nullable=True),
        pa.field('twitter_mentions', pa.int64(), nullable=True),
        pa.field('tiktok_hashtag_views', pa.int64(), nullable=True),
        pa.field('tiktok_video_count', pa.int32(), nullable=True),
        pa.field('youtube_mentions', pa.int64(), nullable=True),
        pa.field('facebook_mentions', pa.int64(), nullable=True),

        # Aggregated scores
        pa.field('total_social_score', pa.float32(), nullable=True),  # Weighted aggregate

        # Sentiment
        pa.field('sentiment_positive_pct', pa.float32(), nullable=True),
        pa.field('sentiment_negative_pct', pa.float32(), nullable=True),

        # Velocity metrics
        pa.field('velocity_7d', pa.float32(), nullable=True),
        pa.field('velocity_30d', pa.float32(), nullable=True),
    ])


def create_social_trending_daily_schema():
    """
    Schema for daily trending topics by region.
    Used to detect viral content and match to fc_uid titles.
    """
    return pa.schema([
        pa.field('fetch_date', pa.date32(), nullable=False),
        pa.field('platform', pa.string(), nullable=False),  # instagram/twitter/tiktok/youtube/facebook
        pa.field('region', pa.string(), nullable=False),  # Country or 'global'
        pa.field('trend_rank', pa.int8(), nullable=False),
        pa.field('trend_name', pa.string(), nullable=False),
        pa.field('volume', pa.int64(), nullable=True),

        # Title matching
        pa.field('fc_uid', pa.string(), nullable=True),  # Matched title (nullable)
        pa.field('is_streaming_related', pa.bool_(), nullable=True),
        pa.field('streaming_relevance', pa.float32(), nullable=True),
    ])


def create_social_sentiment_index_schema():
    """
    Schema for sentiment analysis by title.
    Aggregated from multiple platforms.
    """
    return pa.schema([
        pa.field('fc_uid', pa.string(), nullable=False),
        pa.field('fetch_date', pa.date32(), nullable=False),

        # Sentiment scores (0-1 scale, 0.5 = neutral)
        pa.field('sentiment_score', pa.float32(), nullable=True),
        pa.field('positive_mentions', pa.int64(), nullable=True),
        pa.field('negative_mentions', pa.int64(), nullable=True),
        pa.field('neutral_mentions', pa.int64(), nullable=True),

        # Platform breakdown
        pa.field('twitter_sentiment', pa.float32(), nullable=True),
        pa.field('instagram_sentiment', pa.float32(), nullable=True),
        pa.field('tiktok_sentiment', pa.float32(), nullable=True),
        pa.field('youtube_sentiment', pa.float32(), nullable=True),

        # Keywords detected
        pa.field('top_positive_keywords', pa.string(), nullable=True),  # JSON array
        pa.field('top_negative_keywords', pa.string(), nullable=True),  # JSON array
    ])


def create_empty_parquet(schema, filepath, description):
    """Create an empty parquet file with the given schema."""
    # Create empty table with schema
    empty_table = pa.Table.from_pydict(
        {field.name: [] for field in schema},
        schema=schema
    )

    # Write with metadata
    pq.write_table(
        empty_table,
        filepath,
        compression='snappy',
        write_statistics=True
    )

    print(f"Created: {filepath}")
    print(f"  Schema: {len(schema)} columns")
    print(f"  Purpose: {description}")
    return filepath


def main():
    """Create all social signal parquet templates."""
    print("=" * 60)
    print("FC-ALGO-80 Social Signal Parquet Template Creator")
    print("=" * 60)
    print()

    templates_created = []

    # 1. Social Talent Metrics
    templates_created.append(create_empty_parquet(
        create_social_talent_metrics_schema(),
        os.path.join(OUTPUT_DIR, "social_talent_metrics.parquet"),
        "Weekly talent/cast social metrics from Instagram Statistics API"
    ))
    print()

    # 2. Social Title Metrics
    templates_created.append(create_empty_parquet(
        create_social_title_metrics_schema(),
        os.path.join(OUTPUT_DIR, "social_title_metrics.parquet"),
        "Daily title-level social engagement metrics"
    ))
    print()

    # 3. Social Trending Daily
    templates_created.append(create_empty_parquet(
        create_social_trending_daily_schema(),
        os.path.join(OUTPUT_DIR, "social_trending_daily.parquet"),
        "Daily trending topics by region with fc_uid matching"
    ))
    print()

    # 4. Social Sentiment Index
    templates_created.append(create_empty_parquet(
        create_social_sentiment_index_schema(),
        os.path.join(OUTPUT_DIR, "social_sentiment_index.parquet"),
        "Sentiment analysis aggregated by title"
    ))
    print()

    print("=" * 60)
    print(f"SUCCESS: Created {len(templates_created)} parquet templates")
    print("=" * 60)
    print()
    print("Templates ready for data collection:")
    for t in templates_created:
        print(f"  - {os.path.basename(t)}")
    print()
    print("Next steps:")
    print("  1. Run social_signal_collector.py to populate with API data")
    print("  2. Integrate into ALGO-80 Phase 3: X-Feature Creation")

    return templates_created


if __name__ == "__main__":
    main()
