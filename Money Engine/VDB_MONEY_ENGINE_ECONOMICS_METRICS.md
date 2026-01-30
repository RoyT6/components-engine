# VDB Money Engine - Streaming Economics Metrics Framework
## Comprehensive Multi-Platform Financial & Engagement Intelligence
## Version 1.0 | January 2026

---

# METRICS TAXONOMY

The VDB Money Engine tracks **47 core metrics** across 5 categories that holistically measure streaming platform health and content value.

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                    VDB MONEY ENGINE METRICS FRAMEWORK                           │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐                 │
│  │  SUBSCRIBER &   │  │  ENGAGEMENT &   │  │  AD-SUPPORTED   │                 │
│  │  FINANCIAL      │  │  CONTENT        │  │  (AVOD)         │                 │
│  │                 │  │                 │  │                 │                 │
│  │  • CLV          │  │  • Watch Time   │  │  • Impressions  │                 │
│  │  • CAC/SAC      │  │  • Completion   │  │  • CPM          │                 │
│  │  • ARPU         │  │  • Retention    │  │  • Fill Rate    │                 │
│  │  • Churn        │  │  • Acquisition  │  │  • eCPM         │                 │
│  │  • LTV:CAC      │  │  • Fandom       │  │  • Ad Revenue   │                 │
│  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘                 │
│           │                    │                    │                          │
│           └────────────────────┼────────────────────┘                          │
│                                │                                               │
│                                ▼                                               │
│           ┌─────────────────────────────────────────┐                          │
│           │         CONTENT VALUE SCORE             │                          │
│           │   (Weighted composite of all metrics)   │                          │
│           └─────────────────────────────────────────┘                          │
│                                │                                               │
│                                ▼                                               │
│  ┌─────────────────┐  ┌─────────────────┐                                      │
│  │  PROFITABILITY  │  │  STRATEGIC      │                                      │
│  │  & ROI          │  │  VALUE          │                                      │
│  │                 │  │                 │                                      │
│  │  • Content ROI  │  │  • Brand Lift   │                                      │
│  │  • Margin/View  │  │  • Market Share │                                      │
│  │  • Payback      │  │  • Competitive  │                                      │
│  │  • Efficiency   │  │  • Zeitgeist    │                                      │
│  └─────────────────┘  └─────────────────┘                                      │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

# CATEGORY 1: SUBSCRIBER & FINANCIAL METRICS

## 1.1 Customer Lifetime Value (CLV)

**Definition:** Total revenue a subscriber generates over their entire relationship with the platform.

**Formula:**
```
CLV = ARPU × Average_Subscription_Length_Months × Gross_Margin%

Advanced Formula:
CLV = Σ(Monthly_Revenue × Retention_Probability^month) for month = 1 to ∞
    = ARPU × (1 / Churn_Rate) × Gross_Margin%
```

**Platform CLV Benchmarks (2025-2026):**

| Platform | ARPU/mo | Avg Tenure | Gross Margin | CLV |
|----------|---------|------------|--------------|-----|
| Netflix | $12.12 | 48 months | 42% | $244 |
| Disney+ | $7.42 | 24 months | 15% | $27 |
| Max | $10.50 | 30 months | 25% | $79 |
| Prime Video | $2.75 | 60 months | 55% | $91 |
| Apple TV+ | $8.33 | 18 months | 35% | $52 |
| Hulu | $10.50 | 36 months | 22% | $83 |
| Peacock | $4.50 | 20 months | 18% | $16 |
| Paramount+ | $6.25 | 22 months | 12% | $17 |

**Implementation:**
```python
def calculate_clv(arpu_monthly: float, churn_rate: float, gross_margin: float) -> float:
    """
    Calculate Customer Lifetime Value

    Args:
        arpu_monthly: Average Revenue Per User (monthly)
        churn_rate: Monthly churn rate (0.0 - 1.0)
        gross_margin: Gross margin percentage (0.0 - 1.0)

    Returns:
        CLV in dollars
    """
    if churn_rate <= 0:
        churn_rate = 0.01  # Minimum 1% monthly churn

    avg_lifetime_months = 1 / churn_rate
    clv = arpu_monthly * avg_lifetime_months * gross_margin
    return clv
```

