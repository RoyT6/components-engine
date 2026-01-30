#!/usr/bin/env python3
"""
================================================================================
STUDIO VS PRODUCTION COMPANY CLASSIFICATION ENGINE v1.0.0
================================================================================
Patent Reference: FC-STUDIO-CLASSIFY-2026-001
Created: 2026-01-15
Author: FrameCore Inc.

PURPOSE:
This module provides CLEAR DISTINCTION between two commonly confused entities:

1. TV/FILM STUDIO (TVStudio class)
   - Physical facility for video production
   - Owns soundstages, backlots, post-production houses
   - Provides infrastructure: cameras, lighting, equipment
   - Can be RENTED by production companies
   - Examples: Pinewood Studios, Warner Bros. Studio Leavesden, Cinecittà

2. PRODUCTION COMPANY (ProductionCompany class)
   - Creative entity that manages content creation
   - Handles concept development, budgeting, talent acquisition
   - HIRES studios for physical production
   - Does NOT typically own physical facilities
   - Examples: Bad Robot, Blumhouse, A24, Plan B Entertainment

CRITICAL DATABASE FIX:
The BFD database had INCORRECT definitions mixing these two concepts.
This module provides:
- Clear class definitions
- Classification algorithms
- Database correction utilities
- Validation methods

SCHEMA IMPACT:
This update requires schema version bump to v80.19 with new column definitions:
- studio_canonical: Physical studio facility name
- studio_type: "tv_studio" | "film_studio" | "streamer_studio" | "mixed"
- production_company: Creative production entity
- production_company_type: "major" | "independent" | "boutique" | "streamer"
================================================================================
"""

import os
import sys
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

# =============================================================================
# ENUMS AND TYPES
# =============================================================================

class StudioType(Enum):
    """Types of physical studios"""
    TV_STUDIO = "tv_studio"              # Broadcast/TV production facility
    FILM_STUDIO = "film_studio"          # Feature film production facility
    MIXED_STUDIO = "mixed_studio"        # Both TV and film
    STREAMER_STUDIO = "streamer_studio"  # Owned by streaming service
    POST_PRODUCTION = "post_production"  # Post-production/VFX facility
    SOUND_STAGE = "sound_stage"          # Rental sound stage only
    UNKNOWN = "unknown"


class ProductionCompanyType(Enum):
    """Types of production companies"""
    MAJOR = "major"                      # Big 6/7 studio production arms
    MINI_MAJOR = "mini_major"            # Large independent (Lionsgate, A24)
    INDEPENDENT = "independent"          # Mid-size independent
    BOUTIQUE = "boutique"                # Small specialty producer
    STREAMER = "streamer"                # Streaming service production
    BROADCASTER = "broadcaster"          # TV network production arm
    UNKNOWN = "unknown"


# =============================================================================
# TV STUDIO CLASS (PHYSICAL FACILITY)
# =============================================================================

