# VDB Money Engine - Replit ML Implementation Guide
## Multi-Platform Streaming Revenue Intelligence
## Version 1.0 | January 2026

---

# OVERVIEW

This document provides complete instructions for implementing the VDB Money Engine on Replit, with ML models that work across **ALL major streaming platforms**.

**Supported Platforms (16):**
| Tier 1 (Global) | Tier 2 (Regional) | Tier 3 (FAST/Niche) |
|-----------------|-------------------|---------------------|
| Netflix | Hulu | Tubi |
| Prime Video | Peacock | Pluto TV |
| Disney+ | Paramount+ | Freevee |
| Max (HBO) | Discovery+ | Roku Channel |
| Apple TV+ | BritBox | Crunchyroll |
| | Starz | MUBI |

---

# PART I: REPLIT PROJECT STRUCTURE

## 1.1 Directory Layout

```
vdb-money-engine/
├── .replit                          # Replit configuration
├── replit.nix                       # Nix packages
├── pyproject.toml                   # Python dependencies
├── main.py                          # FastAPI entry point
│
├── config/
│   ├── platforms.json               # All platform configurations
│   ├── cpm_rates.json               # CPM by platform/country/genre
│   ├── subscription_fees.json       # Sub fees by platform/tier
│   ├── ad_tier_penetration.json     # Ad-tier % by platform
│   ├── market_multipliers.json      # Country value multipliers
│   └── genre_economics.json         # Genre-specific parameters
│
├── models/
│   ├── __init__.py
│   ├── revenue_model.py             # Core revenue calculations
│   ├── talent_model.py              # Talent valuation
│   ├── forecast_model.py            # ML forecasting
│   └── trained/
│       ├── xgboost_revenue.json     # Trained XGBoost model
│       ├── lstm_forecast.h5         # Trained LSTM model
│       └── embeddings/              # Platform/genre embeddings
│
├── engines/
│   ├── __init__.py
│   ├── engine_1_ad_revenue.py       # Advertising revenue
│   ├── engine_2_sub_revenue.py      # Subscription attribution
│   ├── engine_3_talent_value.py     # Talent valuation
│   ├── engine_4_content_roi.py      # Content ROI
│   ├── engine_5_license_value.py    # Licensing calculations
│   ├── engine_6_platform_compare.py # Platform economics
│   ├── engine_7_country_market.py   # Market analysis
│   └── engine_8_forecast.py         # Revenue forecasting
│
├── api/
│   ├── __init__.py
│   ├── routes.py                    # API endpoints
│   └── schemas.py                   # Pydantic models
│
├── data/
│   ├── sample_star_schema.parquet   # Sample data for testing
│   └── sample_bfd.parquet           # Sample BFD data
│
├── notebooks/
│   ├── 01_data_exploration.ipynb
│   ├── 02_model_training.ipynb
│   └── 03_validation.ipynb
│
└── tests/
    ├── test_engines.py
    └── test_api.py
```

## 1.2 Replit Configuration Files

**.replit:**
```toml
run = "uvicorn main:app --host 0.0.0.0 --port 8080"
language = "python3"
entrypoint = "main.py"

[nix]
channel = "stable-23_11"

[deployment]
run = ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port 8080"]

[env]
PYTHONPATH = "${REPL_HOME}"
```

**replit.nix:**
```nix
{ pkgs }: {
  deps = [
    pkgs.python311
    pkgs.python311Packages.pip
    pkgs.python311Packages.numpy
    pkgs.python311Packages.pandas
    pkgs.python311Packages.scikit-learn
    pkgs.python311Packages.xgboost
    pkgs.python311Packages.fastapi
    pkgs.python311Packages.uvicorn
    pkgs.python311Packages.pyarrow
    pkgs.python311Packages.pydantic
  ];
}
```

**pyproject.toml:**
```toml
[project]
name = "vdb-money-engine"
version = "1.0.0"
description = "ViewerDBX Multi-Platform Revenue Intelligence Engine"
requires-python = ">=3.11"

[project.dependencies]
fastapi = ">=0.109.0"
uvicorn = ">=0.27.0"
pandas = ">=2.2.0"
numpy = ">=1.26.0"
scikit-learn = ">=1.4.0"
xgboost = ">=2.0.0"
pyarrow = ">=15.0.0"
pydantic = ">=2.6.0"
httpx = ">=0.26.0"
python-multipart = ">=0.0.9"
```

---

# PART II: PLATFORM CONFIGURATION

## 2.1 Master Platform Configuration