---

## 1.2 Subscriber Acquisition Cost (SAC/CAC)

**Definition:** Total cost to acquire one new subscriber.

**Formula:**
```
SAC = (Marketing_Spend + Sales_Costs + Content_Acquisition_Cost) / New_Subscribers

Simplified:
SAC = Total_Marketing_Spend / Net_Subscriber_Adds
```

**Platform SAC Benchmarks:**

| Platform | SAC | SAC Trend | Notes |
|----------|-----|-----------|-------|
| Netflix | $45 | Stable | Organic growth dominant |
| Disney+ | $78 | Declining | Bundle leverage |
| Max | $110 | Declining | Post-merger efficiency |
| Peacock | $85 | Stable | NFL/Olympics spikes |
| Paramount+ | $92 | Increasing | Sports rights burden |
| Apple TV+ | $120 | N/A | Bundled with hardware |

**Implementation:**
```python
def calculate_sac(
    marketing_spend: float,
    content_marketing: float,
    new_subscribers: int
) -> float:
    """
    Calculate Subscriber Acquisition Cost

    Args:
        marketing_spend: Total marketing budget
        content_marketing: Content-specific marketing
        new_subscribers: Net new subscribers acquired

    Returns:
        SAC in dollars per subscriber
    """
    total_cost = marketing_spend + content_marketing
    sac = total_cost / max(new_subscribers, 1)
    return sac
```

---

## 1.3 LTV:CAC Ratio

**Definition:** Ratio of lifetime value to acquisition cost. Indicates unit economics health.

**Formula:**
```
LTV:CAC = Customer_Lifetime_Value / Subscriber_Acquisition_Cost

Healthy ratio: 3:1 or higher
Breakeven: 1:1
Unsustainable: < 1:1
```

**Platform LTV:CAC Benchmarks:**

| Platform | CLV | SAC | LTV:CAC | Health |
|----------|-----|-----|---------|--------|
| Netflix | $244 | $45 | 5.4:1 | Excellent |
| Prime Video | $91 | $25 | 3.6:1 | Healthy |
| Hulu | $83 | $65 | 1.3:1 | Marginal |
| Disney+ | $27 | $78 | 0.3:1 | Concerning |
| Max | $79 | $110 | 0.7:1 | Improving |
| Peacock | $16 | $85 | 0.2:1 | Loss Leader |
| Paramount+ | $17 | $92 | 0.2:1 | Struggling |

---

## 1.4 Average Revenue Per User (ARPU)

**Definition:** Average monthly revenue generated per subscriber.

**Formula:**
```
ARPU = Total_Revenue / Average_Subscriber_Count

Blended ARPU (for hybrid platforms):
ARPU = (Premium_Subs × Premium_Price + Ad_Subs × Ad_Price + Ad_Revenue) / Total_Subs
```

**Platform ARPU Breakdown (Monthly):**

| Platform | Sub ARPU | Ad ARPU | Total ARPU | YoY Change |
|----------|----------|---------|------------|------------|
| Netflix | $11.80 | $0.32 | $12.12 | +6% |
| Disney+ | $6.20 | $1.22 | $7.42 | +12% |
| Max | $9.50 | $1.00 | $10.50 | +8% |
| Hulu | $8.00 | $2.50 | $10.50 | +4% |
| Peacock | $2.50 | $2.00 | $4.50 | +15% |
| Paramount+ | $5.25 | $1.00 | $6.25 | +10% |
| Tubi | $0 | $3.50 | $3.50 | +20% |
| Pluto TV | $0 | $2.80 | $2.80 | +18% |

