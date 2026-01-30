/**
 * Cloudflare Worker - Essential TV Shows API
 * Sub-1-second response times with edge caching
 *
 * Endpoints:
 *   GET /index          - Quick lookup index by IMDB ID
 *   GET /shows          - All 648 essential shows
 *   GET /show/:imdb_id  - Single show by IMDB ID
 *   GET /top100         - Top 100 by views
 *   GET /agg/country    - Views aggregated by country
 *   GET /agg/platform   - Views aggregated by platform
 *   GET /health         - Health check
 */

const CACHE_TTL = 3600; // 1 hour cache

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const path = url.pathname;

    // CORS headers
    const corsHeaders = {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
    };

    // Handle preflight
    if (request.method === 'OPTIONS') {
      return new Response(null, { headers: corsHeaders });
    }

    // Only GET allowed
    if (request.method !== 'GET') {
      return jsonResponse({ error: 'Method not allowed' }, 405, corsHeaders);
    }

    try {
      // Route handling
      if (path === '/health') {
        return jsonResponse({ status: 'ok', timestamp: new Date().toISOString() }, 200, corsHeaders);
      }

      if (path === '/index') {
        return await cachedR2Response(request, env, ctx, 'essential_index.json', corsHeaders);
      }

      if (path === '/shows') {
        return await cachedR2Response(request, env, ctx, 'essential_full.json', corsHeaders);
      }

      if (path === '/top100') {
        return await cachedR2Response(request, env, ctx, 'top_100_by_views.json', corsHeaders);
      }

      if (path === '/agg/country') {
        return await cachedR2Response(request, env, ctx, 'agg_by_country.json', corsHeaders);
      }

      if (path === '/agg/platform') {
        return await cachedR2Response(request, env, ctx, 'agg_by_platform.json', corsHeaders);
      }

      // Single show lookup: /show/tt0903747
      if (path.startsWith('/show/')) {
        const imdbId = path.split('/')[2];
        return await getShowByImdbId(request, env, ctx, imdbId, corsHeaders);
      }

      // Search: /search?q=breaking
      if (path === '/search') {
        const query = url.searchParams.get('q')?.toLowerCase();
        if (!query) {
          return jsonResponse({ error: 'Missing q parameter' }, 400, corsHeaders);
        }
        return await searchShows(request, env, ctx, query, corsHeaders);
      }

      return jsonResponse({ error: 'Not found', endpoints: ['/index', '/shows', '/show/:imdb_id', '/top100', '/agg/country', '/agg/platform', '/search?q='] }, 404, corsHeaders);

    } catch (err) {
      return jsonResponse({ error: err.message }, 500, corsHeaders);
    }
  }
};

/**
 * JSON response helper
 */
function jsonResponse(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      'Content-Type': 'application/json',
      ...extraHeaders
    }
  });
}

/**
 * Fetch from R2 with edge caching
 */
async function cachedR2Response(request, env, ctx, filename, corsHeaders) {
  const cacheKey = new Request(request.url, request);
  const cache = caches.default;

  // Check cache first
  let response = await cache.match(cacheKey);
  if (response) {
    // Clone and add cache hit header
    const headers = new Headers(response.headers);
    headers.set('X-Cache', 'HIT');
    Object.entries(corsHeaders).forEach(([k, v]) => headers.set(k, v));
    return new Response(response.body, { status: response.status, headers });
  }

  // Fetch from R2
  const object = await env.BUCKET.get(filename);
  if (!object) {
    return jsonResponse({ error: `File not found: ${filename}` }, 404, corsHeaders);
  }

  // Create response with cache headers
  const headers = new Headers({
    'Content-Type': 'application/json',
    'Cache-Control': `public, max-age=${CACHE_TTL}`,
    'X-Cache': 'MISS',
    ...corsHeaders
  });

  response = new Response(object.body, { headers });

  // Store in cache (don't await - fire and forget)
  ctx.waitUntil(cache.put(cacheKey, response.clone()));

  return response;
}

/**
 * Get single show by IMDB ID
 */
async function getShowByImdbId(request, env, ctx, imdbId, corsHeaders) {
  // First try to get from cache
  const cacheKey = new Request(`${new URL(request.url).origin}/show/${imdbId}`, request);
  const cache = caches.default;

  let response = await cache.match(cacheKey);
  if (response) {
    const headers = new Headers(response.headers);
    headers.set('X-Cache', 'HIT');
    Object.entries(corsHeaders).forEach(([k, v]) => headers.set(k, v));
    return new Response(response.body, { status: response.status, headers });
  }

  // Fetch index from R2
  const indexObj = await env.BUCKET.get('essential_index.json');
  if (!indexObj) {
    return jsonResponse({ error: 'Index not found' }, 500, corsHeaders);
  }

  const index = await indexObj.json();
  const show = index[imdbId];

  if (!show) {
    return jsonResponse({ error: 'Show not found', imdb_id: imdbId }, 404, corsHeaders);
  }

  const headers = new Headers({
    'Content-Type': 'application/json',
    'Cache-Control': `public, max-age=${CACHE_TTL}`,
    'X-Cache': 'MISS',
    ...corsHeaders
  });

  response = new Response(JSON.stringify(show), { headers });
  ctx.waitUntil(cache.put(cacheKey, response.clone()));

  return response;
}

/**
 * Search shows by title
 */
async function searchShows(request, env, ctx, query, corsHeaders) {
  // Fetch full data
  const fullObj = await env.BUCKET.get('essential_full.json');
  if (!fullObj) {
    return jsonResponse({ error: 'Data not found' }, 500, corsHeaders);
  }

  const shows = await fullObj.json();
  const results = shows.filter(show =>
    show.title?.toLowerCase().includes(query)
  ).slice(0, 50); // Limit to 50 results

  return jsonResponse({
    query,
    count: results.length,
    results
  }, 200, corsHeaders);
}
