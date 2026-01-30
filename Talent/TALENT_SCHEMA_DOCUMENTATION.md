# Cranberry Talent System Documentation
## Version 1.00 | Star Schema Extension for Cast/Crew
## Framecore Inc | ViewerDBX Platform

---

# 1. SYSTEM OVERVIEW

The Talent System extends the Cranberry Star Schema to provide IMDB-style granularity for cast and crew metadata. It enables:

- **Person Identification**: Unique IMDB nm IDs for all actors, directors, writers, producers
- **Cross-Title Linking**: Same person linked across all their title appearances
- **Star Power Analytics**: Social metrics, awards, and viewership contribution per person
- **Career Tracking**: Full filmography with roles, characters, and billing order
- **Talent App Features**: Powers the $100/month Talent App product

---

# 2. ARCHITECTURE

```
                            CRANBERRY STAR SCHEMA V18.00
                       (Extended with Talent Dimension Tables)

    ┌─────────────────────────────────────────────────────────────────────┐
    │                                                                     │
    │  ┌─────────────────────┐      ┌─────────────────────────────────┐  │
    │  │                     │      │                                 │  │
    │  │   Cranberry_BFD     │      │   Cranberry_Star_Schema         │  │
    │  │   (FACT TABLE)      │◄────►│   (Country/Platform Views)      │  │
    │  │                     │      │                                 │  │
    │  │   768,641 rows      │      │   204M rows                     │  │
    │  │   1,708 columns     │      │   4 columns                     │  │
    │  │                     │      │   fc_uid, country, platform,    │  │
    │  │   Primary: fc_uid   │      │   views                         │  │
    │  │                     │      │                                 │  │
    │  └──────────┬──────────┘      └─────────────────────────────────┘  │
    │             │                                                      │
    │             │  NEW EXTENSION                                       │
    │             │                                                      │
    │             ▼                                                      │
    │  ┌─────────────────────┐      ┌─────────────────────────────────┐  │
    │  │                     │      │                                 │  │
    │  │  Title_Credits      │      │   Cranberry_Persons             │  │
    │  │  (BRIDGE TABLE)     │◄────►│   (DIMENSION TABLE)             │  │
    │  │                     │      │                                 │  │
    │  │  ~3-5M rows         │      │   ~500K-2M rows                 │  │
    │  │                     │      │                                 │  │
    │  │  fc_uid (FK to BFD) │      │   person_id (nm######)          │  │
    │  │  person_id (FK)     │      │   person_name                   │  │
    │  │  role_type          │      │   social metrics                │  │
    │  │  billing_order      │      │   star_power_score              │  │
    │  │  character_name     │      │   awards                        │  │
    │  │                     │      │                                 │  │
    │  └─────────────────────┘      └─────────────────────────────────┘  │
    │                                                                     │
    └─────────────────────────────────────────────────────────────────────┘
```

---

# 3. DATA FLOW

```
┌──────────────────────────────────────────────────────────────────────────┐
│                           DATA COLLECTION PIPELINE                        │
├──────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                  │
│  │   IMDB      │    │   TMDB      │    │   BFD       │                  │
│  │  Datasets   │    │    API      │    │ cast_data   │                  │
│  │  (Bulk)     │    │  (Weekly)   │    │  (Parse)    │                  │
│  └──────┬──────┘    └──────┬──────┘    └──────┬──────┘                  │
│         │                  │                  │                          │
│         ▼                  ▼                  ▼                          │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                    imdb_bulk_loader.py                          │    │
│  │                    tmdb_credits_collector.py                    │    │
│  │                    parse_bfd_cast.py                            │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                │                                         │
│                                ▼                                         │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                    talent_integration.py                        │    │
│  │                    (Merge, Deduplicate, Validate)               │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                │                                         │
│                                ▼                                         │
│  ┌───────────────────────┐    ┌────────────────────────────────────┐    │
│  │  Cranberry_Persons    │    │  Cranberry_Title_Credits           │    │
│  │  V1.00.parquet        │    │  V1.00.parquet                     │    │
│  └───────────────────────┘    └────────────────────────────────────┘    │
│                                                                          │
└──────────────────────────────────────────────────────────────────────────┘
```

---

# 4. FILE INVENTORY

