"""
JustWatch Extended GraphQL Scraper - December 2024
Comprehensive scraping with multiple content types, genres, and sorting methods
"""

import requests
import csv
import time
import sys
import io
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

GRAPHQL_URL = "https://apis.justwatch.com/graphql"

HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://www.justwatch.com",
    "Referer": "https://www.justwatch.com/",
}

# Full query with more comprehensive data
TITLES_QUERY = """
query GetPopularTitles(
  $country: Country!
  $language: Language!
  $first: Int!
  $after: String
  $popularTitlesSortBy: PopularTitlesSorting!
  $sortRandomSeed: Int!
  $filter: TitleFilter
) {
  popularTitles(
    country: $country
    sortBy: $popularTitlesSortBy
    sortRandomSeed: $sortRandomSeed
    first: $first
    after: $after
    filter: $filter
  ) {
    totalCount
    pageInfo {
      startCursor
      endCursor
      hasPreviousPage
      hasNextPage
    }
    edges {
      cursor
      node {
        id
        objectId
        objectType
        content(country: $country, language: $language) {
          title
          fullPath
          originalReleaseYear
          originalReleaseDate
          runtime
          shortDescription
          genres {
            shortName
            translation(language: $language)
          }
          credits {
            role
            name
          }
          productionCountries
          externalIds {
            imdbId
            tmdbId
          }
          ageCertification
          posterUrl
          scoring {
            imdbScore
            imdbVotes
            tmdbScore
            tmdbPopularity
            jwRating
          }
        }
        popularityRank(country: $country) {
          rank
          trend
          trendDifference
        }
        offers(country: $country, platform: WEB) {
          monetizationType
          presentationType
          standardWebURL
          package {
            clearName
            technicalName
          }
        }
      }
    }
  }
}
"""

# Genre codes for filtering
GENRES = [
    "act",  # Action
    "ani",  # Animation
    "cmy",  # Comedy
    "crm",  # Crime
    "doc",  # Documentary
    "drm",  # Drama
    "eur",  # European
    "fml",  # Family
    "fnt",  # Fantasy
    "hst",  # History
    "hrr",  # Horror
    "msc",  # Music
    "rma",  # Romance
    "scf",  # Science Fiction
    "spt",  # Sport
    "trl",  # Thriller
    "war",  # War
    "wst",  # Western
    "rly",  # Reality
]

SORT_METHODS = ["POPULAR", "TRENDING"]

