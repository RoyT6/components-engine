"""
Country Allocator Engine v1.0
============================
Allocates global Netflix viewership data to individual countries based on
country_viewership_weights_2025.json with platform-specific adjustments.

Schema Reference: SCHEMA_V25.00.json
Country Count: 22 (per SCHEMA V23.20+)

Usage:
    from country_allocator_engine import CountryAllocatorEngine

    engine = CountryAllocatorEngine()
    results = engine.allocate_from_netflix_report(
        excel_path="path/to/netflix_report.xlsx",
        title_filter="Breaking Bad"  # Optional: filter by show name
    )
"""

import json
import re
import pandas as pd
from pathlib import Path
from typing import Optional, Dict, List, Any, Tuple
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class SeasonData:
    """Represents a single TV show season with viewership data."""
    title: str
    season_number: int
    release_date: str
    hours_viewed: int
    runtime: str
    views_total: int
    available_globally: bool
    period: str = ""  # e.g., "h2_2023"


@dataclass
class CountryAllocation:
    """Represents viewership allocation for a single country."""
    country_code: str
    country_name: str
    region: str
    weight_percent: float
    adjusted_weight: float  # After platform adjustments
    allocated_views: int
    confidence: str


@dataclass
class AllocationResult:
    """Complete allocation result for a TV show season."""
    season_data: SeasonData
    allocations: List[CountryAllocation] = field(default_factory=list)
    total_allocated: int = 0
    allocation_period: str = ""
    platform: str = "Netflix"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON export."""
        return {
            "title": self.season_data.title,
            "season_number": self.season_data.season_number,
            "release_date": self.season_data.release_date,
            "views_total": self.season_data.views_total,
            "period": self.allocation_period,
            "platform": self.platform,
            "country_allocations": {
                alloc.country_code: {
                    "country_name": alloc.country_name,
                    "region": alloc.region,
                    "weight_percent": alloc.weight_percent,
                    "adjusted_weight": alloc.adjusted_weight,
                    "allocated_views": alloc.allocated_views,
                    "confidence": alloc.confidence
                }
                for alloc in self.allocations
            },
            "total_allocated": self.total_allocated,
            "allocation_variance": self.season_data.views_total - self.total_allocated
        }

    def to_schema_columns(self) -> Dict[str, int]:
        """
        Convert to schema-compliant column format.
        Pattern: views_{period}_{country_code}
        """
        columns = {}
        period = self.allocation_period or "h2_2023"

        # Total column
        columns[f"views_{period}_total"] = self.season_data.views_total

        # Country columns
        for alloc in self.allocations:
            col_name = f"views_{period}_{alloc.country_code.lower()}"
            columns[col_name] = alloc.allocated_views

        return columns


class CountryAllocatorEngine:
    """
    Engine for allocating global viewership to countries based on weighted distribution.

    Features:
    - Netflix platform adjustments (e.g., CN=0.0 since Netflix unavailable in China)
    - 22-country allocation model per SCHEMA V23.20+
    - Season parsing from Netflix title format
    - Schema-compliant output format
    """

    # Schema V23.20 canonical 22-country list
    SCHEMA_COUNTRIES_22 = [
        'us', 'cn', 'in', 'gb', 'br', 'de', 'jp', 'fr', 'ca', 'mx',
        'au', 'es', 'it', 'kr', 'nl', 'se', 'sg', 'hk', 'ie', 'ru',
        'tr', 'row'
    ]

    def __init__(
        self,
        weights_path: Optional[str] = None,
        platform: str = "Netflix"
    ):
        """
        Initialize the Country Allocator Engine.

        Args:
            weights_path: Path to country_viewership_weights_2025.json
                         If None, auto-discovers from standard location.
            platform: Streaming platform for adjustments (default: Netflix)
        """
        self.platform = platform
        self.weights_path = weights_path or self._discover_weights_path()
        self.weights_data = self._load_weights()
        self.platform_adjustments = self._get_platform_adjustments()

    def _discover_weights_path(self) -> str:
        """Auto-discover weights file from standard locations."""
        possible_paths = [
            Path(__file__).parent / "Weighters" / "country_viewership_weights_2025.json",
            Path(__file__).parent.parent / "Components" / "Weighters" / "country_viewership_weights_2025.json",
            Path("C:/Users/RoyT6/Downloads/Components/Weighters/country_viewership_weights_2025.json"),
        ]

        for path in possible_paths:
            if path.exists():
                return str(path)

        raise FileNotFoundError(
            "Could not find country_viewership_weights_2025.json. "
            "Please provide explicit weights_path parameter."
        )

    def _load_weights(self) -> Dict[str, Any]:
        """Load country weights from JSON file."""
        with open(self.weights_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def _get_platform_adjustments(self) -> Dict[str, float]:
        """Get platform-specific country adjustments."""
        adjustments = {}

        platform_config = self.weights_data.get("platform_adjustments", {})
        platform_adj = platform_config.get(self.platform, {})

        # Build adjustment map for all countries
        for country_code in self.SCHEMA_COUNTRIES_22:
            uc_code = country_code.upper()
            if uc_code in platform_adj:
                adjustments[country_code] = platform_adj[uc_code]
            elif "default" in platform_adj:
                adjustments[country_code] = platform_adj["default"]
            else:
                adjustments[country_code] = 1.0  # No adjustment

        return adjustments

    def _parse_title_and_season(self, title: str) -> Tuple[str, int]:
        """
        Parse Netflix title format to extract show name and season number.

        Formats handled:
        - "Show Name: Season 1"
        - "Show Name: Part 1"
        - "Show Name: Limited Series"
        - "Show Name: Miniseries"
        - "Show Name // Alternative Title: Season 1"

        Returns:
            Tuple of (show_name, season_number)
        """
        # Handle "//" alternative title format
        if "//" in title:
            title = title.split("//")[0].strip()

        # Season pattern
        season_match = re.search(r':\s*Season\s+(\d+)', title, re.IGNORECASE)
        if season_match:
            season_num = int(season_match.group(1))
            show_name = re.sub(r':\s*Season\s+\d+', '', title, flags=re.IGNORECASE).strip()
            return show_name, season_num

        # Part pattern (treat as season)
        part_match = re.search(r':\s*Part\s+(\d+)', title, re.IGNORECASE)
        if part_match:
            season_num = int(part_match.group(1))
            show_name = re.sub(r':\s*Part\s+\d+', '', title, flags=re.IGNORECASE).strip()
            return show_name, season_num

        # Limited Series / Miniseries (Season 1)
        if re.search(r':\s*(Limited Series|Miniseries|Mini-Series)', title, re.IGNORECASE):
            show_name = re.sub(r':\s*(Limited Series|Miniseries|Mini-Series)', '', title, flags=re.IGNORECASE).strip()
            return show_name, 1

        # No season info found - assume Season 1 or movie
        return title.strip(), 1

    def _parse_runtime_to_hours(self, runtime_str: str) -> float:
        """
        Parse runtime string to hours.

        Formats: "7:34" (H:MM), "1:45:30" (H:MM:SS), "90" (minutes)
        """
        if not runtime_str or pd.isna(runtime_str):
            return 0.0

        runtime_str = str(runtime_str).strip()

        # H:MM:SS or H:MM format
        if ':' in runtime_str:
            parts = runtime_str.split(':')
            if len(parts) == 2:
                hours, minutes = int(parts[0]), int(parts[1])
                return hours + minutes / 60
            elif len(parts) == 3:
                hours, minutes, seconds = int(parts[0]), int(parts[1]), int(parts[2])
                return hours + minutes / 60 + seconds / 3600

        # Plain minutes
        try:
            return float(runtime_str) / 60
        except ValueError:
            return 0.0

    def _calculate_adjusted_weights(self) -> Dict[str, Dict[str, Any]]:
        """
        Calculate adjusted weights after platform adjustments.

        When a country is excluded (e.g., CN=0 for Netflix),
        its weight is redistributed proportionally to remaining countries.
        """
        weights = self.weights_data.get("weights", {})
        adjusted = {}

        # Calculate total effective weight after adjustments
        total_effective = 0.0
        for code in self.SCHEMA_COUNTRIES_22:
            uc_code = code.upper()
            if uc_code in weights:
                base_weight = weights[uc_code]["weight_percent"]
                adjustment = self.platform_adjustments.get(code, 1.0)
                effective = base_weight * adjustment
                total_effective += effective
                adjusted[code] = {
                    "base_weight": base_weight,
                    "adjustment": adjustment,
                    "effective_weight": effective,
                    "country_name": weights[uc_code]["country_name"],
                    "region": weights[uc_code]["region"],
                    "confidence": weights[uc_code].get("confidence", "medium")
                }
            else:
                # Handle countries in schema but not in weights file (hk, ie, ru, tr)
                # Allocate from ROW proportionally
                adjusted[code] = {
                    "base_weight": 0.5,  # Default allocation from ROW
                    "adjustment": 1.0,
                    "effective_weight": 0.5,
                    "country_name": self._get_country_name(code),
                    "region": self._get_region(code),
                    "confidence": "low"
                }
                total_effective += 0.5

        # Normalize to 100%
        if total_effective > 0:
            for code in adjusted:
                adjusted[code]["normalized_weight"] = (
                    adjusted[code]["effective_weight"] / total_effective * 100
                )

        return adjusted

    def _get_country_name(self, code: str) -> str:
        """Get country name for codes not in weights file."""
        names = {
            'hk': 'Hong Kong',
            'ie': 'Ireland',
            'ru': 'Russia',
            'tr': 'Turkey',
            'row': 'Rest of World'
        }
        return names.get(code, code.upper())

    def _get_region(self, code: str) -> str:
        """Get region for codes not in weights file."""
        regions = {
            'hk': 'Asia-Pacific',
            'ie': 'Europe',
            'ru': 'Europe',
            'tr': 'Europe',
            'row': 'Mixed'
        }
        return regions.get(code, 'Mixed')

    def allocate_views(
        self,
        season_data: SeasonData,
        period: Optional[str] = None
    ) -> AllocationResult:
        """
        Allocate global views to countries for a single season.

        Args:
            season_data: SeasonData object with global viewership
            period: Optional period override (e.g., "h2_2023", "q3_2024")

        Returns:
            AllocationResult with per-country allocations
        """
        adjusted_weights = self._calculate_adjusted_weights()

        allocations = []
        total_allocated = 0

        for code in self.SCHEMA_COUNTRIES_22:
            weight_info = adjusted_weights[code]
            normalized = weight_info.get("normalized_weight", 0.0)

            # Calculate allocated views
            allocated = int(season_data.views_total * normalized / 100)
            total_allocated += allocated

            allocation = CountryAllocation(
                country_code=code,
                country_name=weight_info["country_name"],
                region=weight_info["region"],
                weight_percent=weight_info["base_weight"],
                adjusted_weight=normalized,
                allocated_views=allocated,
                confidence=weight_info["confidence"]
            )
            allocations.append(allocation)

        # Handle rounding difference - add to US (largest market)
        rounding_diff = season_data.views_total - total_allocated
        if rounding_diff != 0:
            for alloc in allocations:
                if alloc.country_code == 'us':
                    alloc.allocated_views += rounding_diff
                    total_allocated += rounding_diff
                    break

        # Determine period from release date if not provided
        if not period and season_data.release_date:
            period = self._derive_period_from_date(season_data.release_date)

        return AllocationResult(
            season_data=season_data,
            allocations=allocations,
            total_allocated=total_allocated,
            allocation_period=period or season_data.period,
            platform=self.platform
        )

    def _derive_period_from_date(self, date_str: str) -> str:
        """
        Derive period code from release date.

        Args:
            date_str: Date in various formats (YYYY-MM-DD, etc.)

        Returns:
            Period code like "h1_2023", "h2_2023", "q3_2024"
        """
        try:
            # Handle different date formats
            for fmt in ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"]:
                try:
                    dt = datetime.strptime(str(date_str), fmt)
                    break
                except ValueError:
                    continue
            else:
                return ""

            year = dt.year
            month = dt.month

            # Half-year format
            half = "h1" if month <= 6 else "h2"
            return f"{half}_{year}"

        except Exception:
            return ""

    def load_netflix_report(
        self,
        excel_path: str,
        skip_rows: int = 5
    ) -> pd.DataFrame:
        """
        Load Netflix engagement report Excel file.

        Args:
            excel_path: Path to Netflix Excel report
            skip_rows: Number of header rows to skip (default: 5)

        Returns:
            DataFrame with cleaned Netflix data
        """
        # Read Excel skipping header rows
        df = pd.read_excel(excel_path, header=4)

        # The actual headers are in the first data row
        # Check if first row contains column names
        first_row = df.iloc[0]
        if 'Title' in str(first_row.values):
            # Use first row as headers
            new_headers = first_row.values
            df = df.iloc[1:].reset_index(drop=True)
            df.columns = new_headers

        # Clean column names - remove NaN and strip whitespace
        df.columns = [str(c).strip() if pd.notna(c) else f'col_{i}'
                      for i, c in enumerate(df.columns)]

        # Remove empty rows (where Title is NaN)
        title_col = 'Title' if 'Title' in df.columns else df.columns[1]
        df = df.dropna(subset=[title_col])

        # Standardize column name if needed
        if title_col != 'Title' and 'Title' not in df.columns:
            df = df.rename(columns={title_col: 'Title'})

        return df

    def allocate_from_netflix_report(
        self,
        excel_path: str,
        title_filter: Optional[str] = None,
        content_type: str = "tv",
        period: Optional[str] = None
    ) -> List[AllocationResult]:
        """
        Process Netflix report and allocate views by country.

        Args:
            excel_path: Path to Netflix Excel report
            title_filter: Optional filter for specific show name
            content_type: "tv" for TV shows only, "all" for everything
            period: Override period (e.g., "h2_2023")

        Returns:
            List of AllocationResult objects
        """
        df = self.load_netflix_report(excel_path)
        results = []

        for _, row in df.iterrows():
            title = str(row.get('Title', ''))

            # Apply title filter if specified
            if title_filter:
                if title_filter.lower() not in title.lower():
                    continue

            # Parse title and season
            show_name, season_num = self._parse_title_and_season(title)

            # Skip if filtering for TV only and this looks like a movie
            if content_type == "tv":
                # TV shows typically have season/part indicators
                if season_num == 1 and ':' not in title:
                    # Might be a movie - check runtime
                    runtime_hours = self._parse_runtime_to_hours(row.get('Runtime', ''))
                    if runtime_hours > 3:  # Likely a movie
                        continue

            # Parse views
            views = row.get('Views', 0)
            if pd.isna(views):
                views = 0
            views = int(views)

            if views == 0:
                continue

            # Create SeasonData
            season_data = SeasonData(
                title=show_name,
                season_number=season_num,
                release_date=str(row.get('Release Date', '')),
                hours_viewed=int(row.get('Hours Viewed', 0) or 0),
                runtime=str(row.get('Runtime', '')),
                views_total=views,
                available_globally=str(row.get('Available Globally?', '')).lower() == 'yes',
                period=period or "h2_2023"
            )

            # Allocate views
            result = self.allocate_views(season_data, period)
            results.append(result)

        return results

    def export_to_json(
        self,
        results: List[AllocationResult],
        output_path: str
    ) -> None:
        """Export allocation results to JSON file."""
        output = {
            "metadata": {
                "generated": datetime.now().isoformat(),
                "platform": self.platform,
                "weights_source": self.weights_path,
                "schema_version": "V25.00",
                "country_count": len(self.SCHEMA_COUNTRIES_22)
            },
            "allocations": [r.to_dict() for r in results]
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2)

    def export_to_dataframe(
        self,
        results: List[AllocationResult]
    ) -> pd.DataFrame:
        """
        Export allocation results to pandas DataFrame with schema-compliant columns.

        Returns:
            DataFrame with columns like views_h2_2023_us, views_h2_2023_gb, etc.
        """
        rows = []

        for result in results:
            row = {
                "title": result.season_data.title,
                "season_number": result.season_data.season_number,
                "release_date": result.season_data.release_date,
                "platform": result.platform,
                **result.to_schema_columns()
            }
            rows.append(row)

        return pd.DataFrame(rows)

    def get_allocation_summary(
        self,
        results: List[AllocationResult]
    ) -> Dict[str, Any]:
        """
        Generate summary statistics for allocation results.
        """
        if not results:
            return {"error": "No results to summarize"}

        total_global_views = sum(r.season_data.views_total for r in results)
        total_allocated = sum(r.total_allocated for r in results)

        # Aggregate by country
        country_totals = {code: 0 for code in self.SCHEMA_COUNTRIES_22}
        for result in results:
            for alloc in result.allocations:
                country_totals[alloc.country_code] += alloc.allocated_views

        # Sort by views
        sorted_countries = sorted(
            country_totals.items(),
            key=lambda x: x[1],
            reverse=True
        )

        return {
            "total_titles": len(results),
            "total_global_views": total_global_views,
            "total_allocated_views": total_allocated,
            "allocation_accuracy": total_allocated / total_global_views * 100 if total_global_views > 0 else 0,
            "country_totals": dict(sorted_countries),
            "top_5_countries": sorted_countries[:5],
            "platform_adjustments_applied": {
                k: v for k, v in self.platform_adjustments.items() if v != 1.0
            }
        }


def main():
    """Example usage of the Country Allocator Engine."""
    # Initialize engine
    engine = CountryAllocatorEngine(
        weights_path="C:/Users/RoyT6/Downloads/Components/Weighters/country_viewership_weights_2025.json",
        platform="Netflix"
    )

    # Process Netflix report
    results = engine.allocate_from_netflix_report(
        excel_path="C:/Users/RoyT6/Downloads/Views TRaining Data/What_We_Watched_A_Netflix_Engagement_Report_2023Jul-Dec.xlsx",
        content_type="tv",
        period="h2_2023"
    )

    # Print summary
    summary = engine.get_allocation_summary(results)
    print(f"\n=== Country Allocation Summary ===")
    print(f"Total titles processed: {summary['total_titles']}")
    print(f"Total global views: {summary['total_global_views']:,}")
    print(f"Allocation accuracy: {summary['allocation_accuracy']:.2f}%")
    print(f"\nTop 5 Countries by Views:")
    for code, views in summary['top_5_countries']:
        print(f"  {code.upper()}: {views:,}")

    print(f"\nNetflix Platform Adjustments Applied:")
    for code, adj in summary['platform_adjustments_applied'].items():
        print(f"  {code.upper()}: {adj}")

    # Export results
    engine.export_to_json(
        results,
        "C:/Users/RoyT6/Downloads/Components/country_allocations_output.json"
    )
    print(f"\nResults exported to country_allocations_output.json")

    # Show sample allocation
    if results:
        print(f"\n=== Sample Allocation: {results[0].season_data.title} Season {results[0].season_data.season_number} ===")
        print(f"Global Views: {results[0].season_data.views_total:,}")
        for alloc in results[0].allocations[:5]:
            print(f"  {alloc.country_code.upper()} ({alloc.country_name}): {alloc.allocated_views:,} ({alloc.adjusted_weight:.2f}%)")


if __name__ == "__main__":
    main()