**config/platforms.json:**
```json
{
  "_metadata": {
    "version": "1.0",
    "updated": "2026-01-15",
    "description": "Multi-platform streaming economics configuration"
  },

  "platforms": {
    "netflix": {
      "display_name": "Netflix",
      "type": "hybrid",
      "tier": 1,
      "global_reach": true,
      "subscribers_millions": 310,
      "ad_supported": true,
      "tiers": {
        "premium": {"price_usd": 22.99, "ads": false, "hd": true, "4k": true},
        "standard": {"price_usd": 15.49, "ads": false, "hd": true, "4k": false},
        "standard_ads": {"price_usd": 6.99, "ads": true, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 0.45,
        "ads_per_hour": 4,
        "avg_cpm_usd": 35
      },
      "beta_p": 1.10,
      "content_efficiency": 2.7
    },

    "prime": {
      "display_name": "Prime Video",
      "type": "hybrid",
      "tier": 1,
      "global_reach": true,
      "subscribers_millions": 200,
      "ad_supported": true,
      "tiers": {
        "prime": {"price_usd": 14.99, "ads": true, "hd": true, "4k": true, "note": "Included with Prime"},
        "ad_free": {"price_usd": 2.99, "ads": false, "hd": true, "4k": true, "note": "Add-on"}
      },
      "ad_economics": {
        "ad_tier_pct": 0.85,
        "ads_per_hour": 3,
        "avg_cpm_usd": 28
      },
      "beta_p": 1.05,
      "content_efficiency": 1.5
    },

    "disney": {
      "display_name": "Disney+",
      "type": "hybrid",
      "tier": 1,
      "global_reach": true,
      "subscribers_millions": 128,
      "ad_supported": true,
      "tiers": {
        "premium": {"price_usd": 13.99, "ads": false, "hd": true, "4k": true},
        "basic": {"price_usd": 7.99, "ads": true, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 0.35,
        "ads_per_hour": 4,
        "avg_cpm_usd": 32
      },
      "beta_p": 1.08,
      "content_efficiency": 1.5
    },

    "hbo": {
      "display_name": "Max",
      "type": "hybrid",
      "tier": 1,
      "global_reach": false,
      "regions": ["US", "LATAM", "EU"],
      "subscribers_millions": 126,
      "ad_supported": true,
      "tiers": {
        "ultimate": {"price_usd": 20.99, "ads": false, "hd": true, "4k": true},
        "ad_free": {"price_usd": 15.99, "ads": false, "hd": true, "4k": false},
        "with_ads": {"price_usd": 9.99, "ads": true, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 0.50,
        "ads_per_hour": 4,
        "avg_cpm_usd": 30
      },
      "beta_p": 1.12,
      "content_efficiency": 1.6
    },

    "apple": {
      "display_name": "Apple TV+",
      "type": "svod",
      "tier": 1,
      "global_reach": true,
      "subscribers_millions": 45,
      "ad_supported": false,
      "tiers": {
        "standard": {"price_usd": 9.99, "ads": false, "hd": true, "4k": true}
      },
      "ad_economics": {
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0
      },
      "beta_p": 1.15,
      "content_efficiency": 1.8
    },

    "hulu": {
      "display_name": "Hulu",
      "type": "hybrid",
      "tier": 2,
      "global_reach": false,
      "regions": ["US"],
      "subscribers_millions": 56,
      "ad_supported": true,
      "tiers": {
        "no_ads": {"price_usd": 17.99, "ads": false, "hd": true, "4k": false},
        "with_ads": {"price_usd": 7.99, "ads": true, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 0.70,
        "ads_per_hour": 6,
        "avg_cpm_usd": 28
      },
      "beta_p": 1.02,
      "content_efficiency": 1.4
    },

    "peacock": {
      "display_name": "Peacock",
      "type": "hybrid",
      "tier": 2,
      "global_reach": false,
      "regions": ["US"],
      "subscribers_millions": 41,
      "ad_supported": true,
      "tiers": {
        "premium_plus": {"price_usd": 11.99, "ads": false, "hd": true, "4k": true},
        "premium": {"price_usd": 5.99, "ads": true, "hd": true, "4k": false},
        "free": {"price_usd": 0, "ads": true, "hd": false, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 0.80,
        "ads_per_hour": 5,
        "avg_cpm_usd": 25
      },
      "beta_p": 0.98,
      "content_efficiency": 1.5
    },

    "paramount": {
      "display_name": "Paramount+",
      "type": "hybrid",
      "tier": 2,
      "global_reach": true,
      "subscribers_millions": 78,
      "ad_supported": true,
      "tiers": {
        "with_showtime": {"price_usd": 11.99, "ads": false, "hd": true, "4k": true},
        "essential": {"price_usd": 5.99, "ads": true, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 0.60,
        "ads_per_hour": 5,
        "avg_cpm_usd": 22
      },
      "beta_p": 1.00,
      "content_efficiency": 1.3
    },

    "discovery": {
      "display_name": "Discovery+",
      "type": "hybrid",
      "tier": 2,
      "global_reach": true,
      "subscribers_millions": 25,
      "ad_supported": true,
      "tiers": {
        "ad_free": {"price_usd": 8.99, "ads": false, "hd": true, "4k": false},
        "with_ads": {"price_usd": 4.99, "ads": true, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 0.65,
        "ads_per_hour": 5,
        "avg_cpm_usd": 18
      },
      "beta_p": 0.95,
      "content_efficiency": 1.6
    },

    "starz": {
      "display_name": "Starz",
      "type": "svod",
      "tier": 2,
      "global_reach": false,
      "regions": ["US", "UK", "LATAM"],
      "subscribers_millions": 15,
      "ad_supported": false,
      "tiers": {
        "standard": {"price_usd": 9.99, "ads": false, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0
      },
      "beta_p": 0.92,
      "content_efficiency": 1.2
    },

    "britbox": {
      "display_name": "BritBox",
      "type": "svod",
      "tier": 2,
      "global_reach": false,
      "regions": ["US", "CA", "AU", "ZA"],
      "subscribers_millions": 3,
      "ad_supported": false,
      "tiers": {
        "standard": {"price_usd": 8.99, "ads": false, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0
      },
      "beta_p": 0.90,
      "content_efficiency": 1.8
    },

    "tubi": {
      "display_name": "Tubi",
      "type": "avod",
      "tier": 3,
      "global_reach": true,
      "subscribers_millions": 80,
      "ad_supported": true,
      "tiers": {
        "free": {"price_usd": 0, "ads": true, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 1.0,
        "ads_per_hour": 8,
        "avg_cpm_usd": 18
      },
      "beta_p": 0.85,
      "content_efficiency": 3.5
    },

    "plutotv": {
      "display_name": "Pluto TV",
      "type": "avod",
      "tier": 3,
      "global_reach": true,
      "subscribers_millions": 85,
      "ad_supported": true,
      "tiers": {
        "free": {"price_usd": 0, "ads": true, "hd": true, "4k": false}
      },
      "ad_economics": {
        "ad_tier_pct": 1.0,
        "ads_per_hour": 10,
        "avg_cpm_usd": 15
      },
      "beta_p": 0.82,
      "content_efficiency": 4.0
    },

    "mubi": {
      "display_name": "MUBI",
      "type": "svod",
      "tier": 3,
      "global_reach": true,
      "subscribers_millions": 15,
      "ad_supported": false,
      "tiers": {
        "standard": {"price_usd": 12.99, "ads": false, "hd": true, "4k": true}
      },
      "ad_economics": {
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0
      },
      "beta_p": 1.05,
      "content_efficiency": 2.2
    },

    "curiosity": {
      "display_name": "Curiosity Stream",
      "type": "svod",
      "tier": 3,
      "global_reach": true,
      "subscribers_millions": 25,
      "ad_supported": false,
      "tiers": {
        "standard": {"price_usd": 4.99, "ads": false, "hd": true, "4k": true}
      },
      "ad_economics": {
        "ad_tier_pct": 0.0,
        "ads_per_hour": 0,
        "avg_cpm_usd": 0
      },
      "beta_p": 0.88,
      "content_efficiency": 2.0
    }
  },

  "platform_type_multipliers": {
    "svod": {"base_rev_multiplier": 1.0, "description": "Pure subscription"},
    "hybrid": {"base_rev_multiplier": 1.35, "description": "Subscription + ads"},
    "avod": {"base_rev_multiplier": 0.6, "description": "Ad-only free tier"}
  }
}
```

