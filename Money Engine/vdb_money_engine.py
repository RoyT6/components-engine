"""
VDB Money Engine - Complete Python Implementation
ViewerDBX Content Valuation & Revenue Attribution System
Version 1.0.0

This module provides the complete implementation for:
- Multi-platform revenue attribution (16 streaming platforms)
- Content valuation using demand signals
- Streaming economics calculations (47 core metrics)
- Parrot Analytics-style demand scoring
- Integration with ViewerDBX/ALGO-80 pipeline

Author: ViewerDBX Team
Created: 2026-01-15
"""

import json
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
from datetime import datetime, timedelta
import warnings

# ============================================================================
# CONFIGURATION & CONSTANTS
# ============================================================================

PLATFORM_CONFIG = {
    "netflix": {
        "name": "Netflix",
        "ad_tier_pct": 0.45,
        "ads_per_hour": 4,
        "avg_cpm_usd": 35.0,
        "beta_p": 1.10,
        "base_sub_price": 15.49,
        "ad_sub_price": 6.99,
        "churn_rate": 0.023,
        "content_investment_b": 17.0,
        "global_subs_m": 283,
        "avg_session_min": 95,
        "completion_rate": 0.72
    },
    "prime": {
        "name": "Amazon Prime Video",
        "ad_tier_pct": 0.85,
        "ads_per_hour": 3,
        "avg_cpm_usd": 28.0,
        "beta_p": 1.05,
        "base_sub_price": 14.99,
        "ad_sub_price": 8.99,
        "churn_rate": 0.018,
        "content_investment_b": 12.0,
        "global_subs_m": 200,
        "avg_session_min": 75,
        "completion_rate": 0.68
    },
    "disney": {
        "name": "Disney+",
        "ad_tier_pct": 0.35,
        "ads_per_hour": 4,
        "avg_cpm_usd": 32.0,
        "beta_p": 1.08,
        "base_sub_price": 13.99,
        "ad_sub_price": 7.99,
        "churn_rate": 0.040,
        "content_investment_b": 9.0,
        "global_subs_m": 150,
        "avg_session_min": 85,
        "completion_rate": 0.75
    },
    "hbo": {
        "name": "Max (HBO)",
        "ad_tier_pct": 0.50,
        "ads_per_hour": 4,
        "avg_cpm_usd": 30.0,
        "beta_p": 1.12,
        "base_sub_price": 15.99,
        "ad_sub_price": 9.99,
        "churn_rate": 0.045,
        "content_investment_b": 8.0,
        "global_subs_m": 100,
        "avg_session_min": 110,
        "completion_rate": 0.78
    },
    "apple": {
        "name": "Apple TV+",
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0.0,
        "beta_p": 1.15,
        "base_sub_price": 9.99,
        "ad_sub_price": 0.0,
        "churn_rate": 0.055,
        "content_investment_b": 6.0,
        "global_subs_m": 75,
        "avg_session_min": 90,
        "completion_rate": 0.80
    },
    "hulu": {
        "name": "Hulu",
        "ad_tier_pct": 0.70,
        "ads_per_hour": 6,
        "avg_cpm_usd": 28.0,
        "beta_p": 1.02,
        "base_sub_price": 17.99,
        "ad_sub_price": 7.99,
        "churn_rate": 0.035,
        "content_investment_b": 4.5,
        "global_subs_m": 48,
        "avg_session_min": 70,
        "completion_rate": 0.65
    },
    "peacock": {
        "name": "Peacock",
        "ad_tier_pct": 0.80,
        "ads_per_hour": 5,
        "avg_cpm_usd": 25.0,
        "beta_p": 0.98,
        "base_sub_price": 11.99,
        "ad_sub_price": 5.99,
        "churn_rate": 0.050,
        "content_investment_b": 3.0,
        "global_subs_m": 35,
        "avg_session_min": 55,
        "completion_rate": 0.60
    },
    "paramount": {
        "name": "Paramount+",
        "ad_tier_pct": 0.60,
        "ads_per_hour": 5,
        "avg_cpm_usd": 22.0,
        "beta_p": 1.00,
        "base_sub_price": 11.99,
        "ad_sub_price": 5.99,
        "churn_rate": 0.048,
        "content_investment_b": 6.0,
        "global_subs_m": 63,
        "avg_session_min": 60,
        "completion_rate": 0.62
    },
    "tubi": {
        "name": "Tubi",
        "ad_tier_pct": 1.0,
        "ads_per_hour": 8,
        "avg_cpm_usd": 18.0,
        "beta_p": 0.85,
        "base_sub_price": 0.0,
        "ad_sub_price": 0.0,
        "churn_rate": 0.0,
        "content_investment_b": 0.8,
        "global_subs_m": 80,
        "avg_session_min": 45,
        "completion_rate": 0.55
    },
    "plutotv": {
        "name": "Pluto TV",
        "ad_tier_pct": 1.0,
        "ads_per_hour": 10,
        "avg_cpm_usd": 15.0,
        "beta_p": 0.82,
        "base_sub_price": 0.0,
        "ad_sub_price": 0.0,
        "churn_rate": 0.0,
        "content_investment_b": 0.5,
        "global_subs_m": 85,
        "avg_session_min": 40,
        "completion_rate": 0.50
    },
    "crunchyroll": {
        "name": "Crunchyroll",
        "ad_tier_pct": 0.40,
        "ads_per_hour": 5,
        "avg_cpm_usd": 20.0,
        "beta_p": 0.95,
        "base_sub_price": 9.99,
        "ad_sub_price": 0.0,
        "churn_rate": 0.030,
        "content_investment_b": 1.0,
        "global_subs_m": 13,
        "avg_session_min": 50,
        "completion_rate": 0.70
    },
    "discovery": {
        "name": "Discovery+",
        "ad_tier_pct": 0.55,
        "ads_per_hour": 5,
        "avg_cpm_usd": 20.0,
        "beta_p": 0.92,
        "base_sub_price": 8.99,
        "ad_sub_price": 4.99,
        "churn_rate": 0.042,
        "content_investment_b": 2.0,
        "global_subs_m": 24,
        "avg_session_min": 55,
        "completion_rate": 0.65
    },
    "starz": {
        "name": "Starz",
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0.0,
        "beta_p": 0.88,
        "base_sub_price": 9.99,
        "ad_sub_price": 0.0,
        "churn_rate": 0.060,
        "content_investment_b": 1.5,
        "global_subs_m": 18,
        "avg_session_min": 75,
        "completion_rate": 0.68
    },
    "britbox": {
        "name": "BritBox",
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0.0,
        "beta_p": 0.90,
        "base_sub_price": 8.99,
        "ad_sub_price": 0.0,
        "churn_rate": 0.025,
        "content_investment_b": 0.4,
        "global_subs_m": 3,
        "avg_session_min": 85,
        "completion_rate": 0.75
    },
    "mubi": {
        "name": "MUBI",
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0.0,
        "beta_p": 1.05,
        "base_sub_price": 12.99,
        "ad_sub_price": 0.0,
        "churn_rate": 0.020,
        "content_investment_b": 0.3,
        "global_subs_m": 15,
        "avg_session_min": 100,
        "completion_rate": 0.82
    },
    "shudder": {
        "name": "Shudder",
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0.0,
        "beta_p": 0.88,
        "base_sub_price": 6.99,
        "ad_sub_price": 0.0,
        "churn_rate": 0.030,
        "content_investment_b": 0.2,
        "global_subs_m": 3,
        "avg_session_min": 90,
        "completion_rate": 0.70
    }
}

