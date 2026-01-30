#!/usr/bin/env python3
"""
TMDB Credits Collector for Cranberry Talent System
===================================================
Collects cast/crew credits from TMDB API and populates:
- Cranberry_Persons (dimension table)
- Cranberry_Title_Credits (bridge table)

Integrates with SCHIG data collection pipeline.

Version: 1.00
Created: 2026-01-15
Author: Framecore Inc
"""

import os
import sys
import json
import asyncio
import aiohttp
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field, asdict
from collections import defaultdict
import time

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
        logging.FileHandler('tmdb_credits_collector.log')
    ]
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

@dataclass
class TMDBConfig:
    """TMDB API configuration"""
    api_key: str = ""  # Set via environment or config file
    base_url: str = "https://api.themoviedb.org/3"
    image_base_url: str = "https://image.tmdb.org/t/p/w500"
    rate_limit: int = 45  # requests per second (under 50 limit)
    retry_attempts: int = 3
    retry_delay: float = 1.0
    timeout: int = 30

    # Paths
    output_dir: str = r"C:\Users\RoyT6\Downloads\Talent"
    bfd_path: str = r"C:\Users\RoyT6\Downloads\BFD_V27.54.parquet"

    # Collection settings
    batch_size: int = 100
    max_concurrent: int = 10
    collect_persons: bool = True
    collect_credits: bool = True


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class Person:
    """Person/Talent record"""
    person_id: str  # nm ID (will be looked up or generated)
    tmdb_id: int
    person_name: str
    also_known_as: List[str] = field(default_factory=list)
    birth_date: Optional[str] = None
    birth_year: Optional[int] = None
    death_date: Optional[str] = None
    death_year: Optional[int] = None
    place_of_birth: Optional[str] = None
    gender: int = 0
    known_for_department: Optional[str] = None
    biography: Optional[str] = None
    profile_path: Optional[str] = None
    homepage: Optional[str] = None
    popularity_tmdb: float = 0.0
    instagram_handle: Optional[str] = None
    twitter_handle: Optional[str] = None
    imdb_id_from_tmdb: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        now = datetime.now(timezone.utc).isoformat()
        if not self.created_at:
            self.created_at = now
        self.updated_at = now

        # Extract year from date
        if self.birth_date and not self.birth_year:
            try:
                self.birth_year = int(self.birth_date[:4])
            except (ValueError, IndexError):
                pass
        if self.death_date and not self.death_year:
            try:
                self.death_year = int(self.death_date[:4])
            except (ValueError, IndexError):
                pass


@dataclass
class TitleCredit:
    """Title-Person credit record"""
    credit_id: str = ""
    fc_uid: str = ""
    imdb_id: str = ""
    person_id: str = ""  # nm ID
    tmdb_person_id: int = 0
    person_name: str = ""
    role_type: str = ""
    department: Optional[str] = None
    billing_order: Optional[int] = None
    is_lead: bool = False
    is_supporting: bool = False
    character_name: Optional[str] = None
    job_title: Optional[str] = None
    episode_count: Optional[int] = None
    credit_type: Optional[str] = None
    voice_role: bool = False
    uncredited: bool = False
    tmdb_credit_id: Optional[str] = None
    title_type: Optional[str] = None
    title_name: Optional[str] = None
    title_year: Optional[int] = None
    season_number: Optional[int] = None
    created_at: str = ""
    updated_at: str = ""
    source_priority: str = "tmdb"

    def __post_init__(self):
        now = datetime.now(timezone.utc).isoformat()
        if not self.created_at:
            self.created_at = now
        self.updated_at = now

        # Generate credit_id if not set
        if not self.credit_id and self.fc_uid and self.person_id:
            order_str = f"_{self.billing_order:02d}" if self.billing_order else "_00"
            self.credit_id = f"{self.fc_uid}_{self.person_id}_{self.role_type}{order_str}"

        # Set lead/supporting flags
        if self.billing_order:
            self.is_lead = self.billing_order <= 3
            self.is_supporting = 4 <= self.billing_order <= 10


# =============================================================================
# ROLE TYPE MAPPING
# =============================================================================

