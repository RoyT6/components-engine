# STUDIO ENGINE - TECHNICAL DOCUMENTATION
## Patent Reference: FC-STUDIO-ENGINE-2026-001
## Version: 1.0.0 | Created: 2026-01-15

---

## 1. EXECUTIVE SUMMARY

The FrameCore Studio Engine is a proprietary system for distinguishing, classifying, and tracking TV/Film Studios versus Production Companies in entertainment industry databases. This distinction is critical for:

1. **Revenue Attribution**: Enterprise customers (ITV Studios, Banijay, 101 Studios) at $10,000/month per seat need accurate studio-level analytics
2. **Market Share Calculation**: Parent-subsidiary rollup ensures views from all subsidiaries attribute to parent studios
3. **Content Origin Tracking**: Identify where content is actually made vs. who edited/polished it

---

## 2. PATENT CLAIMS

### Claim 1: Entity Classification System
A computer-implemented method for automatically classifying entertainment industry entities into distinct categories:
- **Major Studios** (Disney, Warner Bros., Universal, etc.)
- **TV Studios** (ITV Studios, Banijay, Fremantle, etc.)
- **Streamer Studios** (Netflix Studios, Amazon Studios, etc.)
- **Production Companies** (smaller entities that produce/edit content)
- **Vanity Labels** (talent-based companies under first-look deals)

### Claim 2: Parent-Subsidiary View Rollup
A method for calculating aggregated viewership metrics where:
```
parent_views = SUM(subsidiary_views) + parent_direct_views
```
This ensures market share calculations correctly attribute subsidiary production to parent corporations.

### Claim 3: Classification Priority Algorithm
A hierarchical classification system with priority ordering:
1. Check exact match against major_studio list
2. Check exact match against tv_studio list
3. Check exact match against streamer_studio list
4. Check parent company relationship
5. Apply regex pattern matching
6. Default classification with confidence score

### Claim 4: Engine Connector Handshake Protocol
A standardized protocol for inter-engine communication enabling:
- Health check verification
- Data exchange synchronization
- Cross-engine update triggers
- Status monitoring and logging

---

## 3. SYSTEM ARCHITECTURE

### 3.1 Core Components

```
Studios/
├── studio_engine.py              # Main engine (500+ lines)
├── studio_engine_connectors.py   # Engine handshake interfaces
├── studio_master_reference.json  # 50 studios with full metadata
├── studio_classification_rules.json  # Classification taxonomy
├── studio_parent_subsidiaries.json   # Parent-child relationships
└── STUDIO_ENGINE_DOCUMENTATION.md    # This file
```

### 3.2 Data Flow

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  Abstract Data  │────▶│  Studio Engine  │────▶│   BFD Database  │
│  (Seeking Alpha)│     │  (Classification)│     │  (768K titles)  │
└─────────────────┘     └─────────────────┘     └─────────────────┘
        │                       │                       │
        │                       ▼                       │
        │               ┌─────────────────┐            │
        │               │   HTML Report   │            │
        │               │   (Top 50)      │            │
        │               └─────────────────┘            │
        │                       │                       │
        ▼                       ▼                       ▼
┌─────────────────────────────────────────────────────────────────┐
│                    ENGINE ORCHESTRATOR                          │
│  MAPIE | SCHIG | ALGO-80 | Components | Abstract Data          │
└─────────────────────────────────────────────────────────────────┘
```

### 3.3 Engine Integration Points

| Engine | Purpose | Handshake Method |
|--------|---------|------------------|
| MAPIE | MAPE tracking, model performance | `handshake_mapie()` |
| SCHIG | Data collection, news refresh | `handshake_schig()` |
| ALGO-80 | ML prediction, BFD updates | `handshake_algo80()` |
| Components | Configuration files | `ComponentsConnector` |
| Abstract Data | Social/financial signals | `AbstractDataConnector` |

---

## 4. CLASSIFICATION TAXONOMY

### 4.1 Entity Type Definitions

| Type | Definition | Examples |
|------|------------|----------|
| `major_studio` | Theatrical film studios with global distribution | Disney, Warner Bros., Universal |
| `tv_studio` | Television content producers, often with broadcast ties | ITV Studios, Banijay, Fremantle |
| `streamer_studio` | In-house production arms of streaming platforms | Netflix Studios, Amazon Studios |
| `production_company` | Smaller entities that produce/edit content | Blumhouse, A24 |
| `vanity_label` | Talent-based companies under first-look deals | Bad Robot, Monkeypaw |

### 4.2 Classification Rules

```python
classification_priority = [
    "1. Check major_studio_exact_matches",
    "2. Check tv_studio_exact_matches",
    "3. Check streamer_studio_exact_matches",
    "4. Check parent company relationship",
    "5. Check production_company_patterns",
    "6. Default to production_company if unclear"
]
```

### 4.3 Pattern Matching

Production companies are identified by suffix patterns:
- `.*Productions$`
- `.*Entertainment$`
- `.*Pictures$`
- `.*Films$`
- `.*Media$`
- `.*Television$`

---

## 5. PARENT-SUBSIDIARY RELATIONSHIPS

### 5.1 Major Media Conglomerates

| Parent | Country | Ultimate Owner | Key Subsidiaries |
|--------|---------|----------------|------------------|
| All3Media | GB | Liberty Global / Sony | Studio Lambert, Objective Media, Lion TV |
| Banijay | FR | LOV Group / Vivendi | Endemol Shine, Tiger Aspect, Kudos, Raw TV |
| Fremantle | GB | RTL / Bertelsmann | Thames, Talkback, Boundless |
| ITV Studios | GB | ITV plc | Mammoth Screen, Cattleya, Tomorrow Studios |
| Disney | US | - | Marvel, Lucasfilm, Pixar, 20th Century, FX |
| Warner Bros. Discovery | US | - | HBO, New Line, DC Studios |
| NBCUniversal | US | Comcast | Universal, DreamWorks, Working Title |
| Paramount Global | US | National Amusements | CBS Studios, MTV, Nickelodeon |

### 5.2 View Rollup Formula

```python
def calculate_parent_views(parent_id, title_studio_views):
    """
    Calculate total views attributed to a parent studio.

    Args:
        parent_id: Canonical parent studio identifier
        title_studio_views: Dict mapping studio -> views per title

    Returns:
        Total views for parent (including all subsidiaries)
    """
    subsidiaries = get_subsidiaries(parent_id)
    total_views = 0

    for studio, views in title_studio_views.items():
        if studio == parent_id or studio in subsidiaries:
            total_views += views

    return total_views
