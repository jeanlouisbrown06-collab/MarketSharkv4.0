"""
MarketShark Event Engine — lib_events.py
========================================
Dynamic viral news events that shake demand and stock prices mid-game.

Each event carries:
  • title            — short headline shown to the player
  • description      — flavour text explaining the cause
  • category_effects — {category_name: multiplier} demand shocks
  • stock_effects    — {ticker: multiplier} price adjustments
  • base_duration    — how many turns the event stays active (±1 random)

Public API
----------
  trigger_daily_event(turn_number, next_event_turn)
      → (event | None, new_next_event_turn)

  tick_active_events(active_events)
      → pruned list (duration decremented, expired removed)

  get_combined_category_multiplier(active_events, category)
      → float (compound of all active events for that category)

  get_combined_stock_multiplier(active_events, ticker)
      → float (compound of all active events for that ticker)

  apply_stock_event_multipliers(stock_prices, active_events)
      → stock_prices dict with adjusted prices (non-destructive copy)
"""

import random

# ── Event catalog ──────────────────────────────────────────────────────────────
# 22 events: viral social, celebrity, tech/macro, supply shocks, seasonal
EVENT_CATALOG = [

    # ── VIRAL / SOCIAL ────────────────────────────────────────────────────────
    {
        "id": "tiktok_makeup",
        "title": "💄 Viral TikTok Makeup Challenge",
        "description": "A #GlowUp challenge explodes on TikTok — teen shoppers are clearing shelves of makeup & skincare.",
        "category_effects": {"Beauty": 1.50, "Health & Personal Care": 1.20},
        "stock_effects": {"SNAP": 1.04, "META": 1.03},
        "base_duration": 2,
    },
    {
        "id": "tiktok_gaming",
        "title": "🎮 TikTok 'RNG God' Gaming Trend Spikes Demand",
        "description": "Viral TikTok series on rare gaming drops sends demand for video games and controllers soaring +55%.",
        "category_effects": {"Video Games": 1.55, "Electronics": 1.15},
        "stock_effects": {"RBLX": 1.06, "NVDA": 1.04, "MSFT": 1.03},
        "base_duration": 2,
    },
    {
        "id": "influencer_sneakers",
        "title": "👟 Sneaker Drop Goes Mega-Viral — Clothing Frenzy",
        "description": "A top influencer's new collab sneaker post hits 50M views. Sportswear & Clothing demand explodes.",
        "category_effects": {"Clothing": 1.60, "Sports & Outdoors": 1.30},
        "stock_effects": {"NKE": 1.07},
        "base_duration": 2,
    },
    {
        "id": "asmr_kitchen",
        "title": "🍳 ASMR Cooking Videos Hit 1B Views — Kitchen Boom",
        "description": "A wave of viral ASMR cooking content sends Home & Kitchen product sales through the roof.",
        "category_effects": {"Home & Kitchen": 1.45, "Food & Grocery": 1.20},
        "stock_effects": {"WMT": 1.03, "AMZN": 1.02},
        "base_duration": 3,
    },
    {
        "id": "booktoker_wave",
        "title": "📚 #BookTok Picks Another Bestseller",
        "description": "#BookTok is obsessed with a new romance novel. Book sales surge massively overnight.",
        "category_effects": {"Books": 1.70},
        "stock_effects": {"AMZN": 1.03},
        "base_duration": 3,
    },
    {
        "id": "roblox_event",
        "title": "🌐 Roblox Mega-Event Drop Drives Gaming Demand",
        "description": "Roblox's biggest in-game event ever drives demand for gaming accessories & digital gear.",
        "category_effects": {"Video Games": 1.50, "Computers": 1.15},
        "stock_effects": {"RBLX": 1.10, "NVDA": 1.03},
        "base_duration": 2,
    },
    {
        "id": "spotify_wrapped",
        "title": "🎧 Spotify Wrapped Frenzy — Audio Gear Sells Out",
        "description": "Spotify Wrapped season sends everyone shopping for headphones, speakers, and music gear.",
        "category_effects": {"Music": 1.60, "Electronics": 1.20},
        "stock_effects": {"SPOT": 1.08, "NVDA": 1.02},
        "base_duration": 2,
    },
    {
        "id": "gen_z_thrift",
        "title": "♻️ Gen Z Thrift Wave Hits Fast Fashion Hard",
        "description": "A viral movement against fast fashion tanks new Clothing demand as thrift stores boom.",
        "category_effects": {"Clothing": 0.72},
        "stock_effects": {"SNAP": 1.02, "META": 1.01},
        "base_duration": 3,
    },

    # ── CELEBRITY / POP CULTURE ───────────────────────────────────────────────
    {
        "id": "celeb_fitness",
        "title": "💪 Celebrity Fitness Routine Goes Viral",
        "description": "A mega-celeb shares their workout routine on Instagram. Sports & Health products fly off shelves.",
        "category_effects": {"Sports & Outdoors": 1.50, "Health & Personal Care": 1.30},
        "stock_effects": {"NKE": 1.05},
        "base_duration": 2,
    },
    {
        "id": "netflix_show",
        "title": "🎬 Netflix Hit Show Triggers Shopping Frenzy",
        "description": "A binge-worthy Netflix series features must-have gadgets & fashion. Electronics and Clothing surge.",
        "category_effects": {"Electronics": 1.35, "Clothing": 1.35},
        "stock_effects": {"NFLX": 1.06, "META": 1.02},
        "base_duration": 2,
    },
    {
        "id": "disney_blockbuster",
        "title": "🏰 Disney Blockbuster — Toys & Merch Explode",
        "description": "A new Disney film sends parents and kids racing for Toys & Games merchandise.",
        "category_effects": {"Toys & Games": 1.65, "Books": 1.15},
        "stock_effects": {"DIS": 1.08, "AMZN": 1.02},
        "base_duration": 3,
    },
    {
        "id": "award_show_fashion",
        "title": "🏆 Award Show Red Carpet Triggers Clothing Rush",
        "description": "Red carpet looks from a major award show go viral overnight. Clothing & Beauty demand spikes.",
        "category_effects": {"Clothing": 1.50, "Beauty": 1.40},
        "stock_effects": {"SNAP": 1.04, "META": 1.03},
        "base_duration": 2,
    },
    {
        "id": "music_collab_drop",
        "title": "🎵 Chart-Topping Collab Album Drops — Music Surge",
        "description": "A surprise collab album hits #1 globally. Music accessory and streaming demand spikes.",
        "category_effects": {"Music": 1.45},
        "stock_effects": {"SPOT": 1.06, "SNAP": 1.03},
        "base_duration": 2,
    },

    # ── TECH / MARKET EVENTS ─────────────────────────────────────────────────
    {
        "id": "ai_gadget_boom",
        "title": "🤖 AI Gadget Craze Hits Consumers — Tech Explodes",
        "description": "A breakout AI product launch sends consumers rushing for Electronics and Computer accessories.",
        "category_effects": {"Electronics": 1.50, "Computers": 1.40, "Office Products": 1.20},
        "stock_effects": {"NVDA": 1.07, "MSFT": 1.05, "AAPL": 1.04},
        "base_duration": 3,
    },
    {
        "id": "tech_earnings_boom",
        "title": "📈 Tech Earnings Boom Boosts NVDA & MSFT +5%",
        "description": "Blowout earnings from big tech spark consumer optimism. Electronics and Computers spending jumps.",
        "category_effects": {"Electronics": 1.30, "Computers": 1.25},
        "stock_effects": {"NVDA": 1.05, "MSFT": 1.04, "GOOGL": 1.04, "AAPL": 1.03},
        "base_duration": 2,
    },
    {
        "id": "ev_hype_surge",
        "title": "⚡ EV Hype Cycle Surges — Automotive & Tesla Rally",
        "description": "A major EV announcement drives demand for Automotive accessories and related tech.",
        "category_effects": {"Automotive": 1.60},
        "stock_effects": {"TSLA": 1.09},
        "base_duration": 2,
    },

    # ── SUPPLY SHOCKS / NEGATIVE ──────────────────────────────────────────────
    {
        "id": "supply_chain_crunch",
        "title": "🚢 Supply Chain Crunch Hits Electronics (-30%)",
        "description": "Port delays and chip shortages cause scarcity panic. Customers hoard what little Electronics remain.",
        "category_effects": {"Electronics": 1.45, "Computers": 1.35},
        "stock_effects": {"NVDA": 0.96, "AAPL": 0.97},
        "base_duration": 3,
    },
    {
        "id": "auto_parts_shortage",
        "title": "🔧 Supply Chain Crunch Hits Automotive Parts (-30%)",
        "description": "Global shortage of automotive parts dries up replacement stock. Sellers can't restock fast enough.",
        "category_effects": {"Automotive": 0.70},
        "stock_effects": {"TSLA": 0.94},
        "base_duration": 2,
    },
    {
        "id": "inflation_shock",
        "title": "💸 Inflation Shock — Shoppers Pull Back on Spending",
        "description": "A CPI spike spooks consumers. Discretionary spending drops across Clothing, Toys, and Beauty.",
        "category_effects": {"Clothing": 0.75, "Toys & Games": 0.72, "Beauty": 0.80},
        "stock_effects": {"AMZN": 0.96, "WMT": 0.97},
        "base_duration": 3,
    },
    {
        "id": "social_media_ad_ban",
        "title": "📵 Social Media Ad Crackdown Slows Impulse Buys",
        "description": "Regulators clamp down on influencer ads. Impulse purchases in Beauty and Clothing slow sharply.",
        "category_effects": {"Beauty": 0.80, "Clothing": 0.82, "Health & Personal Care": 0.85},
        "stock_effects": {"SNAP": 0.92, "META": 0.94},
        "base_duration": 3,
    },

    # ── SEASONAL / LIFESTYLE ──────────────────────────────────────────────────
    {
        "id": "back_to_school",
        "title": "🎓 Back-to-School Rush — Books & Computers Surge",
        "description": "Students stock up for the new semester. Books, Office Products, and Computers fly off shelves.",
        "category_effects": {"Books": 1.45, "Office Products": 1.50, "Computers": 1.40},
        "stock_effects": {"AMZN": 1.03, "MSFT": 1.02},
        "base_duration": 3,
    },
    {
        "id": "fitness_resolution",
        "title": "🏋️ New Year Fitness Wave — Sports & Health Explode",
        "description": "Resolution season hits hard — Sports products and Health supplies are the hottest items around.",
        "category_effects": {"Sports & Outdoors": 1.60, "Health & Personal Care": 1.40},
        "stock_effects": {"NKE": 1.05},
        "base_duration": 3,
    },
    {
        "id": "starbucks_collab",
        "title": "☕ Starbucks × Celeb Drink Collab Sells Out",
        "description": "A massive Starbucks collab drink goes viral. Food and grocery spend surges as fans stock up.",
        "category_effects": {"Food & Grocery": 1.35},
        "stock_effects": {"SBUX": 1.08},
        "base_duration": 2,
    },
    {
        "id": "prime_day_blitz",
        "title": "📦 Amazon Prime Day Frenzy — Cross-Category Boom",
        "description": "Prime Day drives a massive buying spree. Electronics, Kitchen, Clothing, and Toys all surge.",
        "category_effects": {
            "Electronics": 1.40, "Home & Kitchen": 1.30,
            "Clothing": 1.25, "Toys & Games": 1.30,
        },
        "stock_effects": {"AMZN": 1.06},
        "base_duration": 2,
    },
]