TMDB_DEPARTMENT_TO_ROLE = {
    "Acting": "cast",
    "Directing": "director",
    "Writing": "writer",
    "Production": "producer",
    "Camera": "cinematographer",
    "Editing": "editor",
    "Sound": "composer",
    "Art": "production_designer",
    "Costume & Make-Up": "costume_designer",
    "Crew": "other_crew",
    "Visual Effects": "other_crew",
    "Lighting": "other_crew",
}

TMDB_JOB_TO_ROLE = {
    "Director": "director",
    "Writer": "writer",
    "Screenplay": "writer",
    "Story": "writer",
    "Producer": "producer",
    "Executive Producer": "executive_producer",
    "Co-Producer": "producer",
    "Creator": "creator",
    "Showrunner": "showrunner",
    "Original Music Composer": "composer",
    "Director of Photography": "cinematographer",
    "Cinematography": "cinematographer",
    "Editor": "editor",
    "Production Design": "production_designer",
    "Costume Design": "costume_designer",
    "Casting": "casting_director",
    "Stunt Coordinator": "stunt_coordinator",
}


def map_role_type(department: str, job: Optional[str] = None) -> str:
    """Map TMDB department/job to our role_type enum"""
    if job and job in TMDB_JOB_TO_ROLE:
        return TMDB_JOB_TO_ROLE[job]
    if department in TMDB_DEPARTMENT_TO_ROLE:
        return TMDB_DEPARTMENT_TO_ROLE[department]
    return "other_crew"


# =============================================================================
# TMDB API CLIENT
# =============================================================================