| File | Purpose | Location |
|------|---------|----------|
| `cranberry_persons_schema_v1.00.json` | Persons dimension schema | Talent/ |
| `cranberry_title_credits_schema_v1.00.json` | Credits bridge schema | Talent/ |
| `TALENT_SCHEMA_DOCUMENTATION.md` | This documentation | Talent/ |
| `imdb_bulk_loader.py` | Loads IMDB datasets | Talent/ |
| `tmdb_credits_collector.py` | SCHIG extension for TMDB | Talent/ |
| `parse_bfd_cast.py` | Parses existing cast_data | Talent/ |
| `talent_integration.py` | Master integration script | Talent/ |
| `Cranberry_Persons_V1.00.parquet` | Persons dimension table | Talent/ (output) |
| `Cranberry_Title_Credits_V1.00.parquet` | Credits bridge table | Talent/ (output) |

---

# 5. DATA SOURCES

## 5.1 IMDB Datasets (Primary - Bulk Load)

| Dataset | URL | Update | Contents |
|---------|-----|--------|----------|
| `name.basics.tsv.gz` | https://datasets.imdbws.com/name.basics.tsv.gz | Daily | All persons: nm ID, name, birth/death, professions |
| `title.principals.tsv.gz` | https://datasets.imdbws.com/title.principals.tsv.gz | Daily | Top 10 credits per title with ordering |
| `title.crew.tsv.gz` | https://datasets.imdbws.com/title.crew.tsv.gz | Daily | Directors and writers per title |

**IMDB Data License**: Non-commercial use, attribution required

## 5.2 TMDB API (Secondary - Enrichment)

| Endpoint | Purpose | Rate Limit |
|----------|---------|------------|
| `/movie/{id}/credits` | Movie cast/crew | 50 req/sec |
| `/tv/{id}/credits` | TV series cast/crew | 50 req/sec |
| `/tv/{id}/season/{n}/credits` | Season-specific credits | 50 req/sec |
| `/person/{id}` | Person details, bio, photos | 50 req/sec |
| `/person/{id}/external_ids` | Social handles, IMDB ID | 50 req/sec |

**TMDB API Key**: Use existing key from SCHIG config

## 5.3 Social APIs (Weekly Collection)

| API | Platform | Fields |
|-----|----------|--------|
| Instagram Statistics API | Instagram | followers, engagement_rate, posts |
| (RapidAPI) | Twitter | followers, engagement |
| | TikTok | followers, engagement |
| | YouTube | subscribers |

---

# 6. COLUMN REFERENCE

## 6.1 Cranberry_Persons Columns (46 total)

| Column | Type | Description |
|--------|------|-------------|
| `person_id` | string | **PRIMARY KEY** - IMDB nm ID (nm0001667) |
| `tmdb_id` | int64 | TMDB person ID for API lookups |
| `person_name` | string | Primary display name |
| `also_known_as` | list | Alternative names, aliases |
| `birth_date` | date | Full birth date (YYYY-MM-DD) |
| `birth_year` | int16 | Birth year (when full date unavailable) |
| `death_date` | date | Death date (null if alive) |
| `death_year` | int16 | Death year |
| `place_of_birth` | string | Birthplace location |
| `gender` | int8 | 0=unspecified, 1=female, 2=male, 3=non-binary |
| `known_for_department` | string | Primary profession (Acting, Directing, etc.) |
| `primary_professions` | list | IMDB professions list |
| `known_for_titles` | list | IMDB title IDs person is known for |
| `biography` | string | Bio text from TMDB |
| `profile_path` | string | TMDB profile image path |
| `homepage` | string | Official website |
| `popularity_tmdb` | float32 | TMDB popularity score |
| `instagram_handle` | string | Instagram username |
| `twitter_handle` | string | Twitter/X username |
| `tiktok_handle` | string | TikTok username |
| `youtube_channel` | string | YouTube channel ID |
| `social_followers_instagram` | int64 | Instagram followers |
| `social_followers_twitter` | int64 | Twitter followers |
| `social_followers_tiktok` | int64 | TikTok followers |
| `social_followers_total` | int64 | Total across all platforms |
| `social_engagement_rate` | float32 | Avg engagement rate (0-100%) |
| `fake_follower_pct` | float32 | Estimated fake followers % |
| `star_power_score` | float32 | Computed score (0-10) |
| `award_wins` | int32 | Major award wins |
| `award_nominations` | int32 | Major award nominations |
| `emmy_wins` | int16 | Emmy wins |
| `oscar_wins` | int16 | Oscar wins |
| `total_title_appearances` | int32 | Titles in BFD |
| `total_views_contributed` | int64 | Sum of title views |
| `avg_title_views` | float64 | Average views per title |
| `top_genre` | string | Most common genre |
| `career_start_year` | int16 | First credited work |
| `last_active_year` | int16 | Most recent work |
| `is_active` | bool | Active in last 3 years |
| `created_at` | datetime | Record created |
| `updated_at` | datetime | Record updated |
| `data_quality_score` | float32 | Completeness % |

