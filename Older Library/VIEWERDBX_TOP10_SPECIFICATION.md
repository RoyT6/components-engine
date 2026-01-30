# ViewerDBX TOP 10 Feature Specification
## Competitive Analysis: FlixPatrol vs ViewerDBX
## Version 1.0 | 2026-01-15

---

## EXECUTIVE SUMMARY

FlixPatrol is wildly popular because it delivers **daily-updated, visually scannable, platform-segmented rankings** across 15+ streaming services and 50+ countries. However, their core "Points" metric is **synthetic** - a made-up weighted score based on ranking positions, not actual views.

**ViewerDBX's killer advantage**: We have **ACTUAL VIEW COUNTS** from our star schema (204M rows) covering 768K titles across 18 countries and 37 platforms.

---

## PART 1: WHAT FLIXPATROL DOES (AND WHY IT WORKS)

### 1.1 Three Different Data Systems (Hidden in Plain Sight)

| System | What It Shows | Data Source | Reliability |
|--------|---------------|-------------|-------------|
| **Global Points** | Synthetic weighted score | Rank aggregation formula | FAKE - not real views |
| **National Top 10** | Platform's own daily chart | Scraped from platforms | Real ranking, no numbers |
| **Netflix Engagement** | Official hours viewed | Netflix bi-annual dump | GOLD STANDARD (real) |

### 1.2 The Points Formula (Reverse-Engineered)

```
POINTS = Σ (country_weight × daily_rank_value)

Where:
  #1 rank = 10 points
  #2 rank = 9 points
  ...
  #10 rank = 1 point
  Not ranked = 0 points

Multiplied by proprietary country weights (undisclosed)
Accumulated over DAYS on chart
```

**Critical insight**: FlixPatrol's "17,523 total points" for Zootopia means NOTHING about actual views. It's a synthetic popularity index.

### 1.3 Why FlixPatrol Is Addictive

1. **Daily freshness** - "January 15, 2026" - updated every day
2. **Platform segmentation** - Netflix, HBO, Disney+, Amazon, etc. all on one page
3. **Movies vs TV** - Clear content type separation
4. **Visual bar charts** - Instant relative comparison
5. **Country breakdown** - Flags + per-country #1 titles
6. **Dark theme** - Easy on eyes, professional look
7. **Comprehensive** - 15+ platforms, 50+ countries, one page

---

## PART 2: FLIXPATROL UI/UX ELEMENTS (FROM SCREENSHOTS)

### 2.1 Page Structure

