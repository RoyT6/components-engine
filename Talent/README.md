# Cranberry Talent System

## Overview

This folder contains the Talent System extension for the Cranberry Star Schema, enabling IMDB-style cast/crew identification and tracking.

## Quick Start

```batch
# Run the complete pipeline
run_talent_pipeline.bat

# Or run individual steps:
python imdb_bulk_loader.py      # Step 1: Download IMDB data
python parse_bfd_cast.py        # Step 2: Parse existing cast_data
python talent_integration.py    # Step 3: Merge all sources
```

## Files

| File | Purpose |
|------|---------|
| `cranberry_persons_schema_v1.00.json` | Schema for Persons dimension table |
| `cranberry_title_credits_schema_v1.00.json` | Schema for Credits bridge table |
| `TALENT_SCHEMA_DOCUMENTATION.md` | Complete documentation |
| `imdb_bulk_loader.py` | Downloads and processes IMDB datasets |
| `tmdb_credits_collector.py` | Collects credits from TMDB API |
| `parse_bfd_cast.py` | Parses cast_data from BFD |
| `talent_integration.py` | Merges all sources into final tables |
| `run_talent_pipeline.bat` | Windows batch runner |

## Output Files

After running the pipeline:

- `Cranberry_Persons_V1.00.parquet` - Person dimension table (~500K-2M rows)
- `Cranberry_Title_Credits_V1.00.parquet` - Credits bridge table (~3-10M rows)

## Requirements

```
pip install pandas pyarrow requests rapidfuzz aiohttp
```

## Data Sources

1. **IMDB Datasets** (Primary) - https://datasets.imdbws.com/
   - `name.basics.tsv.gz` - All persons
   - `title.principals.tsv.gz` - Top 10 credits per title
   - `title.crew.tsv.gz` - Directors/writers

2. **TMDB API** (Enrichment) - Photos, bios, social handles
   - Requires API key in environment: `TMDB_API_KEY`

3. **BFD cast_data** (Fallback) - Existing comma-separated names

## Architecture

```
Cranberry_BFD (768K rows)
    |
    +---> Cranberry_Star_Schema (204M rows) - Country/Platform views
    |
    +---> Cranberry_Title_Credits (3-10M rows) - NEW
              |
              +---> Cranberry_Persons (500K-2M rows) - NEW
```

## Contact

Framecore Inc
ViewerDBX Platform