# Country viewership weights (from ViewerDBX)
COUNTRY_WEIGHTS = {
    "US": 0.327, "CN": 0.147, "IN": 0.086, "GB": 0.060, "BR": 0.056,
    "DE": 0.048, "JP": 0.045, "FR": 0.040, "MX": 0.038, "CA": 0.032,
    "KR": 0.028, "AU": 0.025, "IT": 0.022, "ES": 0.020, "NL": 0.010,
    "PL": 0.008, "SE": 0.005, "AR": 0.003
}

# Demand signal weights (Parrot Analytics methodology)
DEMAND_WEIGHTS = {
    "social_media": 0.25,
    "video_consumption": 0.20,
    "search_activity": 0.15,
    "wiki_research": 0.15,
    "fan_engagement": 0.10,
    "piracy_proxy": 0.10,
    "critic_reviews": 0.05
}

# Genre decay parameters
GENRE_DECAY = {
    "Drama": {"lambda": 0.015, "A": 0.85, "B": 0.10},
    "Comedy": {"lambda": 0.020, "A": 0.80, "B": 0.12},
    "Action": {"lambda": 0.025, "A": 0.75, "B": 0.08},
    "Thriller": {"lambda": 0.018, "A": 0.82, "B": 0.09},
    "Horror": {"lambda": 0.035, "A": 0.70, "B": 0.05},
    "Romance": {"lambda": 0.022, "A": 0.78, "B": 0.11},
    "Sci-Fi": {"lambda": 0.012, "A": 0.88, "B": 0.12},
    "Fantasy": {"lambda": 0.010, "A": 0.90, "B": 0.15},
    "Documentary": {"lambda": 0.008, "A": 0.92, "B": 0.20},
    "Animation": {"lambda": 0.005, "A": 0.95, "B": 0.25},
    "Reality": {"lambda": 0.040, "A": 0.65, "B": 0.03},
    "Crime": {"lambda": 0.016, "A": 0.84, "B": 0.10}
}


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class Title:
    """Represents a streaming title with all required attributes."""
    fc_uid: str
    title: str
    content_type: str  # 'movie' or 'series'
    genre: str
    runtime_minutes: int
    release_date: Optional[datetime] = None
    seasons: int = 1
    episodes: int = 1
    production_budget: float = 0.0
    marketing_budget: float = 0.0
    talent_score: float = 0.0
    franchise_score: float = 0.0
    imdb_rating: float = 0.0
    rotten_tomatoes: float = 0.0
    exclusive_platform: Optional[str] = None


@dataclass
class DemandSignals:
    """Demand signals for content valuation."""
    social_mentions: int = 0
    social_engagement: float = 0.0
    video_views: int = 0
    search_volume: int = 0
    wiki_pageviews: int = 0
    fan_forum_posts: int = 0
    torrent_downloads: int = 0
    critic_score: float = 0.0
    audience_score: float = 0.0


@dataclass
class ViewMetrics:
    """Viewing metrics for a title."""
    total_views: int = 0
    completion_rate: float = 0.0
    avg_watch_time_min: float = 0.0
    rewatch_rate: float = 0.0
    binge_rate: float = 0.0
    drop_off_point: float = 0.0


@dataclass
class RevenueAttribution:
    """Revenue attribution results for a title."""
    ad_revenue: float = 0.0
    subscription_revenue: float = 0.0
    total_revenue: float = 0.0
    cost_per_view: float = 0.0
    revenue_per_view: float = 0.0
    roi: float = 0.0
    payback_period_days: int = 0