class TMDBClient:
    """Async TMDB API client with rate limiting and retries"""

    def __init__(self, config: TMDBConfig):
        self.config = config
        self.session: Optional[aiohttp.ClientSession] = None
        self.request_times: List[float] = []
        self.semaphore = asyncio.Semaphore(config.max_concurrent)

        # Statistics
        self.stats = {
            "requests_made": 0,
            "requests_failed": 0,
            "persons_collected": 0,
            "credits_collected": 0,
            "rate_limit_waits": 0
        }

    async def __aenter__(self):
        headers = {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        timeout = aiohttp.ClientTimeout(total=self.config.timeout)
        self.session = aiohttp.ClientSession(headers=headers, timeout=timeout)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def _rate_limit(self):
        """Enforce rate limiting"""
        now = time.time()
        # Remove old timestamps (older than 1 second)
        self.request_times = [t for t in self.request_times if now - t < 1.0]

        if len(self.request_times) >= self.config.rate_limit:
            wait_time = 1.0 - (now - self.request_times[0])
            if wait_time > 0:
                self.stats["rate_limit_waits"] += 1
                await asyncio.sleep(wait_time)

        self.request_times.append(time.time())

    async def _request(self, endpoint: str, params: Optional[Dict] = None) -> Optional[Dict]:
        """Make API request with retries"""
        url = f"{self.config.base_url}{endpoint}"

        for attempt in range(self.config.retry_attempts):
            try:
                await self._rate_limit()
                async with self.semaphore:
                    async with self.session.get(url, params=params) as response:
                        self.stats["requests_made"] += 1

                        if response.status == 200:
                            return await response.json()
                        elif response.status == 429:  # Rate limited
                            wait = int(response.headers.get("Retry-After", 10))
                            logger.warning(f"Rate limited. Waiting {wait}s")
                            await asyncio.sleep(wait)
                        elif response.status == 404:
                            return None  # Not found is expected
                        else:
                            logger.warning(f"HTTP {response.status} for {endpoint}")

            except asyncio.TimeoutError:
                logger.warning(f"Timeout for {endpoint} (attempt {attempt + 1})")
            except aiohttp.ClientError as e:
                logger.warning(f"Client error for {endpoint}: {e}")

            if attempt < self.config.retry_attempts - 1:
                await asyncio.sleep(self.config.retry_delay * (attempt + 1))

        self.stats["requests_failed"] += 1
        return None

    # -------------------------------------------------------------------------
    # Movie Credits
    # -------------------------------------------------------------------------

    async def get_movie_credits(self, tmdb_id: int) -> Optional[Dict]:
        """Get cast and crew for a movie"""
        return await self._request(f"/movie/{tmdb_id}/credits")

    # -------------------------------------------------------------------------
    # TV Credits
    # -------------------------------------------------------------------------

    async def get_tv_credits(self, tmdb_id: int) -> Optional[Dict]:
        """Get aggregate cast and crew for a TV series"""
        return await self._request(f"/tv/{tmdb_id}/aggregate_credits")

    async def get_tv_season_credits(self, tv_id: int, season: int) -> Optional[Dict]:
        """Get cast and crew for a specific TV season"""
        return await self._request(f"/tv/{tv_id}/season/{season}/credits")

    # -------------------------------------------------------------------------
    # Person Details
    # -------------------------------------------------------------------------

    async def get_person(self, person_id: int) -> Optional[Dict]:
        """Get detailed person information"""
        return await self._request(f"/person/{person_id}")

    async def get_person_external_ids(self, person_id: int) -> Optional[Dict]:
        """Get external IDs (IMDB, social) for a person"""
        return await self._request(f"/person/{person_id}/external_ids")

    # -------------------------------------------------------------------------
    # Search
    # -------------------------------------------------------------------------

    async def search_person(self, name: str) -> Optional[Dict]:
        """Search for a person by name"""
        return await self._request("/search/person", params={"query": name})

    async def find_by_imdb_id(self, imdb_id: str) -> Optional[Dict]:
        """Find TMDB entity by IMDB ID"""
        return await self._request(f"/find/{imdb_id}", params={"external_source": "imdb_id"})


# =============================================================================
# CREDITS COLLECTOR
# =============================================================================

class CreditsCollector:
    """Collects and processes credits from TMDB"""

    def __init__(self, config: TMDBConfig):
        self.config = config
        self.persons: Dict[int, Person] = {}  # tmdb_id -> Person
        self.credits: List[TitleCredit] = []
        self.tmdb_to_imdb_person: Dict[int, str] = {}  # tmdb_id -> nm ID cache

    async def collect_for_title(
        self,
        client: TMDBClient,
        fc_uid: str,
        imdb_id: str,
        tmdb_id: int,
        title_type: str,
        title_name: str,
        title_year: Optional[int],
        season_number: Optional[int] = None
    ) -> Tuple[List[Person], List[TitleCredit]]:
        """Collect all credits for a title"""
        persons = []
        credits = []

        # Get credits based on title type
        if title_type in ("movie", "tvMovie", "short", "video"):
            credits_data = await client.get_movie_credits(tmdb_id)
        else:
            # TV series - get aggregate or season-specific
            if season_number:
                credits_data = await client.get_tv_season_credits(tmdb_id, season_number)
            else:
                credits_data = await client.get_tv_credits(tmdb_id)

        if not credits_data:
            return persons, credits

        # Process cast
        cast_list = credits_data.get("cast", [])
        for i, cast_member in enumerate(cast_list):
            tmdb_person_id = cast_member.get("id")
            if not tmdb_person_id:
                continue

            # Get or create person
            person = await self._get_or_create_person(client, tmdb_person_id, cast_member)
            if person:
                persons.append(person)

            # Create credit
            character = cast_member.get("character", "")
            # Handle TV aggregate credits format
            if "roles" in cast_member:
                characters = [r.get("character", "") for r in cast_member.get("roles", [])]
                character = characters[0] if characters else ""
                episode_count = cast_member.get("total_episode_count")
            else:
                episode_count = cast_member.get("episode_count")

            credit = TitleCredit(
                fc_uid=fc_uid,
                imdb_id=imdb_id,
                person_id=self.tmdb_to_imdb_person.get(tmdb_person_id, f"tmdb_{tmdb_person_id}"),
                tmdb_person_id=tmdb_person_id,
                person_name=cast_member.get("name", ""),
                role_type="cast",
                department="Acting",
                billing_order=cast_member.get("order", i) + 1,
                character_name=character,
                episode_count=episode_count,
                credit_type="actor" if cast_member.get("gender", 0) == 2 else "actress",
                tmdb_credit_id=cast_member.get("credit_id"),
                title_type=title_type,
                title_name=title_name,
                title_year=title_year,
                season_number=season_number
            )
            credits.append(credit)

        # Process crew
        crew_list = credits_data.get("crew", [])
        # Handle TV aggregate credits format
        if not crew_list and "crew" not in credits_data:
            crew_list = []
            for job_group in credits_data.get("crew", []):
                if isinstance(job_group, dict) and "jobs" in job_group:
                    for job in job_group.get("jobs", []):
                        crew_member = {**job_group, **job}
                        crew_list.append(crew_member)

        for crew_member in crew_list:
            tmdb_person_id = crew_member.get("id")
            if not tmdb_person_id:
                continue

            department = crew_member.get("department", "")
            job = crew_member.get("job", "")

            # Get or create person
            person = await self._get_or_create_person(client, tmdb_person_id, crew_member)
            if person:
                persons.append(person)

            # Create credit
            credit = TitleCredit(
                fc_uid=fc_uid,
                imdb_id=imdb_id,
                person_id=self.tmdb_to_imdb_person.get(tmdb_person_id, f"tmdb_{tmdb_person_id}"),
                tmdb_person_id=tmdb_person_id,
                person_name=crew_member.get("name", ""),
                role_type=map_role_type(department, job),
                department=department,
                job_title=job,
                episode_count=crew_member.get("total_episode_count") or crew_member.get("episode_count"),
                tmdb_credit_id=crew_member.get("credit_id"),
                title_type=title_type,
                title_name=title_name,
                title_year=title_year,
                season_number=season_number
            )
            credits.append(credit)

        client.stats["credits_collected"] += len(credits)
        return persons, credits

    async def _get_or_create_person(
        self,
        client: TMDBClient,
        tmdb_id: int,
        basic_info: Dict
    ) -> Optional[Person]:
        """Get person from cache or fetch from API"""

        # Return cached if exists
        if tmdb_id in self.persons:
            return None  # Already collected

        # Fetch detailed info
        person_data = await client.get_person(tmdb_id)
        external_ids = await client.get_person_external_ids(tmdb_id)

        if not person_data:
            # Create minimal person from basic info
            person = Person(
                person_id=f"tmdb_{tmdb_id}",  # Temporary ID
                tmdb_id=tmdb_id,
                person_name=basic_info.get("name", ""),
                gender=basic_info.get("gender", 0),
                known_for_department=basic_info.get("known_for_department"),
                popularity_tmdb=basic_info.get("popularity", 0.0),
                profile_path=basic_info.get("profile_path")
            )
        else:
            # Get IMDB ID if available
            imdb_id = None
            if external_ids:
                imdb_id = external_ids.get("imdb_id")
                self.tmdb_to_imdb_person[tmdb_id] = imdb_id or f"tmdb_{tmdb_id}"

            person = Person(
                person_id=imdb_id or f"tmdb_{tmdb_id}",
                tmdb_id=tmdb_id,
                person_name=person_data.get("name", ""),
                also_known_as=person_data.get("also_known_as", []),
                birth_date=person_data.get("birthday"),
                death_date=person_data.get("deathday"),
                place_of_birth=person_data.get("place_of_birth"),
                gender=person_data.get("gender", 0),
                known_for_department=person_data.get("known_for_department"),
                biography=person_data.get("biography"),
                profile_path=person_data.get("profile_path"),
                homepage=person_data.get("homepage"),
                popularity_tmdb=person_data.get("popularity", 0.0),
                imdb_id_from_tmdb=imdb_id,
                instagram_handle=external_ids.get("instagram_id") if external_ids else None,
                twitter_handle=external_ids.get("twitter_id") if external_ids else None
            )

        self.persons[tmdb_id] = person
        client.stats["persons_collected"] += 1
        return person


# =============================================================================
# BFD READER
# =============================================================================

def load_bfd_titles(bfd_path: str, limit: Optional[int] = None) -> List[Dict]:
    """Load title information from BFD parquet"""
    if not PANDAS_AVAILABLE or not PARQUET_AVAILABLE:
        logger.error("pandas and pyarrow required to read BFD")
        return []

    logger.info(f"Loading BFD from {bfd_path}")

    # Read only needed columns
    columns = [
        "fc_uid", "imdb_id", "tmdb_id", "title", "title_type",
        "start_year", "season_number", "cast_data"
    ]

    try:
        df = pd.read_parquet(bfd_path, columns=columns)
        logger.info(f"Loaded {len(df):,} titles from BFD")

        # Filter to titles with tmdb_id
        df = df[df["tmdb_id"].notna()]
        logger.info(f"{len(df):,} titles have TMDB IDs")

        if limit:
            df = df.head(limit)
            logger.info(f"Limited to {len(df):,} titles")

        return df.to_dict("records")

    except Exception as e:
        logger.error(f"Error loading BFD: {e}")
        return []


# =============================================================================
# OUTPUT WRITERS
# =============================================================================

def save_persons_parquet(persons: List[Person], output_path: str):
    """Save persons to parquet file"""
    if not PANDAS_AVAILABLE or not PARQUET_AVAILABLE:
        logger.error("pandas and pyarrow required")
        return

    records = [asdict(p) for p in persons]
    df = pd.DataFrame(records)

    # Convert types
    if "birth_year" in df.columns:
        df["birth_year"] = pd.to_numeric(df["birth_year"], errors="coerce").astype("Int16")
    if "death_year" in df.columns:
        df["death_year"] = pd.to_numeric(df["death_year"], errors="coerce").astype("Int16")

    df.to_parquet(output_path, index=False, compression="snappy")
    logger.info(f"Saved {len(df):,} persons to {output_path}")


def save_credits_parquet(credits: List[TitleCredit], output_path: str):
    """Save credits to parquet file"""
    if not PANDAS_AVAILABLE or not PARQUET_AVAILABLE:
        logger.error("pandas and pyarrow required")
        return

    records = [asdict(c) for c in credits]
    df = pd.DataFrame(records)

    # Convert types
    if "billing_order" in df.columns:
        df["billing_order"] = pd.to_numeric(df["billing_order"], errors="coerce").astype("Int16")
    if "episode_count" in df.columns:
        df["episode_count"] = pd.to_numeric(df["episode_count"], errors="coerce").astype("Int16")
    if "title_year" in df.columns:
        df["title_year"] = pd.to_numeric(df["title_year"], errors="coerce").astype("Int16")
    if "season_number" in df.columns:
        df["season_number"] = pd.to_numeric(df["season_number"], errors="coerce").astype("Int16")

    df.to_parquet(output_path, index=False, compression="snappy")
    logger.info(f"Saved {len(df):,} credits to {output_path}")


def save_persons_json(persons: List[Person], output_path: str):
    """Save persons to JSON file"""
    records = [asdict(p) for p in persons]
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved {len(records):,} persons to {output_path}")


def save_credits_json(credits: List[TitleCredit], output_path: str):
    """Save credits to JSON file"""
    records = [asdict(c) for c in credits]
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved {len(records):,} credits to {output_path}")


# =============================================================================
# MAIN COLLECTION FUNCTION
# =============================================================================

async def collect_all_credits(
    config: TMDBConfig,
    titles: List[Dict],
    progress_callback=None
) -> Tuple[List[Person], List[TitleCredit]]:
    """Collect credits for all titles"""

    collector = CreditsCollector(config)
    all_persons = []
    all_credits = []

    async with TMDBClient(config) as client:
        total = len(titles)

        for i, title in enumerate(titles):
            fc_uid = title.get("fc_uid", "")
            imdb_id = title.get("imdb_id", "")
            tmdb_id = title.get("tmdb_id")
            title_type = title.get("title_type", "movie")
            title_name = title.get("title", "")
            title_year = title.get("start_year")
            season_number = title.get("season_number")

            if not tmdb_id:
                continue

            try:
                tmdb_id = int(tmdb_id)
            except (ValueError, TypeError):
                continue

            # Collect credits for this title
            persons, credits = await collector.collect_for_title(
                client=client,
                fc_uid=fc_uid,
                imdb_id=imdb_id,
                tmdb_id=tmdb_id,
                title_type=title_type,
                title_name=title_name,
                title_year=int(title_year) if title_year else None,
                season_number=int(season_number) if season_number else None
            )

            all_persons.extend(persons)
            all_credits.extend(credits)

            # Progress update
            if progress_callback and (i + 1) % 100 == 0:
                progress_callback(i + 1, total, client.stats)

            # Log progress
            if (i + 1) % 500 == 0:
                logger.info(
                    f"Progress: {i + 1:,}/{total:,} titles | "
                    f"Persons: {client.stats['persons_collected']:,} | "
                    f"Credits: {client.stats['credits_collected']:,}"
                )

        # Final stats
        logger.info("=" * 60)
        logger.info("TMDB CREDITS COLLECTION COMPLETE")
        logger.info("=" * 60)
        logger.info(f"Titles processed: {total:,}")
        logger.info(f"API requests: {client.stats['requests_made']:,}")
        logger.info(f"Failed requests: {client.stats['requests_failed']:,}")
        logger.info(f"Rate limit waits: {client.stats['rate_limit_waits']:,}")
        logger.info(f"Unique persons: {len(collector.persons):,}")
        logger.info(f"Total credits: {len(all_credits):,}")
        logger.info("=" * 60)

    # Return unique persons
    unique_persons = list(collector.persons.values())
    return unique_persons, all_credits


# =============================================================================
# CLI ENTRY POINT
# =============================================================================

def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="TMDB Credits Collector for Cranberry")
    parser.add_argument("--api-key", help="TMDB API key (Bearer token)")
    parser.add_argument("--bfd", default=r"C:\Users\RoyT6\Downloads\Cranberry_BFD_V18.02.parquet",
                        help="Path to BFD parquet file")
    parser.add_argument("--output", default=r"C:\Users\RoyT6\Downloads\Talent",
                        help="Output directory")
    parser.add_argument("--limit", type=int, help="Limit number of titles to process")
    parser.add_argument("--batch-size", type=int, default=100, help="Batch size")
    parser.add_argument("--format", choices=["parquet", "json", "both"], default="both",
                        help="Output format")

    args = parser.parse_args()

    # Get API key from args or environment
    api_key = args.api_key or os.environ.get("TMDB_API_KEY")
    if not api_key:
        logger.error("TMDB API key required. Set via --api-key or TMDB_API_KEY env var")
        sys.exit(1)

    # Create config
    config = TMDBConfig(
        api_key=api_key,
        bfd_path=args.bfd,
        output_dir=args.output,
        batch_size=args.batch_size
    )

    # Ensure output directory exists
    Path(config.output_dir).mkdir(parents=True, exist_ok=True)

    # Load titles from BFD
    titles = load_bfd_titles(config.bfd_path, limit=args.limit)
    if not titles:
        logger.error("No titles loaded from BFD")
        sys.exit(1)

    # Collect credits
    logger.info(f"Starting collection for {len(titles):,} titles")
    start_time = time.time()

    persons, credits = asyncio.run(collect_all_credits(config, titles))

    elapsed = time.time() - start_time
    logger.info(f"Collection completed in {elapsed:.1f} seconds")

    # Save outputs
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if args.format in ("parquet", "both"):
        persons_path = os.path.join(config.output_dir, f"tmdb_persons_{timestamp}.parquet")
        credits_path = os.path.join(config.output_dir, f"tmdb_credits_{timestamp}.parquet")
        save_persons_parquet(persons, persons_path)
        save_credits_parquet(credits, credits_path)

    if args.format in ("json", "both"):
        persons_path = os.path.join(config.output_dir, f"tmdb_persons_{timestamp}.json")
        credits_path = os.path.join(config.output_dir, f"tmdb_credits_{timestamp}.json")
        save_persons_json(persons, persons_path)
        save_credits_json(credits, credits_path)

    logger.info("Done!")


if __name__ == "__main__":
    main()
