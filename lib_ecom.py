import pandas as pd
import numpy as np
import random

# ============================================================
# LEVEL SYSTEM
# ============================================================
LEVEL_TIERS = [
    {
        "level": 1,
        "name": "Garage Reseller",
        "xp_required": 0,
        "xp_next": 500,
        "unlocks": ["Buy & sell catalog products", "Basic inventory management"],
        "emoji": "🏠",
        "color": "#64748b",
    },
    {
        "level": 2,
        "name": "Market Analyst",
        "xp_required": 500,
        "xp_next": 2000,
        "unlocks": ["Opportunity Scores revealed", "Best Seller badges", "Category analytics charts"],
        "emoji": "📊",
        "color": "#0284c7",
    },
    {
        "level": 3,
        "name": "Product Shark",
        "xp_required": 2000,
        "xp_next": 5000,
        "unlocks": ["AI Demand Simulator", "Batch price editor", "Trend forecasting"],
        "emoji": "🦈",
        "color": "#7c3aed",
    },
    {
        "level": 4,
        "name": "E-Com Tycoon",
        "xp_required": 5000,
        "xp_next": None,
        "unlocks": ["Bulk supplier discounts (30% off wholesale)", "Advanced stock options", "All features unlocked"],
        "emoji": "💰",
        "color": "#d97706",
    },
]


def calculate_user_level(xp: int) -> dict:
    current = LEVEL_TIERS[0]
    for tier in LEVEL_TIERS:
        if xp >= tier["xp_required"]:
            current = tier

    idx = next(i for i, t in enumerate(LEVEL_TIERS) if t["level"] == current["level"])
    next_tier = LEVEL_TIERS[idx + 1] if idx < len(LEVEL_TIERS) - 1 else None

    if next_tier:
        xp_in_level = xp - current["xp_required"]
        xp_needed = next_tier["xp_required"] - current["xp_required"]
        progress_pct = min(100, int(100 * xp_in_level / xp_needed))
        xp_to_next = next_tier["xp_required"] - xp
    else:
        progress_pct = 100
        xp_to_next = 0

    return {
        "level": current["level"],
        "name": current["name"],
        "emoji": current["emoji"],
        "color": current["color"],
        "unlocks": current["unlocks"],
        "xp_required": current["xp_required"],
        "xp_next": current.get("xp_next"),
        "progress_pct": progress_pct,
        "xp_to_next": xp_to_next,
        "next_name": next_tier["name"] if next_tier else None,
        "next_emoji": next_tier["emoji"] if next_tier else None,
    }


# ============================================================
# DATA LOADING
# ============================================================
def load_sourcing_catalog(file_path: str = "amazon_products.csv") -> pd.DataFrame:
    df = pd.read_csv(file_path)

    numeric_cols = ["stars", "reviews", "price", "listPrice", "boughtInLastMonth", "est_monthly_revenue"]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df["title"] = df["title"].astype(str).str.strip() if "title" in df.columns else "Unknown Product"
    df["category"] = df["category"].astype(str).str.strip() if "category" in df.columns else "Uncategorized"

    if "asin" not in df.columns:
        df["asin"] = df.index.astype(str)
    else:
        df["asin"] = df["asin"].astype(str)

    if "productURL" not in df.columns:
        df["productURL"] = "#"
    else:
        df["productURL"] = df["productURL"].fillna("#")

    if "isBestSeller" in df.columns:
        df["isBestSeller"] = df["isBestSeller"].astype(str).str.lower().isin(["true", "1", "yes"])
    else:
        df["isBestSeller"] = False

    # Wholesale cost: 50% of retail, minimum $5
    df["wholesale_cost"] = np.maximum(5.0, df["price"] * 0.50).round(2)

    # Discount percentage for opportunity scoring
    if "listPrice" in df.columns:
        df["discount_pct"] = np.where(
            (df["listPrice"] > df["price"]) & (df["listPrice"] > 0),
            (df["listPrice"] - df["price"]) / df["listPrice"],
            0.0,
        )
    else:
        df["discount_pct"] = 0.0

    df["est_monthly_revenue"] = (df["price"] * df["boughtInLastMonth"]).round(2)

    # Hidden opportunity score (drives sales simulation — never shown to player directly)
    rating_score = np.where(df["stars"] >= 4.0, 1.0, df["stars"] / 4.0)
    discount_score = np.clip(df["discount_pct"] / 0.50, 0, 1.0)
    review_score = np.log1p(df["reviews"]).rank(pct=True).fillna(0)
    sales_percentile = df["boughtInLastMonth"].rank(pct=True).fillna(0)
    low_sales_score = 1.0 - sales_percentile

    df["opportunity_score"] = np.round(
        100 * (0.25 * rating_score + 0.25 * discount_score + 0.25 * review_score + 0.25 * low_sales_score), 1
    )

    # Drop products with no price
    df = df[df["price"] > 0].copy().reset_index(drop=True)
    return df