@dataclass
class ContentValuation:
    """Complete content valuation results."""
    demand_score: float = 0.0
    financial_score: float = 0.0
    engagement_score: float = 0.0
    strategic_score: float = 0.0
    content_value_score: float = 0.0
    estimated_value_usd: float = 0.0
    acquisition_potential: float = 0.0
    retention_potential: float = 0.0
    title_category: str = "catalog"  # 'tentpole', 'workhorse', 'filler', 'catalog'


# ============================================================================
# CORE CALCULATION ENGINES
# ============================================================================

class AdRevenueEngine:
    """Engine 1: Ad Revenue Attribution Calculator"""

    @staticmethod
    def calculate_ad_revenue(
        views: int,
        platform: str,
        avg_watch_hours: float,
        country: str = "US"
    ) -> Dict[str, float]:
        """
        Calculate ad revenue for a title.

        Formula: Ad_Revenue = Views × Ad_Tier% × Ads/hr × Hours × (CPM/1000)
        """
        config = PLATFORM_CONFIG.get(platform, PLATFORM_CONFIG["netflix"])

        # Skip if platform has no ads
        if config["ad_tier_pct"] == 0:
            return {
                "ad_impressions": 0,
                "ad_revenue_usd": 0.0,
                "cpm_effective": 0.0,
                "ad_tier_viewers": 0
            }

        # Calculate components
        ad_tier_viewers = int(views * config["ad_tier_pct"])
        ads_per_session = config["ads_per_hour"] * avg_watch_hours
        total_impressions = ad_tier_viewers * ads_per_session

        # Apply country CPM modifier
        country_cpm_modifier = {
            "US": 1.0, "GB": 0.85, "CA": 0.80, "AU": 0.75, "DE": 0.70,
            "FR": 0.65, "JP": 0.60, "BR": 0.40, "IN": 0.25, "MX": 0.35
        }.get(country, 0.50)

        effective_cpm = config["avg_cpm_usd"] * country_cpm_modifier
        ad_revenue = total_impressions * (effective_cpm / 1000)

        return {
            "ad_impressions": int(total_impressions),
            "ad_revenue_usd": round(ad_revenue, 2),
            "cpm_effective": round(effective_cpm, 2),
            "ad_tier_viewers": ad_tier_viewers
        }


class SubscriptionAttributionEngine:
    """Engine 2: Subscription Revenue Attribution"""

    @staticmethod
    def calculate_subscription_attribution(
        title: Title,
        view_metrics: ViewMetrics,
        platform: str,
        total_platform_hours: float
    ) -> Dict[str, float]:
        """
        Calculate subscription revenue attribution using time-weighted approach.

        Formula: Sub_Attribution = (Title_Hours / Total_Platform_Hours) × Total_Sub_Revenue
        """
        config = PLATFORM_CONFIG.get(platform, PLATFORM_CONFIG["netflix"])

        # Calculate title's share of viewing
        title_hours = (view_metrics.total_views * view_metrics.avg_watch_time_min) / 60
        time_share = title_hours / max(total_platform_hours, 1)

        # Platform monthly subscription revenue
        monthly_sub_revenue = (
            config["global_subs_m"] * 1_000_000 *
            ((1 - config["ad_tier_pct"]) * config["base_sub_price"] +
             config["ad_tier_pct"] * config["ad_sub_price"])
        )

        # Title's attributed revenue
        attributed_revenue = time_share * monthly_sub_revenue

        # Apply engagement multiplier
        engagement_multiplier = 1.0 + (view_metrics.completion_rate - 0.5) * 0.5
        adjusted_revenue = attributed_revenue * engagement_multiplier

        return {
            "time_share": round(time_share, 6),
            "monthly_attribution_usd": round(adjusted_revenue, 2),
            "annual_attribution_usd": round(adjusted_revenue * 12, 2),
            "engagement_multiplier": round(engagement_multiplier, 3)
        }


class DemandScoreEngine:
    """Engine 3: Parrot Analytics-Style Demand Scoring"""

    @staticmethod
    def calculate_demand_score(
        signals: DemandSignals,
        market_baseline: Optional[Dict[str, float]] = None
    ) -> Dict[str, float]:
        """
        Calculate demand score using weighted touchpoint methodology.

        Based on Parrot Analytics' multi-touch approach.
        """
        # Default baselines (average title performance)
        baseline = market_baseline or {
            "social_mentions": 10000,
            "social_engagement": 0.02,
            "video_views": 100000,
            "search_volume": 5000,
            "wiki_pageviews": 50000,
            "fan_forum_posts": 500,
            "torrent_downloads": 10000,
            "critic_score": 60.0
        }

        # Calculate individual signal scores (0-100 scale)
        scores = {
            "social_media": min(100, (
                (signals.social_mentions / baseline["social_mentions"]) * 50 +
                (signals.social_engagement / baseline["social_engagement"]) * 50
            )),
            "video_consumption": min(100,
                (signals.video_views / baseline["video_views"]) * 100
            ),
            "search_activity": min(100,
                (signals.search_volume / baseline["search_volume"]) * 100
            ),
            "wiki_research": min(100,
                (signals.wiki_pageviews / baseline["wiki_pageviews"]) * 100
            ),
            "fan_engagement": min(100,
                (signals.fan_forum_posts / baseline["fan_forum_posts"]) * 100
            ),
            "piracy_proxy": min(100,
                (signals.torrent_downloads / baseline["torrent_downloads"]) * 100
            ),
            "critic_reviews": min(100,
                (signals.critic_score / baseline["critic_score"]) * 100
            )
        }

        # Calculate weighted demand score
        weighted_score = sum(
            scores[signal] * DEMAND_WEIGHTS[signal]
            for signal in scores
        )

        # Normalize to 0-100 scale with exponential distribution
        demand_expressions = weighted_score * 1000  # Scale to demand expressions

        return {
            "component_scores": {k: round(v, 2) for k, v in scores.items()},
            "raw_demand_score": round(weighted_score, 2),
            "demand_expressions": int(demand_expressions),
            "percentile": DemandScoreEngine._score_to_percentile(weighted_score)
        }

    @staticmethod
    def _score_to_percentile(score: float) -> float:
        """Convert raw score to market percentile."""
        # Using log-normal distribution approximation
        if score <= 0:
            return 0.0
        percentile = 50 + 50 * math.tanh((score - 50) / 30)
        return round(min(99.9, max(0.1, percentile)), 1)


