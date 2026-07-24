import os
import random
from flask import Flask, render_template, request, session, jsonify, redirect, url_for

import lib_ecom
import lib_stocks

app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "marketshark-dev-fallback")

# ── Server-side filesystem sessions (avoids 4 KB cookie limit) ──────────────
app.config["SESSION_TYPE"] = "filesystem"
app.config["SESSION_FILE_DIR"] = "./.flask_sessions"
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_USE_SIGNER"] = True

from flask_session import Session
Session(app)

# ── Load catalog once at startup ─────────────────────────────────────────────
catalog_df = lib_ecom.load_sourcing_catalog("amazon_products.csv")
CATEGORIES = sorted(catalog_df["category"].dropna().unique().tolist())

STARTING_CASH = 10_000.00


# ── Helpers ──────────────────────────────────────────────────────────────────

def init_game():
    session["cash"] = STARTING_CASH
    session["inventory"] = {}        # {asin: item_dict}
    session["portfolio"] = {}        # {ticker: {shares, cost_basis}}
    session["xp"] = 0
    session["turn"] = 1
    session["net_worth_history"] = [STARTING_CASH]
    session["category_trends"] = {}  # {category: {multiplier, turns_remaining}}
    session["pending_summary"] = None
    session["pending_event"] = None
    session.modified = True


def current_net_worth(stock_prices: dict) -> float:
    inv_value = sum(
        item["qty"] * item["wholesale_cost"]
        for item in session.get("inventory", {}).values()
    )
    port_data = lib_stocks.calculate_portfolio_value(
        session.get("portfolio", {}), stock_prices
    )
    return round(session["cash"] + inv_value + port_data["total_value"], 2)


# ── Routes ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    if "cash" not in session:
        init_game()

    stock_prices = lib_stocks.fetch_stock_market_data()
    portfolio_data = lib_stocks.calculate_portfolio_value(
        session.get("portfolio", {}), stock_prices
    )

    inv_value = sum(
        item["qty"] * item["wholesale_cost"]
        for item in session.get("inventory", {}).values()
    )
    net_worth = round(session["cash"] + inv_value + portfolio_data["total_value"], 2)
    level_info = lib_ecom.calculate_user_level(session.get("xp", 0))

    # Pop pending modal data so it only shows once
    pending_summary = session.pop("pending_summary", None)
    pending_event   = session.pop("pending_event", None)
    session.modified = True

    return render_template(
        "game.html",
        cash=session["cash"],
        net_worth=net_worth,
        inv_value=inv_value,
        inventory=session.get("inventory", {}),
        portfolio=portfolio_data,
        stock_prices=stock_prices,
        xp=session.get("xp", 0),
        level_info=level_info,
        turn=session.get("turn", 1),
        categories=CATEGORIES,
        category_trends=session.get("category_trends", {}),
        net_worth_history=session.get("net_worth_history", [STARTING_CASH]),
        pending_summary=pending_summary,
        pending_event=pending_event,
    )