## 6.2 Cranberry_Title_Credits Columns (28 total)

| Column | Type | Description |
|--------|------|-------------|
| `credit_id` | string | **PRIMARY KEY** - Composite unique ID |
| `fc_uid` | string | **FK** to BFD |
| `imdb_id` | string | IMDB title ID (denormalized) |
| `person_id` | string | **FK** to Persons |
| `person_name` | string | Name (denormalized) |
| `role_type` | string | cast/director/writer/producer/etc. |
| `department` | string | TMDB department |
| `billing_order` | int16 | Order in credits (1=lead) |
| `is_lead` | bool | billing_order <= 3 |
| `is_supporting` | bool | billing_order 4-10 |
| `character_name` | string | Character played |
| `character_names_list` | list | Multiple characters |
| `job_title` | string | Specific job (for crew) |
| `episode_count` | int16 | Episodes appeared in |
| `season_regular` | bool | 50%+ episode appearances |
| `credit_type` | string | IMDB category |
| `voice_role` | bool | Voice-only role |
| `uncredited` | bool | Uncredited appearance |
| `tmdb_credit_id` | string | TMDB credit ID |
| `title_type` | string | movie/tvSeries/etc. |
| `title_name` | string | Title (denormalized) |
| `title_year` | int16 | Release year |
| `season_number` | int16 | Season (for TV) |
| `created_at` | datetime | Record created |
| `updated_at` | datetime | Record updated |
| `source_priority` | string | imdb/tmdb/parsed_bfd/manual |

---

# 7. ROLE TYPE MAPPING

```
IMDB Category      →   role_type
─────────────────────────────────
actor              →   cast
actress            →   cast
self               →   cast
archive_footage    →   cast
director           →   director
writer             →   writer
producer           →   producer
composer           →   composer
cinematographer    →   cinematographer
editor             →   editor
production_designer→   production_designer

TMDB Department    →   role_type
─────────────────────────────────
Acting             →   cast
Directing          →   director
Writing            →   writer
Production         →   producer
Camera             →   cinematographer
Editing            →   editor
Sound              →   composer
Art                →   production_designer
Costume & Make-Up  →   costume_designer
Crew               →   other_crew
Visual Effects     →   other_crew
Lighting           →   other_crew
```

---

# 8. STAR POWER FORMULA

```python
# Star Power Score (0-10 scale)
star_power_score = min(10, max(0,
    log10(
        social_followers_total *
        (1 - fake_follower_pct / 100) *
        max(social_engagement_rate, 0.1)
    ) / 3
))

# Components:
# - social_followers_total: Sum of Instagram + Twitter + TikTok + YouTube
# - fake_follower_pct: Penalty for bot followers (0-100%)
# - social_engagement_rate: Average engagement across platforms (0-100%)

# Example:
# Jean Smart: 214,000 followers, 5% fake, 3.2% engagement
# star_power = log10(214000 * 0.95 * 3.2) / 3 = log10(650,240) / 3 = 5.81 / 3 = 1.94
# (Lower than expected - needs awards bonus)

# Awards Bonus (add to base):
# +0.5 per Emmy win
# +1.0 per Oscar win
# +0.2 per major nomination

# Jean Smart adjusted: 1.94 + (3 * 0.5) + (0 * 1.0) = 3.44
```

---

# 9. SAMPLE QUERIES

## Get Title Cast (IMDB Style Display)
```sql
SELECT
    person_name,
    character_name,
    billing_order
FROM Cranberry_Title_Credits
WHERE fc_uid = 'fc_tt5421602_s01'
  AND role_type = 'cast'
ORDER BY billing_order
LIMIT 3;

-- Result:
-- Jean Smart | Deborah Vance | 1
-- Hannah Einbinder | Ava Daniels | 2
-- Carl Clemons-Hopkins | Marcus | 3

-- Display: "Stars: Jean Smart · Hannah Einbinder · Carl Clemons-Hopkins"
```

## Get Person Filmography
```sql
SELECT
    tc.title_name,
    tc.title_year,
    tc.character_name,
    tc.role_type,
    b.views_computed
FROM Cranberry_Title_Credits tc
JOIN Cranberry_BFD b ON tc.fc_uid = b.fc_uid
WHERE tc.person_id = 'nm0001667'
ORDER BY tc.title_year DESC;
```

## Top Star Power Actors
```sql
SELECT
    person_name,
    star_power_score,
    social_followers_total,
    total_title_appearances
FROM Cranberry_Persons
WHERE known_for_department = 'Acting'
  AND is_active = true
ORDER BY star_power_score DESC
LIMIT 100;
```