class ContentValueEngine:
    """Engine 4: Content Value Score Calculator"""

    @staticmethod
    def calculate_content_value(
        title: Title,
        demand_score: float,
        revenue: RevenueAttribution,
        view_metrics: ViewMetrics,
        platform: str
    ) -> ContentValuation:
        """
        Calculate comprehensive Content Value Score.

        CVS = 0.30×F + 0.25×E + 0.25×D + 0.20×S
        Where:
        - F = Financial score
        - E = Engagement score
        - D = Demand score
        - S = Strategic score
        """
        config = PLATFORM_CONFIG.get(platform, PLATFORM_CONFIG["netflix"])

        # Financial Score (F) - ROI based
        total_cost = title.production_budget + title.marketing_budget
        if total_cost > 0:
            roi = (revenue.total_revenue - total_cost) / total_cost
            financial_score = min(100, max(0, 50 + roi * 50))
        else:
            financial_score = 50.0

        # Engagement Score (E)
        engagement_score = (
            view_metrics.completion_rate * 40 +
            view_metrics.rewatch_rate * 30 +
            view_metrics.binge_rate * 20 +
            (1 - view_metrics.drop_off_point) * 10
        )

        # Demand Score (D) - already 0-100
        demand_component = demand_score

        # Strategic Score (S)
        strategic_score = (
            title.franchise_score * 30 +
            title.talent_score * 25 +
            (100 if title.exclusive_platform == platform else 50) * 0.25 +
            ContentValueEngine._genre_strategic_value(title.genre, platform) * 0.20
        )

        # Calculate final CVS
        cvs = (
            0.30 * financial_score +
            0.25 * engagement_score +
            0.25 * demand_component +
            0.20 * strategic_score
        )

        # Estimate dollar value (based on industry benchmarks)
        value_multiplier = cvs / 50  # Normalized around average
        base_value = total_cost if total_cost > 0 else 10_000_000
        estimated_value = base_value * value_multiplier * config["beta_p"]

        # Calculate acquisition/retention potential
        acq_potential = demand_score * 0.6 + strategic_score * 0.4
        ret_potential = engagement_score * 0.7 + financial_score * 0.3

        # Categorize title
        category = ContentValueEngine._categorize_title(cvs, acq_potential, ret_potential)

        return ContentValuation(
            demand_score=round(demand_component, 2),
            financial_score=round(financial_score, 2),
            engagement_score=round(engagement_score, 2),
            strategic_score=round(strategic_score, 2),
            content_value_score=round(cvs, 2),
            estimated_value_usd=round(estimated_value, 2),
            acquisition_potential=round(acq_potential, 2),
            retention_potential=round(ret_potential, 2),
            title_category=category
        )

    @staticmethod
    def _genre_strategic_value(genre: str, platform: str) -> float:
        """Calculate genre's strategic value for specific platform."""
        # Platform-genre affinity matrix
        affinities = {
            "netflix": {"Drama": 90, "Thriller": 85, "Sci-Fi": 80, "Comedy": 75},
            "disney": {"Animation": 95, "Fantasy": 90, "Action": 85, "Comedy": 70},
            "hbo": {"Drama": 95, "Crime": 90, "Thriller": 85, "Documentary": 80},
            "apple": {"Drama": 90, "Thriller": 85, "Sci-Fi": 85, "Documentary": 80},
            "prime": {"Action": 85, "Thriller": 80, "Sci-Fi": 80, "Drama": 75},
            "hulu": {"Drama": 80, "Comedy": 85, "Reality": 75, "Crime": 75},
            "crunchyroll": {"Animation": 100, "Action": 70, "Fantasy": 65, "Comedy": 60},
            "shudder": {"Horror": 100, "Thriller": 80, "Sci-Fi": 60, "Drama": 50}
        }

        platform_affinity = affinities.get(platform, {})
        return platform_affinity.get(genre, 50)

    @staticmethod
    def _categorize_title(cvs: float, acq: float, ret: float) -> str:
        """Categorize title based on scores."""
        if cvs >= 75 and acq >= 70:
            return "tentpole"  # High value, high acquisition
        elif cvs >= 60 and ret >= 70:
            return "workhorse"  # Solid performer, good retention
        elif cvs >= 40:
            return "catalog"  # Average performer
        else:
            return "filler"  # Below average


class GenreDecayEngine:
    """Engine 5: Genre-Specific Temporal Decay"""

    @staticmethod
    def calculate_decay_multiplier(
        genre: str,
        days_since_release: int
    ) -> float:
        """
        Calculate temporal decay multiplier.

        Formula: T(d) = A × exp(-λ × d) + B
        """
        params = GENRE_DECAY.get(genre, GENRE_DECAY["Drama"])

        decay = (
            params["A"] * math.exp(-params["lambda"] * days_since_release) +
            params["B"]
        )

        return round(max(0.05, min(1.0, decay)), 4)

    @staticmethod
    def project_views_over_time(
        initial_views: int,
        genre: str,
        days_to_project: int = 365
    ) -> List[Dict[str, Any]]:
        """Project viewership over time with decay."""
        projections = []

        for day in range(0, days_to_project + 1, 7):  # Weekly projections
            multiplier = GenreDecayEngine.calculate_decay_multiplier(genre, day)
            projected_views = int(initial_views * multiplier)

            projections.append({
                "day": day,
                "decay_multiplier": multiplier,
                "projected_views": projected_views,
                "cumulative_views": sum(p["projected_views"] for p in projections) + projected_views
            })

        return projections


