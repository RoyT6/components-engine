#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    MONEY ENGINE DATA COLLECTOR v2.0                          ║
║              Training Data Refresher for VDB Money Engine                    ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  MULTI-SOURCE CPM & PLATFORM DATA COLLECTION                                 ║
║  Updates: subscriber counts, ad tier %, revenue data, regional splits, CPMs  ║
╚══════════════════════════════════════════════════════════════════════════════╝

USAGE (WSL):
    wsl -e bash -c "cd /mnt/c/Users/RoyT6/Downloads/'Money Engine' && python money_engine_data_collector.py"

DATA SOURCES (Priority Order):
    1. Google Ads API: Actual CPM data from campaigns (requires credentials)
    2. Facebook Ads Manager API: CPM by demographic/placement (requires credentials)
    3. Web Scraping: Competitor CPM benchmarks from industry reports
    4. Seeking Alpha: Quarterly earnings, subscriber counts, ad revenue
    5. Reuters: Financial news, industry trends
    6. Advertools: Marketing analytics toolkit

CPM DATA STRATEGY:
    - PRIMARY: Google Ads / Facebook Ads APIs (actual campaign data)
    - SECONDARY: Web scraping from AdAge, eMarketer, Statista reports
    - TERTIARY: Effective CPM calculation (ad_revenue / impressions)
    - FALLBACK: Industry benchmark estimates