@dataclass
class TVStudio:
    """
    Represents a PHYSICAL FACILITY for video production.

    This is a LOCATION with physical assets that can be rented/used.
    NOT a content creator - provides INFRASTRUCTURE.

    Examples:
    - Pinewood Studios (UK) - physical facility with stages
    - Warner Bros. Studio Leavesden (UK) - production facility
    - Cinecittà (Italy) - historic film studio complex
    - Trilith Studios (USA) - production campus

    DOES NOT INCLUDE:
    - Warner Bros. (the company) - that's a production company
    - Netflix (the service) - that's a streamer/production company
    """

    # Identity
    name: str
    canonical_name: str = ""
    studio_id: str = ""

    # Physical location
    location: str = ""
    country: str = ""
    city: str = ""
    address: str = ""

    # Physical assets
    equipment_list: List[str] = field(default_factory=list)
    sound_stages: int = 0
    total_sq_ft: int = 0
    backlot_acres: float = 0.0

    # Capabilities
    has_post_production: bool = False
    has_vfx: bool = False
    has_sound_mixing: bool = False
    has_color_grading: bool = False

    # Business state
    is_available: bool = True
    rental_rate_day: float = 0.0
    owner_company: str = ""

    # Classification
    studio_type: StudioType = StudioType.UNKNOWN

    def __post_init__(self):
        if not self.canonical_name:
            self.canonical_name = self.name
        if not self.studio_id:
            self.studio_id = self._generate_id()

    def _generate_id(self) -> str:
        """Generate unique studio ID"""
        clean_name = self.canonical_name.lower().replace(" ", "_").replace(".", "")
        return f"STUDIO_{clean_name[:20]}_{self.country.upper()}"

    def rent_out(self) -> str:
        """Change availability status when rented."""
        if self.is_available:
            self.is_available = False
            return f"{self.name} is now rented."
        else:
            return f"{self.name} is currently occupied."

    def release(self) -> str:
        """Release studio back to available status."""
        self.is_available = True
        return f"{self.name} is now available for rental."

    def provides_infrastructure(self) -> str:
        """Describes the core function of a physical studio."""
        services = ["sound stages"]
        if self.has_post_production:
            services.append("post-production")
        if self.has_vfx:
            services.append("VFX")
        if self.has_sound_mixing:
            services.append("sound mixing")
        if self.has_color_grading:
            services.append("color grading")
        return f"Provides {', '.join(services)}, cameras, lighting, and production services."

    def to_dict(self) -> Dict:
        """Export to dictionary for JSON serialization"""
        return {
            "entity_type": "tv_studio",
            "name": self.name,
            "canonical_name": self.canonical_name,
            "studio_id": self.studio_id,
            "location": self.location,
            "country": self.country,
            "city": self.city,
            "studio_type": self.studio_type.value,
            "sound_stages": self.sound_stages,
            "total_sq_ft": self.total_sq_ft,
            "has_post_production": self.has_post_production,
            "has_vfx": self.has_vfx,
            "owner_company": self.owner_company,
            "is_available": self.is_available
        }


# =============================================================================
# PRODUCTION COMPANY CLASS (CONTENT CREATOR)
# =============================================================================

@dataclass
class ProductionCompany:
    """
    Manages the entire process of creating content, from concept to delivery.

    This is a BUSINESS ENTITY that creates content.
    HIRES studios for physical production.

    Examples:
    - Bad Robot Productions (J.J. Abrams)
    - Blumhouse Productions (horror specialty)
    - A24 (indie films)
    - Plan B Entertainment (Brad Pitt)
    - Legendary Entertainment

    INCLUDES MAJOR STUDIO PRODUCTION ARMS:
    - Warner Bros. Pictures (the production entity)
    - Universal Pictures (the production entity)
    - Disney (as content creator, not theme parks)

    DOES NOT INCLUDE:
    - Pinewood Studios - that's a physical facility
    - Netflix the streaming service - that's distribution
    """

    # Identity
    name: str
    canonical_name: str = ""
    company_id: str = ""

    # Business info
    creative_focus: str = ""  # e.g., "Sci-Fi TV Shows", "Horror Films"
    headquarters: str = ""
    country: str = ""
    founded_year: int = 0

    # Parent/subsidiary
    parent_company: str = ""
    subsidiaries: List[str] = field(default_factory=list)

    # Output tracking
    projects: List[str] = field(default_factory=list)
    total_films: int = 0
    total_tv_shows: int = 0

    # Financial
    estimated_revenue: float = 0.0
    domestic_box_office: int = 0
    worldwide_box_office: int = 0

    # Classification
    company_type: ProductionCompanyType = ProductionCompanyType.UNKNOWN

    # Notable info
    key_talent: List[str] = field(default_factory=list)
    notable_titles: List[str] = field(default_factory=list)

    def __post_init__(self):
        if not self.canonical_name:
            self.canonical_name = self.name
        if not self.company_id:
            self.company_id = self._generate_id()

    def _generate_id(self) -> str:
        """Generate unique company ID"""
        clean_name = self.canonical_name.lower().replace(" ", "_").replace(".", "")
        return f"PRODCO_{clean_name[:20]}"

    def develop_project(self, title: str) -> str:
        """Create and manage new projects (script development, budgeting)."""
        self.projects.append(title)
        return f"Developing new project: '{title}'"

    def hire_studio(self, studio: TVStudio) -> str:
        """Contract a physical studio for filming."""
        result = studio.rent_out()
        if "now rented" in result:
            return f"{self.name} has hired {studio.name} for an upcoming shoot."
        else:
            return f"{studio.name} is busy, {self.name} is looking for another studio."

    def manage_logistics(self) -> str:
        """Describes the core function of a production company."""
        return "Oversees budgeting, talent acquisition, scheduling, and overall project management."

    def to_dict(self) -> Dict:
        """Export to dictionary for JSON serialization"""
        return {
            "entity_type": "production_company",
            "name": self.name,
            "canonical_name": self.canonical_name,
            "company_id": self.company_id,
            "creative_focus": self.creative_focus,
            "headquarters": self.headquarters,
            "country": self.country,
            "parent_company": self.parent_company,
            "company_type": self.company_type.value,
            "total_films": self.total_films,
            "total_tv_shows": self.total_tv_shows,
            "domestic_box_office": self.domestic_box_office,
            "worldwide_box_office": self.worldwide_box_office,
            "notable_titles": self.notable_titles[:10]
        }