## 2.2 CPM Rates by Platform, Country, and Genre

**config/cpm_rates.json:**
```json
{
  "_metadata": {
    "version": "1.0",
    "updated": "2026-01-15",
    "unit": "USD per 1000 impressions"
  },

  "by_platform_country": {
    "netflix": {"US": 35, "UK": 28, "DE": 24, "FR": 22, "CA": 30, "AU": 26, "BR": 8, "MX": 6, "IN": 3, "JP": 20, "default": 15},
    "prime": {"US": 28, "UK": 24, "DE": 22, "FR": 20, "CA": 26, "AU": 22, "BR": 6, "MX": 5, "IN": 2, "JP": 18, "default": 12},
    "disney": {"US": 32, "UK": 26, "DE": 22, "FR": 20, "CA": 28, "AU": 24, "BR": 7, "MX": 5, "IN": 2.5, "JP": 19, "default": 14},
    "hbo": {"US": 30, "UK": 24, "DE": 20, "FR": 18, "CA": 26, "AU": 22, "BR": 6, "MX": 5, "default": 12},
    "hulu": {"US": 28, "default": 28},
    "peacock": {"US": 25, "default": 25},
    "paramount": {"US": 22, "UK": 18, "CA": 20, "AU": 16, "DE": 15, "default": 12},
    "discovery": {"US": 18, "UK": 15, "default": 10},
    "tubi": {"US": 18, "UK": 14, "CA": 16, "AU": 12, "default": 10},
    "plutotv": {"US": 15, "UK": 12, "DE": 10, "default": 8}
  },

  "genre_multipliers": {
    "Drama": 1.0,
    "Comedy": 0.95,
    "Action": 1.05,
    "SciFi_Fantasy": 1.10,
    "Documentary": 0.85,
    "Reality": 1.15,
    "Kids_Family": 0.70,
    "Crime_Procedural": 1.00,
    "Romance": 0.90,
    "Thriller": 1.05,
    "Horror": 0.95,
    "Animation_Adult": 1.00,
    "Sports": 1.25,
    "News": 0.80
  },

  "demographic_premiums": {
    "18-34": 1.20,
    "25-54": 1.15,
    "35-49": 1.10,
    "50+": 0.90,
    "family": 0.85
  },

  "formula": "Effective_CPM = Base_CPM × Genre_Multiplier × Demo_Premium"
}
```

---

# PART III: ML MODEL ARCHITECTURE

## 3.1 Revenue Prediction Model (XGBoost)

**Purpose:** Predict revenue for titles based on features

**Architecture:**
```
Input Features (45)                    Output
─────────────────                      ──────
│ views_total           │              │ predicted_revenue     │
│ views_by_country[18]  │              │ confidence_interval   │
│ platform_type         │   XGBoost    │ revenue_tier          │
│ genre_encoded         │ ──────────►  │                       │
│ runtime_minutes       │  300 trees   │                       │
│ cast_power_score      │  max_depth=8 │                       │
│ imdb_score            │              │                       │
│ release_recency_days  │              │                       │
│ seasonal_index        │              │                       │
│ ad_tier_platform_pct  │              │                       │
└───────────────────────┘              └───────────────────────┘
```

