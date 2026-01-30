"""
Streaming Platform Country Allocator Engine
============================================
Version: 1.0.0
Schema: SCHEMA_V25.00
Algorithm: CRANBERRY/ALGO 95.2

Three-Stage Allocation Pipeline:
  STAGE 1: Season Allocation (decay model + viewer types)
  STAGE 2: Country Allocation (22 countries)
  STAGE 3: Platform Allocation (66+ platforms, availability-gated)

Author: ViewerDBX Engine Team
Created: 2026-01-20
"""

import json
import os
import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from pathlib import Path
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


# =============================================================================
# CONFIGURATION & CONSTANTS
# =============================================================================

@dataclass
class AllocatorConfig:
    """Configuration for the allocation engine."""

    # File paths (relative to base_path)
    base_path: str = r"C:\Users\RoyT6\Downloads"

    # Component files
    country_weights_file: str = "Components/Weighters/country_viewership_weights_2025.json"
    platform_matrix_file: str = "Components/Streamers By Country/country_platform_weighting_matrix_v1.json"
    streaming_lookup_dir: str = "Components/Streamers By Country"
    schema_file: str = "Schema/SCHEMA_V25.00.json"

    # Netflix data
    netflix_data_file: str = "Views TRaining Data/What_We_Watched_A_Netflix_Engagement_Report_2024Jan-Jun.xlsx"

    # Output settings
    output_dir: str = "Output/Allocations"

    # Season decay parameters by genre
    genre_decay_rates: Dict[str, float] = field(default_factory=lambda: {
        "drama": 0.75,           # 25% decay per older season
        "comedy": 0.70,          # 30% decay
        "action": 0.72,          # 28% decay
        "thriller": 0.73,        # 27% decay
        "horror": 0.68,          # 32% decay
        "sci-fi": 0.78,          # 22% decay (fans rewatch more)
        "fantasy": 0.80,         # 20% decay (high rewatch value)
        "animation": 0.82,       # 18% decay (very rewatchable)
        "documentary": 0.65,     # 35% decay (less rewatch)
        "reality": 0.60,         # 40% decay (lowest rewatch)
        "crime": 0.74,           # 26% decay
        "romance": 0.71,         # 29% decay
        "default": 0.73          # Default decay rate
    })

    # Viewer type distribution (must sum to 1.0)
    viewer_types: Dict[str, float] = field(default_factory=lambda: {
        "continuers": 0.45,      # Watch each season upon release
        "acquired": 0.35,        # Discovered show, start from S1
        "rewatchers": 0.20       # Anticipate new seasons, rewatch old ones
    })

    # 22 canonical countries from SCHEMA_V25.00
    canonical_countries: List[str] = field(default_factory=lambda: [
        "US", "CN", "IN", "GB", "BR", "DE", "JP", "FR", "CA", "MX",
        "AU", "ES", "IT", "KR", "NL", "SE", "SG", "HK", "IE", "RU", "TR", "ROW"
    ])


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class SeasonAllocation:
    """Represents allocated views for a single season."""
    title: str
    season_number: int
    total_views: int
    continuer_views: int
    acquired_views: int
    rewatcher_views: int
    decay_factor: float
    genre: str


@dataclass
class CountryAllocation:
    """Represents allocated views for a country."""
    country_code: str
    country_name: str
    views: int
    weight_percent: float
    region: str


@dataclass
class PlatformAllocation:
    """Represents allocated views for a platform in a country."""
    platform_id: str
    platform_name: str
    country_code: str
    views: int
    weight_percent: float
    platform_type: str  # SVOD, AVOD, BVOD, vMVPD
    is_available: bool


@dataclass
class FullAllocation:
    """
    Complete allocation record for Star Schema output.

    fc_uid format: {imdb_id}_s{season_number} or {tmdb_id}_s{season_number}
    Examples:
        - tt1234567_s01 (IMDB-based)
        - tmdb_12345_s03 (TMDB-based)
    """
    fc_uid: str  # Format: tt#######_s## or tmdb_#####_s##
    title: str
    season_number: int
    country_code: str
    platform_id: str
    views: int
    # Metadata
    genre: str
    viewer_type_breakdown: Dict[str, int]
    allocation_timestamp: str
    imdb_id: Optional[str] = None
    tmdb_id: Optional[str] = None


# =============================================================================
# STAGE 1: SEASON ALLOCATOR ENGINE
# =============================================================================

