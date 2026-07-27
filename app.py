import os
import random
from flask import Flask, render_template, request, session, jsonify, redirect, url_for

import lib_ecom
import lib_stocks
import lib_events
import lib_rivals
import lib_daytrading

app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "marketshark-dev-fallback")

app.config["SESSION_TYPE"]      = "filesystem"
app.config["SESSION_FILE_DIR"]  = "./.flask_sessions"
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_USE_SIGNER"] = True

from flask_session import Session
Session(app)

catalog_df = lib_ecom.load_sourcing_catalog("amazon_products.csv")
CATEGORIES = sorted(catalog_df["category"].dropna().unique().tolist())

STARTING_CASH = 30.0   # 🦈 tight budget — every dollar counts


# ── Game init ─────────────────────────────────────────────────────────────────

def init_game():
    session["cash"]              = STARTING_CASH
    session["inventory"]         = {}
    session["portfolio"]         = {}
    session["xp"]                = 0
    session["turn"]              = 1
    session["net_worth_history"] = [STARTING_CASH]
    session["category_trends"]   = {}
    session["completed_goals"]   = []
    session["stats"] = {
        "total_units_sold":       0,
        "best_day_profit":        0.0,
        "stock_purchases_made":   False,
        "profitable_stock_sells": 0,
        "sold_during_trend":      False,
        "first_purchase_made":    False,
    }
    session["event_history"]   = []   # last 8 events for news ticker
    session["active_events"]   = []   # lib_events active event objects
    session["next_event_turn"] = random.randint(1, 3)   # turn when next event fires
    session["pending_summary"] = None
    session["pending_event"]   = None
    session["rivals"]            = lib_rivals.init_rivals()
    session["rival_ticker"]      = []
    session["daytrading_stats"]    = lib_daytrading.init_daytrading_stats()
    session["daytrading_positions"] = {}
    session["intraday_prices"]     = {}
    session["current_tick"]        = 0
    session.modified = True


def get_stock_prices() -> dict:
    """Fetch real-time prices then apply any active lib_events multipliers."""
    prices = lib_stocks.fetch_stock_market_data()
    active = session.get("active_events", [])
    return lib_events.apply_stock_event_multipliers(prices, active)


def current_net_worth(stock_prices: dict) -> float:
    inv_value  = sum(i["qty"] * i["wholesale_cost"] for i in session.get("inventory", {}).values())
    port_data  = lib_stocks.calculate_portfolio_value(session.get("portfolio", {}), stock_prices)
    return round(session["cash"] + inv_value + port_data["total_value"], 2)


# ── Goal checker ──────────────────────────────────────────────────────────────

def check_goals(stats: dict, xp: int, net_worth: float, inventory: dict) -> list:
    """Return list of newly completed goal dicts."""
    completed_ids = set(session.get("completed_goals", []))
    newly = []
    for goal in lib_ecom.GOALS:
        gid = goal["id"]
        if gid in completed_ids:
            continue
        done = False
        cats = set(i["category"] for i in inventory.values())
        if   gid == "first_purchase":   done = stats.get("first_purchase_made", False)
        elif gid == "first_sale":        done = stats.get("total_units_sold", 0) >= 1
        elif gid == "profit_5_day":      done = stats.get("best_day_profit", 0.0) >= 5.0
        elif gid == "net_worth_60":      done = net_worth >= 60.0
        elif gid == "first_stock":       done = stats.get("stock_purchases_made", False)
        elif gid == "two_categories":    done = len(cats) >= 2
        elif gid == "sell_20_units":     done = stats.get("total_units_sold", 0) >= 20
        elif gid == "trend_rider":       done = stats.get("sold_during_trend", False)
        elif gid == "profitable_stock":  done = stats.get("profitable_stock_sells", 0) >= 1
        elif gid == "three_categories":  done = len(cats) >= 3
        elif gid == "level_2":           done = lib_ecom.calculate_user_level(xp)["level"] >= 2
        elif gid == "net_worth_100":     done = net_worth >= 100.0
        elif gid == "profit_25_day":     done = stats.get("best_day_profit", 0.0) >= 25.0
        elif gid == "net_worth_300":     done = net_worth >= 300.0
        elif gid == "sell_100_units":    done = stats.get("total_units_sold", 0) >= 100
        elif gid == "net_worth_1000":    done = net_worth >= 1000.0
        if done:
            newly.append(goal)
    return newly