def fetch_titles(country="US", language="en", page_size=100, after=None,
                 content_types=None, genres=None, sort_by="POPULAR",
                 release_year_min=None, release_year_max=None):
    """Fetch titles from JustWatch GraphQL API with filters"""

    variables = {
        "country": country,
        "language": language,
        "first": page_size,
        "popularTitlesSortBy": sort_by,
        "sortRandomSeed": 0,
        "filter": {}
    }

    if after:
        variables["after"] = after

    if content_types:
        variables["filter"]["objectTypes"] = content_types

    if genres:
        variables["filter"]["genres"] = genres

    if release_year_min or release_year_max:
        variables["filter"]["releaseYear"] = {}
        if release_year_min:
            variables["filter"]["releaseYear"]["min"] = release_year_min
        if release_year_max:
            variables["filter"]["releaseYear"]["max"] = release_year_max

    payload = {
        "query": TITLES_QUERY,
        "variables": variables
    }

    try:
        response = requests.post(GRAPHQL_URL, json=payload, headers=HEADERS, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data: {e}")
        return None

def extract_streaming_services(offers):
    """Extract unique streaming service names from offers"""
    if not offers:
        return ""

    services = set()
    for offer in offers:
        if offer.get("package") and offer["package"].get("clearName"):
            services.add(offer["package"]["clearName"])

    return ", ".join(sorted(services))

def extract_director(credits):
    """Extract director name from credits"""
    if not credits:
        return ""

    for credit in credits:
        if credit.get("role") == "DIRECTOR":
            return credit.get("name", "")
    return ""

def format_runtime(runtime_minutes):
    """Convert runtime to ISO 8601 duration format"""
    if not runtime_minutes:
        return ""

    hours = runtime_minutes // 60
    minutes = runtime_minutes % 60
    return f"PT{hours}H{minutes}M0S"

def process_title(node):
    """Process a single title node into CSV row format"""
    content = node.get("content", {})
    scoring = content.get("scoring", {}) or {}
    popularity = node.get("popularityRank", {}) or {}
    external_ids = content.get("externalIds", {}) or {}

    # Extract IMDb score with vote count
    imdb_score = ""
    if scoring.get("imdbScore"):
        votes = scoring.get("imdbVotes", 0)
        if votes:
            if votes >= 1000000:
                vote_str = f"{votes/1000000:.1f}m"
            elif votes >= 1000:
                vote_str = f"{votes/1000:.1f}k"
            else:
                vote_str = str(votes)
            imdb_score = f"{scoring['imdbScore']} ({vote_str})"
        else:
            imdb_score = str(scoring['imdbScore'])

    # Get rank change
    rank_change = ""
    if popularity.get("trendDifference"):
        diff = popularity["trendDifference"]
        if diff > 0:
            rank_change = f"+{diff}"
        else:
            rank_change = str(diff)

    # Build JustWatch URL
    full_path = content.get("fullPath", "")
    jw_url = f"https://www.justwatch.com{full_path}" if full_path else ""

    # Get production country
    prod_countries = content.get("productionCountries", [])
    prod_country = prod_countries[0] if prod_countries else ""

    # Map object type
    obj_type = node.get("objectType", "")
    if obj_type == "MOVIE":
        type_str = "movie"
    elif obj_type == "SHOW":
        type_str = "tv"
    else:
        type_str = obj_type.lower()

    # Get JW rating
    jw_rating = scoring.get("jwRating", "")

    return {
        "title": content.get("title", ""),
        "type": type_str,
        "country": "us",
        "justwatch_url": jw_url,
        "jw_rank": popularity.get("rank", ""),
        "jw_rank_change": rank_change,
        "imdb_score": imdb_score,
        "rt_score": "",
        "streamingServices": extract_streaming_services(node.get("offers", [])),
        "director": extract_director(content.get("credits", [])),
        "productionCountry": prod_country,
        "runtime_mins": content.get("runtime", ""),
        "alternateName": "",
        "dateCreated": content.get("originalReleaseDate", ""),
        "contentRating": content.get("ageCertification", ""),
        "sameAs": "",
        "jw_rating": jw_rating if jw_rating else "",
        "jw_rating_count": "",
        "duration": format_runtime(content.get("runtime")),
        "imdb_id": external_ids.get("imdbId", ""),
        "tmdb_id": external_ids.get("tmdbId", ""),
        "release_year": content.get("originalReleaseYear", ""),
        "tmdb_score": scoring.get("tmdbScore", ""),
        "tmdb_popularity": scoring.get("tmdbPopularity", ""),
        "genres": ", ".join([g.get("shortName", "") for g in content.get("genres", []) if g.get("shortName")]),
        "description": content.get("shortDescription", ""),
    }

def scrape_category(country, content_types=None, genres=None, sort_by="POPULAR",
                    max_pages=50, desc=""):
    """Scrape a specific category"""
    titles = []
    after_cursor = None
    page = 0
    seen_ids = set()

    while page < max_pages:
        page += 1

        data = fetch_titles(
            country=country,
            content_types=content_types,
            genres=genres,
            sort_by=sort_by,
            after=after_cursor
        )

        if not data or "data" not in data:
            break

        popular_titles = data.get("data", {}).get("popularTitles", {})
        edges = popular_titles.get("edges", [])

        if not edges:
            break

        for edge in edges:
            node = edge.get("node", {})
            if node:
                obj_id = node.get("objectId")
                if obj_id not in seen_ids:
                    seen_ids.add(obj_id)
                    title_data = process_title(node)
                    titles.append(title_data)

        # Check for next page
        page_info = popular_titles.get("pageInfo", {})
        if not page_info.get("hasNextPage"):
            break

        after_cursor = page_info.get("endCursor")
        time.sleep(0.3)

    return titles

def scrape_justwatch_comprehensive(country="US"):
    """Comprehensive scraping with multiple strategies"""

    timestamp = datetime.now().strftime("%Y%m%d")
    output_file = f"C:/Users/RoyT6/Downloads/Freckles/Justwatch/justwatch_scraped_output_us_{timestamp}_full.csv"

    all_titles = {}  # Use dict to deduplicate by URL

    print(f"Starting comprehensive JustWatch scrape for {country}...")
    print(f"Output file: {output_file}")
    print("=" * 60)

    # 1. Scrape by content type
    for content_type, type_name in [("MOVIE", "Movies"), ("SHOW", "TV Shows")]:
        for sort_by in SORT_METHODS:
            print(f"\n[{type_name}] Sorting by {sort_by}...", end=" ")
            titles = scrape_category(
                country=country,
                content_types=[content_type],
                sort_by=sort_by,
                max_pages=50
            )

            new_count = 0
            for t in titles:
                url = t.get("justwatch_url", "")
                if url and url not in all_titles:
                    all_titles[url] = t
                    new_count += 1

            print(f"Got {len(titles)} ({new_count} new) | Total: {len(all_titles)}")
            time.sleep(0.5)

    # 2. Scrape by genre for more coverage
    for genre in GENRES[:10]:  # Top 10 genres
        for content_type, type_name in [("MOVIE", "Movie"), ("SHOW", "TV")]:
            print(f"\n[{type_name}/{genre.upper()}] Scraping...", end=" ")
            titles = scrape_category(
                country=country,
                content_types=[content_type],
                genres=[genre],
                sort_by="POPULAR",
                max_pages=30
            )

            new_count = 0
            for t in titles:
                url = t.get("justwatch_url", "")
                if url and url not in all_titles:
                    all_titles[url] = t
                    new_count += 1

            print(f"Got {len(titles)} ({new_count} new) | Total: {len(all_titles)}")
            time.sleep(0.3)

    # 3. Scrape by decade for historical content
    decades = [(1970, 1979), (1980, 1989), (1990, 1999), (2000, 2009), (2010, 2019), (2020, 2025)]
    for year_min, year_max in decades:
        print(f"\n[{year_min}-{year_max}] Scraping...", end=" ")

        data = fetch_titles(
            country=country,
            release_year_min=year_min,
            release_year_max=year_max,
            page_size=100
        )

        if data and "data" in data:
            edges = data.get("data", {}).get("popularTitles", {}).get("edges", [])
            new_count = 0
            for edge in edges:
                node = edge.get("node", {})
                if node:
                    title_data = process_title(node)
                    url = title_data.get("justwatch_url", "")
                    if url and url not in all_titles:
                        all_titles[url] = title_data
                        new_count += 1
            print(f"Got {len(edges)} ({new_count} new) | Total: {len(all_titles)}")
        else:
            print("Failed")

        time.sleep(0.3)

    # Convert to list and write CSV
    final_titles = list(all_titles.values())

    fieldnames = [
        "title", "type", "country", "justwatch_url", "jw_rank", "jw_rank_change",
        "imdb_score", "rt_score", "streamingServices", "director", "productionCountry",
        "runtime_mins", "alternateName", "dateCreated", "contentRating", "sameAs",
        "jw_rating", "jw_rating_count", "duration", "imdb_id", "tmdb_id",
        "release_year", "tmdb_score", "tmdb_popularity", "genres", "description"
    ]

    print("\n" + "=" * 60)
    print(f"Writing {len(final_titles)} titles to CSV...")

    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(final_titles)

    print(f"Done! Saved to {output_file}")

    # Summary stats
    movies = sum(1 for t in final_titles if t['type'] == 'movie')
    shows = sum(1 for t in final_titles if t['type'] == 'tv')
    with_imdb = sum(1 for t in final_titles if t['imdb_id'])

    print(f"\nSummary:")
    print(f"  Total titles: {len(final_titles)}")
    print(f"  Movies: {movies}")
    print(f"  TV Shows: {shows}")
    print(f"  With IMDb ID: {with_imdb}")

    return final_titles

if __name__ == "__main__":
    titles = scrape_justwatch_comprehensive(country="US")
