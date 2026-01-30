# Netflix Ad Economics Integration Guide
## ViewerDBX V18.02 | FC-ALGO-80 V80.18

---

## 1. SYSTEM ARCHITECTURE OVERVIEW

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                         ViewerDBX DATA FLOW                                     │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────────────┐  │
│  │   TRAINING DATA  │    │  ABSTRACT DATA   │    │     COMPONENTS           │  │
│  │  (Ground Truth)  │    │   (56 Signals)   │    │  (Weights/Configs)       │  │
│  │                  │    │                  │    │                          │  │
│  │ Netflix_WWW      │    │ ad_tier_vs_      │    │ platform_allocation_     │  │
│  │ FlixPatrol       │    │ premium_2025     │    │ weights.json             │  │
│  │ Nielsen          │◄───┤                  │    │                          │  │
│  │ BARB_UK          │    │ netflix_ad_      │◄───┤ country_viewership_      │  │
│  │ etc. (52+)       │    │ economics_       │    │ weights_2025.json        │  │
│  │                  │    │ calibration.json │    │                          │  │
│  └────────┬─────────┘    │ [NEW FILE]       │    │ streaming_lookup_*.json  │  │
│           │              └────────┬─────────┘    └────────────┬─────────────┘  │
│           │                       │                           │                │
│           ▼                       ▼                           ▼                │
│  ┌────────────────────────────────────────────────────────────────────────┐   │
│  │                        FC-ALGO-80 ENGINE                               │   │
│  │                                                                        │   │
│  │  Phase 1: Init ──► Phase 2: Load ──► Phase 3: X-Features              │   │
│  │       │                                    │                           │   │
│  │       ▼                                    ▼                           │   │
│  │  Phase 4: ML Training ◄── Uses 56 signals + calibration factors       │   │
│  │       │                                                                │   │
│  │       ▼                                                                │   │
│  │  Phase 5: Prediction ──► Phase 5.5: Release Validation                │   │
│  │       │                                                                │   │
│  │       ▼                                                                │   │
│  │  Phase 6: Country Allocation (18 countries)                           │   │
│  │       │                                                                │   │
│  │       ▼                                                                │   │
│  │  Phase 6.5: Platform Allocation ◄── Netflix calibration applied here  │   │
│  │       │                                                                │   │
│  │       ▼                                                                │   │
│  │  Phase 7: Validation ──► Phase 8: Output                              │   │
│  └───────────────────────────────┬────────────────────────────────────────┘   │
│                                  │                                             │
│                                  ▼                                             │
│  ┌────────────────────────────────────────────────────────────────────────┐   │
│  │                        OUTPUT (STAR SCHEMA)                            │   │
│  │                                                                        │   │
│  │  ┌─────────────────────────┐      ┌─────────────────────────────────┐ │   │
│  │  │   Cranberry_BFD         │      │  Cranberry_Star_Schema          │ │   │
│  │  │   V18.02.parquet        │      │  V18.02.parquet                 │ │   │
│  │  │                         │      │                                 │ │   │
│  │  │  768,641 rows           │ JOIN │  204,192,985 rows               │ │   │
│  │  │  1,713 columns          │◄────►│  4 columns                      │ │   │
│  │  │  (Fact Table)           │      │  (Dimension Table)              │ │   │
│  │  │                         │      │                                 │ │   │
│  │  │  - fc_uid (PK)          │      │  - fc_uid (FK)                  │ │   │
│  │  │  - All metadata         │      │  - country (18)                 │ │   │
│  │  │  - netflix_views        │      │  - platform (16)                │ │   │
│  │  │  - views_h1_2023_*      │      │  - views (allocated)            │ │   │
│  │  │  - X-features           │      │                                 │ │   │
│  │  └─────────────────────────┘      └─────────────────────────────────┘ │   │
│  └────────────────────────────────────────────────────────────────────────┘   │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. WHERE THE NETFLIX DATA INTEGRATES

### 2.1 Signal Framework Integration (SET 5)

From the schema `_56_signals_framework`:

```
SET 5: Platform Delivery
├── Signal 26: dimension
├── Signal 27: completion_rate
├── Signal 28: mau_normalised_views
├── Signal 29: device_weighted_views
├── Signal 30: ad_tier_premium_share  ◄── NETFLIX DATA INTEGRATES HERE
├── Signal 31: region_language_split
└── Signal 32: platform_elasticity_coefficient
```

**Integration Point**: The `netflix_ad_economics_calibration.json` provides:
- `hours_to_views_conversion.views_per_hour` = 1.33
- `ad_tier_engagement_validation.applied_weight_factor` = 1.0
- `top_10_dominance_metrics.tv_dominance_pct` = 93.75%

### 2.2 Files to Update

| File | Field to Add | Value | Purpose |
|------|--------------|-------|---------|
| `ad_tier_vs_premium_2025.json` | `hours_to_views_factor` | 1.33 | Convert hours to views |
| `platform_allocation_weights.json` | `netflix.top_10_multiplier` | 1.05 | Boost Netflix confidence |
| Schema JSON | `_netflix_calibration` | Reference new file | Documentation |

---

## 3. STAR SCHEMA USAGE

### 3.1 Database Structure

**Cranberry_BFD_V18.02.parquet** (Fact Table):
- 768,641 titles × 1,713 columns
- Contains all metadata, X-features, and temporal views
- Primary Key: `fc_uid`