# ============================================================
# SALES SIMULATION — 3 Buyer Persona Model
# ============================================================
def simulate_item_sales_for_turn(item: dict, category_trend_multiplier: float = 1.0) -> int:
    """
    Simulates units sold in one game turn.
    Uses 3 AI buyer personas + Poisson distribution.
    The hidden opportunity_score drives base demand — never exposed to the player.
    """
    # Base demand derived from hidden opportunity score
    base_lambda = (item["opportunity_score"] / 100.0) * 4.5  # 0–4.5 units base

    # Persona 1: Bargain Hunters (25% of market)
    # Like low markup over wholesale — high margin hurts appeal
    margin_ratio = (item["retail_price"] - item["wholesale_cost"]) / max(item["wholesale_cost"], 1.0)
    bargain_appeal = max(0.0, 1.6 - margin_ratio)
    bargain_lambda = base_lambda * 0.25 * bargain_appeal

    # Persona 2: Quality Seekers (40% of market)
    # Love high star ratings and large review counts
    quality_score = (item["stars"] / 5.0) * min(1.0, np.log1p(item["reviews"]) / 8.0)
    quality_lambda = base_lambda * 0.40 * (0.4 + quality_score)

    # Persona 3: Impulse Shoppers (35% of market)
    # Driven by marketing spend and viral trends
    marketing_boost = min(1.8, item["marketing_budget"] / 25.0)
    impulse_lambda = base_lambda * 0.35 * (0.2 + marketing_boost)

    total_lambda = (bargain_lambda + quality_lambda + impulse_lambda) * category_trend_multiplier
    units_sold = int(np.random.poisson(max(0.01, total_lambda)))
    return min(units_sold, item["qty"])


# ============================================================
# RANDOM EVENT ENGINE
# ============================================================
EVENT_TEMPLATES = [
    {
        "headline": "🔥 Viral TikTok challenge spikes {cat} demand by +{pct}%!",
        "multiplier_range": (1.35, 1.65),
        "turns": 3,
        "positive": True,
    },
    {
        "headline": "📱 Mega-influencer unboxing video sends {cat} sales soaring +{pct}%!",
        "multiplier_range": (1.25, 1.55),
        "turns": 2,
        "positive": True,
    },
    {
        "headline": "🎮 Gaming tournament hype drives {cat} spending up +{pct}%!",
        "multiplier_range": (1.30, 1.55),
        "turns": 3,
        "positive": True,
    },
    {
        "headline": "🌟 Celebrity spotted using {cat} product — demand surges +{pct}%!",
        "multiplier_range": (1.40, 1.75),
        "turns": 2,
        "positive": True,
    },
    {
        "headline": "📺 Hit Netflix show features {cat} items — +{pct}% spike overnight!",
        "multiplier_range": (1.30, 1.60),
        "turns": 3,
        "positive": True,
    },
    {
        "headline": "🎉 Holiday season kicks in — {cat} demand jumps +{pct}%!",
        "multiplier_range": (1.20, 1.45),
        "turns": 4,
        "positive": True,
    },
    {
        "headline": "😱 Supply chain crunch makes {cat} scarce — demand spikes +{pct}%!",
        "multiplier_range": (1.50, 2.00),
        "turns": 2,
        "positive": True,
    },
    {
        "headline": "💪 Nationwide fitness craze sends {cat} demand up +{pct}%!",
        "multiplier_range": (1.20, 1.45),
        "turns": 3,
        "positive": True,
    },
    {
        "headline": "📉 Market saturation hits {cat} — demand drops -{pct}% this week.",
        "multiplier_range": (0.55, 0.80),
        "turns": 2,
        "positive": False,
    },
    {
        "headline": "🔕 Competitor mega-sale floods {cat} market — your demand falls -{pct}%.",
        "multiplier_range": (0.60, 0.85),
        "turns": 2,
        "positive": False,
    },
    {
        "headline": "🚀 Back-to-school season boosts {cat} by +{pct}%!",
        "multiplier_range": (1.25, 1.50),
        "turns": 3,
        "positive": True,
    },
    {
        "headline": "🌊 Trend wave: {cat} goes mainstream — +{pct}% demand surge!",
        "multiplier_range": (1.30, 1.60),
        "turns": 2,
        "positive": True,
    },
]


def generate_random_event(categories: list) -> dict | None:
    if not categories:
        return None
    template = random.choice(EVENT_TEMPLATES)
    category = random.choice(categories)
    m_min, m_max = template["multiplier_range"]
    multiplier = round(random.uniform(m_min, m_max), 2)
    pct = int(abs(multiplier - 1.0) * 100)
    headline = template["headline"].format(cat=category, pct=pct)

    return {
        "headline": headline,
        "category": category,
        "multiplier": multiplier,
        "turns": template["turns"],
        "positive": template["positive"],
    }