class TalentValuationEngine:
    """Engine 6: Talent/Cast Contribution Analysis"""

    @staticmethod
    def calculate_talent_contribution(
        cast_members: List[Dict[str, Any]],
        title_views: int
    ) -> Dict[str, Any]:
        """
        Calculate talent's contribution to viewership.

        Uses social following, past performance, and billing position.
        """
        talent_scores = []

        for i, member in enumerate(cast_members):
            # Position weight (lead = 1.0, supporting decreases)
            position_weight = max(0.1, 1.0 - (i * 0.15))

            # Social power (normalized)
            social_followers = member.get("social_followers", 0)
            social_power = min(100, (social_followers / 10_000_000) * 100)

            # Past performance
            avg_past_views = member.get("avg_past_title_views", 0)
            performance_score = min(100, (avg_past_views / 100_000_000) * 100)

            # Combined talent score
            talent_score = (
                social_power * 0.4 +
                performance_score * 0.4 +
                member.get("awards_score", 50) * 0.2
            ) * position_weight

            # View attribution
            view_attribution = title_views * (talent_score / 100) * 0.3  # Max 30% to talent

            talent_scores.append({
                "name": member.get("name", f"Actor {i+1}"),
                "position": i + 1,
                "talent_score": round(talent_score, 2),
                "view_attribution": int(view_attribution),
                "social_power": round(social_power, 2)
            })

        total_talent_attribution = sum(t["view_attribution"] for t in talent_scores)

        return {
            "talent_breakdown": talent_scores,
            "total_talent_attribution": total_talent_attribution,
            "talent_share_pct": round(total_talent_attribution / max(title_views, 1) * 100, 2)
        }


class LicenseValueEngine:
    """Engine 7: Content License/Acquisition Value"""

    @staticmethod
    def calculate_license_value(
        title: Title,
        content_valuation: ContentValuation,
        license_term_months: int = 12,
        exclusive: bool = False
    ) -> Dict[str, float]:
        """
        Calculate fair license value for content acquisition.
        """
        # Base value from content valuation
        base_value = content_valuation.estimated_value_usd

        # Term adjustment (longer term = higher value)
        term_multiplier = 1.0 + (license_term_months - 12) * 0.02

        # Exclusivity premium
        exclusivity_multiplier = 1.5 if exclusive else 1.0

        # Content type adjustment
        type_multiplier = {
            "movie": 1.0,
            "series": 1.2 + (title.seasons - 1) * 0.1
        }.get(title.content_type, 1.0)

        # Calculate final license value
        license_value = (
            base_value *
            term_multiplier *
            exclusivity_multiplier *
            type_multiplier
        )

        # Monthly amortization
        monthly_cost = license_value / license_term_months

        return {
            "recommended_license_value": round(license_value, 2),
            "monthly_amortization": round(monthly_cost, 2),
            "term_months": license_term_months,
            "exclusive": exclusive,
            "value_per_episode": round(license_value / max(title.episodes, 1), 2)
        }


class PlatformComparisonEngine:
    """Engine 8: Cross-Platform Performance Analysis"""

    @staticmethod
    def compare_title_across_platforms(
        title: Title,
        platform_views: Dict[str, int]
    ) -> Dict[str, Any]:
        """
        Compare title performance across different platforms.
        """
        comparisons = []

        for platform, views in platform_views.items():
            config = PLATFORM_CONFIG.get(platform, PLATFORM_CONFIG["netflix"])

            # Calculate efficiency metrics
            efficiency = views / (config["global_subs_m"] * 1_000_000)
            market_index = efficiency / 0.001  # Normalized to average

            # Calculate revenue potential
            ad_rev = AdRevenueEngine.calculate_ad_revenue(
                views, platform, title.runtime_minutes / 60
            )

            comparisons.append({
                "platform": platform,
                "platform_name": config["name"],
                "views": views,
                "efficiency_index": round(market_index * 100, 2),
                "ad_revenue_potential": ad_rev["ad_revenue_usd"],
                "platform_fit_score": ContentValueEngine._genre_strategic_value(
                    title.genre, platform
                )
            })

        # Sort by efficiency
        comparisons.sort(key=lambda x: x["efficiency_index"], reverse=True)

        return {
            "platform_comparison": comparisons,
            "best_platform": comparisons[0]["platform"] if comparisons else None,
            "efficiency_spread": round(
                comparisons[0]["efficiency_index"] - comparisons[-1]["efficiency_index"], 2
            ) if len(comparisons) > 1 else 0
        }


# ============================================================================
# STREAMING ECONOMICS METRICS
# ============================================================================