**Cranberry_Star_Schema_V18.02.parquet** (Dimension Table):
- 204,192,985 rows × 4 columns
- Contains platform-level view allocation
- Foreign Key: `fc_uid` → BFD

### 3.2 Query Examples

**Get Netflix US views total:**
```python
import pandas as pd

star = pd.read_parquet("Cranberry_Star_Schema_V18.02.parquet")
netflix_us = star[(star['platform'] == 'netflix') & (star['country'] == 'US')]
print(f"Netflix US Total Views: {netflix_us['views'].sum():,.0f}")
# Expected: ~513 billion
```

**Validate against article data:**
```python
# From article: 30 hours/month × 310M subscribers × 12 months × 1.33 views/hour
expected_annual = 310_000_000 * 30 * 12 * 1.33
print(f"Expected Annual Views: {expected_annual:,.0f}")
# ~148.8 billion/year

# Star Schema has cumulative 2020-2025 (~5 years)
total_netflix = star[star['platform'] == 'netflix']['views'].sum()
implied_annual = total_netflix / 5
print(f"Star Schema Implied Annual: {implied_annual:,.0f}")
# Should be similar order of magnitude
```

**Join BFD and Star Schema:**
```python
bfd = pd.read_parquet("Cranberry_BFD_V18.02.parquet")
star = pd.read_parquet("Cranberry_Star_Schema_V18.02.parquet")

# Get top Netflix titles by platform views
netflix_views = star[star['platform'] == 'netflix'].groupby('fc_uid')['views'].sum()
top_netflix = netflix_views.nlargest(10)

# Merge with title info
top_titles = bfd[bfd['fc_uid'].isin(top_netflix.index)][['fc_uid', 'title', 'genres']]
result = top_titles.merge(top_netflix.reset_index(), on='fc_uid')
print(result)
```

---

## 4. INTEGRATION INTO FC-ALGO-80 PHASES

### Phase 3: X-Feature Creation
```python
# Load calibration
with open("Abstract Data/netflix_ad_economics_calibration.json") as f:
    calib = json.load(f)

# Apply hours-to-views conversion factor
views_per_hour = calib['hours_to_views_conversion']['views_per_hour']  # 1.33

# For Netflix hours_viewed → views conversion
df['netflix_views_calibrated'] = df['netflix_hours_viewed'] * views_per_hour
```

### Phase 6.5: Platform Allocation
```python
# Load calibration
top_10_multiplier = calib['platform_weighting_calibration']['top_10_confidence_multiplier']  # 1.05

# Apply to Netflix platform weight
platform_weights['netflix'] *= top_10_multiplier
# Re-normalize so sum = 100%
total = sum(platform_weights.values())
platform_weights = {k: v/total*100 for k, v in platform_weights.items()}
```

### Phase 7: Validation
```python
# Validate Netflix totals against calibration bounds
expected_range = calib['integration_instructions']['validation_query']['expected_annual_views_range']
# "130B - 170B"

netflix_annual = star_schema[star_schema['platform'] == 'netflix']['views'].sum() / 5
assert 130e9 < netflix_annual < 170e9, f"Netflix views {netflix_annual:.2e} outside expected range"
```

---

## 5. KEY FORMULAS FROM THE ARTICLE

### Hours to Views
```
Views = Hours_Watched × (60 / Avg_Runtime_Minutes)
Views = 30 hours × (60 / 45 min) = 40 views/month/subscriber
```

### Ad ARPU
```
Ad_ARPU = CPM × (Hours × Ads_per_Hour / 1000)
Ad_ARPU = $65 × (30 × 4 / 1000) = $7.80/month
```

### Total ARPU
```
Total_ARPU = Subscription + Ad_Revenue
Total_ARPU = $6.99 + $7.80 = $14.79/month (2023)
```

### Monthly Netflix Views (2025)
```
Monthly_Views = Subscribers × Hours/Month × Views/Hour
Monthly_Views = 310M × 30 × 1.33 = 12.4B views/month
Annual_Views = 12.4B × 12 = 148.8B views/year
```

---

## 6. VALIDATION CHECKLIST

Before running ALGO-80, verify:

- [ ] `netflix_ad_economics_calibration.json` exists in Abstract Data/
- [ ] Star Schema Netflix total is ~1.3-1.5T (cumulative)
- [ ] Netflix views/hour conversion factor = 1.33
- [ ] Ad-tier weight factor = 1.0 (no discount vs premium)
- [ ] Top 10 multiplier = 1.05 for Netflix confidence boost

---

## 7. FILES REFERENCE

| File | Location | Purpose |
|------|----------|---------|
| `netflix_ad_economics_calibration.json` | Abstract Data/ | NEW - Calibration factors |
| `ad_tier_vs_premium_2025.json` | Abstract Data/ | Ad-tier subscriber data |
| `platform_allocation_weights.json` | Components/ | Platform market shares |
| `Cranberry_BFD_V18.02.parquet` | Downloads/ | Fact table |
| `Cranberry_Star_Schema_V18.02.parquet` | Downloads/ | Dimension table |
| `ALGO_80_cranberry_schema_v80.00.json` | Schema/ | Schema definition |

---

**Document Version**: 1.0
**Created**: 2026-01-15
**Source**: MediaPlayNews Netflix Ad Economics Article
**Integration Target**: FC-ALGO-80 V80.18
