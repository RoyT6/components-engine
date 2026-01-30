"""
VDB Money Engine - FastAPI Server
RESTful API for content valuation and revenue attribution

Deployment: Replit, Railway, Heroku, AWS Lambda
"""

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
from datetime import datetime
import json

from vdb_money_engine import (
    VDBMoneyEngine,
    Title,
    DemandSignals,
    ViewMetrics,
    PLATFORM_CONFIG,
    COUNTRY_WEIGHTS,
    format_currency,
    format_views
)

# ============================================================================
# FastAPI App Configuration
# ============================================================================

app = FastAPI(
    title="VDB Money Engine API",
    description="ViewerDBX Content Valuation & Revenue Attribution System",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware for web clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize engine
engine = VDBMoneyEngine()


# ============================================================================
# Pydantic Request/Response Models
# ============================================================================

class TitleRequest(BaseModel):
    fc_uid: str = Field(..., description="Unique title identifier")
    title: str = Field(..., description="Title name")
    content_type: str = Field(..., description="'movie' or 'series'")
    genre: str = Field(..., description="Primary genre")
    runtime_minutes: int = Field(..., ge=1, description="Runtime in minutes")
    release_date: Optional[str] = Field(None, description="ISO date string")
    seasons: int = Field(1, ge=1)
    episodes: int = Field(1, ge=1)
    production_budget: float = Field(0, ge=0)
    marketing_budget: float = Field(0, ge=0)
    talent_score: float = Field(50, ge=0, le=100)
    franchise_score: float = Field(50, ge=0, le=100)
    imdb_rating: float = Field(0, ge=0, le=10)
    rotten_tomatoes: float = Field(0, ge=0, le=100)
    exclusive_platform: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "fc_uid": "tt1234567",
                "title": "Sample Drama",
                "content_type": "series",
                "genre": "Drama",
                "runtime_minutes": 55,
                "release_date": "2024-01-15",
                "seasons": 2,
                "episodes": 16,
                "production_budget": 50000000,
                "marketing_budget": 15000000,
                "talent_score": 75,
                "franchise_score": 60,
                "imdb_rating": 8.2,
                "rotten_tomatoes": 92,
                "exclusive_platform": "netflix"
            }
        }


class DemandSignalsRequest(BaseModel):
    social_mentions: int = Field(0, ge=0)
    social_engagement: float = Field(0, ge=0, le=1)
    video_views: int = Field(0, ge=0)
    search_volume: int = Field(0, ge=0)
    wiki_pageviews: int = Field(0, ge=0)
    fan_forum_posts: int = Field(0, ge=0)
    torrent_downloads: int = Field(0, ge=0)
    critic_score: float = Field(0, ge=0, le=100)
    audience_score: float = Field(0, ge=0, le=100)


class ViewMetricsRequest(BaseModel):
    total_views: int = Field(..., ge=0)
    completion_rate: float = Field(0.5, ge=0, le=1)
    avg_watch_time_min: float = Field(30, ge=0)
    rewatch_rate: float = Field(0, ge=0, le=1)
    binge_rate: float = Field(0, ge=0, le=1)
    drop_off_point: float = Field(0.5, ge=0, le=1)


class CastMemberRequest(BaseModel):
    name: str
    social_followers: int = Field(0, ge=0)
    avg_past_title_views: int = Field(0, ge=0)
    awards_score: float = Field(50, ge=0, le=100)


class FullValuationRequest(BaseModel):
    title: TitleRequest
    demand_signals: DemandSignalsRequest
    view_metrics: ViewMetricsRequest
    platform: str = Field(..., description="Platform ID (netflix, disney, etc.)")
    total_platform_hours: float = Field(1_000_000_000, ge=0)
    cast_members: Optional[List[CastMemberRequest]] = None


class AdRevenueRequest(BaseModel):
    views: int = Field(..., ge=0)
    platform: str
    avg_watch_hours: float = Field(..., ge=0)
    country: str = Field("US")


