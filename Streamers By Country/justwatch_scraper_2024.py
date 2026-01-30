"""
JustWatch GraphQL Scraper - December 2024
Scrapes movie and TV show data from JustWatch using their internal GraphQL API
"""

import requests
import csv
import time
import sys
import io
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# JustWatch GraphQL API endpoint
GRAPHQL_URL = "https://apis.justwatch.com/graphql"

# Headers to mimic browser request
HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Origin": "https://www.justwatch.com",
    "Referer": "https://www.justwatch.com/",
}

# GraphQL query for popular titles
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
          genres {
            shortName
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
        watchNowOffer(country: $country, platform: WEB) {
          standardWebURL
          package {
            clearName
          }
        }
      }
    }
  }
}
"""

def fetch_titles(country="US", language="en", page_size=100, after=None, content_type=None):
    """Fetch titles from JustWatch GraphQL API"""

    variables = {
        "country": country,
        "language": language,
        "first": page_size,
        "popularTitlesSortBy": "POPULAR",
        "sortRandomSeed": 0,
        "filter": {}
    }

    if after:
        variables["after"] = after

    if content_type:
        variables["filter"]["objectTypes"] = [content_type]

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

    return {
        "title": content.get("title", ""),
        "type": type_str,
        "country": "us",
        "justwatch_url": jw_url,
        "jw_rank": popularity.get("rank", ""),
        "jw_rank_change": rank_change,
        "imdb_score": imdb_score,
        "rt_score": "",  # RT score not directly available in API
        "streamingServices": extract_streaming_services(node.get("offers", [])),
        "director": extract_director(content.get("credits", [])),
        "productionCountry": prod_country,
        "runtime_mins": content.get("runtime", ""),
        "alternateName": "",
        "dateCreated": content.get("originalReleaseDate", ""),
        "contentRating": content.get("ageCertification", ""),
        "sameAs": "",
        "jw_rating": "",  # JW rating requires separate query
        "jw_rating_count": "",
        "duration": format_runtime(content.get("runtime")),
        "imdb_id": external_ids.get("imdbId", ""),
        "tmdb_id": external_ids.get("tmdbId", ""),
        "release_year": content.get("originalReleaseYear", ""),
        "tmdb_score": scoring.get("tmdbScore", ""),
        "tmdb_popularity": scoring.get("tmdbPopularity", ""),
        "genres": ", ".join([g.get("shortName", "") for g in content.get("genres", []) if g.get("shortName")]),
    }

def scrape_justwatch(country="US", max_pages=100, output_file=None):
    """Main scraping function"""

    if output_file is None:
        timestamp = datetime.now().strftime("%Y%m%d")
        output_file = f"C:/Users/RoyT6/Downloads/Freckles/Justwatch/justwatch_scraped_output_us_{timestamp}.csv"

    # CSV columns matching original format + bonus columns
    fieldnames = [
        "title", "type", "country", "justwatch_url", "jw_rank", "jw_rank_change",
        "imdb_score", "rt_score", "streamingServices", "director", "productionCountry",
        "runtime_mins", "alternateName", "dateCreated", "contentRating", "sameAs",
        "jw_rating", "jw_rating_count", "duration", "imdb_id", "tmdb_id",
        "release_year", "tmdb_score", "tmdb_popularity", "genres"
    ]

    all_titles = []
    after_cursor = None
    page = 0

    print(f"Starting JustWatch scrape for {country}...")
    print(f"Output file: {output_file}")
    print("-" * 50)

    while page < max_pages:
        page += 1
        print(f"Fetching page {page}...", end=" ")

        data = fetch_titles(country=country, after=after_cursor)

        if not data or "data" not in data:
            print("Failed to fetch data")
            break

        popular_titles = data.get("data", {}).get("popularTitles", {})
        edges = popular_titles.get("edges", [])

        if not edges:
            print("No more titles found")
            break

        for edge in edges:
            node = edge.get("node", {})
            if node:
                title_data = process_title(node)
                all_titles.append(title_data)

        print(f"Got {len(edges)} titles (Total: {len(all_titles)})")

        # Check for next page
        page_info = popular_titles.get("pageInfo", {})
        if not page_info.get("hasNextPage"):
            print("Reached end of results")
            break

        after_cursor = page_info.get("endCursor")

        # Rate limiting
        time.sleep(0.5)

    # Write to CSV
    print("-" * 50)
    print(f"Writing {len(all_titles)} titles to CSV...")

    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(all_titles)

    print(f"Done! Saved to {output_file}")
    return all_titles

if __name__ == "__main__":
    # Scrape US market - get up to 10000 titles (100 pages x 100 per page)
    titles = scrape_justwatch(country="US", max_pages=100)
    print(f"\nTotal titles scraped: {len(titles)}")
