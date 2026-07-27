"""
lib_rivals.py – AI Rival Sharks competing for Net Worth dominance.
Each rival has a unique personality that drives their investment behavior.
"""

import random

# ── Rival Definitions ─────────────────────────────────────────────────────────

RIVALS = [
    {
        "id": "tuckerberg",
        "name": "Mark Tuckerberg",
        "title": "Tech & Meta Fanatic",
        "emoji": "🤖",
        "style": "tech_heavy",
        "risk": 0.6,
        "aggression": 0.7,
        "description": "All-in on tech stocks and VR gadgets. Believes the metaverse is the future.",
    },
    {
        "id": "puffet",
        "name": "Warren Puffet",
        "title": "The Value Hoarder",
        "emoji": "🦉",
        "style": "conservative",
        "risk": 0.2,
        "aggression": 0.3,
        "description": "Slow and steady. Hoards undervalued inventory and blue-chip stocks.",
    },
    {
        "id": "mollusk",
        "name": "Elon Mollusk",
        "title": "High-Risk Hypebeast",
        "emoji": "🚀",
        "style": "volatile",
        "risk": 0.95,
        "aggression": 0.9,
        "description": "Yolo trades, meme stocks, and moonshot bets. Massive swings every turn.",
    },
    {
        "id": "bazos",
        "name": "Jeff Bazos",
        "title": "The E-Com Prime Lord",
        "emoji": "📦",
        "style": "ecom_king",
        "risk": 0.5,
        "aggression": 0.8,
        "description": "Dominates inventory sales with ruthless efficiency and volume.",
    },
    {
        "id": "gates",
        "name": "Gill Gates",
        "title": "The Systems Architect",
        "emoji": "🖥️",
        "style": "balanced",
        "risk": 0.4,
        "aggression": 0.5,
        "description": "Diversified portfolio. Steady gains through systematic reinvestment.",
    },
]


# ── Initialization ────────────────────────────────────────────────────────────

def init_rivals(starting_cash=50.0):
    """Create initial rival state. Returns list of rival state dicts."""
    rivals_state = []

    # Allocation ratios per style: (cash%, inventory%, stock%)
    _ALLOC = {
        "tech_heavy":   (0.20, 0.25, 0.55),
        "conservative": (0.30, 0.40, 0.30),
        "volatile":     (0.15, 0.25, 0.60),
        "ecom_king":    (0.15, 0.60, 0.25),
        "balanced":     (0.25, 0.35, 0.40),
    }

    for rival in RIVALS:
        alloc = _ALLOC.get(rival["style"], (0.34, 0.33, 0.33))
        cash_alloc = round(starting_cash * alloc[0], 2)
        inv_alloc = round(starting_cash * alloc[1], 2)
        stock_alloc = round(starting_cash * alloc[2], 2)

        rivals_state.append({
            "id": rival["id"],
            "name": rival["name"],
            "title": rival["title"],
            "emoji": rival["emoji"],
            "style": rival["style"],
            "risk": rival["risk"],
            "aggression": rival["aggression"],
            "net_worth": starting_cash,
            "cash": cash_alloc,
            "inventory_value": inv_alloc,
            "stock_value": stock_alloc,
            "streak": 0,           # consecutive profitable turns
            "last_action": "Started trading",
        })
    return rivals_state


# ── Simulation ────────────────────────────────────────────────────────────────

def _generate_inventory_return(rival, turn):
    """Simulate e-commerce sales return based on personality."""
    style = rival["style"]
    aggression = rival["aggression"]
    streak = rival.get("streak", 0)

    # Increased base returns (was -0.02 to 0.12, now -0.02 to 0.20)
    base_return = random.uniform(-0.02, 0.20)

    if style == "ecom_king":
        base_return += random.uniform(0.05, 0.15)  # boosted from 0.03-0.10
    elif style == "conservative":
        base_return = random.uniform(0.02, 0.10)  # boosted from 0.01-0.06
    elif style == "volatile":
        base_return = random.uniform(-0.15, 0.35)  # boosted from -0.10-0.20
    elif style == "tech_heavy":
        base_return += random.uniform(-0.02, 0.12)  # boosted from -0.02-0.08
    elif style == "balanced":
        base_return = random.uniform(0.02, 0.12)  # boosted from 0.0-0.08

    # Winning streak bonus - compounds growth
    if streak >= 3:
        base_return *= 1.15
    
    return round(base_return, 4)