class SeasonAllocatorEngine:
    """
    Allocates global views across seasons using a decay model.

    Viewer Types:
    - Continuers: Watch each season upon release (views concentrate on latest season)
    - Acquired: Discover show during period, start from S1 (views spread across all seasons)
    - Rewatchers: Anticipate new seasons, rewatch previous ones (boost to all seasons)
    """

    def __init__(self, config: AllocatorConfig):
        self.config = config
        self.genre_decay_rates = config.genre_decay_rates
        self.viewer_types = config.viewer_types

    def get_decay_rate(self, genre: str) -> float:
        """Get decay rate for a genre, with fallback to default."""
        genre_lower = genre.lower().strip() if genre else "default"

        # Check for exact match first
        if genre_lower in self.genre_decay_rates:
            return self.genre_decay_rates[genre_lower]

        # Check for partial matches (e.g., "sci-fi" in "Action|Sci-Fi")
        for key, rate in self.genre_decay_rates.items():
            if key in genre_lower:
                return rate

        return self.genre_decay_rates["default"]

    def calculate_season_weights(
        self,
        max_seasons: int,
        latest_available_season: int,
        genre: str
    ) -> Dict[int, Dict[str, float]]:
        """
        Calculate view weights for each season based on viewer types.

        Returns dict: {season_number: {viewer_type: weight}}
        """
        decay_rate = self.get_decay_rate(genre)
        weights = {}

        for season in range(1, latest_available_season + 1):
            seasons_from_latest = latest_available_season - season

            # Base decay factor (older seasons get less weight)
            base_decay = decay_rate ** seasons_from_latest

            # Calculate weights by viewer type
            weights[season] = {
                # Continuers: heavily weighted toward latest season
                "continuers": 1.0 if season == latest_available_season else base_decay * 0.1,

                # Acquired viewers: more evenly distributed, slight preference for earlier seasons
                "acquired": 1.0 / latest_available_season * (1.2 if season <= 2 else 1.0),

                # Rewatchers: boost all seasons, especially penultimate
                "rewatchers": base_decay * (1.3 if season == latest_available_season - 1 else 1.0)
            }

        return weights

    def allocate_views_to_seasons(
        self,
        title: str,
        global_views: int,
        max_seasons: int,
        latest_available_season: int,
        genre: str = "default"
    ) -> List[SeasonAllocation]:
        """
        Allocate global views across seasons for a single title.

        Args:
            title: Show title
            global_views: Total views to allocate
            max_seasons: Maximum seasons ever released
            latest_available_season: Latest season available during reporting period
            genre: Primary genre for decay rate selection

        Returns:
            List of SeasonAllocation objects
        """
        if latest_available_season <= 0:
            latest_available_season = max_seasons if max_seasons > 0 else 1

        # Get weights for each season
        season_weights = self.calculate_season_weights(
            max_seasons,
            latest_available_season,
            genre
        )

        # Calculate total weight per viewer type for normalization
        viewer_type_totals = {vt: 0.0 for vt in self.viewer_types.keys()}
        for season, type_weights in season_weights.items():
            for vt, weight in type_weights.items():
                viewer_type_totals[vt] += weight

        # Allocate views
        allocations = []
        decay_rate = self.get_decay_rate(genre)

        for season in range(1, latest_available_season + 1):
            season_views_by_type = {}
            total_season_views = 0

            for viewer_type, vt_proportion in self.viewer_types.items():
                # Views for this viewer type
                vt_views = global_views * vt_proportion

                # Normalized weight for this season within this viewer type
                if viewer_type_totals[viewer_type] > 0:
                    normalized_weight = season_weights[season][viewer_type] / viewer_type_totals[viewer_type]
                else:
                    normalized_weight = 1.0 / latest_available_season

                season_vt_views = int(vt_views * normalized_weight)
                season_views_by_type[viewer_type] = season_vt_views
                total_season_views += season_vt_views

            # Calculate decay factor for metadata
            seasons_from_latest = latest_available_season - season
            decay_factor = decay_rate ** seasons_from_latest

            allocations.append(SeasonAllocation(
                title=title,
                season_number=season,
                total_views=total_season_views,
                continuer_views=season_views_by_type.get("continuers", 0),
                acquired_views=season_views_by_type.get("acquired", 0),
                rewatcher_views=season_views_by_type.get("rewatchers", 0),
                decay_factor=decay_factor,
                genre=genre
            ))

        # Adjust for rounding errors - add remainder to latest season
        total_allocated = sum(a.total_views for a in allocations)
        remainder = global_views - total_allocated
        if remainder != 0 and allocations:
            allocations[-1].total_views += remainder

        return allocations


# =============================================================================
# STAGE 2: COUNTRY ALLOCATOR ENGINE
# =============================================================================