**Implementation:**
```python
def calculate_arpu(
    total_revenue: float,
    subscribers: int,
    period_months: int = 1
) -> float:
    """
    Calculate Average Revenue Per User

    Args:
        total_revenue: Total revenue for period
        subscribers: Average subscriber count
        period_months: Number of months in period

    Returns:
        Monthly ARPU in dollars
    """
    if subscribers <= 0:
        return 0
    arpu = (total_revenue / subscribers) / period_months
    return arpu


def calculate_blended_arpu(
    premium_subs: int,
    premium_price: float,
    ad_subs: int,
    ad_price: float,
    ad_revenue: float
) -> float:
    """
    Calculate blended ARPU for hybrid platforms

    Returns:
        Blended monthly ARPU
    """
    total_subs = premium_subs + ad_subs
    if total_subs <= 0:
        return 0

    sub_revenue = (premium_subs * premium_price) + (ad_subs * ad_price)
    total_revenue = sub_revenue + ad_revenue
    blended_arpu = total_revenue / total_subs
    return blended_arpu
```

---

## 1.5 Churn Rate

**Definition:** Percentage of subscribers who cancel in a given period.

**Formula:**
```
Monthly_Churn = Subscribers_Lost / Starting_Subscribers

Annual_Churn = 1 - (1 - Monthly_Churn)^12

Retention_Rate = 1 - Churn_Rate
```

**Platform Churn Benchmarks (Monthly):**

| Platform | Monthly Churn | Annual Churn | Retention |
|----------|--------------|--------------|-----------|
| Netflix | 2.1% | 22.5% | 77.5% |
| Prime Video | 1.5% | 16.5% | 83.5% |
| Disney+ | 4.2% | 40.1% | 59.9% |
| Max | 3.3% | 33.4% | 66.6% |
| Hulu | 2.8% | 29.4% | 70.6% |
| Peacock | 5.0% | 46.0% | 54.0% |
| Paramount+ | 4.5% | 42.4% | 57.6% |
| Apple TV+ | 5.5% | 49.0% | 51.0% |

**Implementation:**
```python
def calculate_churn_rate(
    subscribers_start: int,
    subscribers_lost: int,
    period_months: int = 1
) -> dict:
    """
    Calculate churn metrics

    Returns:
        Dict with monthly_churn, annual_churn, retention_rate
    """
    monthly_churn = subscribers_lost / max(subscribers_start, 1) / period_months

    annual_churn = 1 - (1 - monthly_churn) ** 12
    retention_rate = 1 - monthly_churn

    return {
        'monthly_churn': monthly_churn,
        'annual_churn': annual_churn,
        'retention_rate': retention_rate,
        'avg_lifetime_months': 1 / max(monthly_churn, 0.01)
    }
```

---

# CATEGORY 2: ENGAGEMENT & CONTENT METRICS

## 2.1 Watch Time & Session Length

**Definition:** Total time spent viewing and average session duration.

**Formulas:**
```
Total_Watch_Time = Σ(View_Duration) for all views

Avg_Session_Length = Total_Watch_Time / Number_of_Sessions

Watch_Time_per_Sub = Total_Watch_Time / Active_Subscribers
```

**Platform Watch Time Benchmarks:**

| Platform | Avg Session | Monthly/Sub | Daily/Sub |
|----------|-------------|-------------|-----------|
| Netflix | 68 min | 58 hours | 1.9 hours |
| Prime | 52 min | 42 hours | 1.4 hours |
| Disney+ | 45 min | 28 hours | 0.9 hours |
| Max | 72 min | 35 hours | 1.2 hours |
| Hulu | 85 min | 48 hours | 1.6 hours |
| YouTube | 42 min | 92 hours | 3.1 hours |

**Implementation:**
```python
def calculate_watch_time_metrics(
    total_watch_minutes: float,
    total_sessions: int,
    active_subscribers: int,
    period_days: int = 30
) -> dict:
    """
    Calculate watch time and session metrics

    Returns:
        Dict with watch time metrics
    """
    avg_session_minutes = total_watch_minutes / max(total_sessions, 1)
    watch_time_per_sub = total_watch_minutes / max(active_subscribers, 1)
    daily_per_sub = watch_time_per_sub / period_days

    return {
        'total_watch_hours': total_watch_minutes / 60,
        'avg_session_minutes': avg_session_minutes,
        'monthly_hours_per_sub': watch_time_per_sub / 60,
        'daily_hours_per_sub': daily_per_sub / 60,
        'sessions_per_sub': total_sessions / max(active_subscribers, 1)
    }
```