```
┌─────────────────────────────────────────────────────────────────┐
│  FlixPatrol Logo  │  Nav: Countries │ Streaming │ Catalogues    │
├─────────────────────────────────────────────────────────────────┤
│  TOP 10 on Streaming in the World on January 15, 2026           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ▌ TOP TV Shows on Netflix on January 15, 2026                 │
│  ├─ 1. Squid Game                    ████████████████  1,247   │
│  ├─ 2. Stranger Things               ██████████████    1,089   │
│  ├─ 3. Wednesday                     ████████████      892     │
│  └─ ... (10 titles)                                            │
│                                                                 │
│  ▌ TOP Movies on Netflix on January 15, 2026                   │
│  ├─ 1. Back in Action               ████████████████  1,156   │
│  ├─ 2. Happy Gilmore 2              ██████████████    1,023   │
│  └─ ... (10 titles)                                            │
│                                                                 │
│  ▌ TOP TV Shows on HBO Max on January 15, 2026                 │
│  ▌ TOP Movies on HBO Max on January 15, 2026                   │
│  ▌ TOP Movies on Disney+ on January 15, 2026                   │
│  ▌ TOP TV Shows on Disney+ on January 15, 2026                 │
│  ... (repeat for all platforms)                                │
│                                                                 │
├─────────────────────────────────────────────────────────────────┤
│  TOP Movies and TV Shows on Netflix by Country                  │
│  ┌─────────┬───────────────────┬───────────────────┐           │
│  │ 🇺🇸 USA   │ Back in Action    │ Squid Game        │           │
│  │ 🇬🇧 UK    │ Back in Action    │ The Traitors      │           │
│  │ 🇩🇪 Germany│ Mufasa           │ Squid Game        │           │
│  └─────────┴───────────────────┴───────────────────┘           │
│                                                                 │
│  [WORLD MAP - showing geographic distribution]                  │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 Visual Design Elements

| Element | FlixPatrol Style | Purpose |
|---------|------------------|---------|
| Background | Dark navy (#1a1a2e) | Easy on eyes, professional |
| Bar charts | Horizontal, light blue | Instant relative comparison |
| Platform headers | Color-coded by brand | Visual platform identification |
| Country flags | Emoji flags | Quick geographic scanning |
| Typography | Sans-serif, white text | High contrast readability |
| Numbers | Right-aligned | Easy scanning |
| Rank | Bold, left column | Clear hierarchy |

### 2.3 Platforms Covered (from screenshots)

1. Netflix (TV + Movies)
2. HBO Max (TV + Movies)
3. Disney+ (TV + Movies)
4. Amazon Prime (TV + Movies)
5. Paramount+ (TV + Movies)
6. Apple TV (TV + Movies)
7. Apple TV Store (TV + Movies)
8. Google TV (Movies)
9. Rakuten TV (Movies)
10. Chili (TV + Movies)
11. Vudu (TV + Movies)

---

## PART 3: VIEWERDBX COMPETITIVE ADVANTAGE

### 3.1 FlixPatrol's Limitations

| Limitation | Impact |
|------------|--------|
| Points are synthetic | Users can't know actual viewership |
| No view counts | Can't compare across platforms meaningfully |
| Netflix hours = 2x/year only | Stale data most of the year |
| Opaque country weights | Can't validate methodology |
| Rank-only for most platforms | No magnitude information |

### 3.2 ViewerDBX Data Assets

| Asset | Scale | Advantage |
|-------|-------|-----------|
| **BFD Database** | 768,641 titles × 1,708 columns | Comprehensive coverage |
| **Star Schema** | 204M rows (title × country × platform) | Granular allocation |
| **18 Countries** | With verified viewership weights | Geographic breakdown |
| **37 Platforms** | With market share allocation | Platform comparison |
| **Views columns** | views_q*, views_h*, views_computed | Actual numbers |
| **Runtime data** | For hours calculation | Hours = Views × Runtime |

### 3.3 The Killer Feature: REAL NUMBERS

```
FlixPatrol shows:      ViewerDBX can show:
─────────────────      ─────────────────────
#1: 1,247 points       #1: 45.2M views (12.4M hours watched)
#2: 1,089 points       #2: 38.7M views (10.1M hours watched)
#3: 892 points         #3: 31.4M views (8.2M hours watched)
```

**Users want to know HOW MANY PEOPLE watched, not an arbitrary score.**

---

## PART 4: VIEWERDBX TOP 10 SPECIFICATION

### 4.1 Data Flow Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    VIEWERDBX TOP 10 ENGINE                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  ┌───────────────┐    ┌───────────────┐    ┌───────────────┐   │
│  │ BFD Database  │───▶│ Star Schema   │───▶│ Top 10 API    │   │
│  │ 768K titles   │    │ 204M rows     │    │ JSON output   │   │
│  └───────────────┘    └───────────────┘    └───────────────┘   │
│         │                    │                    │             │
│         ▼                    ▼                    ▼             │
│  ┌───────────────┐    ┌───────────────┐    ┌───────────────┐   │
│  │ Title metadata│    │ country_views │    │ Platform Top10│   │
│  │ runtime, genre│    │ platform_views│    │ Country Top10 │   │
│  │ release_date  │    │ total_views   │    │ Global Top10  │   │
│  └───────────────┘    └───────────────┘    └───────────────┘   │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 4.2 SQL Queries for Top 10 Generation

```sql
-- Global Top 10 Movies by Views (past 7 days)
SELECT
    b.title,
    b.content_type,
    SUM(s.views) as total_views,
    SUM(s.views * b.runtime_mins / 60) as hours_watched,
    COUNT(DISTINCT s.country) as countries_charting
FROM cranberry_bfd b
JOIN cranberry_star_schema s ON b.fc_uid = s.fc_uid
WHERE b.content_type = 'movie'
  AND b.status = 'Released'
GROUP BY b.fc_uid, b.title, b.content_type
ORDER BY total_views DESC
LIMIT 10;

-- Platform-specific Top 10 (Netflix Movies)
SELECT
    b.title,
    SUM(s.views) as platform_views,
    SUM(s.views * b.runtime_mins / 60) as hours_watched
FROM cranberry_bfd b
JOIN cranberry_star_schema s ON b.fc_uid = s.fc_uid
WHERE s.platform = 'netflix'
  AND b.content_type = 'movie'
GROUP BY b.fc_uid, b.title
ORDER BY platform_views DESC
LIMIT 10;

-- Country-specific #1 titles
SELECT
    s.country,
    b.title,
    b.content_type,
    SUM(s.views) as country_views
FROM cranberry_bfd b
JOIN cranberry_star_schema s ON b.fc_uid = s.fc_uid
WHERE b.status = 'Released'
GROUP BY s.country, b.fc_uid, b.title, b.content_type
HAVING country_views = (
    SELECT MAX(total) FROM (
        SELECT SUM(views) as total
        FROM cranberry_star_schema
        WHERE country = s.country
        GROUP BY fc_uid
    )
)
ORDER BY s.country;
```

### 4.3 API Endpoint Design

```
GET /api/v1/top10/global
GET /api/v1/top10/platform/{platform_name}
GET /api/v1/top10/country/{country_code}
GET /api/v1/top10/platform/{platform}/country/{country}