# ── Public API ─────────────────────────────────────────────────────────────────

def trigger_daily_event(turn_number: int, next_event_turn: int) -> tuple:
    """
    Checks whether a new event should fire this turn.

    Events are scheduled every 1–3 turns using next_event_turn.
    Returns:
        (event_dict, new_next_event_turn)  — event is None if no trigger yet.
    """
    if turn_number < next_event_turn:
        return None, next_event_turn

    event = _instantiate_event(random.choice(EVENT_CATALOG))
    new_next = turn_number + random.randint(1, 3)
    return event, new_next


def tick_active_events(active_events: list) -> list:
    """
    Decrement duration on every active event.
    Events that reach duration ≤ 0 are removed.
    Returns a new list (non-destructive).
    """
    result = []
    for ev in active_events:
        ev = dict(ev)
        ev["duration"] -= 1
        if ev["duration"] > 0:
            result.append(ev)
    return result


def get_combined_category_multiplier(active_events: list, category: str) -> float:
    """
    Compound all active event multipliers that match `category`.
    Matching is case-insensitive substring — e.g. "Beauty" matches "Beauty".
    Returns 1.0 if no active events affect this category.
    """
    mult = 1.0
    cat_lower = category.lower()
    for ev in active_events:
        for cat_key, m in ev.get("category_effects", {}).items():
            if cat_key.lower() in cat_lower or cat_lower in cat_key.lower():
                mult *= m
    return round(mult, 4)


