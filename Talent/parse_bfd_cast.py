#!/usr/bin/env python3
"""
BFD Cast Data Parser for Cranberry Talent System
=================================================
Parses existing cast_data, directors, writers, producers columns from BFD
and matches names to IMDB person IDs.

This script:
1. Reads cast_data column from BFD (comma-separated names)
2. Fuzzy matches names to persons table
3. Creates initial Title_Credits entries
4. Reports match rate and unmatched names

Version: 1.00
Created: 2026-01-15
Author: Framecore Inc
"""

import os
import sys
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from collections import defaultdict, Counter
import time

# Try to import dependencies
try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False
    print("ERROR: pandas required. Install with: pip install pandas")
    sys.exit(1)

try:
    import pyarrow.parquet as pq
    PARQUET_AVAILABLE = True
except ImportError:
    PARQUET_AVAILABLE = False
    print("WARNING: pyarrow not available for parquet. Install with: pip install pyarrow")

try:
    from rapidfuzz import fuzz, process
    FUZZY_AVAILABLE = True
except ImportError:
    FUZZY_AVAILABLE = False
    print("WARNING: rapidfuzz not available. Install with: pip install rapidfuzz")
    print("Falling back to exact matching only")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('parse_bfd_cast.log')
    ]
)
logger = logging.getLogger(__name__)

# =============================================================================
# CONFIGURATION
# =============================================================================

class ParserConfig:
    """Parser configuration"""
    bfd_path: str = r"C:\Users\RoyT6\Downloads\Cranberry_BFD_V18.02.parquet"
    persons_path: str = r"C:\Users\RoyT6\Downloads\Talent\imdb_persons_latest.parquet"
    output_dir: str = r"C:\Users\RoyT6\Downloads\Talent"

    # Matching settings
    fuzzy_threshold: int = 90  # Minimum fuzzy match score (0-100)
    use_fuzzy: bool = True  # Use fuzzy matching (slower but better)
    max_cast_per_title: int = 20  # Limit cast parsing per title

    # Columns to parse
    cast_columns: List[str] = ["cast_data", "directors", "writers", "producers"]


# =============================================================================
# NAME NORMALIZATION
# =============================================================================

def normalize_name(name: str) -> str:
    """Normalize name for matching"""
    if not name:
        return ""

    # Convert to lowercase
    name = name.lower().strip()

    # Remove common suffixes/prefixes
    name = re.sub(r'\s+(jr\.?|sr\.?|iii?|iv|ii)$', '', name)
    name = re.sub(r'^(sir|dame|dr\.?|mr\.?|mrs\.?|ms\.?)\s+', '', name)

    # Remove parenthetical notes
    name = re.sub(r'\s*\([^)]*\)', '', name)

    # Remove special characters except spaces and hyphens
    name = re.sub(r"[^\w\s\-]", "", name)

    # Normalize whitespace
    name = re.sub(r'\s+', ' ', name).strip()

    return name


def parse_cast_string(cast_string: str, max_entries: int = 20) -> List[str]:
    """Parse cast_data string into list of names"""
    if not cast_string or pd.isna(cast_string):
        return []

    cast_string = str(cast_string).strip()

    # Handle JSON array format
    if cast_string.startswith("["):
        try:
            names = json.loads(cast_string)
            if isinstance(names, list):
                return [str(n).strip() for n in names[:max_entries] if n]
        except json.JSONDecodeError:
            pass

    # Handle comma-separated format
    # Be careful of names with commas in titles
    names = []
    for part in cast_string.split(","):
        part = part.strip()
        if part and len(part) > 1:
            # Skip if looks like a role/character description
            if any(skip in part.lower() for skip in ["voice", "uncredited", "archive"]):
                continue
            names.append(part)

    return names[:max_entries]


# =============================================================================
# NAME MATCHER
# =============================================================================

