# VDB Money Engine

**ViewerDBX Content Valuation & Revenue Attribution System**

## Overview

The VDB Money Engine is a comprehensive streaming content valuation system that integrates:
- Multi-platform revenue attribution (16 streaming platforms)
- Parrot Analytics-style demand scoring
- 47 streaming economics metrics
- Genre-specific temporal decay modeling
- Talent contribution analysis
- License value estimation

## Files

| File | Description |
|------|-------------|
| `vdb_money_engine.py` | Core Python implementation with all 8 engines |
| `api_server.py` | FastAPI REST API wrapper |
| `requirements.txt` | Python dependencies |
| `.replit` | Replit deployment configuration |
| `VDB_MONEY_ENGINE_COMPLETE_SPECIFICATION.md` | Full technical specification |
| `VDB_MONEY_ENGINE_REPLIT_ML_INSTRUCTIONS.md` | Replit deployment guide |
| `VDB_MONEY_ENGINE_ECONOMICS_METRICS.md` | 47 metrics framework |

## Quick Start

### Local Development
```bash
pip install -r requirements.txt
python api_server.py
# API available at http://localhost:8000/docs
```

### Replit Deployment
1. Upload all files to Replit
2. Run `pip install -r requirements.txt`
3. Click Run - API starts automatically

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/valuation/full` | POST | Complete content valuation |
| `/api/v1/revenue/ads` | POST | Ad revenue calculation |
| `/api/v1/demand/score` | POST | Demand score from signals |
| `/api/v1/platform/{id}/economics` | GET | Platform economics report |
| `/api/v1/decay/{genre}` | GET | Genre decay multiplier |
| `/api/v1/clv/{platform}` | GET | Customer lifetime value |
| `/api/v1/platforms` | GET | All platform configs |

## Supported Platforms

Netflix, Prime Video, Disney+, Max (HBO), Apple TV+, Hulu, Peacock, Paramount+,
Tubi, Pluto TV, Crunchyroll, Discovery+, Starz, BritBox, MUBI, Shudder

## Integration with ViewerDBX

This engine integrates as **Phase 9** of the FC-ALGO-80 pipeline:
- Input: Star Schema views data (204M rows)
- Input: BFD title metadata (768K rows)
- Output: Revenue attribution per title/platform/country

## Key Formulas

**Content Value Score:**
```
CVS = 0.30×F + 0.25×E + 0.25×D + 0.20×S
```

**Ad Revenue:**
```
Ad_Revenue = Views × Ad_Tier% × Ads/hr × Hours × (CPM/1000)
```

**Demand Score:**
```
Weighted sum of: Social(25%), Video(20%), Search(15%), Wiki(15%),
Fan(10%), Piracy(10%), Critics(5%)
```

---
Version 1.0.0 | 2026-01-15