def get_combined_stock_multiplier(active_events: list, ticker: str) -> float:
    """
    Compound all active event multipliers for a given stock ticker.
    Returns 1.0 if no active events affect this ticker.
    """
    mult = 1.0
    for ev in active_events:
        if ticker in ev.get("stock_effects", {}):
            mult *= ev["stock_effects"][ticker]
    return round(mult, 4)


def apply_stock_event_multipliers(stock_prices: dict, active_events: list) -> dict:
    """
    Returns a copy of stock_prices with event-driven price adjustments applied.
    Marks adjusted entries with event_adjusted=True and lists which events hit them.
    """
    if not active_events:
        return stock_prices

    result = {}
    for ticker, data in stock_prices.items():
        mult = get_combined_stock_multiplier(active_events, ticker)
        if abs(mult - 1.0) < 1e-9:
            result[ticker] = data
            continue

        d = dict(data)
        orig_price = d["price"]
        d["price"] = round(orig_price * mult, 2)
        prev = d.get("prev_close", orig_price)
        d["change_pct"] = round((d["price"] - prev) / max(prev, 0.01) * 100, 2)
        d["event_adjusted"] = True
        # Collect titles of events affecting this ticker (for tooltip)
        d["event_titles"] = [
            ev["title"] for ev in active_events
            if ticker in ev.get("stock_effects", {})
        ]
        result[ticker] = d

    return result


# ── Internal helpers ───────────────────────────────────────────────────────────

def _instantiate_event(tmpl: dict) -> dict:
    """Return a live event instance from a catalog template."""
    duration = max(1, tmpl["base_duration"] + random.randint(-1, 1))
    return {
        "id":               tmpl["id"],
        "title":            tmpl["title"],
        "description":      tmpl["description"],
        "category_effects": dict(tmpl["category_effects"]),
        "stock_effects":    dict(tmpl["stock_effects"]),
        "duration":         duration,
    }
