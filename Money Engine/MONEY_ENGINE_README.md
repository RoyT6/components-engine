# Money Engine Data Collector v2.0
## ViewerDBX Platform Economics & CPM Training Data System

---

## Overview

The Money Engine Data Collector is a multi-source data aggregation system that collects, processes, and maintains training data for platform economics modeling within ViewerDBX. It provides real-time financial data for streaming platforms including subscriber counts, pricing, ad-tier penetration, and CPM (Cost Per Mille) rates.

**Version:** 2.0
**Created:** 2026-01-16
**Location:** `C:\Users\RoyT6\Downloads\Money Engine\`
**Patent Reference:** FC-MONEY-ENGINE-2026-001

---

## Purpose in ViewerDBX

The Money Engine serves as the **financial data layer** for ViewerDBX's view computation pipeline:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        VIEWERDBX DATA FLOW                                  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  SCHIG (Daily Collection)                                                   │
│       ↓                                                                     │
│  Abstract Engine (X-Features)                                               │
│       ↓                                                                     │
│  FC-ALGO-80 (ML Prediction) ←──── Money Engine (Platform Economics)         │
│       ↓                                  ↑                                  │
│  Studio Engine (Classification)          │                                  │
│       ↓                                  │                                  │
│  Star Schema (Platform Allocation) ──────┘                                  │
│       ↓                                                                     │
│  BFD Output (768K titles x 1,727 cols)                                      │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Key Functions:

1. **Platform Revenue Modeling** - Provides ARPU, subscription prices, ad revenue parameters
2. **CPM Rate Training** - Supplies CPM benchmarks for ad-supported tier calculations
3. **Market Share Computation** - Subscriber counts for platform allocation weights
4. **Churn Analysis** - Platform retention rates for long-term view projections

---

## Data Sources (Priority Order)

| Priority | Source | Data Type | Confidence | Setup Required |
|----------|--------|-----------|------------|----------------|
| 1 | Google Ads API | Actual campaign CPM | 95% | `google-ads.yaml` credentials |
| 2 | Facebook Ads API | CPM by demographic | 95% | Environment variables |
| 3 | Web Scraping | Industry benchmarks | 40-60% | `pip install beautifulsoup4` |
| 4 | Seeking Alpha API | Financial metrics | Medium | RapidAPI key (included) |
| 5 | Baseline Estimates | Industry standards | Low | Built-in |

---

## Output Files

| File | Format | Purpose | Consumers |
|------|--------|---------|-----------|
| `platform_config_live.json` | JSON | Platform economics config | FC-ALGO-80, Star Schema |
| `platform_training_data.parquet` | Parquet | ML training dataset | FC-ALGO-80 Phase 4 |
| `cpm_benchmark_cache.json` | JSON | Scraped CPM cache | Data Collector |
| `data_refresh_log.json` | JSON | Collection audit trail | Monitoring |

---

## Platform Data Schema

```json
{
  "platform_id": {
    "name": "string",
    "ad_tier_pct": 0.0-1.0,
    "ads_per_hour": int,
    "avg_cpm_usd": float,
    "beta_p": float,
    "base_sub_price": float,
    "ad_sub_price": float,
    "churn_rate": 0.0-1.0,
    "content_investment_b": float,
    "global_subs_m": float,
    "avg_session_min": int,
    "completion_rate": 0.0-1.0,
    "_metadata": {
      "source": "string",
      "confidence": "low|medium|high",
      "updated": "ISO8601"
    }
  }
}
```

---

## Usage

### Command Line (WSL)
```bash
wsl -e bash -c "source ~/miniforge3/etc/profile.d/conda.sh && conda activate rapids-24.12 && cd /mnt/c/Users/RoyT6/Downloads/'Money Engine' && python money_engine_data_collector.py"
```

### Programmatic Import
```python
from money_engine_interop import MoneyEngineInterop

# Load platform config for FC-ALGO-80
interop = MoneyEngineInterop()
platform_data = interop.get_platform_config()

# Get CPM for specific platform
netflix_cpm = interop.get_platform_cpm("netflix")
```

---

## Integration with Other Engines

### FC-ALGO-80 Integration
- **Phase 4 (ML Training)**: Uses `platform_training_data.parquet` as feature source
- **Phase 6.5 (Platform Allocation)**: Uses `platform_config_live.json` for allocation weights

### Star Schema Integration
- Platform weights derived from `global_subs_m` values
- Ad revenue calculations use `avg_cpm_usd` and `ad_tier_pct`

### Studio Engine Integration
- Cross-references platform exclusivity deals
- Studio-platform revenue share calculations

### SCHIG Integration
- Triggered after SCHIG daily collection (02:00 AM EST)
- Refreshes platform data weekly or on-demand

---

## Configuration

### Enable Google Ads API
Create `Money Engine/google-ads.yaml`:
```yaml
developer_token: YOUR_DEVELOPER_TOKEN
client_id: YOUR_CLIENT_ID
client_secret: YOUR_CLIENT_SECRET
refresh_token: YOUR_REFRESH_TOKEN
login_customer_id: YOUR_CUSTOMER_ID
```

### Enable Facebook Ads API
Set environment variables:
```bash
export FB_APP_ID="your_app_id"
export FB_APP_SECRET="your_app_secret"
export FB_ACCESS_TOKEN="your_access_token"
```

### Enable Web Scraping
```bash
pip install beautifulsoup4
```

---

## Refresh Schedule

| Data Type | Refresh Frequency | Trigger |
|-----------|-------------------|---------|
| Seeking Alpha | Weekly | Automatic |
| Web Scraping | Weekly | Automatic |
| Google/Facebook Ads | Daily | Manual |
| Baseline Data | Quarterly | Manual update |

---

## Validation Rules

| Metric | Valid Range | Alert Threshold |
|--------|-------------|-----------------|
| CPM | $5 - $100 | Outside range |
| Subscribers | 1M - 500M | > 500M |
| Ad Tier % | 0% - 100% | > 100% |
| Churn Rate | 1% - 10% | > 10% |

---

## Troubleshooting

| Error | Cause | Solution |
|-------|-------|----------|
| `FileNotFoundError` | WSL path issue | Script auto-detects WSL/Windows |
| `HTTP 302` from SA | Rate limited | Wait 60 seconds, retry |
| `HTTP 404` from scraper | URL changed | Update `CPM_BENCHMARK_SOURCES` |
| No CPM values found | All sources failed | Uses baseline estimates |

---

## Changelog

### v2.0 (2026-01-16)
- Added multi-source CPM collection
- Added Google Ads API integration
- Added Facebook Ads API integration
- Added web scraping for industry benchmarks
- Added WSL/Windows path auto-detection
- Added CPM caching system
- Created interoperability layer

### v1.0 (2026-01-15)
- Initial release
- Seeking Alpha integration
- Baseline estimates

---

**Document Version:** 2.0
**Last Updated:** 2026-01-16
**Author:** ViewerDBX Money Engine Team