# =============================================================================
# CLASSIFICATION ENGINE
# =============================================================================

class StudioProductionClassifier:
    """
    Classifies entities as either TV Studios (physical) or Production Companies.

    CRITICAL: This fixes the database confusion between:
    - Physical facilities (rent out space/equipment)
    - Creative businesses (make content)
    """

    # Known physical studios (facilities you can rent)
    KNOWN_PHYSICAL_STUDIOS = {
        # UK Studios
        "pinewood studios": ("Pinewood Studios", "GB", StudioType.MIXED_STUDIO),
        "shepperton studios": ("Shepperton Studios", "GB", StudioType.FILM_STUDIO),
        "warner bros. studio leavesden": ("Warner Bros. Studio Leavesden", "GB", StudioType.FILM_STUDIO),
        "elstree studios": ("Elstree Studios", "GB", StudioType.TV_STUDIO),
        "bbc studioworks": ("BBC Studioworks", "GB", StudioType.TV_STUDIO),
        "itv studios": ("ITV Studios", "GB", StudioType.TV_STUDIO),
        "3 mills studios": ("3 Mills Studios", "GB", StudioType.MIXED_STUDIO),

        # US Studios
        "warner bros. studios burbank": ("Warner Bros. Studios Burbank", "US", StudioType.MIXED_STUDIO),
        "universal studios": ("Universal Studios", "US", StudioType.MIXED_STUDIO),
        "paramount studios": ("Paramount Studios", "US", StudioType.MIXED_STUDIO),
        "sony pictures studios": ("Sony Pictures Studios", "US", StudioType.MIXED_STUDIO),
        "20th century studios": ("20th Century Studios", "US", StudioType.FILM_STUDIO),
        "walt disney studios": ("Walt Disney Studios", "US", StudioType.MIXED_STUDIO),
        "netflix studios": ("Netflix Studios", "US", StudioType.STREAMER_STUDIO),
        "amazon studios facility": ("Amazon Studios Facility", "US", StudioType.STREAMER_STUDIO),
        "trilith studios": ("Trilith Studios", "US", StudioType.MIXED_STUDIO),
        "steiner studios": ("Steiner Studios", "US", StudioType.MIXED_STUDIO),
        "kaufman astoria studios": ("Kaufman Astoria Studios", "US", StudioType.TV_STUDIO),

        # European Studios
        "cinecitta": ("Cinecittà", "IT", StudioType.FILM_STUDIO),
        "babelsberg studio": ("Studio Babelsberg", "DE", StudioType.FILM_STUDIO),
        "barrandov studios": ("Barrandov Studios", "CZ", StudioType.FILM_STUDIO),

        # Other
        "fox studios australia": ("Fox Studios Australia", "AU", StudioType.MIXED_STUDIO),
        "docklands studios melbourne": ("Docklands Studios Melbourne", "AU", StudioType.MIXED_STUDIO),
    }

    # Known production companies (content creators)
    KNOWN_PRODUCTION_COMPANIES = {
        # Major Studio Production Arms
        "warner bros.": ("Warner Bros.", "US", ProductionCompanyType.MAJOR),
        "warner bros. pictures": ("Warner Bros. Pictures", "US", ProductionCompanyType.MAJOR),
        "universal pictures": ("Universal Pictures", "US", ProductionCompanyType.MAJOR),
        "paramount pictures": ("Paramount Pictures", "US", ProductionCompanyType.MAJOR),
        "columbia pictures": ("Columbia Pictures", "US", ProductionCompanyType.MAJOR),
        "walt disney pictures": ("Walt Disney Pictures", "US", ProductionCompanyType.MAJOR),
        "20th century studios": ("20th Century Studios", "US", ProductionCompanyType.MAJOR),
        "sony pictures": ("Sony Pictures", "US", ProductionCompanyType.MAJOR),

        # Mini-Majors
        "lionsgate": ("Lionsgate", "US", ProductionCompanyType.MINI_MAJOR),
        "a24": ("A24", "US", ProductionCompanyType.MINI_MAJOR),
        "studiocanal": ("StudioCanal", "FR", ProductionCompanyType.MINI_MAJOR),
        "legendary entertainment": ("Legendary Entertainment", "US", ProductionCompanyType.MINI_MAJOR),
        "mgm": ("MGM", "US", ProductionCompanyType.MINI_MAJOR),
        "metro-goldwyn-mayer": ("Metro-Goldwyn-Mayer", "US", ProductionCompanyType.MINI_MAJOR),

        # Independents
        "blumhouse": ("Blumhouse Productions", "US", ProductionCompanyType.INDEPENDENT),
        "blumhouse productions": ("Blumhouse Productions", "US", ProductionCompanyType.INDEPENDENT),
        "bad robot": ("Bad Robot Productions", "US", ProductionCompanyType.INDEPENDENT),
        "bad robot productions": ("Bad Robot Productions", "US", ProductionCompanyType.INDEPENDENT),
        "plan b entertainment": ("Plan B Entertainment", "US", ProductionCompanyType.INDEPENDENT),
        "participant media": ("Participant Media", "US", ProductionCompanyType.INDEPENDENT),
        "imagine entertainment": ("Imagine Entertainment", "US", ProductionCompanyType.INDEPENDENT),
        "amblin entertainment": ("Amblin Entertainment", "US", ProductionCompanyType.INDEPENDENT),
        "skydance productions": ("Skydance Productions", "US", ProductionCompanyType.INDEPENDENT),
        "working title films": ("Working Title Films", "GB", ProductionCompanyType.INDEPENDENT),
        "new regency": ("New Regency Productions", "US", ProductionCompanyType.INDEPENDENT),
        "regency enterprises": ("Regency Enterprises", "US", ProductionCompanyType.INDEPENDENT),
        "village roadshow": ("Village Roadshow Pictures", "AU", ProductionCompanyType.INDEPENDENT),

        # Boutique
        "neon": ("Neon", "US", ProductionCompanyType.BOUTIQUE),
        "annapurna pictures": ("Annapurna Pictures", "US", ProductionCompanyType.BOUTIQUE),
        "focus features": ("Focus Features", "US", ProductionCompanyType.BOUTIQUE),
        "fox searchlight": ("Fox Searchlight Pictures", "US", ProductionCompanyType.BOUTIQUE),
        "searchlight pictures": ("Searchlight Pictures", "US", ProductionCompanyType.BOUTIQUE),
        "sony pictures classics": ("Sony Pictures Classics", "US", ProductionCompanyType.BOUTIQUE),

        # Streamers (as production companies)
        "netflix": ("Netflix", "US", ProductionCompanyType.STREAMER),
        "amazon studios": ("Amazon Studios", "US", ProductionCompanyType.STREAMER),
        "amazon mgm studios": ("Amazon MGM Studios", "US", ProductionCompanyType.STREAMER),
        "apple tv+": ("Apple TV+", "US", ProductionCompanyType.STREAMER),
        "apple original films": ("Apple Original Films", "US", ProductionCompanyType.STREAMER),
        "hulu": ("Hulu", "US", ProductionCompanyType.STREAMER),
        "hbo": ("HBO", "US", ProductionCompanyType.STREAMER),
        "max": ("Max", "US", ProductionCompanyType.STREAMER),

        # Broadcasters
        "bbc": ("BBC", "GB", ProductionCompanyType.BROADCASTER),
        "bbc studios": ("BBC Studios", "GB", ProductionCompanyType.BROADCASTER),
        "bbc films": ("BBC Films", "GB", ProductionCompanyType.BROADCASTER),
        "itv": ("ITV", "GB", ProductionCompanyType.BROADCASTER),
        "channel 4": ("Channel 4", "GB", ProductionCompanyType.BROADCASTER),
        "film4": ("Film4", "GB", ProductionCompanyType.BROADCASTER),
    }

    # Patterns that indicate physical studio
    PHYSICAL_STUDIO_PATTERNS = [
        "studios facility",
        "sound stage",
        "production facility",
        "media campus",
        "studio lot",
        "backlot",
    ]

    # Patterns that indicate production company
    PRODUCTION_COMPANY_PATTERNS = [
        "productions",
        "pictures",
        "entertainment",
        "films",
        "media",
    ]

    def __init__(self):
        self.classification_cache = {}
        self.audit_log = []

    def classify(self, entity_name: str) -> Tuple[str, Dict]:
        """
        Classify an entity as either 'tv_studio' or 'production_company'.

        Returns:
            Tuple of (entity_type, metadata_dict)
        """
        if not entity_name:
            return ("unknown", {"confidence": 0.0, "reason": "Empty name"})

        # Check cache
        cache_key = entity_name.lower().strip()
        if cache_key in self.classification_cache:
            return self.classification_cache[cache_key]

        # Step 1: Check known physical studios
        if cache_key in self.KNOWN_PHYSICAL_STUDIOS:
            canonical, country, studio_type = self.KNOWN_PHYSICAL_STUDIOS[cache_key]
            result = ("tv_studio", {
                "confidence": 0.95,
                "canonical_name": canonical,
                "country": country,
                "studio_type": studio_type.value,
                "reason": "Matched known physical studio"
            })
            self.classification_cache[cache_key] = result
            return result

        # Step 2: Check known production companies
        if cache_key in self.KNOWN_PRODUCTION_COMPANIES:
            canonical, country, company_type = self.KNOWN_PRODUCTION_COMPANIES[cache_key]
            result = ("production_company", {
                "confidence": 0.95,
                "canonical_name": canonical,
                "country": country,
                "company_type": company_type.value,
                "reason": "Matched known production company"
            })
            self.classification_cache[cache_key] = result
            return result

        # Step 3: Pattern matching
        for pattern in self.PHYSICAL_STUDIO_PATTERNS:
            if pattern in cache_key:
                result = ("tv_studio", {
                    "confidence": 0.70,
                    "canonical_name": entity_name,
                    "reason": f"Matched pattern '{pattern}'"
                })
                self.classification_cache[cache_key] = result
                return result

        # Step 4: Default to production company (most entities in our DB are production cos)
        result = ("production_company", {
            "confidence": 0.50,
            "canonical_name": entity_name,
            "reason": "Default classification (no pattern match)"
        })
        self.classification_cache[cache_key] = result
        return result

    def classify_batch(self, entity_names: List[str]) -> Dict[str, Tuple[str, Dict]]:
        """Classify multiple entities"""
        results = {}
        for name in entity_names:
            results[name] = self.classify(name)
        return results

    def get_statistics(self) -> Dict:
        """Get classification statistics"""
        studios = sum(1 for v in self.classification_cache.values() if v[0] == "tv_studio")
        prodcos = sum(1 for v in self.classification_cache.values() if v[0] == "production_company")
        unknown = sum(1 for v in self.classification_cache.values() if v[0] == "unknown")

        return {
            "total_classified": len(self.classification_cache),
            "tv_studios": studios,
            "production_companies": prodcos,
            "unknown": unknown,
            "known_physical_studios": len(self.KNOWN_PHYSICAL_STUDIOS),
            "known_production_companies": len(self.KNOWN_PRODUCTION_COMPANIES)
        }