def _generate_stock_return(rival, turn):
    """Simulate stock portfolio gains/losses based on personality."""
    style = rival["style"]
    risk = rival["risk"]
    streak = rival.get("streak", 0)

    # Increased base returns (was -0.05 to 0.08, now -0.08 to 0.15)
    base_return = random.uniform(-0.08, 0.15)

    if style == "tech_heavy":
        base_return = random.uniform(-0.08, 0.22)  # boosted from -0.06-0.14
    elif style == "conservative":
        base_return = random.uniform(-0.02, 0.09)  # boosted from -0.01-0.05
    elif style == "volatile":
        base_return = random.uniform(-0.25, 0.40)  # boosted from -0.15-0.25
    elif style == "ecom_king":
        base_return = random.uniform(-0.04, 0.10)  # boosted from -0.03-0.06
    elif style == "balanced":
        base_return = random.uniform(-0.04, 0.12)  # boosted from -0.03-0.07

    # Winning streak bonus
    if streak >= 3:
        base_return *= 1.2
    elif streak >= 5:
        base_return *= 1.3

    # Increased risk multiplier (was 0.2-0.5, now 0.3-0.7)
    stock_allocation = risk * random.uniform(0.3, 0.7)
    return round(base_return * stock_allocation, 4)


def _decide_reinvestment(rival):
    """Decide how rival allocates cash into inventory vs stocks."""
    style = rival["style"]
    cash = rival["cash"]

    if cash < 1.0:
        return 0.0, 0.0

    if style == "ecom_king":
        inv_pct, stock_pct = 0.7, 0.2
    elif style == "tech_heavy":
        inv_pct, stock_pct = 0.3, 0.6
    elif style == "conservative":
        inv_pct, stock_pct = 0.4, 0.3
    elif style == "volatile":
        inv_pct, stock_pct = random.uniform(0.1, 0.5), random.uniform(0.2, 0.7)
    elif style == "balanced":
        inv_pct, stock_pct = 0.4, 0.4
    else:
        inv_pct, stock_pct = 0.3, 0.3

    # Add randomness
    inv_pct *= random.uniform(0.7, 1.3)
    stock_pct *= random.uniform(0.7, 1.3)

    to_inventory = round(cash * min(inv_pct, 0.8), 2)
    to_stocks = round(cash * min(stock_pct, 0.8), 2)

    # Don't overspend
    total = to_inventory + to_stocks
    if total > cash * 0.9:
        scale = (cash * 0.9) / total
        to_inventory = round(to_inventory * scale, 2)
        to_stocks = round(to_stocks * scale, 2)

    return to_inventory, to_stocks


_ACTION_TEMPLATES = {
    "tech_heavy": [
        "Doubled down on AI chip stocks",
        "Bought bulk VR headsets for resale",
        "Invested in a cloud computing ETF",
        "Liquidated old hardware inventory",
        "Pivoted portfolio to semiconductor plays",
    ],
    "conservative": [
        "Quietly accumulated undervalued goods",
        "Held positions — patience is profit",
        "Reinvested dividends into blue chips",
        "Bought discount inventory at wholesale",
        "Trimmed riskier positions for bonds",
    ],
    "volatile": [
        "YOLO'd into a meme stock at open",
        "Sold everything and rebought at the dip",
        "Tweeted about DogeCoin and went all-in",
        "Bet big on a rocket launch contract",
        "Flipped rare items for 3x markup",
    ],
    "ecom_king": [
        "Cornered supply on trending products",
        "Ran a flash sale — massive volume",
        "Expanded into a new product category",
        "Negotiated bulk wholesale discount",
        "Optimized logistics for faster turnover",
    ],
    "balanced": [
        "Rebalanced portfolio across sectors",
        "Systematic buy across all categories",
        "Trimmed winners, added to laggards",
        "Deployed automated trading strategy",
        "Steady accumulation — no drama",
    ],
}


