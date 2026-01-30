# Engines Project Memory

## Session: 2026-01-21 - Netflix Non-Global Title Support

### Accomplished
- Created `Netflix_2HY_Views_Alt_Countries.xlsx` - Alternative streaming platforms for Netflix non-global titles
- Created `netflix_non_global_alternatives.json` - JSON lookup for 1,471 non-global titles across 41 countries
- Updated `streaming_platform_country_allocator_engine.py` with Netflix non-global handling
- Updated `country_platform_weighting_matrix_v1.json` (schema v25.01) with non-global metadata
- Updated `component_platform_allocation_weights.json` (v1.2.0) with non-global support reference

### Files Created/Modified
| File | Purpose |
|------|---------|
| `Netflix_2HY_Views_Alt_Countries.xlsx` | 4,749 rows with alternative platforms for 41 countries |
| `Components/Weighters/netflix_non_global_alternatives.json` | 1,471 unique non-global titles with country alternatives |
| `Components/Engines/streaming_platform_country_allocator_engine.py` | Added non-global detection and alternative platform allocation |
| `Components/Streamers By Country/country_platform_weighting_matrix_v1.json` | Added netflix_non_global_support metadata |
| `Components/Weighters/component_platform_allocation_weights.json` | Added non-global support reference |

### New Engine Methods
```python
# PlatformAllocatorEngine new methods:
_load_netflix_non_global_alternatives()  # Loads netflix_non_global_alternatives.json
is_netflix_non_global_title(title)       # Returns True if title lacks global Netflix rights
get_non_global_alternatives(title, country)  # Returns list of alternative platforms
_map_justwatch_platforms_to_ids(platforms, country)  # Maps 70+ JustWatch names to canonical IDs

# process_single_title() now auto-detects non-global status
# allocate_views_to_platforms() accepts is_netflix_non_global parameter
```

### Data Flow for Non-Global Titles
```
Netflix H2 2025 Report (All Countries = 'No')
    |
    v
JustWatch Data (41 countries, ~180k+ titles)
    |
    v
netflix_non_global_alternatives.json (1,471 unique titles)
    |
    v
Engine auto-detects non-global --> Uses alternative platforms
```

### Example: Peppa Pig (Non-Global Title)
```
US: Amazon Prime Video, Paramount+, Apple TV+, FuboTV
GB: Amazon Prime Video, Disney+, Paramount+, BBC iPlayer
AU: Amazon Prime Video, Disney+, Stan, Apple TV+
IN: Amazon Prime Video, JioHotstar
```

### JustWatch Platform Mapping (70+ platforms)
- Major: Amazon Prime Video, Disney Plus, Apple TV+, Max, Paramount+
- UK: BBC iPlayer, ITVX, Channel 4, NOW TV, Sky Go, BritBox
- Regional: Stan (AU), Hotstar (IN), Globoplay (BR), Viaplay (Nordics)
- AVOD: Tubi, Pluto TV, Roku Channel, Freevee, Plex

### Pending Work
- Consider adding confidence scores based on JustWatch data freshness
- Add platform priority weighting when multiple alternatives exist
- Historical period support for non-global allocation

---

## Session: 2026-01-20 - Streaming Platform Country Allocator Engine

### Accomplished
- Created `streaming_platform_country_allocator_engine.py` - Complete three-stage allocation pipeline
- Implemented Season Allocator with decay model and three viewer types (continuers, acquired, rewatchers)
- Implemented Country Allocator using 22-country weights from `country_viewership_weights_2025.json`
- Implemented Platform Allocator with availability gating using `country_platform_weighting_matrix_v1.json`
- Fixed fc_uid format to use IMDB/TMDB ID with `_s##` suffix (e.g., `tt4574334_s01`, `tmdb_119051_s02`)
- Added Star Schema compatible export (fc_uid, country, platform, views)
- Tested engine with sample data (Stranger Things, Wednesday)

### Files Created
| File | Purpose |
|------|---------|
| `streaming_platform_country_allocator_engine.py` | Main allocator engine (48KB, 1250 lines) |

### Architecture: Three-Stage Pipeline
```
STAGE 1: Season Allocation
  Global Views --> Per-Season Views
  - Decay model (genre-specific rates)
  - Viewer types: continuers (45%), acquired (35%), rewatchers (20%)

STAGE 2: Country Allocation
  Season Views --> 22-Country Views
  - Uses: country_viewership_weights_2025.json
  - Platform-specific adjustments (e.g., Netflix=0 in China)

STAGE 3: Platform Allocation
  Country Views --> Platform Views
  - Uses: country_platform_weighting_matrix_v1.json (74 platforms)
  - Gated by: streaming_lookup_{country}.json (availability check)
  - Renormalizes weights for available platforms only
```

### fc_uid Format (CRITICAL)
```
Priority 1: IMDB ID --> tt4574334_s01, tt4574334_s02
Priority 2: TMDB ID --> tmdb_119051_s01, tmdb_119051_s02
Fallback:   Title slug --> unknown_stranger_things_s01 (not recommended)
```

### Usage Examples
```python
from Components.Engines.streaming_platform_country_allocator_engine import create_engine, allocate_title

# Quick single title
engine = create_engine()
df = allocate_title(engine, "Stranger Things", 100_000_000, max_seasons=4, genre="sci-fi", imdb_id="tt4574334")

# Batch processing
result_df = engine.process_batch(netflix_df, title_col="Title", views_col="Hours Viewed", imdb_col="imdb_id")
engine.export_star_schema("output.parquet")
```

### CLI Usage
```bash
# Test single title
python streaming_platform_country_allocator_engine.py --test "Wednesday" --imdb tt13443470 --views 80000000 --seasons 2

# Process batch file
python streaming_platform_country_allocator_engine.py --input data.xlsx --output allocations.parquet
```

### Dependencies
- `country_viewership_weights_2025.json` - 18 countries with weights
- `country_platform_weighting_matrix_v1.json` - 22 countries x 74 platforms
- `streaming_lookup_{country}.json` - Per-country title availability (22 files)

### Star Schema Output Format
| fc_uid | country | platform | views |
|--------|---------|----------|-------|
| tt4574334_s01 | US | netflix | 3,243,901 |
| tt4574334_s01 | GB | netflix | 518,066 |
| tt4574334_s04 | US | hulu | 5,592,143 |

### Genre Decay Rates
| Genre | Decay Rate | Notes |
|-------|------------|-------|
| fantasy | 0.80 | High rewatch value |
| animation | 0.82 | Very rewatchable |
| sci-fi | 0.78 | Fans rewatch more |
| drama | 0.75 | Standard decay |
| comedy | 0.70 | Moderate decay |
| reality | 0.60 | Lowest rewatch |

### Known Limitations
- Some countries lack streaming_lookup files (warnings logged)
- China platforms show 0 views for Western titles (no Netflix/etc availability)
- Availability gating requires title IMDB ID to be present in lookup files

### Pending Work
- Integrate with Netflix Excel data loader (needs column mapping for actual file)
- Add support for movies (single season = _s01)
- Add historical period support (Q1 2024, H1 2024, etc.)
- Consider adding confidence scores to allocations