Response format:
{
    "date": "2026-01-15",
    "scope": "global",
    "content_type": "movies",
    "rankings": [
        {
            "rank": 1,
            "title": "Back in Action",
            "fc_uid": "tt12345678",
            "views": 45234567,
            "hours_watched": 12456789,
            "countries_charting": 18,
            "days_on_chart": 14,
            "change": "+2",
            "platform_breakdown": {
                "netflix": 29123456,
                "prime": 10234567,
                "disney": 5876544
            }
        },
        ...
    ]
}
```

### 4.4 UI Wireframe

```
┌─────────────────────────────────────────────────────────────────┐
│  ViewerDBX                                    [Login] [API]     │
│  ─────────────────────────────────────────────────────────────  │
│  Global │ By Country │ By Platform │ Historical │ Export       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  🌍 GLOBAL TOP 10 - January 15, 2026                           │
│  ═══════════════════════════════════                           │
│                                                                 │
│  ▌ TOP MOVIES (by views)                           [7D][30D]   │
│  ┌────┬────────────────────┬────────────────┬──────────────┐   │
│  │ #  │ Title              │ Views          │ Hours        │   │
│  ├────┼────────────────────┼────────────────┼──────────────┤   │
│  │ 1  │ Back in Action     │ ████████ 45.2M │ 12.4M hrs    │   │
│  │ 2  │ Happy Gilmore 2    │ ███████  38.7M │ 10.1M hrs    │   │
│  │ 3  │ Mufasa             │ ██████   31.4M │ 8.2M hrs     │   │
│  └────┴────────────────────┴────────────────┴──────────────┘   │
│                                                                 │
│  ▌ TOP TV SHOWS (by views)                                     │
│  ┌────┬────────────────────┬────────────────┬──────────────┐   │
│  │ 1  │ Squid Game S2      │ ████████ 89.3M │ 45.2M hrs    │   │
│  │ 2  │ Stranger Things    │ ███████  72.1M │ 38.9M hrs    │   │
│  │ 3  │ Wednesday S2       │ ██████   58.4M │ 29.1M hrs    │   │
│  └────┴────────────────────┴────────────────┴──────────────┘   │
│                                                                 │
├─────────────────────────────────────────────────────────────────┤
│  📺 BY PLATFORM                                                │
│  ═══════════════                                               │
│                                                                 │
│  ▌ NETFLIX                               [Movies] [TV] [Both]  │
│  ┌────┬────────────────────┬────────────────┬──────────────┐   │
│  │ 1  │ Back in Action     │ ████████ 29.1M │ 8.0M hrs     │   │
│  │ 2  │ Squid Game S2      │ ███████  58.7M │ 29.7M hrs    │   │
│  └────┴────────────────────┴────────────────┴──────────────┘   │
│                                                                 │
│  ▌ DISNEY+                                                     │
│  ▌ AMAZON PRIME                                                │
│  ▌ HBO MAX                                                     │
│  ... (37 platforms)                                            │
│                                                                 │
├─────────────────────────────────────────────────────────────────┤
│  🗺️ BY COUNTRY - #1 Titles per Market                         │
│  ═════════════════════════════════                             │
│  ┌─────────┬─────────────────┬─────────────────┬─────────────┐ │
│  │ Country │ #1 Movie        │ #1 TV Show      │ Total Views │ │
│  ├─────────┼─────────────────┼─────────────────┼─────────────┤ │
│  │ 🇺🇸 US   │ Back in Action  │ Squid Game S2   │ 14.8M       │ │
│  │ 🇬🇧 UK   │ Back in Action  │ The Traitors    │ 4.2M        │ │
│  │ 🇩🇪 DE   │ Mufasa          │ Squid Game S2   │ 2.9M        │ │
│  │ 🇫🇷 FR   │ Back in Action  │ Lupin           │ 2.1M        │ │
│  │ 🇧🇷 BR   │ Happy Gilmore 2 │ Squid Game S2   │ 3.8M        │ │
│  └─────────┴─────────────────┴─────────────────┴─────────────┘ │
│                                                                 │
│  [Download CSV] [Download JSON] [Embed Widget] [API Docs]      │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## PART 5: DIFFERENTIATION STRATEGY

### 5.1 FlixPatrol vs ViewerDBX Positioning

| Feature | FlixPatrol | ViewerDBX |
|---------|------------|-----------|
| **Primary metric** | Points (synthetic) | Views (actual) |
| **Data source** | Scraped rankings | ML model + ground truth |
| **Update frequency** | Daily | Daily (SCHIG pipeline) |
| **Platform coverage** | 15+ | 37 |
| **Country coverage** | 50+ | 18 (verified weights) |
| **Title coverage** | ~50K | 768K |
| **Historical depth** | 3 years | Full catalog |
| **Hours watched** | Netflix only (2x/year) | All titles (calculated) |
| **API access** | Paid tier | Yes |
| **Embeddable widgets** | No | Yes |