@app.route("/catalog")
def catalog():
    """JSON endpoint for paginated catalog browsing."""
    category  = request.args.get("category", "All")
    search    = request.args.get("search", "").strip().lower()
    page      = max(1, int(request.args.get("page", 1)))
    per_page  = 18
    level     = lib_ecom.calculate_user_level(session.get("xp", 0))["level"]

    df = catalog_df.copy()
    if category != "All":
        df = df[df["category"] == category]
    if search:
        df = df[df["title"].str.lower().str.contains(search, na=False)]

    total = len(df)
    df    = df.iloc[(page - 1) * per_page : page * per_page]

    products = []
    for _, row in df.iterrows():
        p = {
            "asin":           str(row["asin"]),
            "title":          str(row["title"])[:65],
            "category":       str(row["category"]),
            "retail_price":   round(float(row["price"]), 2),
            "wholesale_cost": round(float(row["wholesale_cost"]), 2),
            "stars":          round(float(row["stars"]), 1),
            "reviews":        int(row["reviews"]),
            "isBestSeller":   bool(row["isBestSeller"]),
            "productURL":     str(row.get("productURL", "#")),
        }
        if level >= 2:
            p["opportunity_score"] = round(float(row["opportunity_score"]), 1)
        products.append(p)

    return jsonify({
        "products": products,
        "total":    total,
        "pages":    max(1, (total + per_page - 1) // per_page),
        "page":     page,
    })


@app.route("/buy_inventory", methods=["POST"])
def buy_inventory():
    data  = request.get_json(force=True)
    asin  = str(data.get("asin", ""))
    qty   = max(1, int(data.get("qty", 1)))

    rows = catalog_df[catalog_df["asin"] == asin]
    if rows.empty:
        return jsonify({"success": False, "error": "Product not found in catalog."})

    row  = rows.iloc[0]
    level = lib_ecom.calculate_user_level(session.get("xp", 0))["level"]

    # Level 4 bulk discount (30% off wholesale)
    discount = 0.70 if level >= 4 else 1.0
    unit_cost = round(float(row["wholesale_cost"]) * discount, 2)
    total_cost = round(unit_cost * qty, 2)

    if total_cost > session["cash"]:
        return jsonify({"success": False, "error": f"Not enough cash! Need ${total_cost:,.2f}, have ${session['cash']:,.2f}."})

    session["cash"] = round(session["cash"] - total_cost, 2)

    inventory = session.get("inventory", {})
    if asin in inventory:
        old_qty      = inventory[asin]["qty"]
        old_basis    = inventory[asin]["wholesale_cost"]
        new_qty      = old_qty + qty
        blended      = (old_basis * old_qty + unit_cost * qty) / new_qty
        inventory[asin]["qty"]            = new_qty
        inventory[asin]["wholesale_cost"] = round(blended, 2)
    else:
        inventory[asin] = {
            "title":            str(row["title"])[:65],
            "category":         str(row["category"]),
            "qty":              qty,
            "wholesale_cost":   unit_cost,
            "retail_price":     round(float(row["price"]), 2),
            "marketing_budget": 10.0,
            "stars":            round(float(row["stars"]), 1),
            "reviews":          int(row["reviews"]),
            "opportunity_score": round(float(row["opportunity_score"]), 1),
        }

    session["inventory"] = inventory
    session.modified = True

    return jsonify({"success": True, "cash": session["cash"], "qty_added": qty})


@app.route("/update_listing", methods=["POST"])
def update_listing():
    data              = request.get_json(force=True)
    asin              = str(data.get("asin", ""))
    retail_price      = max(0.01, float(data.get("retail_price", 0)))
    marketing_budget  = max(0.0,  float(data.get("marketing_budget", 0)))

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
    inventory        = session.get("inventory", {})
    category_trends  = session.get("category_trends", {})

    # ── E-Commerce Sales Simulation ───────────────────────────────────────
    total_revenue = total_cogs = total_marketing = 0.0
    items_sold    = []

    for asin, item in list(inventory.items()):
        if item["qty"] <= 0:
            continue
        cat_mult = category_trends.get(item["category"], {}).get("multiplier", 1.0)
        units    = lib_ecom.simulate_item_sales_for_turn(item, cat_mult)

        # Marketing cost paid regardless of sales
        total_marketing += item["marketing_budget"]

        if units > 0:
            revenue = units * item["retail_price"]
            cogs    = units * item["wholesale_cost"]
            profit  = revenue - cogs - item["marketing_budget"]

            total_revenue  += revenue
            total_cogs     += cogs
            inventory[asin]["qty"] -= units

            items_sold.append({
                "title":      item["title"],
                "units_sold": units,
                "revenue":    round(revenue, 2),
                "profit":     round(profit, 2),
            })

    # Remove zero-stock items
    session["inventory"] = {k: v for k, v in inventory.items() if v["qty"] > 0}

    ecom_profit = total_revenue - total_cogs - total_marketing
    session["cash"] = round(session["cash"] + ecom_profit, 2)

    # ── XP Gain ───────────────────────────────────────────────────────────
    xp_gain = max(0, int(ecom_profit / 5))   # 1 XP per $5 net profit
    old_level = lib_ecom.calculate_user_level(session.get("xp", 0))["level"]
    session["xp"] = session.get("xp", 0) + xp_gain
    new_level_info = lib_ecom.calculate_user_level(session["xp"])
    leveled_up = new_level_info["level"] > old_level

    # ── Advance Turn ──────────────────────────────────────────────────────
    session["turn"] = session.get("turn", 1) + 1

    # ── Decay Active Trends ───────────────────────────────────────────────
    updated_trends = {}
    for cat, trend in category_trends.items():
        if trend["turns_remaining"] > 1:
            updated_trends[cat] = {
                "multiplier":       trend["multiplier"],
                "turns_remaining":  trend["turns_remaining"] - 1,
            }

    # ── Random Event (20% chance per turn) ───────────────────────────────
    new_event = None
    if random.random() < 0.20:
        new_event = lib_ecom.generate_random_event(CATEGORIES)
        if new_event:
            updated_trends[new_event["category"]] = {
                "multiplier":      new_event["multiplier"],
                "turns_remaining": new_event["turns"],
            }

    session["category_trends"] = updated_trends

    # ── Net Worth Snapshot ────────────────────────────────────────────────
    stock_prices = lib_stocks.fetch_stock_market_data()
    nw           = current_net_worth(stock_prices)
    history      = session.get("net_worth_history", [STARTING_CASH])
    history.append(nw)
    session["net_worth_history"] = history[-50:]

    # ── Stash summary for modal display ──────────────────────────────────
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
        "net_worth":       nw,
    }
    session["pending_event"] = new_event
    session.modified = True

    return jsonify({"success": True, "redirect": url_for("index")})


@app.route("/buy_stock", methods=["POST"])
def buy_stock():
    data         = request.get_json(force=True)
    ticker       = str(data.get("ticker", "")).upper()
    dollars      = float(data.get("dollars", 0))
    stock_prices = lib_stocks.fetch_stock_market_data()

    if ticker not in stock_prices:
        return jsonify({"success": False, "error": "Invalid ticker."})

    result = lib_stocks.buy_shares(
        session.get("portfolio", {}),
        session["cash"],
        ticker,
        dollars,
        stock_prices[ticker]["price"],
    )
    if result["success"]:
        session["portfolio"] = result["portfolio"]
        session["cash"]      = result["cash"]
        session.modified     = True
        return jsonify({"success": True, "cash": session["cash"]})

    return jsonify({"success": False, "error": result["error"]})


@app.route("/sell_stock", methods=["POST"])
def sell_stock():
    data         = request.get_json(force=True)
    ticker       = str(data.get("ticker", "")).upper()
    shares       = float(data.get("shares", 0))
    stock_prices = lib_stocks.fetch_stock_market_data()

    if ticker not in stock_prices:
        return jsonify({"success": False, "error": "Invalid ticker."})

    result = lib_stocks.sell_shares(
        session.get("portfolio", {}),
        session["cash"],
        ticker,
        shares,
        stock_prices[ticker]["price"],
    )
    if result["success"]:
        session["portfolio"] = result["portfolio"]
        session["cash"]      = result["cash"]
        session.modified     = True
        return jsonify({"success": True, "cash": session["cash"]})

    return jsonify({"success": False, "error": result["error"]})


@app.route("/reset", methods=["POST"])
def reset():
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