def simulate_rival_turns(rivals_state, turn):
    """
    Simulate one turn for all rivals. Mutates rivals_state in place.
    Returns a list of ticker messages for this turn.
    """
    ticker_messages = []

    for rival in rivals_state:
        # 1. Inventory sales
        inv_return = _generate_inventory_return(rival, turn)
        inv_profit = round(rival["inventory_value"] * inv_return, 2)

        # 2. Stock portfolio gains/losses
        stock_return = _generate_stock_return(rival, turn)
        stock_gain = round(rival["stock_value"] * stock_return, 2)

        # 3. Add profits to cash
        rival["cash"] = round(rival["cash"] + inv_profit + stock_gain, 2)
        rival["cash"] = max(rival["cash"], 0.1)  # reduced safety net for more aggression

        # 4. Reinvest
        to_inv, to_stocks = _decide_reinvestment(rival)
        rival["cash"] = round(rival["cash"] - to_inv - to_stocks, 2)
        rival["inventory_value"] = round(rival["inventory_value"] + to_inv, 2)
        rival["stock_value"] = round(rival["stock_value"] + to_stocks, 2)

        # 5. Calculate net worth
        rival["net_worth"] = round(
            rival["cash"] + rival["inventory_value"] + rival["stock_value"], 2
        )

        # 6. Streak tracking
        total_gain = inv_profit + stock_gain
        if total_gain > 0:
            rival["streak"] = rival.get("streak", 0) + 1
        else:
            rival["streak"] = 0

        # 7. Generate action text
        actions = _ACTION_TEMPLATES.get(rival["style"], _ACTION_TEMPLATES["balanced"])
        rival["last_action"] = random.choice(actions)

        # 8. Ticker message (only sometimes — keep it interesting)
        if random.random() < 0.6:
            if total_gain > 0:
                ticker_messages.append(
                    f"{rival['emoji']} {rival['name']} gained ${abs(total_gain):.2f} — \"{rival['last_action']}\""
                )
            elif total_gain < -0.5:
                ticker_messages.append(
                    f"{rival['emoji']} {rival['name']} lost ${abs(total_gain):.2f} — bad day at the office"
                )
            elif rival["streak"] >= 3:
                ticker_messages.append(
                    f"{rival['emoji']} {rival['name']} is on a {rival['streak']}-day winning streak! 🔥"
                )

    # Shuffle ticker so it's not always in the same order
    random.shuffle(ticker_messages)
    return ticker_messages


# ── Leaderboard ───────────────────────────────────────────────────────────────

def get_leaderboard(rivals_state, player_net_worth, player_name="You"):
    """
    Build a sorted leaderboard combining player + rivals.
    Returns list of dicts with rank, name, net_worth, is_player flag.
    """
    entries = []

    # Add player
    entries.append({
        "name": player_name,
        "emoji": "🦈",
        "title": "Market Shark",
        "net_worth": round(player_net_worth, 2),
        "is_player": True,
        "streak": 0,
        "last_action": "",
    })

    # Add rivals
    for rival in rivals_state:
        entries.append({
            "name": rival["name"],
            "emoji": rival["emoji"],
            "title": rival["title"],
            "net_worth": round(rival["net_worth"], 2),
            "is_player": False,
            "streak": rival.get("streak", 0),
            "last_action": rival.get("last_action", ""),
        })

    # Sort by net worth descending
    entries.sort(key=lambda x: x["net_worth"], reverse=True)

    # Add rank
    for i, entry in enumerate(entries):
        entry["rank"] = i + 1

    return entries


def get_ticker_feed(rivals_state, turn=1):
    """
    Get the most recent ticker messages stored in rival state.
    Falls back to generating flavor text for pre-simulation state.
    """
    messages = []

    _INTRO_FLAVOR = {
        "tech_heavy": "entered the market eyeing AI chip stocks 🤖",
        "conservative": "is quietly scouting undervalued assets 🦉",
        "volatile": "just tweeted 'TO THE MOON' — strap in 🚀",
        "ecom_king": "is setting up bulk wholesale supply chains 📦",
        "balanced": "deployed capital across diversified sectors 🖥️",
    }

    for rival in rivals_state:
        action = rival.get("last_action", "")
        if action and action != "Started trading":
            messages.append(
                f"{rival['emoji']} {rival['name']}: {action}"
            )
        else:
            # Intro flavor for pre-simulation
            flavor = _INTRO_FLAVOR.get(rival["style"], "joined the competition")
            messages.append(
                f"{rival['emoji']} {rival['name']} {flavor}"
            )
    return messages[:5]