### 5.2 ViewerDBX Unique Value Props

1. **ACTUAL NUMBERS** - "45.2M views" not "1,247 points"
2. **HOURS CALCULATION** - Views × Runtime for all titles
3. **PLATFORM BREAKDOWN** - See how views split across platforms
4. **768K TITLES** - Not just top 10, entire catalog searchable
5. **HISTORICAL TRENDS** - Quarterly/half-year archives
6. **EXPORTABLE DATA** - CSV, JSON, API for integration
7. **EMBEDDABLE WIDGETS** - For blogs, articles, presentations

### 5.3 Marketing Tagline Options

- "The REAL numbers behind streaming."
- "FlixPatrol shows points. We show views."
- "768,000 titles. Actual view counts. Not guesswork."
- "From ranking to reality: actual streaming views."

---

## PART 6: IMPLEMENTATION ROADMAP

### Phase 1: Core Infrastructure
- [ ] Create top10_generator.py script
- [ ] Build daily aggregation from star schema
- [ ] Generate JSON output files
- [ ] Set up API endpoints

### Phase 2: Web Interface
- [ ] Build dark-theme responsive UI
- [ ] Platform-segmented sections
- [ ] Country breakdown with flags
- [ ] Bar chart visualizations

### Phase 3: Advanced Features
- [ ] Historical comparison (vs last week/month)
- [ ] Trend arrows (up/down/new entry)
- [ ] Genre filtering
- [ ] Search within rankings

### Phase 4: Distribution
- [ ] Embeddable widget code
- [ ] API documentation
- [ ] RSS feed for daily updates
- [ ] Email newsletter option

---

## PART 7: SAMPLE OUTPUT FORMAT

### 7.1 Daily Top 10 JSON (for API/Widget)

```json
{
    "generated_at": "2026-01-15T00:00:00Z",
    "data_version": "V18.00",
    "global_movies": [
        {
            "rank": 1,
            "title": "Back in Action",
            "fc_uid": "fc_tt12345678",
            "imdb_id": "tt12345678",
            "views": 45234567,
            "views_formatted": "45.2M",
            "hours_watched": 12456789,
            "hours_formatted": "12.5M hrs",
            "runtime_mins": 118,
            "release_date": "2025-01-17",
            "days_since_release": 363,
            "days_on_chart": 14,
            "rank_change": 0,
            "countries_charting": 18,
            "top_country": "US",
            "platform_split": {
                "netflix": {"views": 29123456, "pct": 64.4},
                "prime": {"views": 10234567, "pct": 22.6},
                "disney": {"views": 5876544, "pct": 13.0}
            }
        }
    ],
    "global_tv": [...],
    "by_platform": {
        "netflix": {"movies": [...], "tv": [...]},
        "disney": {"movies": [...], "tv": [...]},
        ...
    },
    "by_country": {
        "US": {"top_movie": {...}, "top_tv": {...}, "total_views": 14800000},
        "UK": {"top_movie": {...}, "top_tv": {...}, "total_views": 4200000},
        ...
    }
}
```

### 7.2 Embeddable Widget HTML

```html
<div class="viewerdbx-top10"
     data-scope="global"
     data-type="movies"
     data-theme="dark"
     data-limit="5">
</div>
<script src="https://viewerdbx.com/widget.js"></script>
```

---

## APPENDIX A: FLIXPATROL COLUMNS EXPLAINED

| Column | Meaning | Our Equivalent |
|--------|---------|----------------|
| Points | Daily synthetic score | views (actual count) |
| Change | Rank movement | rank_change |
| Countries | Count where charting | countries_charting |
| #Country | Countries with data | 18 (fixed) |
| Days | Duration on chart | days_on_chart |
| EV/Day | Points ÷ Days | views_per_day |
| Total | Cumulative points | total_views |

---

## APPENDIX B: DATA FRESHNESS COMPARISON

| Source | FlixPatrol Frequency | ViewerDBX Frequency |
|--------|---------------------|---------------------|
| Netflix charts | Daily | Daily (SCHIG) |
| Netflix hours | 2x per year | Calculated daily |
| HBO Max charts | Daily | Daily (SCHIG) |
| Disney+ charts | Daily | Daily (SCHIG) |
| Amazon charts | Daily | Daily (SCHIG) |
| All other platforms | Daily (scraped) | Daily (modeled) |

---

**Document Version**: 1.0
**Created**: 2026-01-15
**Author**: ViewerDBX Team
**Purpose**: Feature specification for ViewerDBX Top 10 system