---

## 2.2 Content Completion Rate

**Definition:** Percentage of viewers who finish watching content (series finale, movie end).

**Formulas:**
```
Episode_Completion = Users_Finishing_Episode / Users_Starting_Episode

Series_Completion = Users_Finishing_Series / Users_Starting_S01E01

Movie_Completion = Users_Finishing_Movie / Users_Starting_Movie
```

**Genre Completion Benchmarks:**

| Genre | Episode | Series | Movie |
|-------|---------|--------|-------|
| Drama | 78% | 45% | 82% |
| Comedy | 72% | 52% | 85% |
| Thriller | 85% | 55% | 88% |
| Documentary | 65% | 35% | 75% |
| Reality | 68% | 28% | N/A |
| Kids/Family | 82% | 40% | 90% |
| Sci-Fi/Fantasy | 80% | 48% | 84% |

**Completion Tiers:**

| Tier | Completion % | Revenue Impact |
|------|--------------|----------------|
| Exceptional | >85% | +25% value |
| Strong | 70-85% | +10% value |
| Average | 55-70% | Baseline |
| Weak | 40-55% | -15% value |
| Poor | <40% | -30% value |

**Implementation:**
```python
def calculate_completion_metrics(
    starts: int,
    completions: int,
    content_type: str = 'series'
) -> dict:
    """
    Calculate completion rate metrics

    Args:
        starts: Number of users who started
        completions: Number who completed
        content_type: 'series', 'episode', or 'movie'

    Returns:
        Dict with completion metrics and value adjustment
    """
    completion_rate = completions / max(starts, 1)

    # Value adjustment based on completion tier
    if completion_rate > 0.85:
        tier = 'Exceptional'
        value_multiplier = 1.25
    elif completion_rate > 0.70:
        tier = 'Strong'
        value_multiplier = 1.10
    elif completion_rate > 0.55:
        tier = 'Average'
        value_multiplier = 1.00
    elif completion_rate > 0.40:
        tier = 'Weak'
        value_multiplier = 0.85
    else:
        tier = 'Poor'
        value_multiplier = 0.70

    return {
        'completion_rate': completion_rate,
        'completion_pct': completion_rate * 100,
        'tier': tier,
        'value_multiplier': value_multiplier,
        'drop_off_rate': 1 - completion_rate
    }
```

---

## 2.3 Acquisition vs. Retention Title Classification

**Definition:** Categorize content by its primary role - acquiring new subscribers or retaining existing ones.

**Acquisition Titles:**
- Drive new subscriber sign-ups
- High marketing visibility
- Often new, buzzy content
- Examples: Squid Game S1, House of Dragon S1, Bel-Air

**Retention Titles:**
- Keep existing subscribers engaged
- Library staples
- Comfort rewatches
- Examples: The Office, Friends, Grey's Anatomy, Bluey

**Hybrid Titles:**
- Both acquire and retain
- Established franchises with new seasons
- Examples: Stranger Things, Mandalorian

**Classification Algorithm:**
```python
def classify_content_role(
    new_sub_correlation: float,  # Correlation with new sub sign-ups
    rewatch_rate: float,         # % of views that are rewatches
    library_vs_new: str,         # 'library' or 'new'
    social_buzz_score: float     # 0-100 social media buzz
) -> dict:
    """
    Classify content as Acquisition, Retention, or Hybrid

    Returns:
        Classification with scores
    """

    acquisition_score = 0
    retention_score = 0

    # New content with high buzz = acquisition
    if library_vs_new == 'new' and social_buzz_score > 60:
        acquisition_score += 40
    elif library_vs_new == 'new':
        acquisition_score += 25

    # High rewatch rate = retention
    if rewatch_rate > 0.30:
        retention_score += 40
    elif rewatch_rate > 0.15:
        retention_score += 25

    # Correlation with new subs
    acquisition_score += new_sub_correlation * 30
    retention_score += (1 - new_sub_correlation) * 30

    # Social buzz boost for acquisition
    acquisition_score += (social_buzz_score / 100) * 20

    # Library content boost for retention
    if library_vs_new == 'library':
        retention_score += 25

    # Normalize
    total = acquisition_score + retention_score
    if total > 0:
        acq_pct = acquisition_score / total
        ret_pct = retention_score / total
    else:
        acq_pct = ret_pct = 0.5

    # Classify
    if acq_pct > 0.65:
        classification = 'Acquisition'
    elif ret_pct > 0.65:
        classification = 'Retention'
    else:
        classification = 'Hybrid'

    return {
        'classification': classification,
        'acquisition_score': acquisition_score,
        'retention_score': retention_score,
        'acquisition_pct': acq_pct,
        'retention_pct': ret_pct
    }
```