# =============================================================================
# DATABASE CORRECTION UTILITY
# =============================================================================

class BFDStudioCorrector:
    """
    Utility to correct studio/production company confusion in BFD database.

    PROBLEM:
    The BFD database has mixed up:
    - 'studio' column sometimes has production companies
    - 'production_companies' column sometimes has physical studios
    - 'studio_type' has inconsistent values

    SOLUTION:
    This utility:
    1. Reads current BFD
    2. Classifies all studio/production_company values
    3. Creates corrected columns
    4. Outputs new BFD version
    """

    def __init__(self, bfd_path: str = None):
        self.classifier = StudioProductionClassifier()
        self.bfd_path = bfd_path or r"C:\Users\RoyT6\Downloads\Cranberry_BFD_V19.60.parquet"
        self.corrections_made = []
        self.audit_log = []

    def analyze_current_state(self) -> Dict:
        """Analyze current studio/production_company data quality"""
        try:
            import pandas as pd

            df = pd.read_parquet(self.bfd_path)

            analysis = {
                "bfd_path": self.bfd_path,
                "total_rows": len(df),
                "timestamp": datetime.now().isoformat()
            }

            # Check studio column
            if 'studio' in df.columns:
                studio_values = df['studio'].dropna().unique()
                analysis["studio_column"] = {
                    "total_unique": len(studio_values),
                    "sample": list(studio_values[:20])
                }

                # Classify sample
                classifications = {}
                for val in studio_values[:100]:
                    entity_type, _ = self.classifier.classify(str(val))
                    classifications[entity_type] = classifications.get(entity_type, 0) + 1
                analysis["studio_column"]["classifications"] = classifications

            # Check production_companies column
            if 'production_companies' in df.columns:
                prodco_values = df['production_companies'].dropna().unique()
                analysis["production_companies_column"] = {
                    "total_unique": len(prodco_values),
                    "sample": list(prodco_values[:20])
                }

            # Check studio_type column
            if 'studio_type' in df.columns:
                analysis["studio_type_values"] = df['studio_type'].value_counts().to_dict()

            return analysis

        except Exception as e:
            return {"error": str(e)}

    def correct_database(self, output_path: str = None) -> Dict:
        """
        Apply corrections to the BFD database.

        Creates new columns:
        - studio_facility: Physical studio facility (if any)
        - studio_facility_type: Type of physical studio
        - production_company_primary: Primary production company
        - production_company_type: Type of production company
        """
        try:
            import pandas as pd

            df = pd.read_parquet(self.bfd_path)
            original_cols = len(df.columns)

            print(f"Loaded BFD: {len(df):,} rows x {original_cols} columns")

            # Initialize new columns
            df['studio_facility'] = None
            df['studio_facility_type'] = None
            df['production_company_primary'] = None
            df['production_company_type_corrected'] = None

            corrections = 0

            # Process each row
            for idx in range(len(df)):
                if idx % 100000 == 0:
                    print(f"  Processing row {idx:,}...")

                # Get current values
                studio_val = df.at[idx, 'studio'] if 'studio' in df.columns else None
                prodco_val = df.at[idx, 'production_companies'] if 'production_companies' in df.columns else None

                # Classify studio value
                if pd.notna(studio_val) and str(studio_val).strip():
                    entity_type, meta = self.classifier.classify(str(studio_val))

                    if entity_type == "tv_studio":
                        df.at[idx, 'studio_facility'] = meta.get('canonical_name', studio_val)
                        df.at[idx, 'studio_facility_type'] = meta.get('studio_type', 'unknown')
                    else:
                        # It's actually a production company, not a studio
                        df.at[idx, 'production_company_primary'] = meta.get('canonical_name', studio_val)
                        df.at[idx, 'production_company_type_corrected'] = meta.get('company_type', 'unknown')
                        corrections += 1

                # Also check production_companies for any physical studios
                if pd.notna(prodco_val) and str(prodco_val).strip():
                    entity_type, meta = self.classifier.classify(str(prodco_val))

                    if entity_type == "tv_studio":
                        # Misplaced physical studio
                        if pd.isna(df.at[idx, 'studio_facility']):
                            df.at[idx, 'studio_facility'] = meta.get('canonical_name', prodco_val)
                            df.at[idx, 'studio_facility_type'] = meta.get('studio_type', 'unknown')
                        corrections += 1
                    else:
                        # Correct - it's a production company
                        if pd.isna(df.at[idx, 'production_company_primary']):
                            df.at[idx, 'production_company_primary'] = meta.get('canonical_name', prodco_val)
                            df.at[idx, 'production_company_type_corrected'] = meta.get('company_type', 'unknown')

            # Determine output path
            if output_path is None:
                # Bump version
                output_path = self.bfd_path.replace("V19.60", "V19.70")

            # Save corrected database
            df.to_parquet(output_path, index=False)

            result = {
                "success": True,
                "input_path": self.bfd_path,
                "output_path": output_path,
                "original_columns": original_cols,
                "new_columns": len(df.columns),
                "rows": len(df),
                "corrections_made": corrections,
                "new_columns_added": [
                    "studio_facility",
                    "studio_facility_type",
                    "production_company_primary",
                    "production_company_type_corrected"
                ]
            }

            print(f"\nCorrections complete:")
            print(f"  - Corrections made: {corrections:,}")
            print(f"  - New columns: {len(df.columns) - original_cols}")
            print(f"  - Saved to: {output_path}")

            return result

        except Exception as e:
            return {"success": False, "error": str(e)}