class NameMatcher:
    """Matches names to person IDs"""

    def __init__(self, config: ParserConfig):
        self.config = config
        self.exact_lookup: Dict[str, str] = {}  # normalized_name -> person_id
        self.all_names: List[str] = []  # For fuzzy matching
        self.name_to_id: Dict[str, str] = {}  # original_name -> person_id

        # Statistics
        self.stats = {
            "exact_matches": 0,
            "fuzzy_matches": 0,
            "no_matches": 0,
            "total_lookups": 0
        }

    def load_persons(self, persons_path: str = None):
        """Load persons lookup table"""
        path = persons_path or self.config.persons_path

        # Try multiple file formats
        persons_data = None

        # Try parquet
        if path.endswith(".parquet") and PARQUET_AVAILABLE:
            try:
                df = pd.read_parquet(path, columns=["person_id", "person_name"])
                persons_data = df.to_dict("records")
                logger.info(f"Loaded {len(persons_data):,} persons from parquet")
            except Exception as e:
                logger.warning(f"Could not load parquet: {e}")

        # Try JSON
        if persons_data is None:
            json_path = path.replace(".parquet", ".json")
            if os.path.exists(json_path):
                try:
                    with open(json_path, "r", encoding="utf-8") as f:
                        persons_data = json.load(f)
                    logger.info(f"Loaded {len(persons_data):,} persons from JSON")
                except Exception as e:
                    logger.warning(f"Could not load JSON: {e}")

        if not persons_data:
            logger.error("No persons data loaded!")
            return False

        # Build lookup tables
        for person in persons_data:
            person_id = person.get("person_id", "")
            person_name = person.get("person_name", "")

            if not person_id or not person_name:
                continue

            # Exact lookup
            normalized = normalize_name(person_name)
            if normalized:
                self.exact_lookup[normalized] = person_id
                self.name_to_id[person_name] = person_id
                self.all_names.append(person_name)

            # Also add known aliases if available
            aliases = person.get("also_known_as", [])
            if aliases:
                for alias in aliases:
                    alias_norm = normalize_name(alias)
                    if alias_norm:
                        self.exact_lookup[alias_norm] = person_id

        logger.info(f"Built lookup with {len(self.exact_lookup):,} names")
        return True

    def match(self, name: str) -> Tuple[Optional[str], str, int]:
        """
        Match a name to person_id.
        Returns: (person_id, match_type, score)
        """
        self.stats["total_lookups"] += 1

        if not name:
            return None, "empty", 0

        # Try exact match first
        normalized = normalize_name(name)
        if normalized in self.exact_lookup:
            self.stats["exact_matches"] += 1
            return self.exact_lookup[normalized], "exact", 100

        # Try fuzzy match if available
        if self.config.use_fuzzy and FUZZY_AVAILABLE and self.all_names:
            result = process.extractOne(
                name,
                self.all_names,
                scorer=fuzz.token_sort_ratio,
                score_cutoff=self.config.fuzzy_threshold
            )

            if result:
                matched_name, score, _ = result
                person_id = self.name_to_id.get(matched_name)
                if person_id:
                    self.stats["fuzzy_matches"] += 1
                    return person_id, "fuzzy", score

        self.stats["no_matches"] += 1
        return None, "none", 0


# =============================================================================
# BFD PARSER
# =============================================================================