def apply_goals(new_goals: list):
    """Award rewards for newly completed goals and update session."""
    if not new_goals:
        return 0.0, 0
    completed = session.get("completed_goals", [])
    bonus_cash = bonus_xp = 0
    for g in new_goals:
        completed.append(g["id"])
        bonus_cash += g["reward_cash"]
        bonus_xp   += g["reward_xp"]
    session["completed_goals"] = completed
    session["cash"] = round(session["cash"] + bonus_cash, 2)
    session["xp"]   = session.get("xp", 0) + bonus_xp
    session.modified = True
    return bonus_cash, bonus_xp


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("welcome.html")


@app.route("/game")
def game():
    if "cash" not in session:
        init_game()

    stock_prices   = get_stock_prices()
    portfolio_data = lib_stocks.calculate_portfolio_value(session.get("portfolio", {}), stock_prices)
    inv_value      = sum(i["qty"] * i["wholesale_cost"] for i in session.get("inventory", {}).values())
    net_worth      = round(session["cash"] + inv_value + portfolio_data["total_value"], 2)
    level_info     = lib_ecom.calculate_user_level(session.get("xp", 0))

    completed_ids = set(session.get("completed_goals", []))
    goals_display = [{**g, "completed": g["id"] in completed_ids} for g in lib_ecom.GOALS]

    pending_summary = session.pop("pending_summary", None)
    pending_event   = session.pop("pending_event", None)
    session.modified = True

    # --- Rival Leaderboard & Ticker ---
    rivals = session.get("rivals", [])
    leaderboard = lib_rivals.get_leaderboard(rivals, net_worth)
    rival_ticker = session.get("rival_ticker", [])
    if not rival_ticker:
        rival_ticker = lib_rivals.get_ticker_feed(rivals)

    return render_template(
        "game.html",
        cash=session["cash"], net_worth=net_worth, inv_value=inv_value,
        inventory=session.get("inventory", {}),
        portfolio=portfolio_data, stock_prices=stock_prices,
        xp=session.get("xp", 0), level_info=level_info,
        turn=session.get("turn", 1), categories=CATEGORIES,
        category_trends=session.get("category_trends", {}),
        net_worth_history=session.get("net_worth_history", [STARTING_CASH]),
        goals=goals_display, completed_count=len(completed_ids),
        event_history=session.get("event_history", []),
        active_events=session.get("active_events", []),
        pending_summary=pending_summary, pending_event=pending_event,
        starting_cash=STARTING_CASH,
        leaderboard=leaderboard, rival_ticker=rival_ticker,
    )