class StreamingEconomicsCalculator:
    """Comprehensive streaming economics metrics calculator."""

    @staticmethod
    def calculate_clv(
        platform: str,
        avg_tenure_months: float = 24.0
    ) -> Dict[str, float]:
        """
        Calculate Customer Lifetime Value.

        CLV = ARPU × Avg_Tenure × Gross_Margin
        """
        config = PLATFORM_CONFIG.get(platform, PLATFORM_CONFIG["netflix"])

        # Calculate blended ARPU
        ad_tier_arpu = config["ad_sub_price"] + (
            config["ads_per_hour"] * 30 * config["avg_cpm_usd"] / 1000
        )
        premium_arpu = config["base_sub_price"]

        blended_arpu = (
            config["ad_tier_pct"] * ad_tier_arpu +
            (1 - config["ad_tier_pct"]) * premium_arpu
        )

        # Estimate gross margin (industry average ~40-60%)
        gross_margin = 0.50

        # Calculate CLV
        clv = blended_arpu * avg_tenure_months * gross_margin

        return {
            "blended_arpu": round(blended_arpu, 2),
            "avg_tenure_months": avg_tenure_months,
            "gross_margin": gross_margin,
            "clv": round(clv, 2)
        }

    @staticmethod
    def calculate_sac(
        marketing_spend: float,
        new_subscribers: int
    ) -> float:
        """
        Calculate Subscriber Acquisition Cost.

        SAC = Total_Marketing_Spend / New_Subscribers
        """
        if new_subscribers <= 0:
            return 0.0
        return round(marketing_spend / new_subscribers, 2)

    @staticmethod
    def calculate_churn_metrics(
        platform: str,
        subscribers_start: int,
        subscribers_end: int,
        period_months: int = 1
    ) -> Dict[str, float]:
        """Calculate churn-related metrics."""
        config = PLATFORM_CONFIG.get(platform, PLATFORM_CONFIG["netflix"])

        net_change = subscribers_end - subscribers_start
        churn_rate = config["churn_rate"]
        churned = int(subscribers_start * churn_rate * period_months)
        acquired = net_change + churned

        return {
            "monthly_churn_rate": churn_rate,
            "annual_churn_rate": round(1 - (1 - churn_rate) ** 12, 4),
            "estimated_churned": churned,
            "estimated_acquired": acquired,
            "net_change": net_change,
            "retention_rate": round(1 - churn_rate, 4)
        }

    @staticmethod
    def calculate_engagement_metrics(
        view_metrics: ViewMetrics,
        platform: str
    ) -> Dict[str, float]:
        """Calculate comprehensive engagement metrics."""
        config = PLATFORM_CONFIG.get(platform, PLATFORM_CONFIG["netflix"])

        # Benchmark against platform averages
        completion_index = view_metrics.completion_rate / config["completion_rate"]
        session_index = view_metrics.avg_watch_time_min / config["avg_session_min"]

        # Engagement score (0-100)
        engagement_score = min(100, (
            view_metrics.completion_rate * 40 +
            view_metrics.rewatch_rate * 100 * 25 +
            view_metrics.binge_rate * 100 * 20 +
            (1 - view_metrics.drop_off_point) * 15
        ))

        return {
            "completion_rate": view_metrics.completion_rate,
            "completion_index": round(completion_index, 2),
            "session_index": round(session_index, 2),
            "rewatch_rate": view_metrics.rewatch_rate,
            "binge_rate": view_metrics.binge_rate,
            "engagement_score": round(engagement_score, 2)
        }

    @staticmethod
    def calculate_content_efficiency(
        title: Title,
        views: int,
        revenue: float
    ) -> Dict[str, float]:
        """Calculate content investment efficiency metrics."""
        total_cost = title.production_budget + title.marketing_budget

        if total_cost <= 0:
            return {
                "cost_per_view": 0.0,
                "revenue_per_view": 0.0,
                "roi": 0.0,
                "efficiency_ratio": 0.0
            }

        cost_per_view = total_cost / max(views, 1)
        revenue_per_view = revenue / max(views, 1)
        roi = (revenue - total_cost) / total_cost
        efficiency_ratio = revenue / total_cost

        return {
            "cost_per_view": round(cost_per_view, 4),
            "revenue_per_view": round(revenue_per_view, 4),
            "roi": round(roi, 4),
            "efficiency_ratio": round(efficiency_ratio, 4),
            "total_investment": total_cost,
            "total_return": revenue
        }


# ============================================================================
# MAIN VDB MONEY ENGINE CLASS
# ============================================================================