```

---

## 6. API DATA SOURCES

### 6.1 Seeking Alpha Integration

Financial data for publicly traded media companies:

| Company | Ticker | Data Points |
|---------|--------|-------------|
| Disney | DIS | Revenue, subscriber count, content spend |
| Warner Bros. Discovery | WBD | Revenue, streaming metrics |
| Netflix | NFLX | Subscriber growth, content investment |
| Paramount Global | PARA | Revenue, platform metrics |
| Comcast (NBCUniversal) | CMCSA | Revenue, Peacock subscribers |

### 6.2 TMDB Integration

Studio/production company data from TMDB API:
- `production_companies` field for films
- `networks` field for TV series
- Company IDs for cross-referencing

### 6.3 FlixPatrol Integration

Weekly/daily rankings for content performance:
- Top 10 by platform
- Country-specific rankings
- Genre breakdowns

---

## 7. OUTPUT FORMATS

### 7.1 Top 50 Studios Report

HTML report with interactive tables showing:
- Rank (1-50)
- Studio name and type
- Parent company
- Total views (with rollup)
- Market share percentage
- Key titles
- Year-over-year change

### 7.2 BFD Column Updates

Columns updated by Studio Engine:
- `studio` - Primary studio name
- `studio_type` - Classification (major/tv/streamer/production)
- `parent_studio` - Parent corporation
- `production_company` - Production company if different
- `studio_country` - Country of origin

### 7.3 Audit Output

JSON audit file with:
- Execution timestamp
- Classification statistics
- Rollup calculations
- Confidence scores
- Data source references

---

## 8. VALIDATION RULES

### 8.1 Classification Confidence

| Confidence Level | Criteria |
|------------------|----------|
| High (>0.9) | Exact match in master reference |
| Medium (0.7-0.9) | Pattern match with parent verification |
| Low (0.5-0.7) | Pattern match only |
| Uncertain (<0.5) | No match, defaulted to production_company |

### 8.2 Data Integrity Checks

```python
validation_rules = {
    "studio_not_null": "studio column must have value",
    "valid_type": "studio_type must be in allowed types",
    "parent_exists": "parent_studio must exist in master reference",
    "country_valid": "studio_country must be valid ISO code"
}
```

---

## 9. USAGE INSTRUCTIONS

### 9.1 Command Line Interface

```bash
# Generate Top 50 report
python studio_engine.py --generate-top50 --html

# Refresh news data from Seeking Alpha
python studio_engine.py --refresh-news

# Update BFD studio columns
python studio_engine.py --update-bfd

# Full pipeline run
python studio_engine.py --full-run --html

# Handshake with all engines
python studio_engine.py --handshake
```

### 9.2 Connector Testing

```bash
# Test all engine connections
python studio_engine_connectors.py
```

---

## 10. AUDIT TRAIL

### 10.1 Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2026-01-15 | Initial release |

### 10.2 Data Sources

| Source | Last Updated | Records |
|--------|--------------|---------|
| studio_master_reference.json | 2026-01-15 | 50 studios |
| studio_classification_rules.json | 2026-01-15 | 100+ rules |
| studio_parent_subsidiaries.json | 2026-01-15 | 10 parents, 80+ subs |

### 10.3 Patent Filing Information

- **Patent Reference**: FC-STUDIO-ENGINE-2026-001
- **Filing Date**: 2026-01-15
- **Inventor**: FrameCore Studio Engine
- **Classification**: G06F 16/00 (Information Retrieval)

---

## 11. LEGAL NOTICES

### 11.1 Proprietary Information

This documentation and associated code are proprietary to FrameCore and constitute trade secrets. Unauthorized reproduction, distribution, or disclosure is prohibited.

### 11.2 Patent Pending

The methods and systems described herein are patent pending. Any use without explicit authorization from FrameCore is prohibited.

---

**Document Version**: 1.0.0
**Last Updated**: 2026-01-15
**Author**: FrameCore Studio Engine
**Classification**: CONFIDENTIAL - INTERNAL USE ONLY