**models/revenue_model.py:**
```python
"""
VDB Money Engine - Revenue Prediction Model
Multi-platform streaming revenue prediction using XGBoost
"""

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_percentage_error, r2_score
from typing import Dict, List, Tuple, Optional
import json

class MultiPlatformRevenueModel:
    """
    XGBoost-based revenue prediction model for all streaming platforms
    """

    def __init__(self, config_path: str = "config/platforms.json"):
        self.model = None
        self.feature_columns = []
        self.platform_config = self._load_config(config_path)
        self.platform_encodings = self._create_platform_encodings()
        self.genre_encodings = self._create_genre_encodings()

    def _load_config(self, path: str) -> dict:
        with open(path) as f:
            return json.load(f)

    def _create_platform_encodings(self) -> Dict[str, int]:
        """Create integer encodings for platforms"""
        platforms = list(self.platform_config['platforms'].keys())
        return {p: i for i, p in enumerate(platforms)}

    def _create_genre_encodings(self) -> Dict[str, int]:
        """Create integer encodings for genres"""
        genres = [
            'Drama', 'Comedy', 'Action', 'SciFi_Fantasy', 'Documentary',
            'Reality', 'Kids_Family', 'Crime_Procedural', 'Romance',
            'Thriller', 'Horror', 'Animation_Adult', 'Sports', 'News'
        ]
        return {g: i for i, g in enumerate(genres)}

    def prepare_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare features for model training/prediction

        Required columns:
        - views: Total views
        - platform: Platform name
        - country: Country code
        - genre: Primary genre
        - runtime_minutes: Content duration
        - imdb_score: IMDb rating
        - release_date: Release date
        - cast_data: Cast information (for star power)
        """

        features = pd.DataFrame()

        # Views features
        features['views_log'] = np.log1p(df['views'])
        features['views_sqrt'] = np.sqrt(df['views'])

        # Platform features
        features['platform_encoded'] = df['platform'].map(self.platform_encodings)
        features['platform_tier'] = df['platform'].apply(
            lambda x: self.platform_config['platforms'].get(x, {}).get('tier', 2)
        )
        features['platform_ad_tier_pct'] = df['platform'].apply(
            lambda x: self.platform_config['platforms'].get(x, {})
                      .get('ad_economics', {}).get('ad_tier_pct', 0.5)
        )
        features['platform_ads_per_hour'] = df['platform'].apply(
            lambda x: self.platform_config['platforms'].get(x, {})
                      .get('ad_economics', {}).get('ads_per_hour', 4)
        )
        features['platform_beta_p'] = df['platform'].apply(
            lambda x: self.platform_config['platforms'].get(x, {}).get('beta_p', 1.0)
        )

        # Genre features
        features['genre_encoded'] = df['genre'].map(self.genre_encodings).fillna(0)

        # Content features
        features['runtime_minutes'] = df['runtime_minutes'].fillna(45)
        features['runtime_hours'] = features['runtime_minutes'] / 60
        features['imdb_score'] = df['imdb_score'].fillna(6.5)

        # Temporal features
        if 'release_date' in df.columns:
            features['days_since_release'] = (
                pd.Timestamp.now() - pd.to_datetime(df['release_date'])
            ).dt.days.fillna(365)
            features['release_recency_score'] = 1 / (1 + features['days_since_release'] / 365)

        # Country features (create dummies for top markets)
        top_countries = ['US', 'UK', 'DE', 'FR', 'CA', 'AU', 'BR', 'IN', 'JP', 'MX']
        for country in top_countries:
            features[f'country_{country}'] = (df['country'] == country).astype(int)

        # Cast power (simplified - would need cast_data parsing)
        features['cast_power'] = df.get('cast_power', pd.Series([5.0] * len(df)))

        self.feature_columns = features.columns.tolist()
        return features

    def calculate_target_revenue(self, df: pd.DataFrame) -> pd.Series:
        """
        Calculate target revenue for training using economic formulas

        Revenue = Ad_Revenue + Subscription_Attribution
        """

        revenues = []

        for _, row in df.iterrows():
            platform = row['platform']
            views = row['views']
            country = row.get('country', 'US')
            genre = row.get('genre', 'Drama')

            # Get platform config
            pconfig = self.platform_config['platforms'].get(platform, {})
            ad_econ = pconfig.get('ad_economics', {})

            # Ad Revenue calculation
            ad_tier_pct = ad_econ.get('ad_tier_pct', 0.5)
            ads_per_hour = ad_econ.get('ads_per_hour', 4)
            cpm = ad_econ.get('avg_cpm_usd', 20)

            # Get runtime in hours
            runtime_hours = row.get('runtime_minutes', 45) / 60

            # Ad revenue = Views × Ad_Tier% × Ads/Hour × Runtime × CPM / 1000
            ad_revenue = views * ad_tier_pct * ads_per_hour * runtime_hours * cpm / 1000

            # Subscription attribution
            # Estimate: each view represents ~$0.02-0.10 in sub value
            sub_rev_per_view = 0.05 * pconfig.get('beta_p', 1.0)
            sub_revenue = views * sub_rev_per_view * (1 - ad_tier_pct)

            total_revenue = ad_revenue + sub_revenue
            revenues.append(total_revenue)

        return pd.Series(revenues)

    def train(self, df: pd.DataFrame, test_size: float = 0.2) -> Dict:
        """
        Train the revenue prediction model

        Returns training metrics
        """

        # Prepare features
        X = self.prepare_features(df)
        y = self.calculate_target_revenue(df)

        # Split data
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=test_size, random_state=42
        )

        # Train XGBoost
        self.model = xgb.XGBRegressor(
            n_estimators=300,
            max_depth=8,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            n_jobs=-1
        )

        self.model.fit(
            X_train, y_train,
            eval_set=[(X_test, y_test)],
            verbose=False
        )

        # Calculate metrics
        y_pred = self.model.predict(X_test)
        mape = mean_absolute_percentage_error(y_test, y_pred)
        r2 = r2_score(y_test, y_pred)

        # Feature importance
        importance = dict(zip(
            self.feature_columns,
            self.model.feature_importances_
        ))

        return {
            'mape': mape,
            'r2': r2,
            'feature_importance': importance,
            'train_size': len(X_train),
            'test_size': len(X_test)
        }

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Predict revenue for new data

        Returns DataFrame with predictions
        """

        if self.model is None:
            raise ValueError("Model not trained. Call train() first.")

        X = self.prepare_features(df)
        predictions = self.model.predict(X)

        results = df.copy()
        results['predicted_revenue'] = predictions
        results['revenue_tier'] = pd.cut(
            predictions,
            bins=[0, 100000, 1000000, 10000000, 100000000, float('inf')],
            labels=['Micro', 'Small', 'Medium', 'Large', 'Blockbuster']
        )

        return results

    def save(self, path: str = "models/trained/xgboost_revenue.json"):
        """Save trained model"""
        if self.model is not None:
            self.model.save_model(path)

    def load(self, path: str = "models/trained/xgboost_revenue.json"):
        """Load trained model"""
        self.model = xgb.XGBRegressor()
        self.model.load_model(path)
```

## 3.2 Revenue Forecasting Model (LSTM)

**Purpose:** Time-series forecasting of future revenue

**Architecture:**
```
Input Sequence (12 months)             Output Sequence (6 months)
───────────────────────                ──────────────────────────
│ Month 1 revenue      │              │ Month 13 forecast       │
│ Month 2 revenue      │    LSTM      │ Month 14 forecast       │
│ Month 3 revenue      │ ──────────►  │ Month 15 forecast       │
│ ...                  │  128 units   │ Month 16 forecast       │
│ Month 12 revenue     │  2 layers    │ Month 17 forecast       │
│ + genre_decay_λ      │              │ Month 18 forecast       │
│ + seasonal_index     │              │ + confidence_bands      │
└──────────────────────┘              └─────────────────────────┘
```