class VDBMoneyEngine:
    """
    Main VDB Money Engine orchestrator.

    Integrates all calculation engines for comprehensive content valuation
    and revenue attribution.
    """

    def __init__(self, platform_config: Optional[Dict] = None):
        """Initialize the Money Engine."""
        self.platform_config = platform_config or PLATFORM_CONFIG
        self.ad_engine = AdRevenueEngine()
        self.sub_engine = SubscriptionAttributionEngine()
        self.demand_engine = DemandScoreEngine()
        self.value_engine = ContentValueEngine()
        self.decay_engine = GenreDecayEngine()
        self.talent_engine = TalentValuationEngine()
        self.license_engine = LicenseValueEngine()
        self.platform_compare = PlatformComparisonEngine()
        self.economics = StreamingEconomicsCalculator()

    def full_valuation(
        self,
        title: Title,
        demand_signals: DemandSignals,
        view_metrics: ViewMetrics,
        platform: str,
        total_platform_hours: float = 1_000_000_000,
        cast_members: Optional[List[Dict]] = None
    ) -> Dict[str, Any]:
        """
        Perform complete content valuation.

        Returns comprehensive analysis including:
        - Revenue attribution (ads + subscriptions)
        - Demand score
        - Content value score
        - Engagement metrics
        - Talent contribution
        - License value
        """
        results = {
            "title": {
                "fc_uid": title.fc_uid,
                "name": title.title,
                "type": title.content_type,
                "genre": title.genre,
                "platform": platform
            },
            "timestamp": datetime.now().isoformat()
        }

        # 1. Ad Revenue
        avg_watch_hours = view_metrics.avg_watch_time_min / 60
        results["ad_revenue"] = self.ad_engine.calculate_ad_revenue(
            view_metrics.total_views, platform, avg_watch_hours
        )

        # 2. Subscription Attribution
        results["subscription_attribution"] = self.sub_engine.calculate_subscription_attribution(
            title, view_metrics, platform, total_platform_hours
        )

        # 3. Total Revenue
        total_revenue = (
            results["ad_revenue"]["ad_revenue_usd"] +
            results["subscription_attribution"]["monthly_attribution_usd"]
        )

        # 4. Revenue Attribution Object
        revenue = RevenueAttribution(
            ad_revenue=results["ad_revenue"]["ad_revenue_usd"],
            subscription_revenue=results["subscription_attribution"]["monthly_attribution_usd"],
            total_revenue=total_revenue
        )

        if title.production_budget > 0:
            revenue.cost_per_view = title.production_budget / max(view_metrics.total_views, 1)
            revenue.revenue_per_view = total_revenue / max(view_metrics.total_views, 1)
            revenue.roi = (total_revenue - title.production_budget) / title.production_budget

        results["revenue_summary"] = {
            "total_monthly_revenue": round(total_revenue, 2),
            "ad_share_pct": round(results["ad_revenue"]["ad_revenue_usd"] / max(total_revenue, 1) * 100, 2),
            "sub_share_pct": round(results["subscription_attribution"]["monthly_attribution_usd"] / max(total_revenue, 1) * 100, 2),
            "cost_per_view": round(revenue.cost_per_view, 4),
            "revenue_per_view": round(revenue.revenue_per_view, 4),
            "roi": round(revenue.roi, 4)
        }

        # 5. Demand Score
        demand_result = self.demand_engine.calculate_demand_score(demand_signals)
        results["demand_analysis"] = demand_result

        # 6. Content Value Score
        valuation = self.value_engine.calculate_content_value(
            title,
            demand_result["raw_demand_score"],
            revenue,
            view_metrics,
            platform
        )
        results["content_valuation"] = {
            "content_value_score": valuation.content_value_score,
            "financial_score": valuation.financial_score,
            "engagement_score": valuation.engagement_score,
            "demand_score": valuation.demand_score,
            "strategic_score": valuation.strategic_score,
            "estimated_value_usd": valuation.estimated_value_usd,
            "acquisition_potential": valuation.acquisition_potential,
            "retention_potential": valuation.retention_potential,
            "title_category": valuation.title_category
        }

        # 7. Engagement Metrics
        results["engagement_metrics"] = self.economics.calculate_engagement_metrics(
            view_metrics, platform
        )

        # 8. Genre Decay Projection
        if title.release_date:
            days_since = (datetime.now() - title.release_date).days
            results["temporal_analysis"] = {
                "days_since_release": days_since,
                "current_decay_multiplier": self.decay_engine.calculate_decay_multiplier(
                    title.genre, days_since
                ),
                "projected_decay_90d": self.decay_engine.calculate_decay_multiplier(
                    title.genre, days_since + 90
                )
            }

        # 9. Talent Contribution (if cast provided)
        if cast_members:
            results["talent_analysis"] = self.talent_engine.calculate_talent_contribution(
                cast_members, view_metrics.total_views
            )

        # 10. License Value
        results["license_valuation"] = self.license_engine.calculate_license_value(
            title, valuation, license_term_months=12, exclusive=True
        )

        # 11. Content Efficiency
        results["content_efficiency"] = self.economics.calculate_content_efficiency(
            title, view_metrics.total_views, total_revenue
        )

        return results

    def batch_valuation(
        self,
        titles: List[Tuple[Title, DemandSignals, ViewMetrics]],
        platform: str,
        total_platform_hours: float = 1_000_000_000
    ) -> List[Dict[str, Any]]:
        """Perform batch valuation for multiple titles."""
        results = []
        for title, signals, metrics in titles:
            result = self.full_valuation(
                title, signals, metrics, platform, total_platform_hours
            )
            results.append(result)
        return results

    def platform_economics_report(self, platform: str) -> Dict[str, Any]:
        """Generate platform-level economics report."""
        config = self.platform_config.get(platform, self.platform_config["netflix"])

        # CLV calculation
        clv = self.economics.calculate_clv(platform)

        # Revenue mix
        monthly_ad_revenue = (
            config["global_subs_m"] * 1_000_000 *
            config["ad_tier_pct"] *
            config["ads_per_hour"] * 30 *
            config["avg_cpm_usd"] / 1000
        )

        monthly_sub_revenue = (
            config["global_subs_m"] * 1_000_000 *
            ((1 - config["ad_tier_pct"]) * config["base_sub_price"] +
             config["ad_tier_pct"] * config["ad_sub_price"])
        )

        total_monthly = monthly_ad_revenue + monthly_sub_revenue

        return {
            "platform": platform,
            "platform_name": config["name"],
            "subscriber_metrics": {
                "global_subscribers_m": config["global_subs_m"],
                "ad_tier_pct": config["ad_tier_pct"],
                "monthly_churn_rate": config["churn_rate"]
            },
            "revenue_metrics": {
                "monthly_ad_revenue_m": round(monthly_ad_revenue / 1_000_000, 2),
                "monthly_sub_revenue_m": round(monthly_sub_revenue / 1_000_000, 2),
                "total_monthly_revenue_m": round(total_monthly / 1_000_000, 2),
                "ad_revenue_share_pct": round(monthly_ad_revenue / total_monthly * 100, 2)
            },
            "unit_economics": {
                "blended_arpu": clv["blended_arpu"],
                "clv": clv["clv"],
                "content_investment_b": config["content_investment_b"],
                "content_per_sub": round(
                    config["content_investment_b"] * 1000 / config["global_subs_m"], 2
                )
            },
            "engagement_benchmarks": {
                "avg_session_min": config["avg_session_min"],
                "completion_rate": config["completion_rate"]
            }
        }


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def export_to_json(data: Any, filepath: str) -> None:
    """Export data to JSON file."""
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, default=str)