class BFDCastParser:
    """Parses cast data from BFD"""

    def __init__(self, config: ParserConfig, matcher: NameMatcher):
        self.config = config
        self.matcher = matcher

        # Results
        self.credits: List[Dict] = []
        self.unmatched_names: Counter = Counter()

        # Statistics
        self.stats = {
            "titles_processed": 0,
            "titles_with_cast": 0,
            "total_names_parsed": 0,
            "credits_created": 0
        }

    def parse_bfd(self, limit: Optional[int] = None) -> List[Dict]:
        """Parse all cast data from BFD"""

        logger.info(f"Loading BFD from {self.config.bfd_path}")

        # Columns to read
        columns = ["fc_uid", "imdb_id", "title", "title_type", "start_year", "season_number"]
        columns.extend([c for c in self.config.cast_columns if c not in columns])

        try:
            df = pd.read_parquet(self.config.bfd_path, columns=columns)
            logger.info(f"Loaded {len(df):,} titles from BFD")
        except Exception as e:
            logger.error(f"Error loading BFD: {e}")
            return []

        if limit:
            df = df.head(limit)
            logger.info(f"Limited to {limit:,} titles")

        # Process each title
        for idx, row in df.iterrows():
            self.stats["titles_processed"] += 1

            fc_uid = row.get("fc_uid", "")
            imdb_id = row.get("imdb_id", "")
            title = row.get("title", "")
            title_type = row.get("title_type", "")
            title_year = row.get("start_year")
            season_number = row.get("season_number")

            if pd.isna(title_year):
                title_year = None
            else:
                try:
                    title_year = int(title_year)
                except (ValueError, TypeError):
                    title_year = None

            if pd.isna(season_number):
                season_number = None
            else:
                try:
                    season_number = int(season_number)
                except (ValueError, TypeError):
                    season_number = None

            has_cast = False

            # Process each cast column
            for col in self.config.cast_columns:
                value = row.get(col, "")
                if pd.isna(value) or not value:
                    continue

                # Determine role type
                if col == "cast_data":
                    role_type = "cast"
                elif col == "directors":
                    role_type = "director"
                elif col == "writers":
                    role_type = "writer"
                elif col == "producers":
                    role_type = "producer"
                else:
                    role_type = "other_crew"

                # Parse names
                names = parse_cast_string(value, self.config.max_cast_per_title)
                if not names:
                    continue

                has_cast = True
                self.stats["total_names_parsed"] += len(names)

                # Match each name
                for order, name in enumerate(names, start=1):
                    person_id, match_type, score = self.matcher.match(name)

                    # Track unmatched
                    if person_id is None:
                        self.unmatched_names[name] += 1
                        person_id = f"unmatched_{normalize_name(name)[:50]}"

                    # Create credit
                    credit = {
                        "credit_id": f"{fc_uid}_{person_id}_{role_type}_{order:02d}",
                        "fc_uid": fc_uid,
                        "imdb_id": imdb_id if not pd.isna(imdb_id) else "",
                        "person_id": person_id,
                        "person_name": name,
                        "role_type": role_type,
                        "billing_order": order,
                        "is_lead": order <= 3 and role_type == "cast",
                        "is_supporting": 4 <= order <= 10 and role_type == "cast",
                        "title_type": title_type if not pd.isna(title_type) else "",
                        "title_name": title if not pd.isna(title) else "",
                        "title_year": title_year,
                        "season_number": season_number,
                        "match_type": match_type,
                        "match_score": score,
                        "source_priority": "parsed_bfd",
                        "created_at": datetime.now(timezone.utc).isoformat(),
                        "updated_at": datetime.now(timezone.utc).isoformat()
                    }
                    self.credits.append(credit)
                    self.stats["credits_created"] += 1

            if has_cast:
                self.stats["titles_with_cast"] += 1

            # Progress
            if self.stats["titles_processed"] % 50000 == 0:
                logger.info(
                    f"Processed {self.stats['titles_processed']:,} titles | "
                    f"Credits: {self.stats['credits_created']:,}"
                )

        return self.credits

    def get_match_report(self) -> Dict:
        """Generate matching statistics report"""
        total_lookups = self.matcher.stats["total_lookups"]
        if total_lookups == 0:
            return {}

        return {
            "titles_processed": self.stats["titles_processed"],
            "titles_with_cast": self.stats["titles_with_cast"],
            "total_names_parsed": self.stats["total_names_parsed"],
            "credits_created": self.stats["credits_created"],
            "exact_matches": self.matcher.stats["exact_matches"],
            "fuzzy_matches": self.matcher.stats["fuzzy_matches"],
            "no_matches": self.matcher.stats["no_matches"],
            "exact_match_rate": f"{self.matcher.stats['exact_matches'] / total_lookups * 100:.1f}%",
            "fuzzy_match_rate": f"{self.matcher.stats['fuzzy_matches'] / total_lookups * 100:.1f}%",
            "total_match_rate": f"{(self.matcher.stats['exact_matches'] + self.matcher.stats['fuzzy_matches']) / total_lookups * 100:.1f}%",
            "top_unmatched": self.unmatched_names.most_common(100)
        }


# =============================================================================
# OUTPUT
# =============================================================================