class PlatformCompareRequest(BaseModel):
    title: TitleRequest
    platform_views: Dict[str, int]


# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/")
async def root():
    """API health check and info."""
    return {
        "service": "VDB Money Engine API",
        "version": "1.0.0",
        "status": "operational",
        "endpoints": {
            "docs": "/docs",
            "full_valuation": "/api/v1/valuation/full",
            "ad_revenue": "/api/v1/revenue/ads",
            "demand_score": "/api/v1/demand/score",
            "platform_economics": "/api/v1/platform/{platform}/economics",
            "platforms": "/api/v1/platforms",
            "countries": "/api/v1/countries"
        }
    }


@app.get("/api/v1/platforms")
async def get_platforms():
    """Get all supported platforms with their configurations."""
    return {
        "platforms": {
            pid: {
                "name": cfg["name"],
                "ad_tier_pct": cfg["ad_tier_pct"],
                "has_ads": cfg["ad_tier_pct"] > 0,
                "base_price": cfg["base_sub_price"],
                "ad_price": cfg["ad_sub_price"],
                "global_subs_m": cfg["global_subs_m"]
            }
            for pid, cfg in PLATFORM_CONFIG.items()
        },
        "count": len(PLATFORM_CONFIG)
    }


@app.get("/api/v1/countries")
async def get_countries():
    """Get country viewership weights."""
    return {
        "countries": COUNTRY_WEIGHTS,
        "count": len(COUNTRY_WEIGHTS)
    }


@app.get("/api/v1/platform/{platform}/economics")
async def get_platform_economics(platform: str):
    """Get platform-level economics report."""
    if platform not in PLATFORM_CONFIG:
        raise HTTPException(status_code=404, detail=f"Platform '{platform}' not found")

    return engine.platform_economics_report(platform)


@app.post("/api/v1/valuation/full")
async def full_valuation(request: FullValuationRequest):
    """
    Perform comprehensive content valuation.

    Returns complete analysis including revenue attribution,
    demand score, content value score, and more.
    """
    # Convert request to domain objects
    release_date = None
    if request.title.release_date:
        try:
            release_date = datetime.fromisoformat(request.title.release_date)
        except ValueError:
            pass

    title = Title(
        fc_uid=request.title.fc_uid,
        title=request.title.title,
        content_type=request.title.content_type,
        genre=request.title.genre,
        runtime_minutes=request.title.runtime_minutes,
        release_date=release_date,
        seasons=request.title.seasons,
        episodes=request.title.episodes,
        production_budget=request.title.production_budget,
        marketing_budget=request.title.marketing_budget,
        talent_score=request.title.talent_score,
        franchise_score=request.title.franchise_score,
        imdb_rating=request.title.imdb_rating,
        rotten_tomatoes=request.title.rotten_tomatoes,
        exclusive_platform=request.title.exclusive_platform
    )

    signals = DemandSignals(
        social_mentions=request.demand_signals.social_mentions,
        social_engagement=request.demand_signals.social_engagement,
        video_views=request.demand_signals.video_views,
        search_volume=request.demand_signals.search_volume,
        wiki_pageviews=request.demand_signals.wiki_pageviews,
        fan_forum_posts=request.demand_signals.fan_forum_posts,
        torrent_downloads=request.demand_signals.torrent_downloads,
        critic_score=request.demand_signals.critic_score,
        audience_score=request.demand_signals.audience_score
    )

    metrics = ViewMetrics(
        total_views=request.view_metrics.total_views,
        completion_rate=request.view_metrics.completion_rate,
        avg_watch_time_min=request.view_metrics.avg_watch_time_min,
        rewatch_rate=request.view_metrics.rewatch_rate,
        binge_rate=request.view_metrics.binge_rate,
        drop_off_point=request.view_metrics.drop_off_point
    )

    cast = None
    if request.cast_members:
        cast = [
            {
                "name": c.name,
                "social_followers": c.social_followers,
                "avg_past_title_views": c.avg_past_title_views,
                "awards_score": c.awards_score
            }
            for c in request.cast_members
        ]

    # Validate platform
    if request.platform not in PLATFORM_CONFIG:
        raise HTTPException(status_code=400, detail=f"Invalid platform: {request.platform}")

    # Run valuation
    result = engine.full_valuation(
        title=title,
        demand_signals=signals,
        view_metrics=metrics,
        platform=request.platform,
        total_platform_hours=request.total_platform_hours,
        cast_members=cast
    )

    return result