def format_currency(value: float) -> str:
    """Format value as currency string."""
    if value >= 1_000_000_000:
        return f"${value/1_000_000_000:.2f}B"
    elif value >= 1_000_000:
        return f"${value/1_000_000:.2f}M"
    elif value >= 1_000:
        return f"${value/1_000:.2f}K"
    else:
        return f"${value:.2f}"


def format_views(value: int) -> str:
    """Format view count string."""
    if value >= 1_000_000_000:
        return f"{value/1_000_000_000:.2f}B"
    elif value >= 1_000_000:
        return f"{value/1_000_000:.2f}M"
    elif value >= 1_000:
        return f"{value/1_000:.2f}K"
    else:
        return str(value)


# ============================================================================
# EXAMPLE USAGE
# ============================================================================

if __name__ == "__main__":
    # Initialize the Money Engine
    engine = VDBMoneyEngine()

    # Create sample title
    sample_title = Title(
        fc_uid="tt1234567",
        title="Sample Drama Series",
        content_type="series",
        genre="Drama",
        runtime_minutes=55,
        release_date=datetime(2024, 1, 15),
        seasons=2,
        episodes=16,
        production_budget=50_000_000,
        marketing_budget=15_000_000,
        talent_score=75,
        franchise_score=60,
        imdb_rating=8.2,
        rotten_tomatoes=92,
        exclusive_platform="netflix"
    )

    # Create sample demand signals
    sample_signals = DemandSignals(
        social_mentions=150000,
        social_engagement=0.045,
        video_views=2500000,
        search_volume=85000,
        wiki_pageviews=450000,
        fan_forum_posts=3500,
        torrent_downloads=75000,
        critic_score=85,
        audience_score=88
    )

    # Create sample view metrics
    sample_metrics = ViewMetrics(
        total_views=125_000_000,
        completion_rate=0.78,
        avg_watch_time_min=48,
        rewatch_rate=0.15,
        binge_rate=0.45,
        drop_off_point=0.25
    )

    # Sample cast
    sample_cast = [
        {"name": "Lead Actor", "social_followers": 25_000_000, "avg_past_title_views": 200_000_000, "awards_score": 85},
        {"name": "Supporting Actor", "social_followers": 8_000_000, "avg_past_title_views": 80_000_000, "awards_score": 70},
        {"name": "Character Actor", "social_followers": 500_000, "avg_past_title_views": 30_000_000, "awards_score": 60}
    ]

    # Run full valuation
    print("=" * 70)
    print("VDB MONEY ENGINE - SAMPLE VALUATION")
    print("=" * 70)

    result = engine.full_valuation(
        title=sample_title,
        demand_signals=sample_signals,
        view_metrics=sample_metrics,
        platform="netflix",
        total_platform_hours=5_000_000_000,
        cast_members=sample_cast
    )

    # Print results
    print(f"\nTitle: {result['title']['name']}")
    print(f"Platform: {result['title']['platform']}")
    print("-" * 70)

    print("\n[REVENUE SUMMARY]")
    print(f"  Total Monthly Revenue: {format_currency(result['revenue_summary']['total_monthly_revenue'])}")
    print(f"  Ad Revenue Share: {result['revenue_summary']['ad_share_pct']}%")
    print(f"  Subscription Share: {result['revenue_summary']['sub_share_pct']}%")
    print(f"  ROI: {result['revenue_summary']['roi']:.2%}")

    print("\n[CONTENT VALUATION]")
    print(f"  Content Value Score: {result['content_valuation']['content_value_score']}/100")
    print(f"  Estimated Value: {format_currency(result['content_valuation']['estimated_value_usd'])}")
    print(f"  Title Category: {result['content_valuation']['title_category'].upper()}")

    print("\n[DEMAND ANALYSIS]")
    print(f"  Demand Score: {result['demand_analysis']['raw_demand_score']:.2f}")
    print(f"  Market Percentile: {result['demand_analysis']['percentile']}th")

    print("\n[ENGAGEMENT METRICS]")
    print(f"  Engagement Score: {result['engagement_metrics']['engagement_score']}/100")
    print(f"  Completion Rate: {result['engagement_metrics']['completion_rate']:.1%}")

    print("\n[LICENSE VALUE]")
    print(f"  Recommended License: {format_currency(result['license_valuation']['recommended_license_value'])}")
    print(f"  Monthly Amortization: {format_currency(result['license_valuation']['monthly_amortization'])}")

    print("\n" + "=" * 70)

    # Platform economics report
    print("\n[PLATFORM ECONOMICS - NETFLIX]")
    platform_report = engine.platform_economics_report("netflix")
    print(f"  Global Subscribers: {platform_report['subscriber_metrics']['global_subscribers_m']}M")
    print(f"  Monthly Revenue: ${platform_report['revenue_metrics']['total_monthly_revenue_m']}M")
    print(f"  Ad Revenue Share: {platform_report['revenue_metrics']['ad_revenue_share_pct']}%")
    print(f"  Blended ARPU: ${platform_report['unit_economics']['blended_arpu']}")
    print(f"  Customer LTV: ${platform_report['unit_economics']['clv']}")

    print("\n" + "=" * 70)
    print("Valuation complete. Export results with export_to_json()")