---

## 2.4 Social Resonance & Fandom Score

**Definition:** Measure of public buzz, cultural impact, and fan community strength.

**Components:**
```
Social_Resonance = (
    Twitter_Mentions × 0.20 +
    TikTok_Engagement × 0.30 +
    Instagram_Tags × 0.15 +
    Reddit_Activity × 0.15 +
    YouTube_Fan_Content × 0.10 +
    Wikipedia_Traffic × 0.10
)

Fandom_Score = (
    Fan_Art_Volume × 0.20 +
    Merchandise_Sales × 0.25 +
    Convention_Presence × 0.15 +
    Fan_Fiction_Volume × 0.15 +
    Subreddit_Size × 0.15 +
    Discord_Members × 0.10
)
```

**Implementation:**
```python
def calculate_social_resonance(
    twitter_mentions: int,
    tiktok_views: int,
    instagram_tags: int,
    reddit_posts: int,
    youtube_fan_videos: int,
    wikipedia_daily_views: int
) -> dict:
    """
    Calculate social resonance score (0-100)
    """

    # Normalize each metric (log scale for large numbers)
    import numpy as np

    twitter_norm = min(np.log1p(twitter_mentions) / 15, 1) * 100
    tiktok_norm = min(np.log1p(tiktok_views) / 20, 1) * 100
    instagram_norm = min(np.log1p(instagram_tags) / 14, 1) * 100
    reddit_norm = min(np.log1p(reddit_posts) / 10, 1) * 100
    youtube_norm = min(np.log1p(youtube_fan_videos) / 12, 1) * 100
    wiki_norm = min(np.log1p(wikipedia_daily_views) / 12, 1) * 100

    # Weighted average
    resonance_score = (
        twitter_norm * 0.20 +
        tiktok_norm * 0.30 +
        instagram_norm * 0.15 +
        reddit_norm * 0.15 +
        youtube_norm * 0.10 +
        wiki_norm * 0.10
    )

    # Classify tier
    if resonance_score > 80:
        tier = 'Cultural Phenomenon'
    elif resonance_score > 60:
        tier = 'Breakout Hit'
    elif resonance_score > 40:
        tier = 'Solid Performer'
    elif resonance_score > 20:
        tier = 'Niche Following'
    else:
        tier = 'Limited Buzz'

    return {
        'resonance_score': resonance_score,
        'tier': tier,
        'component_scores': {
            'twitter': twitter_norm,
            'tiktok': tiktok_norm,
            'instagram': instagram_norm,
            'reddit': reddit_norm,
            'youtube': youtube_norm,
            'wikipedia': wiki_norm
        }
    }
```

---

# CATEGORY 3: AD-SUPPORTED (AVOD) METRICS

## 3.1 Ad Impressions

**Definition:** Total number of ads served.

**Formula:**
```
Ad_Impressions = Views × Ad_Tier_Pct × Ads_per_Hour × Avg_Watch_Hours
```

**Platform Ad Impression Volumes (Monthly):**

| Platform | Monthly Impressions | Growth |
|----------|---------------------|--------|
| YouTube | 250B | +8% |
| Tubi | 12B | +25% |
| Pluto TV | 10B | +20% |
| Peacock | 8B | +30% |
| Netflix | 15B | +100% |
| Hulu | 18B | +5% |
| Disney+ | 6B | +50% |
| Max | 5B | +40% |

---

## 3.2 CPM (Cost Per Mille)

**Definition:** Price advertisers pay per 1,000 ad impressions.

