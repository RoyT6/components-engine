# Country Views Weighting Components

## Version 1.01 | Created 2026-01-20

This directory contains modular JSON components for distributing global streaming views data across 22 countries aligned with SCHEMA_V25.00.

---

## Component Files

| File | Purpose | Update Frequency |
|------|---------|------------------|
| `01_country_weights.json` | Base country weight percentages (22 countries) | Quarterly |
| `02_regional_aggregates.json` | Regional groupings with Netflix revenue data | Quarterly |
| `03_platform_multipliers.json` | Platform-specific country adjustments | Quarterly |
| `04_temporal_modifiers.json` | Quarterly/half-yearly seasonal adjustments | Annual |
| `05_content_origin_adjustments.json` | Content type/origin weight boosts | As needed |
| `06_platform_financials_Q4_2025.json` | Latest platform earnings data | Quarterly |
| `07_platform_availability.json` | Platform availability by country | As needed |
| `08_market_data.json` | Global market size and growth data | Annual |

---

## Usage Formula

```python
country_views = total_views * (weight_percent / 100) * platform_multiplier * temporal_modifier * content_adjustment
```

### Example: Netflix K-Drama in Q4

```python
total_views = 1,000,000
country = "kr"  # South Korea

# Load components
weight = 1.8  # from 01_country_weights.json
platform_mult = 1.15  # from 03_platform_multipliers.json (Netflix/kr)
q4_modifier = 1.04  # from 04_temporal_modifiers.json
k_drama_boost = 2.5  # from 05_content_origin_adjustments.json

kr_views = 1000000 * (1.8/100) * 1.15 * 1.04 * 2.5
# = 53,820 views allocated to South Korea
```

---

## Countries (22 total)

| Code | Country | Weight % | Region |
|------|---------|----------|--------|
| us | United States | 36.0 | North America |
| cn | China | 12.0 | Asia-Pacific |
| in | India | 8.0 | Asia-Pacific |
| gb | United Kingdom | 6.0 | Europe |
| br | Brazil | 5.0 | Latin America |
| de | Germany | 4.5 | Europe |
| jp | Japan | 4.0 | Asia-Pacific |
| fr | France | 3.5 | Europe |
| ca | Canada | 3.3 | North America |
| mx | Mexico | 3.0 | Latin America |
| au | Australia | 2.5 | Oceania |
| es | Spain | 2.0 | Europe |
| it | Italy | 2.0 | Europe |
| kr | South Korea | 1.8 | Asia-Pacific |
| ru | Russia | 1.5 | Europe |
| tr | Turkey | 1.2 | Europe |
| nl | Netherlands | 1.0 | Europe |
| se | Sweden | 0.7 | Europe |
| ie | Ireland | 0.6 | Europe |
| sg | Singapore | 0.5 | Asia-Pacific |
| hk | Hong Kong | 0.4 | Asia-Pacific |
| row | Rest of World | 0.5 | Mixed |
| **TOTAL** | | **100.0** | |

---

## Platform Data Freshness

| Platform | Report Period | Reported Date |
|----------|---------------|---------------|
| Netflix | Q4 2025 | 2026-01-20 |
| Disney DTC | Q4 FY25 | 2025-11-13 |
| Max/HBO | Q3 2025 | 2025-11 |
| Paramount+ | Q4 2024 | 2025-02 |
| Apple TV+ | FY Q4 2025 | 2026-01 |
| Peacock | Q3 2025 | 2025-10 |

---

## Key Data Sources

- Netflix Q4 2025 Earnings: https://www.cnbc.com/2026/01/20/netflix-nflx-earnings-q4-2025.html
- Disney Q4 FY25 Earnings: https://thewaltdisneycompany.com/the-walt-disney-company-reports-fourth-quarter-and-full-year-earnings-for-fiscal-2025/
- Warner Bros. Discovery: https://www.cnbc.com/2025/02/27/warner-bros-discovery-wbd-q4-2024-earnings.html
- Paramount+ Q4: https://variety.com/2025/tv/news/paramount-5-6-million-subcribers-q4-loss-operating-costs-1236321554/
- Apple Services: https://www.apple.com/newsroom/2026/01/2025-marked-a-record-breaking-year-for-apple-services/
- Peacock: https://www.hollywoodreporter.com/business/business-news/comcast-first-quarter-earnings-1236199684/

---

## Schema Alignment

These components align with `SCHEMA_V25.00.json`:
- 22 countries matching `countries_22` array
- ISO 3166-1 alpha-2 codes (lowercase)
- GB is canonical for United Kingdom (not UK)
- ROW = Rest of World allocation

---

## Maintenance Notes

1. **Quarterly Updates**: After each platform earnings release, update:
   - `06_platform_financials_Q4_2025.json` (rename to current quarter)
   - `02_regional_aggregates.json` (Netflix regional revenue)

2. **Platform Availability Changes**: Update `07_platform_availability.json` when:
   - New markets launch
   - Services are blocked/restricted

3. **Weight Adjustments**: Review `01_country_weights.json` annually based on:
   - Market revenue shifts
   - Subscriber growth patterns
   - New quarterly financial data