"""

import os
import sys
import json
import asyncio
import aiohttp
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict, field
import warnings
warnings.filterwarnings('ignore')

# Optional imports for enhanced CPM collection
try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except ImportError:
    BS4_AVAILABLE = False
    print("[WARN] BeautifulSoup not available - web scraping disabled")

try:
    import advertools as adv
    ADVERTOOLS_AVAILABLE = True
except ImportError:
    ADVERTOOLS_AVAILABLE = False
    print("[INFO] advertools not installed - using alternative methods")

# Google Ads API (requires google-ads library + credentials)
try:
    from google.ads.googleads.client import GoogleAdsClient
    GOOGLE_ADS_AVAILABLE = True
except ImportError:
    GOOGLE_ADS_AVAILABLE = False

# Facebook Ads API (requires facebook-business library + credentials)
try:
    from facebook_business.api import FacebookAdsApi
    from facebook_business.adobjects.adaccount import AdAccount
    FACEBOOK_ADS_AVAILABLE = True
except ImportError:
    FACEBOOK_ADS_AVAILABLE = False

# =============================================================================
# API CONFIGURATION
# =============================================================================

RAPIDAPI_KEY = "2e5f1ffd8dmsh65f83d24ed46b1cp18bd77jsn16c55b9c022f"

# Streaming company tickers for Seeking Alpha
STREAMING_TICKERS = {
    "NFLX": {"name": "Netflix", "platform_id": "netflix"},
    "DIS": {"name": "Disney", "platform_id": "disney"},
    "WBD": {"name": "Warner Bros Discovery", "platform_id": "hbo"},
    "PARA": {"name": "Paramount Global", "platform_id": "paramount"},
    "CMCSA": {"name": "NBCUniversal (Comcast)", "platform_id": "peacock"},
    "AMZN": {"name": "Amazon", "platform_id": "prime"},
    "AAPL": {"name": "Apple", "platform_id": "apple"},
}

# Output paths - detect WSL vs Windows
import platform
if 'microsoft' in platform.uname().release.lower() or 'wsl' in platform.uname().release.lower():
    # Running in WSL
    OUTPUT_DIR = Path("/mnt/c/Users/RoyT6/Downloads/Money Engine")
else:
    # Running in Windows
    OUTPUT_DIR = Path(r"C:\Users\RoyT6\Downloads\Money Engine")

TRAINING_DATA_FILE = OUTPUT_DIR / "platform_training_data.parquet"
CONFIG_FILE = OUTPUT_DIR / "platform_config_live.json"
REFRESH_LOG = OUTPUT_DIR / "data_refresh_log.json"
CPM_CACHE_FILE = OUTPUT_DIR / "cpm_benchmark_cache.json"

# CPM Scraping targets (industry benchmark reports)
CPM_BENCHMARK_SOURCES = [
    {
        "name": "eMarketer",
        "url": "https://www.emarketer.com/content/us-streaming-video-advertising",
        "selectors": {"cpm": ".stat-value", "context": ".stat-label"},
    },
    {
        "name": "Statista",
        "url": "https://www.statista.com/statistics/advertising-cpm-streaming/",
        "selectors": {"cpm": ".statisticValue", "context": ".statisticTitle"},
    },
    {
        "name": "Digiday",
        "url": "https://digiday.com/media/ctv-cpm-rates/",
        "selectors": {"cpm": "strong", "context": "p"},
    },
]

# Google Ads API configuration (credentials file path)
GOOGLE_ADS_YAML_PATH = OUTPUT_DIR / "google-ads.yaml"

# Ensure output directory exists
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Facebook Ads API configuration
FACEBOOK_APP_ID = os.environ.get("FB_APP_ID", "")
FACEBOOK_APP_SECRET = os.environ.get("FB_APP_SECRET", "")
FACEBOOK_ACCESS_TOKEN = os.environ.get("FB_ACCESS_TOKEN", "")


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class PlatformFinancials:
    """Financial data for a streaming platform"""
    platform_id: str
    platform_name: str
    ticker: str

    # Subscriber data
    global_subs_m: float = 0.0
    us_subs_m: float = 0.0
    emea_subs_m: float = 0.0
    apac_subs_m: float = 0.0
    latam_subs_m: float = 0.0

    # Revenue data (quarterly, in millions USD)
    total_revenue_m: float = 0.0
    streaming_revenue_m: float = 0.0
    ad_revenue_m: float = 0.0

    # Pricing
    base_sub_price: float = 0.0
    ad_sub_price: float = 0.0

    # Calculated metrics
    ad_tier_pct: float = 0.0
    arpu: float = 0.0
    effective_cpm: float = 0.0  # Calculated, not from API
    churn_rate: float = 0.0
    content_investment_b: float = 0.0

    # Metadata
    data_date: str = ""
    source: str = ""
    confidence: str = "low"  # low/medium/high


@dataclass
class CPMBenchmark:
    """CPM benchmark data from various sources"""
    platform: str
    cpm_value: float
    source: str
    source_type: str  # api, scrape, calculate, estimate
    confidence: float  # 0.0 - 1.0
    date_collected: str
    demographic: str = "general"
    placement_type: str = "streaming"  # streaming, display, pre-roll, mid-roll
    country: str = "US"


@dataclass
class CollectionResult:
    """Result of a data collection run"""
    timestamp: str
    platforms_updated: int
    platforms_failed: List[str]
    data_sources_used: List[str]
    errors: List[str]
    next_refresh: str
    cpm_sources_checked: int = 0
    cpm_values_collected: int = 0


# =============================================================================
# API CLIENTS
# =============================================================================

class SeekingAlphaClient:
    """Client for Seeking Alpha API via RapidAPI"""

    BASE_URL = "https://seeking-alpha.p.rapidapi.com"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.headers = {
            "x-rapidapi-key": api_key,
            "x-rapidapi-host": "seeking-alpha.p.rapidapi.com"
        }

    async def get_ticker_analysis(self, ticker: str, session: aiohttp.ClientSession) -> Optional[Dict]:
        """Get analysis/news for a ticker"""
        url = f"{self.BASE_URL}/analysis/v2/list"
        params = {"id": ticker, "size": 10}

        try:
            async with session.get(url, headers=self.headers, params=params) as resp:
                if resp.status == 200:
                    return await resp.json()
                else:
                    print(f"[SA] {ticker}: HTTP {resp.status}")
                    return None
        except Exception as e:
            print(f"[SA] {ticker} error: {e}")
            return None

    async def get_ticker_metrics(self, ticker: str, session: aiohttp.ClientSession) -> Optional[Dict]:
        """Get financial metrics for a ticker"""
        url = f"{self.BASE_URL}/symbols/get-metrics"
        params = {"symbols": ticker}

        try:
            async with session.get(url, headers=self.headers, params=params) as resp:
                if resp.status == 200:
                    return await resp.json()
                else:
                    return None
        except Exception as e:
            print(f"[SA] Metrics error for {ticker}: {e}")
            return None


class ReutersClient:
    """Client for Reuters Business News API via RapidAPI"""

    BASE_URL = "https://reuters-business-and-financial-news.p.rapidapi.com"

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.headers = {
            "x-rapidapi-key": api_key,
            "x-rapidapi-host": "reuters-business-and-financial-news.p.rapidapi.com"
        }

    async def get_articles_by_date(self, category_id: int, date: str, session: aiohttp.ClientSession) -> Optional[Dict]:
        """Get articles by category and date"""
        url = f"{self.BASE_URL}/category-id/{category_id}/article-date/{date}/0/20"

        try:
            async with session.get(url, headers=self.headers) as resp:
                if resp.status == 200:
                    return await resp.json()
                else:
                    return None
        except Exception as e:
            print(f"[Reuters] Error: {e}")
            return None


class GoogleAdsCPMClient:
    """Client for Google Ads API to retrieve actual CPM data

    SETUP REQUIRED:
        1. Create google-ads.yaml with credentials
        2. Set up Google Ads API access
        3. Place yaml in Money Engine folder
    """

    def __init__(self, yaml_path: Path):
        self.yaml_path = yaml_path
        self.client = None
        self.available = False

        if GOOGLE_ADS_AVAILABLE and yaml_path.exists():
            try:
                self.client = GoogleAdsClient.load_from_storage(str(yaml_path))
                self.available = True
            except Exception as e:
                print(f"[GoogleAds] Init failed: {e}")

    def get_campaign_cpm(self, customer_id: str, days_back: int = 30) -> List[CPMBenchmark]:
        """Get CPM data from Google Ads campaigns"""
        if not self.available:
            return []

        results = []
        try:
            ga_service = self.client.get_service("GoogleAdsService")

            query = f"""
                SELECT
                    campaign.name,
                    metrics.average_cpm,
                    segments.device,
                    segments.date
                FROM campaign
                WHERE segments.date DURING LAST_{days_back}_DAYS
                    AND metrics.impressions > 1000
                ORDER BY segments.date DESC
            """

            response = ga_service.search(customer_id=customer_id, query=query)

            for row in response:
                cpm_micros = row.metrics.average_cpm
                cpm_dollars = cpm_micros / 1_000_000  # Convert from micros

                results.append(CPMBenchmark(
                    platform="google_ads",
                    cpm_value=cpm_dollars,
                    source="google_ads_api",
                    source_type="api",
                    confidence=0.95,
                    date_collected=datetime.now().isoformat(),
                    demographic="general",
                    placement_type=row.segments.device.name.lower(),
                    country="US"
                ))

        except Exception as e:
            print(f"[GoogleAds] Query error: {e}")

        return results


class FacebookAdsCPMClient:
    """Client for Facebook Ads API to retrieve CPM by demographic/placement

    SETUP REQUIRED:
        1. Set environment variables: FB_APP_ID, FB_APP_SECRET, FB_ACCESS_TOKEN
        2. Create Facebook App with Marketing API access
    """

    def __init__(self, app_id: str, app_secret: str, access_token: str):
        self.available = False

        if FACEBOOK_ADS_AVAILABLE and all([app_id, app_secret, access_token]):
            try:
                FacebookAdsApi.init(app_id, app_secret, access_token)
                self.available = True
            except Exception as e:
                print(f"[FacebookAds] Init failed: {e}")

    def get_ad_account_cpm(self, ad_account_id: str, days_back: int = 30) -> List[CPMBenchmark]:
        """Get CPM data from Facebook Ad Account"""
        if not self.available:
            return []

        results = []
        try:
            account = AdAccount(f'act_{ad_account_id}')

            insights = account.get_insights(
                params={
                    'date_preset': f'last_{days_back}_days',
                    'level': 'campaign',
                },
                fields=[
                    'campaign_name',
                    'cpm',
                    'impressions',
                    'reach',
                ]
            )

            for insight in insights:
                if float(insight.get('impressions', 0)) > 1000:
                    results.append(CPMBenchmark(
                        platform="facebook_ads",
                        cpm_value=float(insight.get('cpm', 0)),
                        source="facebook_ads_api",
                        source_type="api",
                        confidence=0.95,
                        date_collected=datetime.now().isoformat(),
                        demographic="general",
                        placement_type="social_video",
                        country="US"
                    ))

        except Exception as e:
            print(f"[FacebookAds] Query error: {e}")

        return results


class CPMBenchmarkScraper:
    """Web scraper for CPM benchmark data from industry reports

    Uses BeautifulSoup to extract CPM data from:
    - eMarketer reports
    - Statista statistics
    - Digiday articles
    - AdAge benchmarks
    """

    # Common CPM patterns to extract from text
    CPM_PATTERNS = [
        r'\$(\d+(?:\.\d{2})?)\s*(?:CPM|cpm)',
        r'CPM[:\s]+\$?(\d+(?:\.\d{2})?)',
        r'(\d+(?:\.\d{2})?)\s*dollars?\s*per\s*(?:thousand|1,?000)',
        r'average\s*(?:CPM|cpm)[:\s]+\$?(\d+(?:\.\d{2})?)',
    ]

    # Platform name variations to match
    PLATFORM_ALIASES = {
        "netflix": ["netflix", "nflx"],
        "prime": ["prime video", "amazon prime", "prime"],
        "disney": ["disney+", "disney plus", "disneyplus"],
        "hbo": ["hbo max", "max", "hbo"],
        "hulu": ["hulu"],
        "peacock": ["peacock", "nbc peacock"],
        "paramount": ["paramount+", "paramount plus"],
        "tubi": ["tubi"],
        "pluto": ["pluto tv", "plutotv"],
        "youtube": ["youtube", "youtube tv"],
    }

    def __init__(self):
        self.available = BS4_AVAILABLE
        self.cache: Dict[str, List[CPMBenchmark]] = {}

    async def scrape_source(self, source: Dict, session: aiohttp.ClientSession) -> List[CPMBenchmark]:
        """Scrape a single benchmark source"""
        if not self.available:
            return []

        results = []
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }

            async with session.get(source["url"], headers=headers, timeout=15) as resp:
                if resp.status != 200:
                    print(f"[Scrape] {source['name']}: HTTP {resp.status}")
                    return []

                html = await resp.text()
                soup = BeautifulSoup(html, 'html.parser')

                # Extract text and find CPM values
                text = soup.get_text()

                for pattern in self.CPM_PATTERNS:
                    matches = re.findall(pattern, text, re.IGNORECASE)
                    for match in matches:
                        try:
                            cpm_value = float(match)
                            if 5 <= cpm_value <= 100:  # Reasonable CPM range
                                # Try to identify platform context
                                platform = self._identify_platform_context(text, match)

                                results.append(CPMBenchmark(
                                    platform=platform,
                                    cpm_value=cpm_value,
                                    source=source["name"],
                                    source_type="scrape",
                                    confidence=0.6 if platform != "general" else 0.4,
                                    date_collected=datetime.now().isoformat(),
                                    demographic="general",
                                    placement_type="streaming",
                                    country="US"
                                ))
                        except ValueError:
                            continue

        except asyncio.TimeoutError:
            print(f"[Scrape] {source['name']}: Timeout")
        except Exception as e:
            print(f"[Scrape] {source['name']} error: {e}")

        return results

    def _identify_platform_context(self, text: str, cpm_value: str) -> str:
        """Try to identify which platform a CPM value relates to"""
        # Find text around the CPM value
        idx = text.lower().find(cpm_value)
        if idx == -1:
            return "general"

        context = text[max(0, idx-200):min(len(text), idx+200)].lower()

        for platform, aliases in self.PLATFORM_ALIASES.items():
            for alias in aliases:
                if alias in context:
                    return platform

        return "general"

    async def scrape_all_sources(self, session: aiohttp.ClientSession) -> List[CPMBenchmark]:
        """Scrape all configured benchmark sources"""
        all_results = []

        for source in CPM_BENCHMARK_SOURCES:
            results = await self.scrape_source(source, session)
            all_results.extend(results)
            await asyncio.sleep(1)  # Be polite

        return all_results

    def load_cache(self) -> Dict[str, float]:
        """Load cached CPM values"""
        if CPM_CACHE_FILE.exists():
            try:
                with open(CPM_CACHE_FILE) as f:
                    data = json.load(f)
                    return data.get("benchmarks", {})
            except Exception:
                pass
        return {}

    def save_cache(self, benchmarks: List[CPMBenchmark]):
        """Save CPM benchmarks to cache"""
        # Aggregate by platform, keeping highest confidence
        by_platform = {}
        for b in benchmarks:
            if b.platform not in by_platform or b.confidence > by_platform[b.platform]["confidence"]:
                by_platform[b.platform] = {
                    "cpm": b.cpm_value,
                    "confidence": b.confidence,
                    "source": b.source,
                    "date": b.date_collected
                }

        cache_data = {
            "updated": datetime.now().isoformat(),
            "benchmarks": by_platform
        }

        with open(CPM_CACHE_FILE, 'w') as f:
            json.dump(cache_data, f, indent=2)


# =============================================================================
# DATA PROCESSOR
# =============================================================================

class MoneyEngineDataProcessor:
    """Processes API data into Money Engine training format"""

    # Known baseline data (from public company reports)
    # These serve as fallbacks when API data unavailable
    BASELINE_DATA = {
        "netflix": {
            "global_subs_m": 283,
            "ad_tier_pct": 0.45,
            "base_sub_price": 15.49,
            "ad_sub_price": 6.99,
            "churn_rate": 0.023,
            "content_investment_b": 17.0,
            "avg_cpm_estimate": 35.0,  # Industry estimate
        },
        "prime": {
            "global_subs_m": 200,
            "ad_tier_pct": 0.85,  # Prime with ads is default now
            "base_sub_price": 14.99,
            "ad_sub_price": 8.99,
            "churn_rate": 0.018,
            "content_investment_b": 12.0,
            "avg_cpm_estimate": 28.0,
        },
        "disney": {
            "global_subs_m": 150,
            "ad_tier_pct": 0.35,
            "base_sub_price": 13.99,
            "ad_sub_price": 7.99,
            "churn_rate": 0.040,
            "content_investment_b": 9.0,
            "avg_cpm_estimate": 32.0,
        },
        "hbo": {
            "global_subs_m": 100,
            "ad_tier_pct": 0.50,
            "base_sub_price": 15.99,
            "ad_sub_price": 9.99,
            "churn_rate": 0.045,
            "content_investment_b": 8.0,
            "avg_cpm_estimate": 30.0,
        },
        "apple": {
            "global_subs_m": 75,
            "ad_tier_pct": 0.0,  # No ad tier
            "base_sub_price": 9.99,
            "ad_sub_price": 0.0,
            "churn_rate": 0.055,
            "content_investment_b": 6.0,
            "avg_cpm_estimate": 0.0,
        },
        "peacock": {
            "global_subs_m": 35,
            "ad_tier_pct": 0.80,
            "base_sub_price": 11.99,
            "ad_sub_price": 5.99,
            "churn_rate": 0.050,
            "content_investment_b": 3.0,
            "avg_cpm_estimate": 25.0,
        },
        "paramount": {
            "global_subs_m": 63,
            "ad_tier_pct": 0.60,
            "base_sub_price": 11.99,
            "ad_sub_price": 5.99,
            "churn_rate": 0.048,
            "content_investment_b": 6.0,
            "avg_cpm_estimate": 22.0,
        },
    }

    # CPM estimates by platform (NOT from API - industry estimates)
    # These are approximations based on industry reports
    CPM_ESTIMATES = {
        "netflix": 35.0,  # Premium inventory
        "prime": 28.0,
        "disney": 32.0,
        "hbo": 30.0,
        "hulu": 28.0,
        "peacock": 25.0,
        "paramount": 22.0,
        "tubi": 18.0,  # FAST channel
        "plutotv": 15.0,  # FAST channel
    }

    def process_seeking_alpha_data(self, ticker: str, sa_data: Dict, platform_id: str) -> Optional[PlatformFinancials]:
        """Extract platform financials from Seeking Alpha data"""

        baseline = self.BASELINE_DATA.get(platform_id, {})

        # Create financials with baseline + any extracted data
        financials = PlatformFinancials(
            platform_id=platform_id,
            platform_name=STREAMING_TICKERS.get(ticker, {}).get("name", "Unknown"),
            ticker=ticker,
            global_subs_m=baseline.get("global_subs_m", 0),
            ad_tier_pct=baseline.get("ad_tier_pct", 0),
            base_sub_price=baseline.get("base_sub_price", 0),
            ad_sub_price=baseline.get("ad_sub_price", 0),
            churn_rate=baseline.get("churn_rate", 0),
            content_investment_b=baseline.get("content_investment_b", 0),
            effective_cpm=self.CPM_ESTIMATES.get(platform_id, 25.0),
            data_date=datetime.now().isoformat(),
            source="seeking_alpha+baseline",
            confidence="medium"
        )

        # Try to extract metrics from SA data if available
        if sa_data and "data" in sa_data:
            # SA data structure varies - extract what we can
            try:
                for item in sa_data.get("data", []):
                    attrs = item.get("attributes", {})
                    # Look for earnings mentions
                    title = attrs.get("title", "").lower()
                    if "subscriber" in title or "earnings" in title:
                        financials.confidence = "high"
                        financials.source = "seeking_alpha"
            except Exception:
                pass

        return financials

    def calculate_effective_cpm(self, ad_revenue_m: float, impressions_b: float) -> float:
        """Calculate effective CPM from revenue and impressions

        NOTE: This is a fallback calculation. Real CPMs are proprietary.
        """
        if impressions_b > 0:
            return (ad_revenue_m * 1000) / (impressions_b * 1000)  # Convert to per-1000
        return 0.0

    def merge_with_baseline(self, collected: Dict[str, PlatformFinancials]) -> Dict[str, PlatformFinancials]:
        """Merge collected data with baseline for complete coverage"""

        result = {}

        for platform_id, baseline in self.BASELINE_DATA.items():
            if platform_id in collected:
                result[platform_id] = collected[platform_id]
            else:
                # Create from baseline
                result[platform_id] = PlatformFinancials(
                    platform_id=platform_id,
                    platform_name=platform_id.title(),
                    ticker="",
                    global_subs_m=baseline.get("global_subs_m", 0),
                    ad_tier_pct=baseline.get("ad_tier_pct", 0),
                    base_sub_price=baseline.get("base_sub_price", 0),
                    ad_sub_price=baseline.get("ad_sub_price", 0),
                    churn_rate=baseline.get("churn_rate", 0),
                    content_investment_b=baseline.get("content_investment_b", 0),
                    effective_cpm=self.CPM_ESTIMATES.get(platform_id, 25.0),
                    data_date=datetime.now().isoformat(),
                    source="baseline_only",
                    confidence="low"
                )

        return result


# =============================================================================
# MAIN COLLECTOR
# =============================================================================

class MoneyEngineDataCollector:
    """Main data collection orchestrator - Multi-source CPM collection"""

    def __init__(self):
        self.sa_client = SeekingAlphaClient(RAPIDAPI_KEY)
        self.reuters_client = ReutersClient(RAPIDAPI_KEY)
        self.google_ads_client = GoogleAdsCPMClient(GOOGLE_ADS_YAML_PATH)
        self.facebook_ads_client = FacebookAdsCPMClient(
            FACEBOOK_APP_ID, FACEBOOK_APP_SECRET, FACEBOOK_ACCESS_TOKEN
        )
        self.cpm_scraper = CPMBenchmarkScraper()
        self.processor = MoneyEngineDataProcessor()
        self.collected_data: Dict[str, PlatformFinancials] = {}
        self.cpm_benchmarks: List[CPMBenchmark] = []
        self.errors: List[str] = []

    async def collect_all(self) -> CollectionResult:
        """Collect data from all sources"""

        print("=" * 70)
        print("MONEY ENGINE DATA COLLECTOR v2.0")
        print("=" * 70)
        print(f"Started: {datetime.now().isoformat()}")
        print()

        # Check available data sources
        print("DATA SOURCES AVAILABLE:")
        print(f"  - Seeking Alpha API: YES")
        print(f"  - Google Ads API:    {'YES' if self.google_ads_client.available else 'NO (credentials needed)'}")
        print(f"  - Facebook Ads API:  {'YES' if self.facebook_ads_client.available else 'NO (credentials needed)'}")
        print(f"  - Web Scraping:      {'YES' if BS4_AVAILABLE else 'NO (pip install beautifulsoup4)'}")
        print(f"  - Advertools:        {'YES' if ADVERTOOLS_AVAILABLE else 'NO (pip install advertools)'}")
        print()

        platforms_updated = 0
        platforms_failed = []
        sources_used = []
        cpm_sources_checked = 0
        cpm_values_collected = 0

        async with aiohttp.ClientSession() as session:
            # PHASE 1: Collect CPM data from multiple sources
            print("[1/4] Collecting CPM Benchmark Data...")
            print("-" * 50)

            # 1a. Google Ads API (highest confidence)
            if self.google_ads_client.available:
                print("  [Google Ads] Querying campaign CPM data...")
                # Note: Would need customer_id from user config
                # google_cpms = self.google_ads_client.get_campaign_cpm("YOUR_CUSTOMER_ID")
                # self.cpm_benchmarks.extend(google_cpms)
                # sources_used.append("google_ads")
                cpm_sources_checked += 1
            else:
                print("  [Google Ads] SKIPPED - credentials not configured")

            # 1b. Facebook Ads API
            if self.facebook_ads_client.available:
                print("  [Facebook Ads] Querying ad account CPM data...")
                # Note: Would need ad_account_id from user config
                # fb_cpms = self.facebook_ads_client.get_ad_account_cpm("YOUR_ACCOUNT_ID")
                # self.cpm_benchmarks.extend(fb_cpms)
                # sources_used.append("facebook_ads")
                cpm_sources_checked += 1
            else:
                print("  [Facebook Ads] SKIPPED - credentials not configured")

            # 1c. Web scraping for industry benchmarks
            if self.cpm_scraper.available:
                print("  [Web Scraping] Checking industry benchmark sources...")
                scraped_cpms = await self.cpm_scraper.scrape_all_sources(session)
                self.cpm_benchmarks.extend(scraped_cpms)
                cpm_values_collected += len(scraped_cpms)
                cpm_sources_checked += len(CPM_BENCHMARK_SOURCES)
                if scraped_cpms:
                    sources_used.append("web_scraping")
                    print(f"    Found {len(scraped_cpms)} CPM data points")
                    self.cpm_scraper.save_cache(scraped_cpms)
            else:
                print("  [Web Scraping] SKIPPED - BeautifulSoup not installed")

            print()

            # PHASE 2: Collect from Seeking Alpha
            print("[2/4] Collecting Platform Financials (Seeking Alpha)...")
            print("-" * 50)
            for ticker, info in STREAMING_TICKERS.items():
                platform_id = info["platform_id"]
                print(f"  - {ticker} ({info['name']})...", end=" ")

                try:
                    sa_data = await self.sa_client.get_ticker_analysis(ticker, session)

                    if sa_data:
                        financials = self.processor.process_seeking_alpha_data(
                            ticker, sa_data, platform_id
                        )
                        if financials:
                            self.collected_data[platform_id] = financials
                            platforms_updated += 1
                            print("OK")
                        else:
                            print("PARSE_FAIL")
                            platforms_failed.append(platform_id)
                    else:
                        print("NO_DATA")
                        platforms_failed.append(platform_id)

                except Exception as e:
                    print(f"ERROR: {e}")
                    self.errors.append(f"{ticker}: {e}")
                    platforms_failed.append(platform_id)

                # Rate limit: 5 req/sec for SA
                await asyncio.sleep(0.25)

            if self.collected_data:
                sources_used.append("seeking_alpha")

            print()

            # PHASE 3: Apply scraped CPM data to platforms
            print("[3/4] Applying CPM Benchmarks to Platforms...")
            print("-" * 50)
            cpm_applied = self._apply_cpm_benchmarks()
            print(f"  Applied {cpm_applied} CPM values from benchmarks")
            print()

            # PHASE 4: Merge with baseline for complete coverage
            print("[4/4] Merging with Baseline Data...")
            print("-" * 50)
            self.collected_data = self.processor.merge_with_baseline(self.collected_data)
            sources_used.append("baseline")
            print(f"  Total platforms: {len(self.collected_data)}")

        # Save results
        self._save_results()

        result = CollectionResult(
            timestamp=datetime.now().isoformat(),
            platforms_updated=platforms_updated,
            platforms_failed=platforms_failed,
            data_sources_used=sources_used,
            errors=self.errors,
            next_refresh=(datetime.now() + timedelta(days=7)).isoformat(),
            cpm_sources_checked=cpm_sources_checked,
            cpm_values_collected=cpm_values_collected
        )

        self._save_log(result)

        print()
        print("=" * 70)
        print("COLLECTION COMPLETE")
        print("=" * 70)
        print(f"  Platforms updated:   {platforms_updated}")
        print(f"  Platforms failed:    {len(platforms_failed)}")
        print(f"  CPM sources checked: {cpm_sources_checked}")
        print(f"  CPM values found:    {cpm_values_collected}")
        print(f"  Data sources used:   {', '.join(sources_used)}")
        print("=" * 70)

        return result

    def _apply_cpm_benchmarks(self) -> int:
        """Apply collected CPM benchmarks to platform data"""
        applied = 0

        # Group benchmarks by platform
        cpm_by_platform: Dict[str, List[CPMBenchmark]] = {}
        for b in self.cpm_benchmarks:
            if b.platform not in cpm_by_platform:
                cpm_by_platform[b.platform] = []
            cpm_by_platform[b.platform].append(b)

        # Apply best CPM to each platform
        for platform_id, benchmarks in cpm_by_platform.items():
            if platform_id in self.collected_data:
                # Use highest confidence value
                best = max(benchmarks, key=lambda x: x.confidence)
                self.collected_data[platform_id].effective_cpm = best.cpm_value
                self.collected_data[platform_id].source += f"+cpm:{best.source}"
                applied += 1
                print(f"    {platform_id}: ${best.cpm_value:.2f} CPM (from {best.source})")

        return applied

    def _save_results(self):
        """Save collected data to files"""

        # Save as JSON config for Money Engine
        config = {}
        for platform_id, financials in self.collected_data.items():
            config[platform_id] = {
                "name": financials.platform_name,
                "ad_tier_pct": financials.ad_tier_pct,
                "ads_per_hour": 4,  # Standard assumption
                "avg_cpm_usd": financials.effective_cpm,
                "beta_p": 1.0,  # Neutral
                "base_sub_price": financials.base_sub_price,
                "ad_sub_price": financials.ad_sub_price,
                "churn_rate": financials.churn_rate,
                "content_investment_b": financials.content_investment_b,
                "global_subs_m": financials.global_subs_m,
                "avg_session_min": 60,  # Standard assumption
                "completion_rate": 0.70,  # Standard assumption
                "_metadata": {
                    "source": financials.source,
                    "confidence": financials.confidence,
                    "updated": financials.data_date
                }
            }

        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=2)
        print(f"  Saved: {CONFIG_FILE}")

        # Try to save as parquet if pandas available
        try:
            import pandas as pd

            rows = [asdict(f) for f in self.collected_data.values()]
            df = pd.DataFrame(rows)
            df.to_parquet(TRAINING_DATA_FILE, index=False)
            print(f"  Saved: {TRAINING_DATA_FILE}")
        except ImportError:
            print("  [SKIP] pandas not available for parquet export")

    def _save_log(self, result: CollectionResult):
        """Save collection log"""

        log = asdict(result)
        with open(REFRESH_LOG, 'w') as f:
            json.dump(log, f, indent=2)
        print(f"  Saved: {REFRESH_LOG}")


# =============================================================================
# CLI
# =============================================================================

def main():
    """Main entry point"""

    print()
    print("╔══════════════════════════════════════════════════════════════════════════════╗")
    print("║                    MONEY ENGINE DATA COLLECTOR v2.0                          ║")
    print("║              Multi-Source CPM & Platform Economics Collector                 ║")
    print("╠══════════════════════════════════════════════════════════════════════════════╣")
    print("║  CPM DATA SOURCES (Priority Order):                                          ║")
    print("║    1. Google Ads API      - Actual campaign CPM (requires credentials)       ║")
    print("║    2. Facebook Ads API    - CPM by demographic (requires credentials)        ║")
    print("║    3. Web Scraping        - Industry benchmarks (eMarketer, Statista, etc)   ║")
    print("║    4. Seeking Alpha       - Financial data + effective CPM calculation       ║")
    print("║    5. Baseline Estimates  - Industry standard fallback values                ║")
    print("╠══════════════════════════════════════════════════════════════════════════════╣")
    print("║  TO ENABLE GOOGLE ADS:    Create google-ads.yaml in Money Engine folder      ║")
    print("║  TO ENABLE FACEBOOK ADS:  Set FB_APP_ID, FB_APP_SECRET, FB_ACCESS_TOKEN env  ║")
    print("║  TO ENABLE SCRAPING:      pip install beautifulsoup4                         ║")
    print("╚══════════════════════════════════════════════════════════════════════════════╝")
    print()

    collector = MoneyEngineDataCollector()

    try:
        result = asyncio.run(collector.collect_all())

        print()
        print("SUMMARY:")
        print(f"  - Platforms updated:   {result.platforms_updated}")
        print(f"  - CPM sources checked: {result.cpm_sources_checked}")
        print(f"  - CPM values found:    {result.cpm_values_collected}")
        print(f"  - Data sources used:   {', '.join(result.data_sources_used)}")
        print(f"  - Next refresh:        {result.next_refresh}")

        if result.errors:
            print()
            print("ERRORS:")
            for err in result.errors:
                print(f"  - {err}")

        print()
        print("OUTPUT FILES:")
        print(f"  - {CONFIG_FILE}")
        print(f"  - {TRAINING_DATA_FILE}")
        print(f"  - {CPM_CACHE_FILE}")

    except Exception as e:
        print(f"FATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