@app.post("/api/v1/revenue/ads")
async def calculate_ad_revenue(request: AdRevenueRequest):
    """Calculate ad revenue for given views and platform."""
    if request.platform not in PLATFORM_CONFIG:
        raise HTTPException(status_code=400, detail=f"Invalid platform: {request.platform}")

    from vdb_money_engine import AdRevenueEngine
    result = AdRevenueEngine.calculate_ad_revenue(
        views=request.views,
        platform=request.platform,
        avg_watch_hours=request.avg_watch_hours,
        country=request.country
    )

    return {
        "input": {
            "views": request.views,
            "platform": request.platform,
            "avg_watch_hours": request.avg_watch_hours,
            "country": request.country
        },
        "result": result
    }


@app.post("/api/v1/demand/score")
async def calculate_demand_score(signals: DemandSignalsRequest):
    """Calculate demand score from signals."""
    from vdb_money_engine import DemandScoreEngine

    demand_signals = DemandSignals(
        social_mentions=signals.social_mentions,
        social_engagement=signals.social_engagement,
        video_views=signals.video_views,
        search_volume=signals.search_volume,
        wiki_pageviews=signals.wiki_pageviews,
        fan_forum_posts=signals.fan_forum_posts,
        torrent_downloads=signals.torrent_downloads,
        critic_score=signals.critic_score,
        audience_score=signals.audience_score
    )

    result = DemandScoreEngine.calculate_demand_score(demand_signals)

    return {
        "input": signals.model_dump(),
        "result": result
    }


@app.get("/api/v1/decay/{genre}")
async def get_genre_decay(
    genre: str,
    days: int = Query(default=30, ge=0, le=3650, description="Days since release")
):
    """Get decay multiplier for a genre at given days."""
    from vdb_money_engine import GenreDecayEngine, GENRE_DECAY

    if genre not in GENRE_DECAY:
        available = list(GENRE_DECAY.keys())
        raise HTTPException(
            status_code=400,
            detail=f"Invalid genre: {genre}. Available: {available}"
        )

    multiplier = GenreDecayEngine.calculate_decay_multiplier(genre, days)

    return {
        "genre": genre,
        "days_since_release": days,
        "decay_multiplier": multiplier,
        "genre_parameters": GENRE_DECAY[genre]
    }


@app.post("/api/v1/platform/compare")
async def compare_platforms(request: PlatformCompareRequest):
    """Compare title performance across platforms."""
    from vdb_money_engine import PlatformComparisonEngine

    title = Title(
        fc_uid=request.title.fc_uid,
        title=request.title.title,
        content_type=request.title.content_type,
        genre=request.title.genre,
        runtime_minutes=request.title.runtime_minutes
    )

    # Validate platforms
    for platform in request.platform_views.keys():
        if platform not in PLATFORM_CONFIG:
            raise HTTPException(status_code=400, detail=f"Invalid platform: {platform}")

    result = PlatformComparisonEngine.compare_title_across_platforms(
        title, request.platform_views
    )

    return result


@app.get("/api/v1/clv/{platform}")
async def calculate_clv(
    platform: str,
    tenure_months: float = Query(default=24.0, ge=1, le=120)
):
    """Calculate Customer Lifetime Value for a platform."""
    if platform not in PLATFORM_CONFIG:
        raise HTTPException(status_code=404, detail=f"Platform '{platform}' not found")

    from vdb_money_engine import StreamingEconomicsCalculator

    result = StreamingEconomicsCalculator.calculate_clv(platform, tenure_months)

    return {
        "platform": platform,
        "result": result
    }


# ============================================================================
# Run Server
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