## Co-Star Network
```sql
SELECT
    p2.person_name as costar,
    COUNT(*) as shared_titles
FROM Cranberry_Title_Credits tc1
JOIN Cranberry_Title_Credits tc2
    ON tc1.fc_uid = tc2.fc_uid
    AND tc1.person_id != tc2.person_id
JOIN Cranberry_Persons p2 ON tc2.person_id = p2.person_id
WHERE tc1.person_id = 'nm0001667'
  AND tc1.role_type = 'cast'
  AND tc2.role_type = 'cast'
GROUP BY tc2.person_id, p2.person_name
ORDER BY shared_titles DESC
LIMIT 10;
```

---

# 10. INTEGRATION WITH FC-ALGO-80

## Update to Phase 3 (X-Feature Creation)

The `abs_talent_social_power` feature should now use actual person data:

```python
# OLD (approximation from cast_data string):
abs_talent_social_power = estimated_from_names()

# NEW (from Persons table):
def compute_talent_social_power(fc_uid):
    # Get top 5 billed cast
    lead_cast = title_credits[
        (title_credits.fc_uid == fc_uid) &
        (title_credits.role_type == 'cast') &
        (title_credits.billing_order <= 5)
    ]

    # Join with persons to get social metrics
    lead_persons = lead_cast.merge(persons, on='person_id')

    # Compute aggregate
    total_reach = lead_persons['social_followers_total'].sum()
    avg_engagement = lead_persons['social_engagement_rate'].mean()
    avg_fake = lead_persons['fake_follower_pct'].mean()

    # Normalize to 0-10 scale
    raw_score = math.log10(
        max(total_reach, 1) *
        (1 - avg_fake / 100) *
        max(avg_engagement, 0.1)
    )

    return min(10, max(0, raw_score / 3))
```

## Update to BFD Columns

Add these columns to BFD for quick access:

| Column | Type | Description |
|--------|------|-------------|
| `lead_cast_ids` | list | Top 3 billed cast person_ids |
| `lead_cast_names` | list | Top 3 billed cast names |
| `director_ids` | list | Director person_ids |
| `director_names` | list | Director names |
| `cast_star_power_total` | float | Sum of top 5 cast star_power |
| `cast_social_reach_total` | int64 | Sum of top 5 cast followers |

---

# 11. SCHEDULE & MAINTENANCE

| Task | Frequency | Script | Output |
|------|-----------|--------|--------|
| IMDB Bulk Load | Weekly (Sunday 04:00) | imdb_bulk_loader.py | Persons + Credits |
| TMDB Enrichment | Daily (with SCHIG) | tmdb_credits_collector.py | Person details |
| Social Collection | Weekly (Sunday 03:00) | social_talent_metrics.py | Followers, engagement |
| BFD Cast Parse | On demand | parse_bfd_cast.py | Name→ID mapping |
| Star Power Calc | Weekly (after social) | talent_integration.py | star_power_score |

---

# 12. API KEYS REQUIRED

| Service | Key Location | Rate Limit |
|---------|--------------|------------|
| TMDB | `ALL API KEYS UPDATED V20.pdf` | 50/sec |
| Instagram Statistics API | `ALL API KEYS UPDATED V20.pdf` | Per plan |
| RapidAPI | `2e5f1ffd8dmsh65f83d24ed46b1cp18bd77jsn16c55b9c022f` | Per plan |

---

# 13. VALIDATION RULES

```python
VALIDATION_RULES = {
    'person_id': {
        'pattern': r'^nm\d{7,8}$',
        'required': True
    },
    'star_power_score': {
        'min': 0,
        'max': 10,
        'action': 'clip'
    },
    'billing_order': {
        'min': 1,
        'max': 1000,
        'action': 'reject_if_invalid'
    },
    'role_type': {
        'enum': ['cast', 'director', 'writer', 'producer', 'executive_producer',
                 'creator', 'showrunner', 'composer', 'cinematographer', 'editor',
                 'production_designer', 'costume_designer', 'casting_director',
                 'stunt_coordinator', 'other_crew'],
        'action': 'set_to_other_crew'
    }
}
```

---

# 14. EXPECTED METRICS

| Metric | Target | Description |
|--------|--------|-------------|
| Persons | 500K - 2M | Unique persons with nm IDs |
| Credits | 3M - 10M | Title-person links |
| Coverage | 95%+ | BFD titles with parsed credits |
| ID Match Rate | 80%+ | cast_data names matched to nm IDs |
| Social Coverage | Top 10K | Actors with social metrics |

---

**Document Version**: 1.00
**Created**: 2026-01-15
**Author**: Framecore Inc
**Part of**: ViewerDBX Platform / Cranberry Star Schema

---