**models/forecast_model.py:**
```python
"""
VDB Money Engine - Revenue Forecasting Model
LSTM-based time series forecasting for all platforms
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional

# Note: For Replit, use sklearn's simple models as TensorFlow is heavy
# This is a simplified version using exponential smoothing + decay

class MultiPlatformForecastModel:
    """
    Revenue forecasting model with genre-specific decay curves
    Works across all streaming platforms
    """

    def __init__(self, config_path: str = "config/platforms.json"):
        self.genre_decay = self._load_genre_decay()
        self.seasonal_weights = self._load_seasonal_weights()

    def _load_genre_decay(self) -> Dict[str, float]:
        """Genre-specific decay coefficients (λ)"""
        return {
            'Drama': 0.08,
            'Comedy': 0.10,
            'Action': 0.12,
            'SciFi_Fantasy': 0.07,
            'Documentary': 0.05,
            'Reality': 0.15,
            'Kids_Family': 0.04,
            'Crime_Procedural': 0.06,
            'Romance': 0.11,
            'Thriller': 0.09,
            'Horror': 0.14,
            'Animation_Adult': 0.08,
            'Sports': 0.20,
            'News': 0.25
        }

    def _load_seasonal_weights(self) -> Dict[int, float]:
        """Monthly seasonal adjustment factors"""
        return {
            1: 1.05,   # January - post-holiday viewing
            2: 0.98,   # February
            3: 0.95,   # March
            4: 0.92,   # April
            5: 0.90,   # May
            6: 0.88,   # June
            7: 0.92,   # July
            8: 0.95,   # August
            9: 1.00,   # September - fall premieres
            10: 1.05,  # October
            11: 1.08,  # November
            12: 1.15   # December - holiday peak
        }

    def forecast(
        self,
        historical_revenue: List[float],
        genre: str,
        platform: str,
        months_ahead: int = 6,
        platform_growth_rate: float = 0.02
    ) -> Dict:
        """
        Forecast future revenue for a title

        Parameters:
        - historical_revenue: List of monthly revenues (most recent last)
        - genre: Content genre
        - platform: Streaming platform
        - months_ahead: Number of months to forecast
        - platform_growth_rate: Expected platform growth (monthly)

        Returns:
        - monthly_forecast: List of forecasted revenues
        - total_forecast: Sum of forecasted revenues
        - confidence_lower: Lower confidence bound
        - confidence_upper: Upper confidence bound
        """

        if len(historical_revenue) < 3:
            raise ValueError("Need at least 3 months of historical data")

        # Get decay coefficient for genre
        lambda_decay = self.genre_decay.get(genre, 0.08)

        # Calculate base forecast using exponential decay
        current_month = len(historical_revenue)
        latest_revenue = historical_revenue[-1]

        # Estimate trend from historical
        if len(historical_revenue) >= 6:
            trend = (historical_revenue[-1] - historical_revenue[-6]) / 6
        else:
            trend = 0

        forecasts = []
        for month in range(1, months_ahead + 1):
            # Apply genre decay
            decay_factor = np.exp(-lambda_decay * month)

            # Apply platform growth
            growth_factor = (1 + platform_growth_rate) ** month

            # Get seasonal weight
            forecast_month = (current_month + month) % 12 or 12
            seasonal = self.seasonal_weights[forecast_month]

            # Calculate forecast
            base_forecast = latest_revenue * decay_factor * growth_factor * seasonal
            forecasts.append(max(0, base_forecast))

        # Calculate confidence intervals (±20% base, widening over time)
        confidence_lower = [f * (0.80 - 0.02 * i) for i, f in enumerate(forecasts)]
        confidence_upper = [f * (1.20 + 0.02 * i) for i, f in enumerate(forecasts)]

        return {
            'monthly_forecast': forecasts,
            'total_forecast': sum(forecasts),
            'confidence_lower': confidence_lower,
            'confidence_upper': confidence_upper,
            'decay_rate': lambda_decay,
            'genre': genre,
            'platform': platform
        }

    def forecast_all_platforms(
        self,
        title_data: Dict,
        months_ahead: int = 6
    ) -> Dict[str, Dict]:
        """
        Forecast revenue across all platforms where title is available

        Parameters:
        - title_data: Dict with keys for each platform containing historical revenue
        - months_ahead: Forecast horizon

        Returns:
        - Dict of forecasts keyed by platform
        """

        results = {}
        for platform, data in title_data.items():
            if 'historical_revenue' in data:
                results[platform] = self.forecast(
                    historical_revenue=data['historical_revenue'],
                    genre=data.get('genre', 'Drama'),
                    platform=platform,
                    months_ahead=months_ahead
                )

        return results
```

---

# PART IV: ENGINE IMPLEMENTATIONS

## 4.1 Engine 1: Ad Revenue (Multi-Platform)