# =============================================================================
# KEY DIFFERENCES DOCUMENTATION
# =============================================================================

KEY_DIFFERENCES = """
================================================================================
KEY DIFFERENCES: TV STUDIO vs PRODUCTION COMPANY
================================================================================

Feature              | TV STUDIO (Physical)      | PRODUCTION COMPANY (Creative)
---------------------|---------------------------|-------------------------------
Definition           | Physical facility         | Business entity
Primary Asset        | Soundstages, equipment    | Intellectual property, talent
Scale                | Location-based            | Project-based
Ownership            | Owns physical assets      | May rent facilities
Primary Goal         | Rent out infrastructure   | Create content
Risk Model           | Real estate investment    | Project-by-project
Revenue Source       | Rental fees, services     | Box office, licensing
Examples             | Pinewood, Trilith,        | Warner Bros., A24,
                     | Cinecittà                 | Blumhouse, Netflix

CRITICAL DISTINCTION:
- Warner Bros. STUDIOS (Burbank) = Physical facility (TV_STUDIO)
- Warner Bros. Pictures = Production company (PRODUCTION_COMPANY)
- They are DIFFERENT entities even though same parent company!

SCHEMA COLUMNS:
- studio_facility: Name of physical production facility
- studio_facility_type: tv_studio | film_studio | mixed | streamer_studio
- production_company_primary: Main production company for content
- production_company_type: major | mini_major | independent | boutique | streamer

================================================================================
"""