class CountryAllocatorEngine:
    """
    Allocates views across 22 countries using weighted distribution.

    Uses country_viewership_weights_2025.json for base weights
    and platform_adjustments for platform-specific modifications.
    """

    def __init__(self, config: AllocatorConfig):
        self.config = config
        self.country_weights = {}
        self.platform_adjustments = {}
        self.regional_aggregates = {}
        self._load_weights()

    def _load_weights(self):
        """Load country weights from JSON file."""
        weights_path = Path(self.config.base_path) / self.config.country_weights_file

        try:
            with open(weights_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            self.country_weights = data.get("weights", {})
            self.platform_adjustments = data.get("platform_adjustments", {})
            self.regional_aggregates = data.get("regional_aggregates", {})

            logger.info(f"Loaded country weights for {len(self.country_weights)} countries")

        except Exception as e:
            logger.error(f"Failed to load country weights: {e}")
            # Initialize with default weights if file fails
            self._initialize_default_weights()

    def _initialize_default_weights(self):
        """Initialize default country weights if JSON fails to load."""
        self.country_weights = {
            "US": {"weight_percent": 37.0, "country_name": "United States", "region": "North America"},
            "CN": {"weight_percent": 12.5, "country_name": "China", "region": "Asia-Pacific"},
            "IN": {"weight_percent": 8.0, "country_name": "India", "region": "Asia-Pacific"},
            "GB": {"weight_percent": 6.5, "country_name": "United Kingdom", "region": "Europe"},
            "BR": {"weight_percent": 5.0, "country_name": "Brazil", "region": "Latin America"},
            "DE": {"weight_percent": 4.5, "country_name": "Germany", "region": "Europe"},
            "JP": {"weight_percent": 4.0, "country_name": "Japan", "region": "Asia-Pacific"},
            "FR": {"weight_percent": 3.5, "country_name": "France", "region": "Europe"},
            "CA": {"weight_percent": 3.5, "country_name": "Canada", "region": "North America"},
            "MX": {"weight_percent": 3.0, "country_name": "Mexico", "region": "Latin America"},
            "AU": {"weight_percent": 2.5, "country_name": "Australia", "region": "Oceania"},
            "ES": {"weight_percent": 2.0, "country_name": "Spain", "region": "Europe"},
            "IT": {"weight_percent": 2.0, "country_name": "Italy", "region": "Europe"},
            "KR": {"weight_percent": 1.8, "country_name": "South Korea", "region": "Asia-Pacific"},
            "NL": {"weight_percent": 1.0, "country_name": "Netherlands", "region": "Europe"},
            "SE": {"weight_percent": 0.7, "country_name": "Sweden", "region": "Europe"},
            "SG": {"weight_percent": 0.5, "country_name": "Singapore", "region": "Asia-Pacific"},
            "HK": {"weight_percent": 0.3, "country_name": "Hong Kong", "region": "Asia-Pacific"},
            "IE": {"weight_percent": 0.2, "country_name": "Ireland", "region": "Europe"},
            "RU": {"weight_percent": 0.2, "country_name": "Russia", "region": "Europe"},
            "TR": {"weight_percent": 0.3, "country_name": "Turkey", "region": "Europe"},
            "ROW": {"weight_percent": 2.0, "country_name": "Rest of World", "region": "Mixed"},
        }
        logger.warning("Using default country weights")

    def get_platform_adjustment(self, platform: str, country_code: str) -> float:
        """Get platform-specific adjustment multiplier for a country."""
        if platform not in self.platform_adjustments:
            return 1.0

        platform_adj = self.platform_adjustments[platform]

        if country_code in platform_adj:
            return platform_adj[country_code]
        elif "default" in platform_adj:
            return platform_adj["default"]

        return 1.0

    def allocate_views_to_countries(
        self,
        total_views: int,
        platform: Optional[str] = None
    ) -> List[CountryAllocation]:
        """
        Allocate views across all 22 countries.

        Args:
            total_views: Total views to allocate
            platform: Optional platform for platform-specific adjustments

        Returns:
            List of CountryAllocation objects
        """
        allocations = []

        # Calculate adjusted weights if platform specified
        adjusted_weights = {}
        total_adjusted_weight = 0.0

        for country_code, data in self.country_weights.items():
            base_weight = data.get("weight_percent", 0)

            if platform:
                adjustment = self.get_platform_adjustment(platform, country_code)
                adjusted_weight = base_weight * adjustment
            else:
                adjusted_weight = base_weight

            adjusted_weights[country_code] = adjusted_weight
            total_adjusted_weight += adjusted_weight

        # Normalize and allocate
        for country_code in self.config.canonical_countries:
            if country_code not in adjusted_weights:
                continue

            data = self.country_weights.get(country_code, {})
            adjusted_weight = adjusted_weights[country_code]

            # Normalize to 100%
            if total_adjusted_weight > 0:
                normalized_weight = (adjusted_weight / total_adjusted_weight) * 100
            else:
                normalized_weight = 100.0 / len(self.config.canonical_countries)

            country_views = int(total_views * (normalized_weight / 100))

            allocations.append(CountryAllocation(
                country_code=country_code,
                country_name=data.get("country_name", country_code),
                views=country_views,
                weight_percent=normalized_weight,
                region=data.get("region", "Unknown")
            ))

        # Adjust for rounding - add remainder to US (largest market)
        total_allocated = sum(a.views for a in allocations)
        remainder = total_views - total_allocated
        if remainder != 0:
            for a in allocations:
                if a.country_code == "US":
                    a.views += remainder
                    break

        return allocations


# =============================================================================
# STAGE 3: PLATFORM ALLOCATOR ENGINE
# =============================================================================

class PlatformAllocatorEngine:
    """
    Allocates country views across streaming platforms.

    Uses country_platform_weighting_matrix_v1.json for platform weights
    and streaming_lookup_{country}.json files for availability gating.

    NEW: Supports Netflix non-global titles via netflix_non_global_alternatives.json
    For titles where Netflix doesn't have global rights, views are allocated to
    alternative streaming platforms available in each country.
    """

    def __init__(self, config: AllocatorConfig):
        self.config = config
        self.platform_matrix = {}
        self.platform_master = {}
        self.streaming_lookups = {}  # {country_code: {platform: [titles]}}
        self.netflix_non_global_alternatives = {}  # {title_lower: {countries: {country: [platforms]}}}
        self._load_platform_matrix()
        self._load_netflix_non_global_alternatives()

    def _load_platform_matrix(self):
        """Load platform weighting matrix."""
        matrix_path = Path(self.config.base_path) / self.config.platform_matrix_file

        try:
            with open(matrix_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            self.platform_matrix = data.get("country_platform_matrix", {})
            self.platform_master = data.get("platform_master", {})

            logger.info(f"Loaded platform matrix for {len(self.platform_matrix)} countries")
            logger.info(f"Loaded {len(self.platform_master)} platform definitions")

        except Exception as e:
            logger.error(f"Failed to load platform matrix: {e}")

    def _load_netflix_non_global_alternatives(self):
        """
        Load Netflix non-global alternatives data.

        This file contains titles where Netflix doesn't have global rights,
        along with alternative streaming platforms available in each country.
        """
        # Path to the alternatives file
        alternatives_path = Path(self.config.base_path) / "Components/Weighters/netflix_non_global_alternatives.json"

        try:
            with open(alternatives_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            self.netflix_non_global_alternatives = data.get("titles", {})
            metadata = data.get("_metadata", {})

            logger.info(f"Loaded Netflix non-global alternatives: {len(self.netflix_non_global_alternatives)} titles")
            logger.info(f"  Countries covered: {metadata.get('total_countries', 'unknown')}")

        except FileNotFoundError:
            logger.warning("Netflix non-global alternatives file not found - feature disabled")
            self.netflix_non_global_alternatives = {}
        except Exception as e:
            logger.error(f"Failed to load Netflix non-global alternatives: {e}")
            self.netflix_non_global_alternatives = {}

    def is_netflix_non_global_title(self, title: str) -> bool:
        """Check if a title is in the Netflix non-global list."""
        if not title or not self.netflix_non_global_alternatives:
            return False
        title_lower = str(title).lower().strip()
        return title_lower in self.netflix_non_global_alternatives

    def get_non_global_alternatives(self, title: str, country_code: str) -> List[str]:
        """
        Get alternative streaming platforms for a Netflix non-global title in a specific country.

        Args:
            title: The title name
            country_code: ISO country code (e.g., 'US', 'GB')

        Returns:
            List of platform names available in that country, or empty list if none
        """
        if not title or not self.netflix_non_global_alternatives:
            return []

        title_lower = str(title).lower().strip()
        title_data = self.netflix_non_global_alternatives.get(title_lower, {})

        if not title_data:
            return []

        countries = title_data.get("countries", {})

        # Try both uppercase and lowercase country code
        country_upper = country_code.upper()
        country_lower = country_code.lower()

        return countries.get(country_upper, countries.get(country_lower, []))

    def _map_justwatch_platforms_to_ids(
        self,
        justwatch_platforms: List[str],
        country_code: str
    ) -> List[str]:
        """
        Map JustWatch platform names to our canonical platform IDs.

        Args:
            justwatch_platforms: List of platform names from JustWatch (e.g., "Amazon Prime Video", "Disney Plus")
            country_code: ISO country code for context

        Returns:
            List of canonical platform IDs that exist in our platform_weights for this country
        """
        # Mapping from JustWatch names to our platform IDs
        name_to_id = {
            # Major global platforms
            "amazon prime video": "amazon_prime_video",
            "prime video": "amazon_prime_video",
            "amazon video": "amazon_prime_video",
            "netflix": "netflix",
            "disney plus": "disney_plus",
            "disney+": "disney_plus",
            "apple tv plus": "apple_tv_plus",
            "apple tv+": "apple_tv_plus",
            "apple tv": "apple_tv_plus",
            "max": "max_hbo",
            "hbo max": "max_hbo",
            "hbo": "max_hbo",
            "paramount plus": "paramount_plus",
            "paramount+": "paramount_plus",
            "peacock": "peacock",
            "peacock premium": "peacock",
            "hulu": "hulu",
            "crunchyroll": "crunchyroll",
            "mubi": "mubi",
            "discovery plus": "discovery_plus",
            "discovery+": "discovery_plus",

            # UK platforms
            "bbc iplayer": "bbc_iplayer",
            "iplayer": "bbc_iplayer",
            "itvx": "itvx",
            "itv hub": "itvx",
            "channel 4": "channel_4",
            "all 4": "channel_4",
            "now tv": "now_tv",
            "now": "now_tv",
            "sky go": "sky_go",
            "britbox": "britbox",

            # Regional platforms
            "stan": "stan",
            "binge": "binge",
            "hotstar": "hotstar",
            "disney+ hotstar": "hotstar",
            "jiocinema": "jiocinema",
            "sonyliv": "sonyliv",
            "zee5": "zee5",
            "voot": "voot",
            "globoplay": "globoplay",
            "claro video": "claro_video",
            "blim tv": "blim_tv",
            "vix": "vix",
            "canal+": "canal_plus",
            "canal plus": "canal_plus",
            "movistar plus": "movistar_plus",
            "movistar+": "movistar_plus",
            "rtl+": "rtl_plus",
            "rtl plus": "rtl_plus",
            "joyn": "joyn",
            "videoland": "videoland",
            "viaplay": "viaplay",

            # Asian platforms
            "tencent video": "tencent_video",
            "iqiyi": "iqiyi",
            "youku": "youku",
            "bilibili": "bilibili",
            "u-next": "u_next",
            "tver": "tver",
            "abema": "abema_tv",
            "wavve": "wavve",
            "watcha": "watcha",
            "tving": "tving",
            "coupang play": "coupang_play",
            "viu": "viu",
            "vidio": "vidio",

            # AVOD/Free platforms
            "tubi": "tubi",
            "tubi tv": "tubi",
            "pluto tv": "pluto_tv",
            "plutotv": "pluto_tv",
            "roku channel": "roku_channel",
            "freevee": "freevee",
            "amazon freevee": "freevee",
            "plex": "plex",
            "plex player": "plex",
            "xumo": "xumo",

            # Other platforms
            "starz": "starz",
            "amc+": "amc_plus",
            "amc plus": "amc_plus",
            "showtime": "showtime",
            "curiositystream": "curiositystream",
            "curiosity stream": "curiositystream",
            "espn+": "espn_plus",
            "espn plus": "espn_plus",
            "fubo tv": "fubo_tv",
            "fubotv": "fubo_tv",
            "sling tv": "sling_tv",
            "dazn": "dazn",
        }

        # Get available platform IDs for this country
        country_data = self.platform_matrix.get(country_code, {})
        available_in_country = set(country_data.get("platform_weights", {}).keys())

        mapped_platforms = set()
        for jw_platform in justwatch_platforms:
            jw_lower = jw_platform.lower().strip()

            # Try direct mapping
            if jw_lower in name_to_id:
                platform_id = name_to_id[jw_lower]
                if platform_id in available_in_country:
                    mapped_platforms.add(platform_id)
                continue

            # Try partial matching for compound names
            for name_pattern, platform_id in name_to_id.items():
                if name_pattern in jw_lower or jw_lower in name_pattern:
                    if platform_id in available_in_country:
                        mapped_platforms.add(platform_id)
                    break

        return list(mapped_platforms)

    def load_streaming_lookup(self, country_code: str) -> Dict[str, List[Dict]]:
        """
        Load streaming lookup for a specific country.
        Returns dict: {platform_id: [title_objects]}
        """
        if country_code in self.streaming_lookups:
            return self.streaming_lookups[country_code]

        # Map country code to filename
        lookup_filename = f"streaming_lookup_{country_code.lower()}.json"
        lookup_path = Path(self.config.base_path) / self.config.streaming_lookup_dir / lookup_filename

        try:
            with open(lookup_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            platforms_data = data.get("platforms", {})

            # Convert to {platform: [imdb_ids]} for quick lookup
            platform_titles = {}
            for platform_id, platform_data in platforms_data.items():
                titles = platform_data.get("titles", [])
                platform_titles[platform_id] = [t.get("imdb_id") for t in titles]

            self.streaming_lookups[country_code] = platform_titles
            logger.debug(f"Loaded streaming lookup for {country_code}: {len(platform_titles)} platforms")

            return platform_titles

        except FileNotFoundError:
            logger.warning(f"No streaming lookup found for {country_code}")
            self.streaming_lookups[country_code] = {}
            return {}
        except Exception as e:
            logger.error(f"Failed to load streaming lookup for {country_code}: {e}")
            self.streaming_lookups[country_code] = {}
            return {}

    def check_title_availability(
        self,
        country_code: str,
        platform_id: str,
        imdb_id: Optional[str] = None,
        title: Optional[str] = None
    ) -> bool:
        """
        Check if a title is available on a platform in a country.

        If no imdb_id provided, assumes available on all platforms
        that are generally available in that country.
        """
        if not imdb_id:
            # If no specific title, check if platform exists in country
            country_data = self.platform_matrix.get(country_code, {})
            platform_weights = country_data.get("platform_weights", {})
            return platform_id in platform_weights

        # Load country's streaming lookup
        lookup = self.load_streaming_lookup(country_code)

        if not lookup:
            # No lookup data - fall back to platform matrix availability
            country_data = self.platform_matrix.get(country_code, {})
            platform_weights = country_data.get("platform_weights", {})
            return platform_id in platform_weights

        # Check if title is on this platform
        platform_titles = lookup.get(platform_id, [])
        return imdb_id in platform_titles

    def get_available_platforms_for_title(
        self,
        country_code: str,
        imdb_id: Optional[str] = None
    ) -> List[str]:
        """Get list of platforms where title is available in a country."""
        country_data = self.platform_matrix.get(country_code, {})
        platform_weights = country_data.get("platform_weights", {})

        if not imdb_id:
            # Return all platforms available in country
            return list(platform_weights.keys())

        # Filter by title availability
        lookup = self.load_streaming_lookup(country_code)
        available = []

        for platform_id in platform_weights.keys():
            platform_titles = lookup.get(platform_id, [])
            if imdb_id in platform_titles or not lookup:
                # Available if explicitly listed OR if no lookup data (assume available)
                available.append(platform_id)

        return available

    def allocate_views_to_platforms(
        self,
        country_code: str,
        country_views: int,
        imdb_id: Optional[str] = None,
        title: Optional[str] = None,
        is_netflix_non_global: bool = False
    ) -> List[PlatformAllocation]:
        """
        Allocate country views across available platforms.

        Args:
            country_code: ISO country code
            country_views: Views to allocate for this country
            imdb_id: Optional IMDB ID for availability checking
            title: Optional title name for logging
            is_netflix_non_global: If True, use Netflix non-global alternatives

        Returns:
            List of PlatformAllocation objects
        """
        allocations = []

        # Check if this is a Netflix non-global title with alternatives in this country
        non_global_platforms = []
        if is_netflix_non_global and title:
            non_global_platforms = self.get_non_global_alternatives(title, country_code)
            if non_global_platforms:
                logger.debug(f"Using Netflix non-global alternatives for '{title}' in {country_code}: {len(non_global_platforms)} platforms")

        # Get country's platform data
        country_data = self.platform_matrix.get(country_code, {})
        platform_weights = country_data.get("platform_weights", {})

        if not platform_weights:
            logger.warning(f"No platform data for country {country_code}")
            return allocations

        # Determine available platforms
        if non_global_platforms:
            # For Netflix non-global titles, use the alternative platforms from JustWatch data
            # Map JustWatch platform names to our platform IDs
            available_platforms = self._map_justwatch_platforms_to_ids(non_global_platforms, country_code)
            if not available_platforms:
                # Fallback to standard allocation if no mapping found
                available_platforms = self.get_available_platforms_for_title(country_code, imdb_id)
        else:
            # Standard allocation
            available_platforms = self.get_available_platforms_for_title(country_code, imdb_id)

        if not available_platforms:
            logger.warning(f"No platforms available for title in {country_code}")
            return allocations

        # Calculate total weight for available platforms (for renormalization)
        total_available_weight = 0.0
        for platform_id in available_platforms:
            weight_data = platform_weights.get(platform_id, {})
            total_available_weight += weight_data.get("weight_pct", 0)

        if total_available_weight == 0:
            # Equal distribution if no weight data
            total_available_weight = len(available_platforms)
            for platform_id in available_platforms:
                if platform_id in platform_weights:
                    platform_weights[platform_id]["weight_pct"] = 1.0

        # Allocate views
        for platform_id in available_platforms:
            weight_data = platform_weights.get(platform_id, {})
            original_weight = weight_data.get("weight_pct", 0)

            # Renormalize weight to 100% of available platforms
            if total_available_weight > 0:
                normalized_weight = (original_weight / total_available_weight) * 100
            else:
                normalized_weight = 100.0 / len(available_platforms)

            platform_views = int(country_views * (normalized_weight / 100))

            # Get platform metadata
            platform_info = self.platform_master.get(platform_id, {})

            allocations.append(PlatformAllocation(
                platform_id=platform_id,
                platform_name=weight_data.get("platform_name", platform_info.get("name", platform_id)),
                country_code=country_code,
                views=platform_views,
                weight_percent=normalized_weight,
                platform_type=weight_data.get("type", platform_info.get("type", "SVOD")),
                is_available=True
            ))

        # Adjust for rounding - add remainder to largest platform
        total_allocated = sum(a.views for a in allocations)
        remainder = country_views - total_allocated
        if remainder != 0 and allocations:
            # Find platform with highest weight
            allocations.sort(key=lambda x: x.weight_percent, reverse=True)
            allocations[0].views += remainder

        return allocations


# =============================================================================
# MAIN ORCHESTRATOR: STREAMING PLATFORM COUNTRY ALLOCATOR ENGINE
# =============================================================================

class StreamingPlatformCountryAllocatorEngine:
    """
    Main orchestrator that combines all three allocation stages.

    Pipeline:
        Global Views → Season Views → Country Views → Platform Views
    """

    def __init__(self, config: Optional[AllocatorConfig] = None):
        self.config = config or AllocatorConfig()

        # Initialize sub-engines
        self.season_allocator = SeasonAllocatorEngine(self.config)
        self.country_allocator = CountryAllocatorEngine(self.config)
        self.platform_allocator = PlatformAllocatorEngine(self.config)

        # Results storage
        self.allocations: List[FullAllocation] = []
        self.summary_stats = {}

        logger.info("Streaming Platform Country Allocator Engine initialized")

    def load_netflix_data(self) -> pd.DataFrame:
        """Load Netflix engagement report from Excel file."""
        excel_path = Path(self.config.base_path) / self.config.netflix_data_file

        try:
            df = pd.read_excel(excel_path)
            logger.info(f"Loaded Netflix data: {len(df)} rows, {len(df.columns)} columns")
            return df
        except Exception as e:
            logger.error(f"Failed to load Netflix data: {e}")
            return pd.DataFrame()

    @staticmethod
    def generate_fc_uid(
        imdb_id: Optional[str] = None,
        tmdb_id: Optional[str] = None,
        season_number: int = 1,
        fallback_title: Optional[str] = None
    ) -> str:
        """
        Generate fc_uid in the canonical format: {id}_s{season_number}

        Priority: IMDB ID > TMDB ID > fallback title slug

        Examples:
            - tt1234567_s01 (IMDB-based)
            - tmdb_12345_s03 (TMDB-based)
            - unknown_stranger_things_s02 (fallback)
        """
        season_suffix = f"_s{season_number:02d}"

        # Priority 1: IMDB ID (format: tt#######)
        if imdb_id and imdb_id.strip():
            imdb_clean = imdb_id.strip()
            # Ensure it has 'tt' prefix
            if not imdb_clean.startswith("tt"):
                imdb_clean = f"tt{imdb_clean}"
            return f"{imdb_clean}{season_suffix}"

        # Priority 2: TMDB ID (format: tmdb_#####)
        if tmdb_id and str(tmdb_id).strip():
            tmdb_clean = str(tmdb_id).strip()
            # Extract numeric part if it contains 'tv/' prefix
            if "tv/" in tmdb_clean:
                tmdb_clean = tmdb_clean.replace("tv/", "")
            # Ensure tmdb_ prefix
            if not tmdb_clean.startswith("tmdb_"):
                tmdb_clean = f"tmdb_{tmdb_clean}"
            return f"{tmdb_clean}{season_suffix}"

        # Priority 3: Fallback to title slug
        if fallback_title:
            slug = fallback_title.lower().replace(" ", "_")[:30]
            slug = "".join(c for c in slug if c.isalnum() or c == "_")
            return f"unknown_{slug}{season_suffix}"

        # Last resort
        return f"unknown_{season_suffix}"

    def process_single_title(
        self,
        title: str,
        global_views: int,
        max_seasons: int,
        latest_available_season: int,
        genre: str = "default",
        imdb_id: Optional[str] = None,
        tmdb_id: Optional[str] = None,
        is_netflix_non_global: Optional[bool] = None
    ) -> List[FullAllocation]:
        """
        Process a single title through the full allocation pipeline.

        Args:
            title: Show title
            global_views: Total global views to allocate
            max_seasons: Maximum seasons ever released
            latest_available_season: Latest season available during reporting period
            genre: Primary genre for decay rate selection
            imdb_id: IMDB ID (e.g., 'tt1234567') - PREFERRED for fc_uid
            tmdb_id: TMDB ID (e.g., '12345' or 'tv/12345') - fallback for fc_uid
            is_netflix_non_global: If True, use Netflix non-global alternatives for platform allocation.
                                   If None, auto-detect from netflix_non_global_alternatives.json

        Returns:
            List of FullAllocation records (one per season-country-platform combo)
        """
        results = []
        timestamp = datetime.now().isoformat()

        # Auto-detect Netflix non-global status if not provided
        if is_netflix_non_global is None:
            is_netflix_non_global = self.platform_allocator.is_netflix_non_global_title(title)
            if is_netflix_non_global:
                logger.info(f"Title '{title}' identified as Netflix non-global - using alternative platforms")

        # STAGE 1: Season Allocation
        season_allocations = self.season_allocator.allocate_views_to_seasons(
            title=title,
            global_views=global_views,
            max_seasons=max_seasons,
            latest_available_season=latest_available_season,
            genre=genre
        )

        for season_alloc in season_allocations:
            # Generate canonical fc_uid for this season
            fc_uid = self.generate_fc_uid(
                imdb_id=imdb_id,
                tmdb_id=tmdb_id,
                season_number=season_alloc.season_number,
                fallback_title=title
            )

            # STAGE 2: Country Allocation (for this season's views)
            country_allocations = self.country_allocator.allocate_views_to_countries(
                total_views=season_alloc.total_views,
                platform="Netflix"  # Apply Netflix adjustments since source is Netflix data
            )

            for country_alloc in country_allocations:
                # STAGE 3: Platform Allocation (for this country's views)
                # For Netflix non-global titles, use alternative platforms where available
                platform_allocations = self.platform_allocator.allocate_views_to_platforms(
                    country_code=country_alloc.country_code,
                    country_views=country_alloc.views,
                    imdb_id=imdb_id,
                    title=title,
                    is_netflix_non_global=is_netflix_non_global
                )

                for platform_alloc in platform_allocations:
                    results.append(FullAllocation(
                        fc_uid=fc_uid,
                        title=title,
                        season_number=season_alloc.season_number,
                        country_code=country_alloc.country_code,
                        platform_id=platform_alloc.platform_id,
                        views=platform_alloc.views,
                        genre=genre,
                        viewer_type_breakdown={
                            "continuers": season_alloc.continuer_views,
                            "acquired": season_alloc.acquired_views,
                            "rewatchers": season_alloc.rewatcher_views
                        },
                        allocation_timestamp=timestamp,
                        imdb_id=imdb_id,
                        tmdb_id=tmdb_id
                    ))

        return results

    def process_batch(
        self,
        titles_df: pd.DataFrame,
        title_col: str = "title",
        views_col: str = "views",
        seasons_col: str = "max_seasons",
        latest_season_col: str = "latest_season",
        genre_col: str = "genre",
        imdb_col: str = "imdb_id",
        tmdb_col: str = "tmdb_id"
    ) -> pd.DataFrame:
        """
        Process a batch of titles from a DataFrame.

        Args:
            titles_df: DataFrame containing title data
            title_col: Column name for title
            views_col: Column name for global views
            seasons_col: Column name for max seasons
            latest_season_col: Column name for latest available season
            genre_col: Column name for genre
            imdb_col: Column name for IMDB ID (preferred for fc_uid)
            tmdb_col: Column name for TMDB ID (fallback for fc_uid)

        Returns:
            DataFrame in Star Schema format with columns:
            fc_uid (format: tt#######_s## or tmdb_#####_s##), country, platform, views
        """
        all_allocations = []

        for idx, row in titles_df.iterrows():
            try:
                title = str(row.get(title_col, "Unknown"))
                global_views = int(row.get(views_col, 0))
                max_seasons = int(row.get(seasons_col, 1)) if seasons_col in row.index else 1
                latest_season = int(row.get(latest_season_col, max_seasons)) if latest_season_col in row.index else max_seasons
                genre = str(row.get(genre_col, "default")) if genre_col in row.index else "default"

                # Extract IMDB and TMDB IDs
                imdb_id = None
                tmdb_id = None

                if imdb_col in row.index and pd.notna(row.get(imdb_col)):
                    imdb_id = str(row.get(imdb_col)).strip()
                    if imdb_id == "" or imdb_id.lower() == "nan":
                        imdb_id = None

                if tmdb_col in row.index and pd.notna(row.get(tmdb_col)):
                    tmdb_id = str(row.get(tmdb_col)).strip()
                    if tmdb_id == "" or tmdb_id.lower() == "nan":
                        tmdb_id = None

                if global_views <= 0:
                    continue

                allocations = self.process_single_title(
                    title=title,
                    global_views=global_views,
                    max_seasons=max_seasons,
                    latest_available_season=latest_season,
                    genre=genre,
                    imdb_id=imdb_id,
                    tmdb_id=tmdb_id
                )

                all_allocations.extend(allocations)

                if (idx + 1) % 100 == 0:
                    logger.info(f"Processed {idx + 1} titles...")

            except Exception as e:
                logger.error(f"Error processing row {idx}: {e}")
                continue

        # Convert to DataFrame
        if not all_allocations:
            return pd.DataFrame()

        records = []
        for alloc in all_allocations:
            records.append({
                "fc_uid": alloc.fc_uid,
                "title": alloc.title,
                "season_number": alloc.season_number,
                "country": alloc.country_code,
                "platform": alloc.platform_id,
                "views": alloc.views,
                "genre": alloc.genre,
                "imdb_id": alloc.imdb_id,
                "tmdb_id": alloc.tmdb_id,
                "allocation_timestamp": alloc.allocation_timestamp
            })

        df = pd.DataFrame(records)

        # Store allocations
        self.allocations = all_allocations

        logger.info(f"Generated {len(df)} allocation records for {len(titles_df)} titles")

        return df

    def export_star_schema(
        self,
        output_path: Optional[str] = None,
        format: str = "parquet"
    ) -> str:
        """
        Export allocations in Star Schema format.

        Columns: fc_uid, country, platform, views
        """
        if not self.allocations:
            logger.warning("No allocations to export")
            return ""

        # Create Star Schema DataFrame
        records = []
        for alloc in self.allocations:
            records.append({
                "fc_uid": alloc.fc_uid,
                "country": alloc.country_code,
                "platform": alloc.platform_id,
                "views": alloc.views
            })

        df = pd.DataFrame(records)

        # Aggregate duplicate combinations
        df = df.groupby(["fc_uid", "country", "platform"], as_index=False)["views"].sum()

        # Generate output path
        if not output_path:
            output_dir = Path(self.config.base_path) / self.config.output_dir
            output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = str(output_dir / f"Platform_Country_Allocation_{timestamp}.{format}")

        # Export
        if format == "parquet":
            df.to_parquet(output_path, index=False)
        elif format == "csv":
            df.to_csv(output_path, index=False)
        else:
            df.to_parquet(output_path, index=False)

        logger.info(f"Exported Star Schema to {output_path}")
        logger.info(f"  Rows: {len(df):,}")
        logger.info(f"  Unique fc_uids: {df['fc_uid'].nunique():,}")
        logger.info(f"  Countries: {df['country'].nunique()}")
        logger.info(f"  Platforms: {df['platform'].nunique()}")

        return output_path

    def get_summary_stats(self) -> Dict[str, Any]:
        """Get summary statistics of the allocation."""
        if not self.allocations:
            return {}

        df = pd.DataFrame([{
            "fc_uid": a.fc_uid,
            "country": a.country_code,
            "platform": a.platform_id,
            "views": a.views
        } for a in self.allocations])

        stats = {
            "total_records": len(df),
            "total_views": int(df["views"].sum()),
            "unique_titles": df["fc_uid"].nunique(),
            "countries": df["country"].nunique(),
            "platforms": df["platform"].nunique(),
            "views_by_country": df.groupby("country")["views"].sum().to_dict(),
            "views_by_platform": df.groupby("platform")["views"].sum().to_dict(),
            "top_10_platforms": df.groupby("platform")["views"].sum().nlargest(10).to_dict()
        }

        self.summary_stats = stats
        return stats


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

def create_engine(base_path: Optional[str] = None) -> StreamingPlatformCountryAllocatorEngine:
    """Create and return a configured allocator engine."""
    config = AllocatorConfig()
    if base_path:
        config.base_path = base_path
    return StreamingPlatformCountryAllocatorEngine(config)


def allocate_title(
    engine: StreamingPlatformCountryAllocatorEngine,
    title: str,
    global_views: int,
    max_seasons: int = 1,
    genre: str = "drama",
    imdb_id: Optional[str] = None,
    tmdb_id: Optional[str] = None
) -> pd.DataFrame:
    """
    Quick allocation for a single title.

    Args:
        engine: Configured allocator engine
        title: Show title
        global_views: Total global views
        max_seasons: Number of seasons
        genre: Primary genre
        imdb_id: IMDB ID (e.g., 'tt1475582') - REQUIRED for proper fc_uid
        tmdb_id: TMDB ID (e.g., '66732') - fallback if no IMDB ID

    Example:
        engine = create_engine()
        df = allocate_title(
            engine,
            "Stranger Things",
            100_000_000,
            max_seasons=4,
            genre="sci-fi",
            imdb_id="tt4574334"
        )
        # fc_uid will be: tt4574334_s01, tt4574334_s02, etc.
    """
    allocations = engine.process_single_title(
        title=title,
        global_views=global_views,
        max_seasons=max_seasons,
        latest_available_season=max_seasons,
        genre=genre,
        imdb_id=imdb_id,
        tmdb_id=tmdb_id
    )

    engine.allocations = allocations

    return pd.DataFrame([{
        "fc_uid": a.fc_uid,
        "title": a.title,
        "season": a.season_number,
        "country": a.country_code,
        "platform": a.platform_id,
        "views": a.views,
        "imdb_id": a.imdb_id,
        "tmdb_id": a.tmdb_id
    } for a in allocations])


# =============================================================================
# CLI INTERFACE
# =============================================================================

def main():
    """Command-line interface for the allocator engine."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Streaming Platform Country Allocator Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process Netflix data
  python streaming_platform_country_allocator_engine.py --input netflix_data.xlsx --output allocations.parquet

  # Single title test with IMDB ID (recommended)
  python streaming_platform_country_allocator_engine.py --test "Stranger Things" --imdb tt4574334 --views 100000000 --seasons 4 --genre sci-fi

  # Single title test with TMDB ID (fallback)
  python streaming_platform_country_allocator_engine.py --test "Wednesday" --tmdb 119051 --views 50000000 --seasons 2

fc_uid Format:
  - With IMDB ID: tt4574334_s01, tt4574334_s02, etc.
  - With TMDB ID: tmdb_119051_s01, tmdb_119051_s02, etc.
  - Fallback:     unknown_stranger_things_s01 (not recommended)
        """
    )

    parser.add_argument("--input", "-i", help="Input file (Excel/CSV with views data)")
    parser.add_argument("--output", "-o", help="Output file path")
    parser.add_argument("--format", "-f", choices=["parquet", "csv"], default="parquet")
    parser.add_argument("--test", "-t", help="Test with a single title name")
    parser.add_argument("--imdb", help="IMDB ID for test title (e.g., tt4574334)")
    parser.add_argument("--tmdb", help="TMDB ID for test title (e.g., 66732)")
    parser.add_argument("--views", "-v", type=int, default=10_000_000, help="Views for test title")
    parser.add_argument("--seasons", "-s", type=int, default=1, help="Seasons for test title")
    parser.add_argument("--genre", "-g", default="drama", help="Genre for test title")
    parser.add_argument("--base-path", "-b", help="Override base path")
    parser.add_argument("--verbose", action="store_true", help="Verbose output")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Create engine
    config = AllocatorConfig()
    if args.base_path:
        config.base_path = args.base_path

    engine = StreamingPlatformCountryAllocatorEngine(config)

    if args.test:
        # Test mode - single title
        print(f"\nAllocating views for: {args.test}")
        print(f"  IMDB ID: {args.imdb or '(not provided)'}")
        print(f"  TMDB ID: {args.tmdb or '(not provided)'}")
        print(f"  Global views: {args.views:,}")
        print(f"  Seasons: {args.seasons}")
        print(f"  Genre: {args.genre}")

        # Generate sample fc_uid to show format
        sample_fc_uid = engine.generate_fc_uid(args.imdb, args.tmdb, 1, args.test)
        print(f"  fc_uid format: {sample_fc_uid}")
        print("-" * 60)

        df = allocate_title(
            engine,
            args.test,
            args.views,
            args.seasons,
            args.genre,
            imdb_id=args.imdb,
            tmdb_id=args.tmdb
        )

        # Show summary
        print(f"\nGenerated {len(df):,} allocation records")

        # Show unique fc_uids
        print(f"\nfc_uids generated:")
        for fc_uid in df["fc_uid"].unique():
            print(f"  {fc_uid}")

        print(f"\nViews by Country (Top 10):")
        country_views = df.groupby("country")["views"].sum().sort_values(ascending=False).head(10)
        for country, views in country_views.items():
            print(f"  {country}: {views:,}")

        print(f"\nViews by Platform (Top 10):")
        platform_views = df.groupby("platform")["views"].sum().sort_values(ascending=False).head(10)
        for platform, views in platform_views.items():
            print(f"  {platform}: {views:,}")

        if args.output:
            if args.format == "parquet":
                df.to_parquet(args.output, index=False)
            else:
                df.to_csv(args.output, index=False)
            print(f"\nSaved to: {args.output}")

    elif args.input:
        # Batch mode
        print(f"Loading input file: {args.input}")

        if args.input.endswith(".xlsx") or args.input.endswith(".xls"):
            input_df = pd.read_excel(args.input)
        else:
            input_df = pd.read_csv(args.input)

        print(f"Processing {len(input_df)} titles...")
        print(f"Columns detected: {list(input_df.columns)}")

        result_df = engine.process_batch(input_df)

        if args.output:
            output_path = engine.export_star_schema(args.output, args.format)
            print(f"Exported to: {output_path}")

        # Show summary
        stats = engine.get_summary_stats()
        print(f"\nSummary:")
        print(f"  Total records: {stats.get('total_records', 0):,}")
        print(f"  Total views: {stats.get('total_views', 0):,}")
        print(f"  Unique titles: {stats.get('unique_titles', 0):,}")
        print(f"  Countries: {stats.get('countries', 0)}")
        print(f"  Platforms: {stats.get('platforms', 0)}")

    else:
        # Demo mode with proper IMDB ID
        print("Streaming Platform Country Allocator Engine - Demo Mode")
        print("=" * 60)

        # Quick demo with example title and proper IMDB ID
        demo_title = "Stranger Things"
        demo_imdb = "tt4574334"
        demo_views = 50_000_000
        demo_seasons = 4

        print(f"\nDemo: Allocating {demo_views:,} views for '{demo_title}'")
        print(f"  IMDB ID: {demo_imdb}")
        print(f"  Seasons: {demo_seasons}")

        df = allocate_title(
            engine,
            demo_title,
            demo_views,
            demo_seasons,
            "sci-fi",
            imdb_id=demo_imdb
        )

        print(f"\nResults: {len(df):,} allocation records")
        print(f"\nfc_uids generated:")
        for fc_uid in sorted(df["fc_uid"].unique()):
            print(f"  {fc_uid}")

        print(f"\nSample output (first 20 rows):")
        print(df.head(20).to_string(index=False))

        print("\n" + "=" * 60)
        print("Use --help for full options")
        print("\nIMPORTANT: Always provide --imdb or --tmdb for proper fc_uid generation")


if __name__ == "__main__":
    main()