def save_credits(credits: List[Dict], output_dir: str, timestamp: str):
    """Save parsed credits"""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # Parquet
    if PARQUET_AVAILABLE:
        df = pd.DataFrame(credits)

        # Convert types
        int_cols = ["billing_order", "title_year", "season_number", "match_score"]
        for col in int_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int16")

        bool_cols = ["is_lead", "is_supporting"]
        for col in bool_cols:
            if col in df.columns:
                df[col] = df[col].astype("boolean")

        parquet_path = os.path.join(output_dir, f"parsed_bfd_credits_{timestamp}.parquet")
        df.to_parquet(parquet_path, index=False, compression="snappy")
        logger.info(f"Saved {len(df):,} credits to {parquet_path}")

    # JSON
    json_path = os.path.join(output_dir, f"parsed_bfd_credits_{timestamp}.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(credits, f, indent=2, ensure_ascii=False, default=str)
    logger.info(f"Saved {len(credits):,} credits to {json_path}")


def save_report(report: Dict, output_dir: str, timestamp: str):
    """Save matching report"""
    report_path = os.path.join(output_dir, f"cast_parsing_report_{timestamp}.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False, default=str)
    logger.info(f"Saved report to {report_path}")


def save_unmatched(unmatched: Counter, output_dir: str, timestamp: str):
    """Save unmatched names for manual review"""
    unmatched_path = os.path.join(output_dir, f"unmatched_names_{timestamp}.csv")

    with open(unmatched_path, "w", encoding="utf-8") as f:
        f.write("name,count\n")
        for name, count in unmatched.most_common():
            # Escape quotes
            name_escaped = name.replace('"', '""')
            f.write(f'"{name_escaped}",{count}\n')

    logger.info(f"Saved {len(unmatched):,} unmatched names to {unmatched_path}")


# =============================================================================
# MAIN
# =============================================================================

def run_parser(config: ParserConfig, limit: Optional[int] = None) -> Tuple[List[Dict], Dict]:
    """Main parser function"""

    # Initialize matcher
    matcher = NameMatcher(config)

    # Try to load persons from various sources
    persons_loaded = False

    # Try specified path
    if os.path.exists(config.persons_path):
        persons_loaded = matcher.load_persons(config.persons_path)

    # Try to find latest persons file
    if not persons_loaded:
        output_dir = Path(config.output_dir)
        parquet_files = list(output_dir.glob("*persons*.parquet"))
        json_files = list(output_dir.glob("*persons*.json"))

        all_files = parquet_files + json_files
        if all_files:
            # Use most recent
            latest = max(all_files, key=lambda f: f.stat().st_mtime)
            logger.info(f"Using persons file: {latest}")
            persons_loaded = matcher.load_persons(str(latest))

    if not persons_loaded:
        logger.warning("No persons data available - all names will be unmatched")
        logger.warning("Run imdb_bulk_loader.py first to create persons data")

    # Parse BFD
    parser = BFDCastParser(config, matcher)
    credits = parser.parse_bfd(limit)

    # Get report
    report = parser.get_match_report()

    return credits, report, parser.unmatched_names


def main():
    """CLI entry point"""
    import argparse

    parser = argparse.ArgumentParser(description="Parse cast_data from BFD")
    parser.add_argument("--bfd", default=r"C:\Users\RoyT6\Downloads\Cranberry_BFD_V18.02.parquet",
                        help="Path to BFD parquet file")
    parser.add_argument("--persons", default=r"C:\Users\RoyT6\Downloads\Talent\imdb_persons_latest.parquet",
                        help="Path to persons parquet/json file")
    parser.add_argument("--output", default=r"C:\Users\RoyT6\Downloads\Talent",
                        help="Output directory")
    parser.add_argument("--limit", type=int, help="Limit number of titles to process")
    parser.add_argument("--fuzzy-threshold", type=int, default=90,
                        help="Fuzzy match threshold (0-100)")
    parser.add_argument("--no-fuzzy", action="store_true",
                        help="Disable fuzzy matching (exact only)")

    args = parser.parse_args()

    config = ParserConfig()
    config.bfd_path = args.bfd
    config.persons_path = args.persons
    config.output_dir = args.output
    config.fuzzy_threshold = args.fuzzy_threshold
    config.use_fuzzy = not args.no_fuzzy

    logger.info("BFD Cast Parser Configuration:")
    logger.info(f"  BFD Path: {config.bfd_path}")
    logger.info(f"  Persons Path: {config.persons_path}")
    logger.info(f"  Output Dir: {config.output_dir}")
    logger.info(f"  Fuzzy Matching: {config.use_fuzzy}")
    logger.info(f"  Fuzzy Threshold: {config.fuzzy_threshold}")

    start_time = time.time()

    credits, report, unmatched = run_parser(config, args.limit)

    elapsed = time.time() - start_time
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Save outputs
    if credits:
        save_credits(credits, config.output_dir, timestamp)

    if report:
        save_report(report, config.output_dir, timestamp)
        logger.info("=" * 60)
        logger.info("PARSING REPORT")
        logger.info("=" * 60)
        for key, value in report.items():
            if key != "top_unmatched":
                logger.info(f"  {key}: {value}")
        logger.info("=" * 60)

    if unmatched:
        save_unmatched(unmatched, config.output_dir, timestamp)

    logger.info(f"Total runtime: {elapsed:.1f} seconds")


if __name__ == "__main__":
    main()
