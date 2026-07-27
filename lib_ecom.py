import pandas as pd
import numpy as np
import random

# ============================================================
# LEVEL SYSTEM
# ============================================================
LEVEL_TIERS = [
    {"level": 1, "name": "Garage Reseller", "xp_required": 0,    "xp_next": 500,  "emoji": "🏠", "color": "#64748b",
     "unlocks": ["Buy & sell catalog products", "Basic inventory management"]},
    {"level": 2, "name": "Market Analyst",  "xp_required": 500,  "xp_next": 2000, "emoji": "📊", "color": "#0284c7",
     "unlocks": ["Opportunity Scores revealed", "Best Seller badges", "Analytics tab"]},
    {"level": 3, "name": "Product Shark",   "xp_required": 2000, "xp_next": 5000, "emoji": "🦈", "color": "#7c3aed",
     "unlocks": ["Demand Preview tool", "Batch price editor", "Trend forecasting"]},
    {"level": 4, "name": "E-Com Tycoon",    "xp_required": 5000, "xp_next": None, "emoji": "💰", "color": "#d97706",
     "unlocks": ["30% bulk wholesale discount", "All features unlocked"]},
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
        xp_needed   = next_tier["xp_required"] - current["xp_required"]
        progress_pct = min(100, int(100 * xp_in_level / xp_needed))
        xp_to_next   = next_tier["xp_required"] - xp
    else:
        progress_pct = 100
        xp_to_next   = 0
    return {
        "level": current["level"], "name": current["name"],
        "emoji": current["emoji"], "color": current["color"],
        "unlocks": current["unlocks"], "xp_required": current["xp_required"],
        "xp_next": current.get("xp_next"), "progress_pct": progress_pct,
        "xp_to_next": xp_to_next,
        "next_name": next_tier["name"] if next_tier else None,
        "next_emoji": next_tier["emoji"] if next_tier else None,
    }


# ============================================================
# GOALS SYSTEM
# ============================================================
GOALS = [
    {"id": "first_purchase",  "title": "🛒 Open for Business",  "desc": "Buy your first wholesale product",              "reward_cash":   2.0, "reward_xp":  15},
    {"id": "first_sale",      "title": "💰 First Sale!",         "desc": "Sell your first product to a customer",         "reward_cash":   3.0, "reward_xp":  25},
    {"id": "profit_5_day",    "title": "📈 In The Money",        "desc": "Earn $5+ profit in a single day",               "reward_cash":   5.0, "reward_xp":  50},
    {"id": "net_worth_60",    "title": "🔥 Double Up",           "desc": "Grow your net worth to $60",                    "reward_cash":  10.0, "reward_xp":  75},
    {"id": "first_stock",     "title": "📈 Stock Rookie",        "desc": "Buy your first stock",                          "reward_cash":   2.0, "reward_xp":  30},
    {"id": "two_categories",  "title": "🌐 Diversified",         "desc": "Own products from 2 different categories",      "reward_cash":   8.0, "reward_xp":  60},
    {"id": "sell_20_units",   "title": "🏭 High Volume",         "desc": "Sell 20 units total across all products",       "reward_cash":  15.0, "reward_xp": 100},
    {"id": "trend_rider",     "title": "🌊 Trend Rider",         "desc": "Make sales during an active market trend",      "reward_cash":  12.0, "reward_xp":  75},
    {"id": "profitable_stock","title": "📊 Stock Winner",        "desc": "Close a stock position at a profit",            "reward_cash":  15.0, "reward_xp": 100},
    {"id": "three_categories","title": "🗺️ Empire Builder",      "desc": "Own products from 3+ different categories",     "reward_cash":  20.0, "reward_xp": 125},
    {"id": "level_2",         "title": "📊 Market Analyst",      "desc": "Reach Level 2 (earn 500 XP)",                   "reward_cash":  25.0, "reward_xp":   0},
    {"id": "net_worth_100",   "title": "💯 Centurion",           "desc": "Reach $100 net worth",                          "reward_cash":  20.0, "reward_xp": 150},
    {"id": "profit_25_day",   "title": "💸 Power Day",           "desc": "Earn $25+ profit in a single day",              "reward_cash":  25.0, "reward_xp": 175},
    {"id": "net_worth_300",   "title": "🦈 Shark Territory",     "desc": "Reach $300 net worth",                          "reward_cash":  50.0, "reward_xp": 250},
    {"id": "sell_100_units",  "title": "🚀 Mass Market",         "desc": "Sell 100 units total",                          "reward_cash":  40.0, "reward_xp": 200},
    {"id": "net_worth_1000",  "title": "💰 Tycoon",              "desc": "Reach $1,000 net worth",                        "reward_cash": 100.0, "reward_xp": 500},
]


# ============================================================
# DATA LOADING
# ============================================================
def load_sourcing_catalog(file_path: str = "amazon_products.csv") -> pd.DataFrame:
    df = pd.read_csv(file_path)

    for col in ["stars", "reviews", "price", "listPrice", "boughtInLastMonth", "est_monthly_revenue"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    df["title"]    = df["title"].astype(str).str.strip()    if "title"    in df.columns else "Unknown"
    df["category"] = df["category"].astype(str).str.strip() if "category" in df.columns else "Uncategorized"
    df["asin"]     = df["asin"].astype(str)                 if "asin"     in df.columns else df.index.astype(str)
    df["productURL"] = df["productURL"].fillna("#")         if "productURL" in df.columns else "#"

    if "isBestSeller" in df.columns:
        df["isBestSeller"] = df["isBestSeller"].astype(str).str.lower().isin(["true", "1", "yes"])
    else:
        df["isBestSeller"] = False

    # Wholesale cost: 50% of retail, minimum $5
    df["wholesale_cost"] = np.maximum(5.0, df["price"] * 0.50).round(2)

    # Discount percentage
    if "listPrice" in df.columns:
        df["discount_pct"] = np.where(
            (df["listPrice"] > df["price"]) & (df["listPrice"] > 0),
            (df["listPrice"] - df["price"]) / df["listPrice"], 0.0)
    else:
        df["discount_pct"] = 0.0

    df["est_monthly_revenue"] = (df["price"] * df["boughtInLastMonth"]).round(2)

    # ── Market demand score: normalized boughtInLastMonth (0→1 percentile) ──
    df["market_demand_score"] = df["boughtInLastMonth"].rank(pct=True).fillna(0).round(4)

    # ── Hidden opportunity score (never shown, drives sales simulation) ──────
    rating_score   = np.where(df["stars"] >= 4.0, 1.0, df["stars"] / 4.0)
    discount_score = np.clip(df["discount_pct"] / 0.50, 0, 1.0)
    review_score   = np.log1p(df["reviews"]).rank(pct=True).fillna(0)
    low_sales_score = 1.0 - df["market_demand_score"]

    df["opportunity_score"] = np.round(
        100 * (0.25 * rating_score + 0.25 * discount_score +
               0.25 * review_score + 0.25 * low_sales_score), 1)

    df = df[df["price"] > 0].copy().reset_index(drop=True)
    return df


# ============================================================
# ENHANCED SALES SIMULATION — Quality-Driven Demand Model
# ============================================================
def simulate_item_sales_for_turn(item: dict, category_trend_multiplier: float = 1.0) -> int:
    """
    Units sold per turn, driven by real product quality signals:
      - Star rating  (biggest single factor: 5⭐ products outsell 3⭐ by ~8×)
      - Review count (social proof on log scale: 0→none, 1000→strong)
      - Market demand (boughtInLastMonth percentile: proven popularity)
      - Price markup  (high margin reduces Bargain Hunter conversions)
      - Marketing $   (boosts Impulse Shoppers significantly)
      - Trend mult    (external category demand shock)
    The opportunity_score is still stored for possible later use but does NOT
    drive demand here — real quality metrics do.
    """

    # ── 1. Star rating multiplier ──────────────────────────────────────────
    # 2.0⭐ → 0.08×  |  3.5⭐ → 0.50×  |  4.5⭐ → 1.80×  |  5.0⭐ → 3.00×
    stars = float(item.get("stars", 3.0))
    star_score = max(0.0, (stars - 2.0) / 3.0)          # 0 at 2⭐, 1 at 5⭐
    star_mult  = 0.08 + (star_score ** 1.6) * 2.92       # range: 0.08 – 3.0

    # ── 2. Review count (social proof) ────────────────────────────────────
    # log scale: 0 → 0.0, 10 → 0.33, 100 → 0.66, 1000 → 0.99, 10k → 1.27
    reviews     = float(item.get("reviews", 0))
    review_mult = min(1.3, np.log1p(reviews) / 9.2)

    # ── 3. Market demand signal ────────────────────────────────────────────
    # 0th percentile → 0.3×  |  50th → 1.05×  |  99th → 1.8×
    mds         = float(item.get("market_demand_score", 0.3))
    demand_mult = 0.3 + mds * 1.5

    # ── Base units (quality × social proof × market demand) ───────────────
    # Tuned so a 4.5⭐/500-review/median-demand product → ~1.2 expected units/day
    base = 0.30 * star_mult * (0.35 + review_mult) * demand_mult

    # ── 4. Price competitiveness (Bargain Hunters) ─────────────────────────
    wholesale = max(float(item.get("wholesale_cost", 5.0)), 0.01)
    retail    = max(float(item.get("retail_price",   wholesale * 2)), 0.01)
    margin    = (retail - wholesale) / wholesale
    # 0% markup → 1.5×  |  100% → 1.0×  |  300% → 0.4×  (never below 0.2)
    price_factor = max(0.20, 1.50 - margin * 0.37)

    # ── 5. Marketing budget (Impulse Shoppers) ─────────────────────────────
    mktg = float(item.get("marketing_budget", 5.0))
    # $0 → 0.8×  |  $10 → 1.5×  |  $25 → 2.3×  |  $50+ → 3.3×
    mktg_factor = 0.8 + min(2.5, mktg / 12.5)

    # ── 6. Trend multiplier ────────────────────────────────────────────────
    total_lambda = base * price_factor * mktg_factor * category_trend_multiplier

    units_sold = int(np.random.poisson(max(0.005, total_lambda)))
    return min(units_sold, int(item.get("qty", 0)))


# ============================================================
# RICH TREND EVENT ENGINE
# ============================================================

# Category → stock tickers that move when this category trends
CATEGORY_STOCK_HINTS = {
    "Electronics":          ["AAPL", "NVDA", "SONY", "MSFT"],
    "Computers":            ["AAPL", "MSFT", "NVDA"],
    "Toys & Games":         ["RBLX", "DIS", "HASBRO"],
    "Sports & Outdoors":    ["NKE", "ADDYY"],
    "Clothing":             ["NKE", "ADDYY"],
    "Health & Personal Care": ["WMT"],
    "Home & Kitchen":       ["WMT", "AMZN"],
    "Books":                ["AMZN"],
    "Music":                ["SPOT", "SONY"],
    "Video Games":          ["RBLX", "NVDA", "MSFT"],
    "Beauty":               ["ULTA"],
    "Automotive":           ["TSLA"],
    "Food & Grocery":       ["WMT", "SBUX"],
    "Office Products":      ["MSFT", "AMZN"],
}

# Positive event templates
POSITIVE_EVENTS = [
    {"headline": "🔥 Viral TikTok challenge spikes {cat} demand +{pct}% for {turns} days!",
     "mult_range": (1.40, 1.75), "turns_range": (2, 4)},
    {"headline": "📱 Mega-influencer unboxing video sends {cat} sales soaring +{pct}%!",
     "mult_range": (1.30, 1.60), "turns_range": (2, 3)},
    {"headline": "🎮 Gaming/streaming event drives {cat} spending up +{pct}%!",
     "mult_range": (1.25, 1.55), "turns_range": (2, 4)},
    {"headline": "🌟 Celebrity spotted using a {cat} product — demand surges +{pct}%!",
     "mult_range": (1.40, 1.80), "turns_range": (2, 3)},
    {"headline": "📺 Hit Netflix show features {cat} items — overnight +{pct}% spike!",
     "mult_range": (1.30, 1.65), "turns_range": (3, 4)},
    {"headline": "🎉 Holiday buzz hits {cat} — demand jumps +{pct}%!",
     "mult_range": (1.20, 1.45), "turns_range": (3, 5)},
    {"headline": "😱 Supply crunch makes {cat} scarce — demand spikes +{pct}%!",
     "mult_range": (1.55, 2.10), "turns_range": (2, 3)},
    {"headline": "💪 Nationwide fitness craze sends {cat} demand up +{pct}%!",
     "mult_range": (1.20, 1.50), "turns_range": (3, 4)},
    {"headline": "🚀 Back-to-school season boosts {cat} by +{pct}%!",
     "mult_range": (1.25, 1.55), "turns_range": (3, 5)},
    {"headline": "🌊 Trend wave: {cat} goes mainstream — +{pct}% demand surge!",
     "mult_range": (1.35, 1.65), "turns_range": (2, 4)},
    {"headline": "🏆 Award show buzz triggers a {cat} shopping frenzy — +{pct}%!",
     "mult_range": (1.30, 1.70), "turns_range": (2, 3)},
    {"headline": "🎵 Chart-topping song mentions {cat} — search traffic up +{pct}%!",
     "mult_range": (1.20, 1.55), "turns_range": (2, 3)},
]

# Negative event templates
NEGATIVE_EVENTS = [
    {"headline": "📉 Market saturation hits {cat} — demand drops -{pct}% this week.",
     "mult_range": (0.50, 0.78), "turns_range": (2, 3)},
    {"headline": "🔕 Competitor mega-sale floods {cat} market — your sales fall -{pct}%.",
     "mult_range": (0.55, 0.80), "turns_range": (2, 3)},
    {"headline": "⚠️ Bad press about {cat} quality scares shoppers away (-{pct}%).",
     "mult_range": (0.45, 0.72), "turns_range": (2, 4)},
    {"headline": "🌧️ Consumer spending slows in {cat} this week (-{pct}%).",
     "mult_range": (0.60, 0.82), "turns_range": (2, 3)},
]

# Mega-event (multi-category + big impact)
MEGA_EVENTS = [
    {"headline": "⚡ MEGA TREND: Prime Day frenzy hits ALL categories! Demand up across the board!",
     "categories": "ALL", "mult_range": (1.50, 2.00), "turns_range": (2, 3)},
    {"headline": "🌐 MARKET CRASH: Consumer confidence tanks. Demand falls across all categories.",
     "categories": "ALL", "mult_range": (0.40, 0.65), "turns_range": (2, 3)},
    {"headline": "🎄 Holiday season officially here! Tech & Toys surge massively!",
     "categories": ["Electronics", "Toys & Games", "Video Games", "Computers"],
     "mult_range": (1.60, 2.20), "turns_range": (4, 6)},
    {"headline": "🏋️ New Year fitness resolution wave! Sports & Health explode in demand!",
     "categories": ["Sports & Outdoors", "Health & Personal Care"],
     "mult_range": (1.70, 2.30), "turns_range": (3, 4)},
    {"headline": "🎓 Back-to-school mega season! Books, Electronics, Office surge!",
     "categories": ["Books", "Electronics", "Office Products", "Computers"],
     "mult_range": (1.40, 1.80), "turns_range": (3, 5)},
]


def generate_random_event(categories: list, turn: int = 1) -> dict | None:
    """
    Generates a market event. Probabilities:
      - 3% chance:  MEGA event (multi-category, huge impact)
      - 10% chance: Negative event (single category)
      - 22% chance: Positive event (single category)
    Scale increases slightly with turn number to keep late game exciting.
    """
    roll = random.random()
    late_game_bonus = min(0.08, turn * 0.002)  # Up to +8% event chance in late game

    if roll < (0.03 + late_game_bonus / 3):
        # ── Mega event ──
        tmpl = random.choice(MEGA_EVENTS)
        m_min, m_max = tmpl["mult_range"]
        t_min, t_max = tmpl["turns_range"]
        multiplier = round(random.uniform(m_min, m_max), 2)
        turns      = random.randint(t_min, t_max)
        pct        = int(abs(multiplier - 1.0) * 100)

        if tmpl["categories"] == "ALL":
            affected = categories
        else:
            affected = [c for c in tmpl["categories"] if c in categories] or [random.choice(categories)]

        return {
            "headline":   tmpl["headline"],
            "categories": affected,
            "multiplier": multiplier,
            "turns":      turns,
            "positive":   multiplier >= 1.0,
            "is_mega":    True,
            "stock_hints": [],
        }

    elif roll < (0.13 + late_game_bonus):
        # ── Negative event ──
        tmpl     = random.choice(NEGATIVE_EVENTS)
        category = random.choice(categories)
        m_min, m_max = tmpl["mult_range"]
        t_min, t_max = tmpl["turns_range"]
        multiplier = round(random.uniform(m_min, m_max), 2)
        turns      = random.randint(t_min, t_max)
        pct        = int(abs(multiplier - 1.0) * 100)
        headline   = tmpl["headline"].format(cat=category, pct=pct)

        return {
            "headline":   headline,
            "categories": [category],
            "multiplier": multiplier,
            "turns":      turns,
            "positive":   False,
            "is_mega":    False,
            "stock_hints": _get_stock_hints(category, positive=False),
        }

    elif roll < (0.35 + late_game_bonus):
        # ── Positive event ──
        tmpl     = random.choice(POSITIVE_EVENTS)
        category = random.choice(categories)
        m_min, m_max = tmpl["mult_range"]
        t_min, t_max = tmpl["turns_range"]
        multiplier = round(random.uniform(m_min, m_max), 2)
        turns      = random.randint(t_min, t_max)
        pct        = int((multiplier - 1.0) * 100)
        headline   = tmpl["headline"].format(cat=category, pct=pct, turns=turns)

        return {
            "headline":   headline,
            "categories": [category],
            "multiplier": multiplier,
            "turns":      turns,
            "positive":   True,
            "is_mega":    False,
            "stock_hints": _get_stock_hints(category, positive=True),
        }

    return None  # No event this turn


def _get_stock_hints(category: str, positive: bool) -> list[str]:
    """Returns relevant stock tickers to watch based on affected category."""
    for key, tickers in CATEGORY_STOCK_HINTS.items():
        if key.lower() in category.lower() or category.lower() in key.lower():
            return tickers[:3]
    return []


# ═══════════════════════════════════════════════════════════════════════════════
# MYSTERY WAREHOUSE PALLETS
# ═══════════════════════════════════════════════════════════════════════════════

MYSTERY_PALLETS = {
    "returned_goods": {
        "name": "Returned Goods Pallet",
        "cost": 25.00,
        "item_count": (3, 5),
        "retail_value_range": (35, 60),
        "description": "Salvaged customer returns. 3–5 random items, retail $35–$60 each.",
        "emoji": "📦",
        "tech_only": False,
        "ultra_rare_chance": 0.0,
    },
    "tech_vault": {
        "name": "Tech & Electronics Vault",
        "cost": 65.00,
        "item_count": (2, 4),
        "retail_value_range": (50, 150),
        "description": "Premium tech surplus. 2–4 tech items with high margin potential.",
        "emoji": "🔌",
        "tech_only": True,
        "ultra_rare_chance": 0.0,
    },
    "overstock_mega": {
        "name": "Overstock Mega-Crate",
        "cost": 120.00,
        "item_count": (6, 10),
        "retail_value_range": (30, 90),
        "description": "Massive overstock lot. 6–10 items, 15% chance for an Ultra-Rare freebie!",
        "emoji": "🏗️",
        "tech_only": False,
        "ultra_rare_chance": 0.15,
    },
}

TECH_CATEGORIES = [
    "Electronics", "Computers", "Computer Accessories", "Smartphones",
    "Cell Phones & Accessories", "Camera & Photo", "GPS & Navigation",
    "Headphones", "Video Games", "Portable Audio & Video",
    "Television & Video", "Car Electronics",
]


def open_pallet(pallet_type: str, catalog_df) -> dict:
    """
    Opens a mystery pallet and returns revealed items.
    Returns: {"items": [...], "ultra_rare": bool}
    """
    import random

    pallet = MYSTERY_PALLETS.get(pallet_type)
    if not pallet:
        return {"items": [], "ultra_rare": False}

    num_items = random.randint(*pallet["item_count"])
    retail_lo, retail_hi = pallet["retail_value_range"]

    # Filter catalog
    pool = catalog_df.copy()
    if pallet["tech_only"]:
        pool = pool[pool["category"].isin(TECH_CATEGORIES)]
        if pool.empty:
            pool = catalog_df[catalog_df["category"].str.contains(
                "Electron|Comput|Phone|Tech|Video Game", case=False, na=False
            )]
        if pool.empty:
            pool = catalog_df.copy()

    # Filter by approximate price range for realism
    pool = pool[(pool["price"] >= retail_lo * 0.5) & (pool["price"] <= retail_hi * 1.5)]
    if len(pool) < num_items:
        pool = catalog_df.sample(min(num_items * 3, len(catalog_df)))

    # Sample items
    sampled = pool.sample(min(num_items, len(pool))).to_dict("records")

    revealed_items = []
    ultra_rare_hit = False

    for row in sampled:
        retail_price = round(random.uniform(retail_lo, retail_hi), 2)
        # Wholesale cost is a fraction (pallet cost spread + randomness)
        wholesale_cost = round(random.uniform(pallet["cost"] / num_items * 0.3,
                                              pallet["cost"] / num_items * 0.9), 2)

        is_ultra = False
        if pallet["ultra_rare_chance"] > 0 and random.random() < pallet["ultra_rare_chance"]:
            is_ultra = True
            ultra_rare_hit = True
            wholesale_cost = 0.00
            retail_price = round(random.uniform(retail_hi, retail_hi * 2.5), 2)

        revealed_items.append({
            "asin": str(row.get("asin", f"PALLET-{random.randint(10000,99999)}")),
            "title": str(row.get("title", "Mystery Item"))[:65],
            "category": str(row.get("category", "General")),
            "wholesale_cost": wholesale_cost,
            "retail_price": retail_price,
            "stars": round(float(row.get("stars", 3.5)), 1),
            "reviews": int(row.get("reviews", 0)),
            "boughtInLastMonth": int(row.get("boughtInLastMonth", 0)),
            "market_demand_score": round(float(row.get("market_demand_score", 0.3)), 3),
            "opportunity_score": round(float(row.get("opportunity_score", 50)), 1),
            "is_ultra_rare": is_ultra,
        })

    return {"items": revealed_items, "ultra_rare": ultra_rare_hit}