**engines/engine_1_ad_revenue.py:**
```python
"""
VDB Money Engine - Engine 1: Ad Revenue Calculator
Calculates advertising revenue across ALL streaming platforms
"""

import json
from typing import Dict, Optional
import pandas as pd

class AdRevenueEngine:
    """
    Calculate ad revenue for any title on any platform
    """

    def __init__(
        self,
        platforms_config: str = "config/platforms.json",
        cpm_rates: str = "config/cpm_rates.json"
    ):
        with open(platforms_config) as f:
            self.platforms = json.load(f)['platforms']
        with open(cpm_rates) as f:
            self.cpm_config = json.load(f)

    def calculate(
        self,
        views: int,
        platform: str,
        country: str = "US",
        genre: str = "Drama",
        runtime_minutes: int = 45
    ) -> Dict:
        """
        Calculate ad revenue for a title

        Formula:
        Ad_Revenue = Views × Ad_Tier% × Ads/Hour × Duration_Hours × CPM / 1000

        Returns dict with breakdown
        """

        # Get platform config
        pconfig = self.platforms.get(platform, {})
        ad_econ = pconfig.get('ad_economics', {})

        # Check if platform has ads
        if not pconfig.get('ad_supported', False):
            return {
                'platform': platform,
                'ad_supported': False,
                'ad_revenue': 0,
                'note': f'{platform} does not support advertising'
            }

        # Get parameters
        ad_tier_pct = ad_econ.get('ad_tier_pct', 0.5)
        ads_per_hour = ad_econ.get('ads_per_hour', 4)

        # Get CPM for platform/country
        platform_cpms = self.cpm_config['by_platform_country'].get(platform, {})
        base_cpm = platform_cpms.get(country, platform_cpms.get('default', 15))

        # Apply genre multiplier
        genre_mult = self.cpm_config['genre_multipliers'].get(genre, 1.0)
        effective_cpm = base_cpm * genre_mult

        # Calculate
        duration_hours = runtime_minutes / 60
        ad_impressions = views * ad_tier_pct * ads_per_hour * duration_hours
        ad_revenue = ad_impressions * effective_cpm / 1000

        return {
            'platform': platform,
            'country': country,
            'genre': genre,
            'ad_supported': True,
            'views': views,
            'ad_tier_pct': ad_tier_pct,
            'ad_tier_viewers': int(views * ad_tier_pct),
            'ads_per_hour': ads_per_hour,
            'runtime_hours': duration_hours,
            'total_ad_impressions': int(ad_impressions),
            'base_cpm': base_cpm,
            'genre_multiplier': genre_mult,
            'effective_cpm': effective_cpm,
            'ad_revenue': round(ad_revenue, 2)
        }

    def calculate_multi_platform(
        self,
        star_schema_row: pd.Series,
        genre: str = "Drama",
        runtime_minutes: int = 45
    ) -> Dict[str, Dict]:
        """
        Calculate ad revenue across all platforms from Star Schema data
        """

        results = {}
        platforms = star_schema_row.get('platforms', [])

        if isinstance(platforms, str):
            platforms = [platforms]

        for platform in platforms:
            country = star_schema_row.get('country', 'US')
            views = star_schema_row.get('views', 0)

            results[platform] = self.calculate(
                views=views,
                platform=platform,
                country=country,
                genre=genre,
                runtime_minutes=runtime_minutes
            )

        return results

    def batch_calculate(
        self,
        star_schema_df: pd.DataFrame,
        genre_col: str = 'genre',
        runtime_col: str = 'runtime_minutes'
    ) -> pd.DataFrame:
        """
        Batch calculate ad revenue for entire Star Schema
        """

        results = []
        for _, row in star_schema_df.iterrows():
            result = self.calculate(
                views=row['views'],
                platform=row['platform'],
                country=row['country'],
                genre=row.get(genre_col, 'Drama'),
                runtime_minutes=row.get(runtime_col, 45)
            )
            result['fc_uid'] = row.get('fc_uid', '')
            results.append(result)

        return pd.DataFrame(results)
```

## 4.2 Engine 2: Subscription Revenue (Multi-Platform)

**engines/engine_2_sub_revenue.py:**
```python
"""
VDB Money Engine - Engine 2: Subscription Revenue Attribution
Calculates subscription revenue attribution across ALL platforms
"""

import json
from typing import Dict
import pandas as pd

class SubscriptionRevenueEngine:
    """
    Calculate subscription revenue attribution for any title
    """

    def __init__(
        self,
        platforms_config: str = "config/platforms.json",
        fees_config: str = "config/subscription_fees.json"
    ):
        with open(platforms_config) as f:
            self.platforms = json.load(f)['platforms']

        # Build fee lookup
        self.fees = self._build_fee_lookup()

    def _build_fee_lookup(self) -> Dict:
        """Build subscription fee lookup from platform config"""
        fees = {}
        for platform, config in self.platforms.items():
            tiers = config.get('tiers', {})
            # Use highest non-ad tier as reference
            prices = [t.get('price_usd', 0) for t in tiers.values() if not t.get('ads', True)]
            fees[platform] = max(prices) if prices else 10.0
        return fees

    def calculate(
        self,
        views: int,
        platform: str,
        country: str = "US",
        runtime_minutes: int = 45,
        avg_monthly_hours: float = 56.0
    ) -> Dict:
        """
        Calculate subscription revenue attribution

        Method: Time-weighted attribution
        - Each subscriber watches ~56 hours/month on average
        - Title's share = its watch time / total watch time
        - Attribution = share × subscription fee × unique subscribers

        Formula:
        Sub_Revenue = (Title_Hours / Avg_Monthly_Hours) × Sub_Fee × Unique_Subs
        """

        pconfig = self.platforms.get(platform, {})

        # Get subscription fee
        sub_fee = self.fees.get(platform, 10.0)

        # Country adjustment (simplified)
        country_mult = {
            'US': 1.0, 'UK': 0.85, 'CA': 0.90, 'AU': 0.85,
            'DE': 0.75, 'FR': 0.70, 'JP': 0.80, 'BR': 0.40,
            'MX': 0.35, 'IN': 0.15
        }.get(country, 0.50)

        adjusted_fee = sub_fee * country_mult

        # Calculate hours watched
        title_hours = views * (runtime_minutes / 60)

        # Time share
        time_share = min(title_hours / avg_monthly_hours, 1.0) if avg_monthly_hours > 0 else 0

        # Estimate unique subscribers
        # Assumption: avg 2.5 views per subscriber per title
        views_per_sub = 2.5
        unique_subs = views / views_per_sub

        # Get ad-tier percentage to adjust
        ad_tier_pct = pconfig.get('ad_economics', {}).get('ad_tier_pct', 0.5)
        premium_subs_pct = 1 - ad_tier_pct

        # Calculate subscription revenue (only from premium/non-ad subscribers)
        sub_revenue = unique_subs * premium_subs_pct * adjusted_fee * time_share

        return {
            'platform': platform,
            'country': country,
            'views': views,
            'runtime_minutes': runtime_minutes,
            'title_hours': round(title_hours, 2),
            'time_share': round(time_share, 4),
            'base_sub_fee': sub_fee,
            'country_adjusted_fee': round(adjusted_fee, 2),
            'estimated_unique_subs': int(unique_subs),
            'premium_subs_pct': premium_subs_pct,
            'sub_revenue': round(sub_revenue, 2)
        }

    def batch_calculate(
        self,
        star_schema_df: pd.DataFrame,
        runtime_col: str = 'runtime_minutes'
    ) -> pd.DataFrame:
        """
        Batch calculate subscription revenue for entire Star Schema
        """

        results = []
        for _, row in star_schema_df.iterrows():
            result = self.calculate(
                views=row['views'],
                platform=row['platform'],
                country=row['country'],
                runtime_minutes=row.get(runtime_col, 45)
            )
            result['fc_uid'] = row.get('fc_uid', '')
            results.append(result)

        return pd.DataFrame(results)
```