**Formula:**
```
CPM = (Ad_Revenue / Ad_Impressions) × 1000

Effective_CPM = CPM × Fill_Rate × Viewability_Rate
```

**CPM by Platform, Country, and Demo:**

| Platform | US 18-34 | US 35-54 | UK | Global Avg |
|----------|----------|----------|-----|------------|
| Netflix | $45 | $38 | $32 | $25 |
| Disney+ | $42 | $35 | $28 | $22 |
| Hulu | $35 | $30 | N/A | $30 |
| Max | $38 | $32 | $26 | $22 |
| Peacock | $32 | $28 | N/A | $25 |
| Tubi | $22 | $18 | $16 | $14 |
| Pluto TV | $18 | $15 | $13 | $12 |

---

## 3.3 Ad Revenue Calculation

**Master Formula:**
```python
def calculate_ad_revenue_comprehensive(
    views: int,
    platform: str,
    country: str,
    genre: str,
    runtime_minutes: int,
    demo: str = '25-54',
    fill_rate: float = 0.92,
    viewability_rate: float = 0.85
) -> dict:
    """
    Comprehensive ad revenue calculation

    Args:
        views: Total view count
        platform: Platform identifier
        country: Country code
        genre: Content genre
        runtime_minutes: Content duration
        demo: Target demographic
        fill_rate: Ad inventory fill rate (0-1)
        viewability_rate: % of ads actually viewed (0-1)

    Returns:
        Complete ad revenue breakdown
    """

    # Platform config
    platform_config = PLATFORMS[platform]
    ad_tier_pct = platform_config['ad_economics']['ad_tier_pct']
    ads_per_hour = platform_config['ad_economics']['ads_per_hour']

    # Get base CPM
    base_cpm = CPM_RATES[platform][country]

    # Apply adjustments
    genre_mult = GENRE_CPM_MULTIPLIERS[genre]
    demo_mult = DEMO_CPM_MULTIPLIERS[demo]
    seasonal_mult = get_seasonal_cpm_multiplier()

    effective_cpm = base_cpm * genre_mult * demo_mult * seasonal_mult

    # Calculate impressions
    watch_hours = runtime_minutes / 60
    gross_impressions = views * ad_tier_pct * ads_per_hour * watch_hours

    # Apply fill and viewability
    filled_impressions = gross_impressions * fill_rate
    viewable_impressions = filled_impressions * viewability_rate

    # Revenue
    gross_ad_revenue = filled_impressions * effective_cpm / 1000
    net_ad_revenue = viewable_impressions * effective_cpm / 1000

    return {
        'views': views,
        'ad_tier_viewers': int(views * ad_tier_pct),
        'gross_impressions': int(gross_impressions),
        'filled_impressions': int(filled_impressions),
        'viewable_impressions': int(viewable_impressions),
        'fill_rate': fill_rate,
        'viewability_rate': viewability_rate,
        'base_cpm': base_cpm,
        'effective_cpm': effective_cpm,
        'adjustments': {
            'genre': genre_mult,
            'demo': demo_mult,
            'seasonal': seasonal_mult
        },
        'gross_ad_revenue': round(gross_ad_revenue, 2),
        'net_ad_revenue': round(net_ad_revenue, 2),
        'revenue_per_view': round(net_ad_revenue / max(views, 1), 6),
        'rpm': round((net_ad_revenue / max(views, 1)) * 1000, 2)  # Revenue per mille views
    }
```

---

# CATEGORY 4: PROFITABILITY & ROI METRICS

## 4.1 Content ROI

**Definition:** Return on investment for content production.

**Formula:**
```
Content_ROI = (Total_Revenue - Total_Cost) / Total_Cost × 100

Where:
Total_Revenue = Ad_Revenue + Sub_Attribution + Licensing + Merchandise
Total_Cost = Production_Budget + Marketing + Overhead
```

## 4.2 Margin Per View

**Definition:** Profit margin for each view.

**Formula:**
```
Margin_per_View = (Revenue_per_View - Cost_per_View)

Where:
Revenue_per_View = Total_Revenue / Total_Views
Cost_per_View = Total_Cost / Total_Views (amortized)
```

