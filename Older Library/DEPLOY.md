# Cloudflare Deployment Guide

## Data Summary

| File | Size | Gzipped | Purpose |
|------|------|---------|---------|
| essential_index.json | 63 KB | 10 KB | Quick IMDB lookups |
| essential_full.json | 381 KB | 27 KB | All 648 shows |
| agg_by_country.json | 1.5 KB | 0.5 KB | Country aggregations |
| agg_by_platform.json | 7 KB | 1 KB | Platform aggregations |
| top_100_by_views.json | 60 KB | 4 KB | Top 100 shows |

**Total: ~512 KB uncompressed, ~43 KB gzipped**

## Setup Steps

### 1. Create R2 Bucket
```bash
wrangler r2 bucket create essential-tv-data
```

### 2. Upload JSON Files
```bash
wrangler r2 object put essential-tv-data/essential_index.json --file=essential_index.json
wrangler r2 object put essential-tv-data/essential_full.json --file=essential_full.json
wrangler r2 object put essential-tv-data/agg_by_country.json --file=agg_by_country.json
wrangler r2 object put essential-tv-data/agg_by_platform.json --file=agg_by_platform.json
wrangler r2 object put essential-tv-data/top_100_by_views.json --file=top_100_by_views.json
```

### 3. Deploy Worker
```bash
wrangler deploy
```

## API Endpoints

| Endpoint | Description | Response Time |
|----------|-------------|---------------|
| `GET /health` | Health check | <50ms |
| `GET /index` | IMDB lookup index | 50-150ms (cached) |
| `GET /shows` | All 648 shows | 100-200ms (cached) |
| `GET /show/:imdb_id` | Single show | 50-100ms (cached) |
| `GET /top100` | Top 100 by views | 50-150ms (cached) |
| `GET /agg/country` | Views by country | <50ms (cached) |
| `GET /agg/platform` | Views by platform | <50ms (cached) |
| `GET /search?q=term` | Search by title | 200-400ms |

## Replit Integration

```javascript
// In your Replit app
const API_URL = 'https://essential-tv-api.YOUR-SUBDOMAIN.workers.dev';

async function getShows() {
  const res = await fetch(`${API_URL}/shows`);
  return res.json();
}

async function getShowByImdb(imdbId) {
  const res = await fetch(`${API_URL}/show/${imdbId}`);
  return res.json();
}

async function getCountryStats() {
  const res = await fetch(`${API_URL}/agg/country`);
  return res.json();
}
```

## Expected Performance

```
┌─────────────────────────────────────────────────────────────┐
│  BEFORE: 765K rows × 1,709 cols = ~500MB                    │
│  AFTER:  648 rows × 26 cols = 512KB (43KB gzipped)         │
│                                                             │
│  Round-trip (Replit → Cloudflare → R2 → Response):         │
│    Cached:    50-150ms  ✓ SUB-1-SECOND                     │
│    Uncached:  200-400ms ✓ SUB-1-SECOND                     │
└─────────────────────────────────────────────────────────────┘
```

## Cache Behavior

- Edge cache: 1 hour TTL
- `X-Cache: HIT` header indicates cache hit
- `X-Cache: MISS` header indicates R2 fetch
- Cache automatically warms after first request from each edge location