# =============================================================================
# EXAMPLE USAGE
# =============================================================================

def example_usage():
    """Demonstrate the distinction between studios and production companies"""

    print("=" * 70)
    print("STUDIO VS PRODUCTION COMPANY - EXAMPLE USAGE")
    print("=" * 70)

    # 1. Create a TV Studio instance (physical facility)
    pinewood = TVStudio(
        name="Pinewood Studios",
        location="Iver Heath, Buckinghamshire",
        country="GB",
        equipment_list=["Cameras", "Lighting", "Green Screens", "Sound Stages"],
        sound_stages=16,
        total_sq_ft=1000000,
        has_post_production=True,
        has_vfx=True,
        studio_type=StudioType.MIXED_STUDIO
    )

    # 2. Create a Production Company instance (content creator)
    blumhouse = ProductionCompany(
        name="Blumhouse Productions",
        creative_focus="Horror Films and TV",
        headquarters="Los Angeles, CA",
        country="US",
        founded_year=2000,
        company_type=ProductionCompanyType.INDEPENDENT,
        notable_titles=["Get Out", "The Purge", "Paranormal Activity", "Insidious"]
    )

    # 3. Production company develops project
    print("\n1. Production company develops a project:")
    print(f"   {blumhouse.develop_project('Haunted Hospital')}")

    # 4. Production company hires the studio
    print("\n2. Production company hires physical studio:")
    print(f"   {blumhouse.hire_studio(pinewood)}")

    # 5. Show different functions
    print("\n3. Core functions:")
    print(f"   {pinewood.name} (TV STUDIO):")
    print(f"      {pinewood.provides_infrastructure()}")
    print(f"   {blumhouse.name} (PRODUCTION COMPANY):")
    print(f"      {blumhouse.manage_logistics()}")

    # 6. Classification example
    print("\n4. Classification examples:")
    classifier = StudioProductionClassifier()

    test_entities = [
        "Warner Bros.",
        "Warner Bros. Studios Burbank",
        "Pinewood Studios",
        "Netflix",
        "Blumhouse Productions",
        "Trilith Studios",
        "A24"
    ]

    for entity in test_entities:
        entity_type, meta = classifier.classify(entity)
        print(f"   '{entity}' -> {entity_type} (confidence: {meta['confidence']:.2f})")

    print("\n" + KEY_DIFFERENCES)