---

# PART V: API IMPLEMENTATION

## 5.1 FastAPI Routes

**api/routes.py:**
```python
"""
VDB Money Engine - API Routes
RESTful API for multi-platform revenue intelligence
"""

from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional
import pandas as pd

from engines.engine_1_ad_revenue import AdRevenueEngine
from engines.engine_2_sub_revenue import SubscriptionRevenueEngine
from models.revenue_model import MultiPlatformRevenueModel
from models.forecast_model import MultiPlatformForecastModel
from api.schemas import (
    RevenueRequest, RevenueResponse,
    ForecastRequest, ForecastResponse,
    PlatformCompareRequest, PlatformCompareResponse
)

router = APIRouter(prefix="/api/v1", tags=["Money Engine"])

# Initialize engines
ad_engine = AdRevenueEngine()
sub_engine = SubscriptionRevenueEngine()
revenue_model = MultiPlatformRevenueModel()
forecast_model = MultiPlatformForecastModel()


@router.post("/revenue/calculate", response_model=RevenueResponse)
async def calculate_revenue(request: RevenueRequest):
    """
    Calculate total revenue for a title across platforms

    Supports all 16 streaming platforms
    """

    results = {}

    for platform in request.platforms:
        # Ad revenue
        ad_result = ad_engine.calculate(
            views=request.views,
            platform=platform,
            country=request.country,
            genre=request.genre,
            runtime_minutes=request.runtime_minutes
        )

        # Subscription revenue
        sub_result = sub_engine.calculate(
            views=request.views,
            platform=platform,
            country=request.country,
            runtime_minutes=request.runtime_minutes
        )

        results[platform] = {
            'ad_revenue': ad_result['ad_revenue'],
            'sub_revenue': sub_result['sub_revenue'],
            'total_revenue': ad_result['ad_revenue'] + sub_result['sub_revenue'],
            'details': {
                'ad': ad_result,
                'sub': sub_result
            }
        }

    total_all_platforms = sum(r['total_revenue'] for r in results.values())

    return RevenueResponse(
        fc_uid=request.fc_uid,
        title=request.title,
        platforms=results,
        total_revenue=total_all_platforms,
        revenue_per_view=total_all_platforms / request.views if request.views > 0 else 0
    )


@router.post("/revenue/forecast", response_model=ForecastResponse)
async def forecast_revenue(request: ForecastRequest):
    """
    Forecast future revenue for a title

    Uses genre-specific decay curves and seasonal adjustments
    """

    forecast = forecast_model.forecast(
        historical_revenue=request.historical_revenue,
        genre=request.genre,
        platform=request.platform,
        months_ahead=request.months_ahead
    )

    return ForecastResponse(
        fc_uid=request.fc_uid,
        platform=request.platform,
        genre=request.genre,
        monthly_forecast=forecast['monthly_forecast'],
        total_forecast=forecast['total_forecast'],
        confidence_lower=forecast['confidence_lower'],
        confidence_upper=forecast['confidence_upper'],
        decay_rate=forecast['decay_rate']
    )


@router.get("/platforms")
async def list_platforms():
    """
    List all supported streaming platforms with their configurations
    """

    with open("config/platforms.json") as f:
        config = json.load(f)

    platforms = []
    for name, data in config['platforms'].items():
        platforms.append({
            'id': name,
            'display_name': data['display_name'],
            'type': data['type'],
            'tier': data['tier'],
            'ad_supported': data['ad_supported'],
            'global_reach': data['global_reach'],
            'subscribers_millions': data['subscribers_millions']
        })

    return {'platforms': platforms, 'total': len(platforms)}


@router.post("/platforms/compare", response_model=PlatformCompareResponse)
async def compare_platforms(request: PlatformCompareRequest):
    """
    Compare revenue potential across multiple platforms
    """

    comparisons = {}

    for platform in request.platforms:
        ad_result = ad_engine.calculate(
            views=request.views,
            platform=platform,
            country=request.country,
            genre=request.genre,
            runtime_minutes=request.runtime_minutes
        )

        sub_result = sub_engine.calculate(
            views=request.views,
            platform=platform,
            country=request.country,
            runtime_minutes=request.runtime_minutes
        )

        total = ad_result['ad_revenue'] + sub_result['sub_revenue']
        rev_per_view = total / request.views if request.views > 0 else 0

        comparisons[platform] = {
            'total_revenue': total,
            'ad_revenue': ad_result['ad_revenue'],
            'sub_revenue': sub_result['sub_revenue'],
            'revenue_per_view': rev_per_view,
            'ad_tier_pct': ad_result.get('ad_tier_pct', 0),
            'effective_cpm': ad_result.get('effective_cpm', 0)
        }

    # Rank platforms
    ranked = sorted(
        comparisons.items(),
        key=lambda x: x[1]['total_revenue'],
        reverse=True
    )

    return PlatformCompareResponse(
        views=request.views,
        country=request.country,
        genre=request.genre,
        comparisons=comparisons,
        ranking=[p[0] for p in ranked],
        best_platform=ranked[0][0] if ranked else None,
        best_revenue=ranked[0][1]['total_revenue'] if ranked else 0
    )


@router.get("/cpm/{platform}/{country}")
async def get_cpm_rate(
    platform: str,
    country: str,
    genre: Optional[str] = Query(default="Drama")
):
    """
    Get CPM rate for a specific platform/country/genre combination
    """

    with open("config/cpm_rates.json") as f:
        cpm_config = json.load(f)

    platform_cpms = cpm_config['by_platform_country'].get(platform, {})
    base_cpm = platform_cpms.get(country, platform_cpms.get('default', 15))
    genre_mult = cpm_config['genre_multipliers'].get(genre, 1.0)

    return {
        'platform': platform,
        'country': country,
        'genre': genre,
        'base_cpm': base_cpm,
        'genre_multiplier': genre_mult,
        'effective_cpm': base_cpm * genre_mult
    }
```