@app.route("/catalog")
def catalog():
    category = request.args.get("category", "All")
    search   = request.args.get("search", "").strip().lower()
    sort_by  = request.args.get("sort", "price_asc")
    page     = max(1, int(request.args.get("page", 1)))
    per_page = 18
    level    = lib_ecom.calculate_user_level(session.get("xp", 0))["level"]

    df = catalog_df.copy()
    if category != "All":
        df = df[df["category"] == category]
    if search:
        df = df[df["title"].str.lower().str.contains(search, na=False)]

    sort_map = {
        "price_asc":  ("wholesale_cost", True),
        "price_desc": ("wholesale_cost", False),
        "rating":     ("stars", False),
        "reviews":    ("reviews", False),
        "demand":     ("boughtInLastMonth", False),
    }
    col, asc = sort_map.get(sort_by, ("wholesale_cost", True))
    df = df.sort_values(col, ascending=asc)

    total = len(df)
    df    = df.iloc[(page - 1) * per_page : page * per_page]

    products = []
    for _, row in df.iterrows():
        p = {
            "asin":                str(row["asin"]),
            "title":               str(row["title"])[:65],
            "category":            str(row["category"]),
            "retail_price":        round(float(row["price"]), 2),
            "wholesale_cost":      round(float(row["wholesale_cost"]), 2),
            "stars":               round(float(row["stars"]), 1),
            "reviews":             int(row["reviews"]),
            "isBestSeller":        bool(row["isBestSeller"]),
            "boughtInLastMonth":   int(row.get("boughtInLastMonth", 0)),
            "market_demand_score": round(float(row.get("market_demand_score", 0.3)), 3),
            "productURL":          str(row.get("productURL", "#")),
        }
        if level >= 2:
            p["opportunity_score"] = round(float(row["opportunity_score"]), 1)
        products.append(p)

    return jsonify({
        "products": products, "total": total,
        "pages": max(1, (total + per_page - 1) // per_page), "page": page,
    })


@app.route("/buy_inventory", methods=["POST"])
def buy_inventory():
    data = request.get_json(force=True)
    asin = str(data.get("asin", ""))
    qty  = max(1, int(data.get("qty", 1)))

    rows = catalog_df[catalog_df["asin"] == asin]
    if rows.empty:
        return jsonify({"success": False, "error": "Product not found."})
    row   = rows.iloc[0]
    level = lib_ecom.calculate_user_level(session.get("xp", 0))["level"]

    discount   = 0.70 if level >= 4 else 1.0
    unit_cost  = round(float(row["wholesale_cost"]) * discount, 2)
    total_cost = round(unit_cost * qty, 2)

    if total_cost > session["cash"]:
        return jsonify({"success": False, "error": f"Need ${total_cost:,.2f}, you have ${session['cash']:,.2f}."})

    session["cash"] = round(session["cash"] - total_cost, 2)

    inventory = session.get("inventory", {})
    if asin in inventory:
        old_qty = inventory[asin]["qty"]
        new_qty = old_qty + qty
        blended = (inventory[asin]["wholesale_cost"] * old_qty + unit_cost * qty) / new_qty
        inventory[asin]["qty"]            = new_qty
        inventory[asin]["wholesale_cost"] = round(blended, 2)
    else:
        inventory[asin] = {
            "title":               str(row["title"])[:65],
            "category":            str(row["category"]),
            "qty":                 qty,
            "wholesale_cost":      unit_cost,
            "retail_price":        round(float(row["price"]), 2),
            "marketing_budget":    5.0,
            "stars":               round(float(row["stars"]), 1),
            "reviews":             int(row["reviews"]),
            "boughtInLastMonth":   int(row.get("boughtInLastMonth", 0)),
            "market_demand_score": round(float(row.get("market_demand_score", 0.3)), 3),
            "opportunity_score":   round(float(row["opportunity_score"]), 1),
        }
    session["inventory"] = inventory

    stats = session.get("stats", {})
    stats["first_purchase_made"] = True
    session["stats"] = stats

    stock_prices = get_stock_prices()
    nw           = current_net_worth(stock_prices)
    new_goals    = check_goals(stats, session.get("xp", 0), nw, inventory)
    bonus_cash, _ = apply_goals(new_goals)

    session.modified = True
    return jsonify({
        "success": True, "cash": session["cash"], "qty_added": qty,
        "new_goals": [g["title"] for g in new_goals],
    })

@app.route("/buy_pallet", methods=["POST"])
def buy_pallet():
    data = request.get_json(force=True)
    pallet_id = data.get("pallet_id", "")
    pallets = lib_ecom.MYSTERY_PALLETS
    if pallet_id not in pallets:
        return jsonify({"success": False, "msg": "Unknown pallet type."})
    cost = pallets[pallet_id]["cost"]
    if session.get("cash", 0) < cost:
        return jsonify({"success": False, "msg": "Not enough cash!"})
    session["cash"] -= cost
    result = lib_ecom.open_pallet(pallet_id, catalog_df)
    items = result["items"]
    ultra_rare = result["ultra_rare"]
    # Add items to inventory
    inv = session.setdefault("inventory", {})
    for item in items:
        asin = item["asin"]
        if asin in inv:
            inv[asin]["qty"] = inv[asin].get("qty", 0) + 1
        else:
            inv[asin] = {
                "title": item["title"],
                "category": item["category"],
                "wholesale_cost": item["wholesale_cost"],
                "retail_price": item["retail_price"],
                "qty": 1,
                "img": item.get("img", ""),
                "stars": item.get("stars", 4.0),
                "reviews": item.get("reviews", 0),
                "boughtInLastMonth": item.get("boughtInLastMonth", 0),
                "marketing_budget": item.get("marketing_budget", 0)
            }
    session.modified = True
    return jsonify({
        "success": True,
        "cash": session["cash"],
        "items": items,
        "ultra_rare": ultra_rare,
        "pallet_name": pallets[pallet_id]["name"]
    })



@app.route("/update_listing", methods=["POST"])
def update_listing():
    data             = request.get_json(force=True)
    asin             = str(data.get("asin", ""))
    retail_price     = max(0.01, float(data.get("retail_price", 0)))
    marketing_budget = max(0.0,  float(data.get("marketing_budget", 0)))

    inventory = session.get("inventory", {})
    if asin not in inventory:
        return jsonify({"success": False, "error": "Item not in inventory."})
    inventory[asin]["retail_price"]     = round(retail_price, 2)
    inventory[asin]["marketing_budget"] = round(marketing_budget, 2)
    session["inventory"] = inventory
    session.modified = True
    return jsonify({"success": True})


@app.route("/end_turn", methods=["POST"])
def end_turn():
    inventory       = session.get("inventory", {})
    category_trends = session.get("category_trends", {})
    stats           = session.get("stats", {})

    # ── Sales simulation ────────────────────────────────────────────────────
    total_revenue = total_cogs = total_marketing = 0.0
    items_sold = []
    units_this_turn = 0
    sold_during_trend_this_turn = False

    # Active lib_events affect this turn's demand & stock prices
    active_events = session.get("active_events", [])

    for asin, item in list(inventory.items()):
        if item["qty"] <= 0:
            continue
        cat        = item["category"]
        trend      = category_trends.get(cat, {})
        trend_mult = trend.get("multiplier", 1.0)
        # Compound category_trends multiplier with lib_events multiplier
        event_mult = lib_events.get_combined_category_multiplier(active_events, cat)
        mult       = round(trend_mult * event_mult, 4)

        units = lib_ecom.simulate_item_sales_for_turn(item, mult)
        total_marketing += item["marketing_budget"]

        if units > 0:
            revenue = units * item["retail_price"]
            cogs    = units * item["wholesale_cost"]
            profit  = revenue - cogs - item["marketing_budget"]
            total_revenue += revenue
            total_cogs    += cogs
            inventory[asin]["qty"] -= units
            units_this_turn += units
            if mult != 1.0:
                sold_during_trend_this_turn = True
            items_sold.append({
                "title":        item["title"],
                "category":     cat,
                "units_sold":   units,
                "revenue":      round(revenue, 2),
                "profit":       round(profit, 2),
                "trend_active": mult != 1.0,
            })

    session["inventory"] = {k: v for k, v in inventory.items() if v["qty"] > 0}

    ecom_profit     = total_revenue - total_cogs - total_marketing
    session["cash"] = round(session["cash"] + ecom_profit, 2)

    # ── Update running stats ────────────────────────────────────────────────
    stats["total_units_sold"] = stats.get("total_units_sold", 0) + units_this_turn
    if ecom_profit > stats.get("best_day_profit", 0.0):
        stats["best_day_profit"] = round(ecom_profit, 2)
    if sold_during_trend_this_turn:
        stats["sold_during_trend"] = True
    session["stats"] = stats

    # ── XP ──────────────────────────────────────────────────────────────────
    xp_gain   = max(0, int(ecom_profit / 4))
    old_level = lib_ecom.calculate_user_level(session.get("xp", 0))["level"]
    session["xp"] = session.get("xp", 0) + xp_gain
    new_level_info = lib_ecom.calculate_user_level(session["xp"])
    leveled_up     = new_level_info["level"] > old_level

    # ── Advance turn ─────────────────────────────────────────────────────────
    session["turn"] = session.get("turn", 1) + 1

    # ── Decay active trends ──────────────────────────────────────────────────
    updated_trends = {
        cat: {"multiplier": t["multiplier"], "turns_remaining": t["turns_remaining"] - 1}
        for cat, t in category_trends.items()
        if t["turns_remaining"] > 1
    }

    # ── Fire new event ───────────────────────────────────────────────────────
    new_event = lib_ecom.generate_random_event(CATEGORIES, turn=session["turn"])
    if new_event:
        for cat in new_event["categories"]:
            updated_trends[cat] = {
                "multiplier":      new_event["multiplier"],
                "turns_remaining": new_event["turns"],
            }
        hist = session.get("event_history", [])
        hist.insert(0, {
            "headline": new_event["headline"],
            "positive": new_event["positive"],
            "turn":     session["turn"],
            "is_mega":  new_event.get("is_mega", False),
        })
        session["event_history"] = hist[:8]

    session["category_trends"] = updated_trends

    # ── lib_events: tick active events then possibly fire a new one ──────────
    active_events = lib_events.tick_active_events(active_events)
    new_lib_event, next_event_turn = lib_events.trigger_daily_event(
        session["turn"], session.get("next_event_turn", 1)
    )
    if new_lib_event:
        active_events.append(new_lib_event)
        hist = session.get("event_history", [])
        positive = all(v >= 1.0 for v in new_lib_event["category_effects"].values())
        hist.insert(0, {
            "headline": f"{new_lib_event['title']} — {new_lib_event['description']}",
            "positive": positive,
            "turn":     session["turn"],
            "is_mega":  False,
        })
        session["event_history"] = hist[:8]
    session["active_events"]   = active_events
    session["next_event_turn"] = next_event_turn

    # ── Net worth snapshot ───────────────────────────────────────────────────
    stock_prices = get_stock_prices()
    nw           = current_net_worth(stock_prices)
    nw_hist      = session.get("net_worth_history", [STARTING_CASH])
    nw_hist.append(nw)
    session["net_worth_history"] = nw_hist[-50:]

    # ── Goal check ───────────────────────────────────────────────────────────
    new_goals = check_goals(stats, session["xp"], nw, session["inventory"])
    bonus_cash, _ = apply_goals(new_goals)
    if bonus_cash:
        nw = round(nw + bonus_cash, 2)

    # ── Pack summary for modal ───────────────────────────────────────────────
    session["pending_summary"] = {
        "turn":            session["turn"] - 1,
        "items_sold":      items_sold,
        "total_revenue":   round(total_revenue, 2),
        "total_cogs":      round(total_cogs, 2),
        "total_marketing": round(total_marketing, 2),
        "ecom_profit":     round(ecom_profit, 2),
        "xp_gain":         xp_gain,
        "leveled_up":      leveled_up,
        "new_level":       new_level_info,
        "net_worth":       round(nw, 2),
        "new_goals":       new_goals,
        "bonus_cash":      round(bonus_cash, 2),
    }
    session["pending_event"] = new_event

    # --- Simulate AI Rival Turns ---
    rivals = session.get("rivals", [])
    if rivals:
        ticker_msgs = lib_rivals.simulate_rival_turns(rivals, session.get("turn", 1))
        session["rivals"] = rivals
        # Keep last 10 ticker messages
        existing_ticker = session.get("rival_ticker", [])
        session["rival_ticker"] = (ticker_msgs + existing_ticker)[:10]

    session.modified = True

    return jsonify({"success": True, "redirect": url_for("game")})


@app.route("/api/active_events")
def api_active_events():
    """Return currently active lib_events for the UI news feed."""
    active = session.get("active_events", [])
    return jsonify({
        "active_events": active,
        "next_event_turn": session.get("next_event_turn", 1),
        "current_turn": session.get("turn", 1),
    })


@app.route("/buy_stock", methods=["POST"])
def buy_stock():
    data    = request.get_json(force=True)
    ticker  = str(data.get("ticker", "")).upper()
    dollars = float(data.get("dollars", 0))
    prices  = get_stock_prices()

    if ticker not in prices:
        return jsonify({"success": False, "error": "Invalid ticker."})

    result = lib_stocks.buy_shares(
        session.get("portfolio", {}), session["cash"],
        ticker, dollars, prices[ticker]["price"])

    if not result["success"]:
        return jsonify({"success": False, "error": result["error"]})

    session["portfolio"] = result["portfolio"]
    session["cash"]      = result["cash"]

    stats = session.get("stats", {})
    stats["stock_purchases_made"] = True
    session["stats"] = stats

    nw        = current_net_worth(prices)
    new_goals = check_goals(stats, session.get("xp", 0), nw, session.get("inventory", {}))
    apply_goals(new_goals)

    session.modified = True
    return jsonify({"success": True, "cash": session["cash"],
                    "new_goals": [g["title"] for g in new_goals]})


@app.route("/sell_stock", methods=["POST"])
def sell_stock():
    data   = request.get_json(force=True)
    ticker = str(data.get("ticker", "")).upper()
    shares = float(data.get("shares", 0))
    prices = get_stock_prices()

    if ticker not in prices:
        return jsonify({"success": False, "error": "Invalid ticker."})

    result = lib_stocks.sell_shares(
        session.get("portfolio", {}), session["cash"],
        ticker, shares, prices[ticker]["price"])

    if not result["success"]:
        return jsonify({"success": False, "error": result["error"]})

    session["portfolio"] = result["portfolio"]
    session["cash"]      = result["cash"]

    profit = result.get("profit", 0.0)
    if profit > 0:
        stats = session.get("stats", {})
        stats["profitable_stock_sells"] = stats.get("profitable_stock_sells", 0) + 1
        session["stats"] = stats
        nw        = current_net_worth(prices)
        new_goals = check_goals(stats, session.get("xp", 0), nw, session.get("inventory", {}))
        apply_goals(new_goals)

    session.modified = True
    return jsonify({"success": True, "cash": session["cash"], "profit": round(profit, 2)})


@app.route("/reset", methods=["POST"])
def reset():
    session.clear()
    return redirect(url_for("index"))



# ── Day Trading Routes ────────────────────────────────────────────────────────

@app.route("/daytrading/init", methods=["POST"])
def daytrading_init():
    """Initialize intraday price data for all stocks."""
    prices = get_stock_prices()
    intraday = {}
    current_prices = {}
    
    # Generate intraday prices for all stocks
    for symbol, data in prices.items():
        base_price = data["price"]
        ticks = lib_daytrading.generate_intraday_prices(base_price, num_ticks=30)
        intraday[symbol] = ticks
        current_prices[symbol] = ticks[0]["price"] if ticks else base_price
    
    # Initialize session
    session["intraday_prices"] = intraday
    session["current_tick"] = 0
    session["daytrading_positions"] = {}
    session["daytrading_stats"] = lib_daytrading.init_daytrading_stats()
    session.modified = True
    
    return jsonify({
        "success": True,
        "current_tick": 0,
        "prices": current_prices,
        "price_changes": {sym: 0 for sym in current_prices},
        "positions": {},
        "stats": {
            "total_trades": 0,
            "realized_pnl": 0.0
        },
        "history": [],
        "cash": session.get("cash", 0)
    })


@app.route("/daytrading/tick", methods=["POST"])
def daytrading_tick():
    """Advance to next price tick."""
    current_tick = session.get("current_tick", 0)
    current_tick += 1
    session["current_tick"] = current_tick
    session.modified = True
    
    intraday = session.get("intraday_prices", {})
    current_prices = {}
    price_changes = {}
    
    # Calculate current prices and changes
    for symbol, ticks in intraday.items():
        current_price = lib_daytrading.get_current_tick_price(ticks, current_tick)
        current_prices[symbol] = current_price
        
        # Calculate price change from previous tick
        if current_tick > 0:
            prev_price = lib_daytrading.get_current_tick_price(ticks, current_tick - 1)
            price_changes[symbol] = round(current_price - prev_price, 2)
        else:
            price_changes[symbol] = 0
    
    # Get positions and stats
    positions = session.get("daytrading_positions", {})
    stats = session.get("daytrading_stats", lib_daytrading.init_daytrading_stats())
    
    # Check if session should end (30 ticks)
    session_ended = current_tick >= 30
    final_pnl = 0
    
    if session_ended:
        # Calculate final P&L including unrealized positions
        for symbol, pos in positions.items():
            current_price = current_prices.get(symbol, 0)
            pnl_data = lib_daytrading.calculate_position_pnl(pos, current_price)
            final_pnl += pnl_data["unrealized_pnl"]
        
        final_pnl = round(stats.get("total_profit", 0) + final_pnl, 2)
        
        # Add final P&L to player cash
        session["cash"] = round(session.get("cash", 0) + final_pnl, 2)
        
        # Reset day trading state
        session["daytrading_positions"] = {}
        session["intraday_prices"] = {}
        session["current_tick"] = 0
        session.modified = True
    
    return jsonify({
        "success": True,
        "current_tick": current_tick,
        "prices": current_prices,
        "price_changes": price_changes,
        "positions": positions,
        "stats": {
            "total_trades": stats.get("total_trades", 0),
            "realized_pnl": stats.get("total_profit", 0)
        },
        "history": stats.get("trade_history", []),
        "cash": session.get("cash", 0),
        "session_ended": session_ended,
        "final_pnl": final_pnl if session_ended else 0
    })


@app.route("/daytrading/buy", methods=["POST"])
def daytrading_buy():
    """Execute a day trading buy order."""
    data = request.get_json()
    symbol = data.get("symbol")
    quantity = int(data.get("quantity", 0))
    
    # Get current price
    intraday = session.get("intraday_prices", {})
    current_tick = session.get("current_tick", 0)
    
    if symbol not in intraday:
        return jsonify({"success": False, "message": "Invalid symbol"})
    
    current_price = lib_daytrading.get_current_tick_price(intraday[symbol], current_tick)
    cash = session.get("cash", 0)
    
    # Validate
    valid, error = lib_daytrading.validate_buy_order(symbol, quantity, current_price, cash)
    if not valid:
        return jsonify({"success": False, "message": error})
    
    # Execute
    result = lib_daytrading.execute_buy(symbol, quantity, current_price, cash)
    session["cash"] = result["new_cash"]
    
    # Update positions
    positions = session.get("daytrading_positions", {})
    positions = lib_daytrading.add_to_position(positions, symbol, quantity, current_price)
    session["daytrading_positions"] = positions
    
    # Update stats
    stats = session.get("daytrading_stats", lib_daytrading.init_daytrading_stats())
    result["tick"] = current_tick
    stats = lib_daytrading.update_stats(stats, result)
    session["daytrading_stats"] = stats
    
    # Get all current prices
    current_prices = {}
    for sym, ticks in intraday.items():
        current_prices[sym] = lib_daytrading.get_current_tick_price(ticks, current_tick)
    
    session.modified = True
    return jsonify({
        "success": True,
        "price": current_price,
        "cash": session["cash"],
        "positions": positions,
        "prices": current_prices,
        "stats": {
            "total_trades": stats.get("total_trades", 0),
            "realized_pnl": stats.get("total_profit", 0)
        },
        "history": stats.get("trade_history", [])
    })


@app.route("/daytrading/sell", methods=["POST"])
def daytrading_sell():
    """Execute a day trading sell order."""
    data = request.get_json()
    symbol = data.get("symbol")
    quantity = int(data.get("quantity", 0))
    
    positions = session.get("daytrading_positions", {})
    
    if symbol not in positions:
        return jsonify({"success": False, "message": "No position in this symbol"})
    
    position = positions[symbol]
    
    # Validate
    valid, error = lib_daytrading.validate_sell_order(symbol, quantity, position["quantity"])
    if not valid:
        return jsonify({"success": False, "message": error})
    
    # Get current price
    intraday = session.get("intraday_prices", {})
    current_tick = session.get("current_tick", 0)
    current_price = lib_daytrading.get_current_tick_price(intraday[symbol], current_tick)
    
    # Execute
    cash = session.get("cash", 0)
    avg_buy_price = position["avg_price"]
    result = lib_daytrading.execute_sell(symbol, quantity, current_price, avg_buy_price, cash)
    
    session["cash"] = result["new_cash"]
    
    # Update positions
    positions = lib_daytrading.remove_from_position(positions, symbol, quantity)
    session["daytrading_positions"] = positions
    
    # Update stats
    stats = session.get("daytrading_stats", lib_daytrading.init_daytrading_stats())
    result["tick"] = current_tick
    stats = lib_daytrading.update_stats(stats, result)
    session["daytrading_stats"] = stats
    
    # Get all current prices
    current_prices = {}
    for sym, ticks in intraday.items():
        current_prices[sym] = lib_daytrading.get_current_tick_price(ticks, current_tick)
    
    session.modified = True
    return jsonify({
        "success": True,
        "price": current_price,
        "cash": session["cash"],
        "positions": positions,
        "prices": current_prices,
        "stats": {
            "total_trades": stats.get("total_trades", 0),
            "realized_pnl": stats.get("total_profit", 0)
        },
        "history": stats.get("trade_history", [])
    })


@app.route("/daytrading/status", methods=["GET"])
def daytrading_status():
    """Get current day trading status including positions and P&L."""
    positions = session.get("daytrading_positions", {})
    intraday = session.get("intraday_prices", {})
    current_tick = session.get("current_tick", 0)
    stats = session.get("daytrading_stats", lib_daytrading.init_daytrading_stats())
    
    # Calculate current P&L for each position
    positions_with_pnl = {}
    total_market_value = 0
    total_unrealized_pnl = 0
    
    for symbol, pos in positions.items():
        current_price = lib_daytrading.get_current_tick_price(intraday.get(symbol, []), current_tick)
        pnl = lib_daytrading.calculate_position_pnl(pos, current_price)
        
        positions_with_pnl[symbol] = {
            **pos,
            **pnl,
            "current_price": current_price
        }
        
        total_market_value += pnl["market_value"]
        total_unrealized_pnl += pnl["unrealized_pnl"]
    
    return jsonify({
        "success": True,
        "positions": positions_with_pnl,
        "stats": stats,
        "current_tick": current_tick,
        "total_market_value": round(total_market_value, 2),
        "total_unrealized_pnl": round(total_unrealized_pnl, 2),
        "cash": session.get("cash", 0)
    })
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