# =============================================================================
# MAIN
# =============================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Studio vs Production Company Classification Engine"
    )
    parser.add_argument("--example", action="store_true", help="Run example usage")
    parser.add_argument("--analyze", action="store_true", help="Analyze BFD studio data")
    parser.add_argument("--correct", action="store_true", help="Correct BFD database")
    parser.add_argument("--classify", type=str, help="Classify a single entity")
    parser.add_argument("--output", type=str, help="Output path for corrected database")

    args = parser.parse_args()

    if args.example:
        example_usage()

    elif args.analyze:
        corrector = BFDStudioCorrector()
        analysis = corrector.analyze_current_state()
        print(json.dumps(analysis, indent=2, default=str))

    elif args.correct:
        corrector = BFDStudioCorrector()
        result = corrector.correct_database(args.output)
        print(json.dumps(result, indent=2, default=str))

    elif args.classify:
        classifier = StudioProductionClassifier()
        entity_type, meta = classifier.classify(args.classify)
        print(f"\nEntity: {args.classify}")
        print(f"Type: {entity_type}")
        print(f"Metadata: {json.dumps(meta, indent=2)}")

    else:
        parser.print_help()
        print("\n" + "=" * 70)
        print("Quick start: python studio_vs_production_company.py --example")
        print("=" * 70)