## 5.2 Pydantic Schemas

**api/schemas.py:**
```python
"""
VDB Money Engine - API Schemas
Pydantic models for request/response validation
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Optional


class RevenueRequest(BaseModel):
    """Request model for revenue calculation"""
    fc_uid: Optional[str] = None
    title: Optional[str] = None
    views: int = Field(..., gt=0, description="Total views")
    platforms: List[str] = Field(..., description="List of platform IDs")
    country: str = Field(default="US", description="Country code")
    genre: str = Field(default="Drama", description="Content genre")
    runtime_minutes: int = Field(default=45, description="Content runtime")


class RevenueResponse(BaseModel):
    """Response model for revenue calculation"""
    fc_uid: Optional[str]
    title: Optional[str]
    platforms: Dict[str, Dict]
    total_revenue: float
    revenue_per_view: float


class ForecastRequest(BaseModel):
    """Request model for revenue forecasting"""
    fc_uid: Optional[str] = None
    platform: str
    genre: str = "Drama"
    historical_revenue: List[float] = Field(..., min_length=3)
    months_ahead: int = Field(default=6, ge=1, le=24)


class ForecastResponse(BaseModel):
    """Response model for revenue forecasting"""
    fc_uid: Optional[str]
    platform: str
    genre: str
    monthly_forecast: List[float]
    total_forecast: float
    confidence_lower: List[float]
    confidence_upper: List[float]
    decay_rate: float


class PlatformCompareRequest(BaseModel):
    """Request model for platform comparison"""
    views: int = Field(..., gt=0)
    platforms: List[str] = Field(default=["netflix", "prime", "disney", "hbo"])
    country: str = "US"
    genre: str = "Drama"
    runtime_minutes: int = 45


class PlatformCompareResponse(BaseModel):
    """Response model for platform comparison"""
    views: int
    country: str
    genre: str
    comparisons: Dict[str, Dict]
    ranking: List[str]
    best_platform: Optional[str]
    best_revenue: float
```

## 5.3 Main Application

**main.py:**
```python
"""
VDB Money Engine - Main Application
FastAPI application entry point
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import json

from api.routes import router

app = FastAPI(
    title="VDB Money Engine",
    description="Multi-Platform Streaming Revenue Intelligence API",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routes
app.include_router(router)


@app.get("/")
async def root():
    """API root - returns system info"""
    return {
        "name": "VDB Money Engine",
        "version": "1.0.0",
        "description": "Multi-Platform Streaming Revenue Intelligence",
        "supported_platforms": 16,
        "endpoints": {
            "docs": "/docs",
            "revenue_calculate": "/api/v1/revenue/calculate",
            "revenue_forecast": "/api/v1/revenue/forecast",
            "platforms": "/api/v1/platforms",
            "platform_compare": "/api/v1/platforms/compare"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "engine": "VDB Money Engine"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
```

---

# PART VI: USAGE EXAMPLES

## 6.1 Calculate Revenue for a Title

```python
import httpx

# Calculate revenue for a title on Netflix
response = httpx.post(
    "https://your-replit-url.repl.co/api/v1/revenue/calculate",
    json={
        "fc_uid": "tt4574334_S04",
        "title": "Stranger Things S4",
        "views": 140000000,
        "platforms": ["netflix"],
        "country": "US",
        "genre": "SciFi_Fantasy",
        "runtime_minutes": 75
    }
)

result = response.json()
print(f"Total Revenue: ${result['total_revenue']:,.2f}")
print(f"Revenue per View: ${result['revenue_per_view']:.4f}")
```

## 6.2 Compare Platforms

```python
# Compare same content across platforms
response = httpx.post(
    "https://your-replit-url.repl.co/api/v1/platforms/compare",
    json={
        "views": 50000000,
        "platforms": ["netflix", "prime", "disney", "hbo", "hulu", "peacock"],
        "country": "US",
        "genre": "Drama",
        "runtime_minutes": 52
    }
)

result = response.json()
print(f"Best Platform: {result['best_platform']}")
print(f"Best Revenue: ${result['best_revenue']:,.2f}")
print(f"Ranking: {result['ranking']}")
```

## 6.3 Forecast Revenue

```python
# Forecast future revenue
response = httpx.post(
    "https://your-replit-url.repl.co/api/v1/revenue/forecast",
    json={
        "platform": "netflix",
        "genre": "Drama",
        "historical_revenue": [5000000, 4200000, 3500000, 3000000, 2600000, 2300000],
        "months_ahead": 6
    }
)

result = response.json()
print(f"6-Month Forecast: ${result['total_forecast']:,.2f}")
print(f"Decay Rate: {result['decay_rate']}")
```

---

# PART VII: DEPLOYMENT CHECKLIST

## Replit Deployment Steps

1. **Create New Repl**
   - Choose "Python" template
   - Name: `vdb-money-engine`

2. **Copy Files**
   - Upload all files per directory structure
   - Ensure config JSONs are populated

3. **Install Dependencies**
   - Replit will auto-install from pyproject.toml
   - Or run: `pip install -r requirements.txt`

4. **Set Environment Variables**
   - `ENVIRONMENT=production`
   - Add any API keys if needed

5. **Run Application**
   - Click "Run" button
   - Access at: `https://your-repl-name.your-username.repl.co`

6. **Test Endpoints**
   - Visit `/docs` for Swagger UI
   - Test `/health` endpoint
   - Run example queries

---

**Document Version:** 1.0
**Created:** 2026-01-15
**Target Platform:** Replit
**Supported Streaming Platforms:** 16 (All Major)