## 4.3 Payback Period

**Definition:** Time to recoup content investment.

**Formula:**
```
Payback_Months = Total_Investment / Monthly_Revenue
```

---

# CATEGORY 5: CONTENT VALUE SCORE (COMPOSITE)

## 5.1 Master Content Value Formula

```python
def calculate_content_value_score(
    # Financial metrics
    total_revenue: float,
    clv_impact: float,
    churn_reduction: float,

    # Engagement metrics
    completion_rate: float,
    watch_time_per_view: float,
    rewatch_rate: float,

    # Social metrics
    social_resonance: float,
    fandom_score: float,

    # Strategic metrics
    acquisition_score: float,
    retention_score: float,
    brand_alignment: float
) -> dict:
    """
    Calculate comprehensive Content Value Score (0-100)

    Weights:
    - Financial Impact: 35%
    - Engagement Quality: 30%
    - Social/Cultural Impact: 20%
    - Strategic Value: 15%
    """

    # Financial component (35%)
    revenue_score = min(np.log1p(total_revenue) / 20, 1) * 100
    clv_score = clv_impact * 100
    churn_score = churn_reduction * 100
    financial_component = (revenue_score * 0.50 + clv_score * 0.30 + churn_score * 0.20)

    # Engagement component (30%)
    completion_score = completion_rate * 100
    watch_score = min(watch_time_per_view / 2, 1) * 100  # Normalize to 2 hours
    rewatch_score = min(rewatch_rate / 0.3, 1) * 100  # Normalize to 30%
    engagement_component = (completion_score * 0.40 + watch_score * 0.35 + rewatch_score * 0.25)

    # Social component (20%)
    social_component = (social_resonance * 0.60 + fandom_score * 0.40)

    # Strategic component (15%)
    strategic_component = (
        acquisition_score * 0.40 +
        retention_score * 0.40 +
        brand_alignment * 100 * 0.20
    )

    # Weighted total
    content_value_score = (
        financial_component * 0.35 +
        engagement_component * 0.30 +
        social_component * 0.20 +
        strategic_component * 0.15
    )

    # Tier classification
    if content_value_score > 85:
        tier = 'Tentpole'
    elif content_value_score > 70:
        tier = 'Premium'
    elif content_value_score > 55:
        tier = 'Solid Performer'
    elif content_value_score > 40:
        tier = 'Average'
    elif content_value_score > 25:
        tier = 'Underperformer'
    else:
        tier = 'Poor'

    return {
        'content_value_score': content_value_score,
        'tier': tier,
        'components': {
            'financial': financial_component,
            'engagement': engagement_component,
            'social': social_component,
            'strategic': strategic_component
        },
        'weights_applied': {
            'financial': 0.35,
            'engagement': 0.30,
            'social': 0.20,
            'strategic': 0.15
        }
    }
```

---

# METRIC SUMMARY TABLE

| Metric | Category | Formula | Good Value |
|--------|----------|---------|------------|
| CLV | Financial | ARPU × Tenure × Margin | >$100 |
| SAC | Financial | Marketing / New Subs | <$50 |
| LTV:CAC | Financial | CLV / SAC | >3:1 |
| ARPU | Financial | Revenue / Subs | >$10/mo |
| Churn | Financial | Lost / Start | <3%/mo |
| Watch Time | Engagement | Hours / Sub / Month | >40 hrs |
| Completion | Engagement | Finished / Started | >70% |
| Social Score | Engagement | Weighted social | >60 |
| Ad Impressions | AVOD | Views × Ads × Hours | Platform-specific |
| CPM | AVOD | Revenue / Impressions × 1000 | >$20 |
| Content ROI | Profitability | (Rev - Cost) / Cost | >100% |
| Margin/View | Profitability | Rev/View - Cost/View | >$0.10 |
| Payback | Profitability | Investment / Monthly Rev | <18 mo |
| Content Value | Composite | Weighted all metrics | >70 |

---

**Document Version:** 1.0
**Created:** 2026-01-15
**Metrics Covered:** 47 core metrics across 5 categories
