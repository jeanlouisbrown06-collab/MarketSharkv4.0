"""
MarketShark Stock Market Engine — 15 real tickers powered by yfinance.
"""

# ── 15 tickers with category correlation hints for the trend engine ───────────
TICKERS = {
    "AMZN": {"name": "Amazon",    "emoji": "📦", "sector": "E-Commerce",   "color": "#f59e0b"},
    "AAPL": {"name": "Apple",     "emoji": "🍎", "sector": "Big Tech",     "color": "#94a3b8"},
    "MSFT": {"name": "Microsoft", "emoji": "💻", "sector": "Big Tech",     "color": "#0ea5e9"},
    "NVDA": {"name": "NVIDIA",    "emoji": "🎮", "sector": "AI / Chips",   "color": "#22c55e"},
    "TSLA": {"name": "Tesla",     "emoji": "⚡", "sector": "EV / Energy",  "color": "#ef4444"},
    "META": {"name": "Meta",      "emoji": "👥", "sector": "Social Media", "color": "#3b82f6"},
    "GOOGL":{"name": "Alphabet",  "emoji": "🔍", "sector": "Big Tech",     "color": "#f59e0b"},
    "NFLX": {"name": "Netflix",   "emoji": "🎬", "sector": "Streaming",    "color": "#ef4444"},
    "RBLX": {"name": "Roblox",    "emoji": "🎲", "sector": "Gaming",       "color": "#8b5cf6"},
    "DIS":  {"name": "Disney",    "emoji": "🏰", "sector": "Entertainment","color": "#0ea5e9"},
    "NKE":  {"name": "Nike",      "emoji": "👟", "sector": "Sportswear",   "color": "#f97316"},
    "WMT":  {"name": "Walmart",   "emoji": "🛒", "sector": "Retail",       "color": "#16a34a"},
    "SBUX": {"name": "Starbucks", "emoji": "☕", "sector": "Food & Bev",   "color": "#16a34a"},
    "SNAP": {"name": "Snap",      "emoji": "👻", "sector": "Social Media", "color": "#facc15"},
    "SPOT": {"name": "Spotify",   "emoji": "🎧", "sector": "Music / Audio","color": "#22c55e"},
}

# Offline fallback prices (approximate July 2026 levels)
FALLBACK_PRICES = {
    "AMZN":  213.00, "AAPL":  211.00, "MSFT":  478.00, "NVDA":  135.00,
    "TSLA":  248.00, "META":  734.00, "GOOGL": 190.00, "NFLX":  1255.00,
    "RBLX":   37.50, "DIS":    90.00, "NKE":    72.00, "WMT":    98.00,
    "SBUX":   85.00, "SNAP":    9.50, "SPOT":  650.00,
}


def fetch_stock_market_data() -> dict:
    """
    Returns price + daily % change for every ticker.
    Falls back gracefully if yfinance or network is unavailable.
    """
    result = {}
    try:
        import yfinance as yf

        tickers_str = " ".join(TICKERS.keys())
        raw = yf.download(tickers_str, period="2d", progress=False, auto_adjust=True)
        closes = raw.get("Close", raw)

        for ticker in TICKERS:
            try:
                series = closes[ticker].dropna()
                if len(series) >= 2:
                    current = float(series.iloc[-1])
                    prev    = float(series.iloc[-2])
                elif len(series) == 1:
                    current = float(series.iloc[-1])
                    prev    = FALLBACK_PRICES.get(ticker, current)
                else:
                    raise ValueError("no data")
                change_pct = ((current - prev) / prev * 100) if prev > 0 else 0.0
                result[ticker] = {
                    "price":      round(current, 2),
                    "prev_close": round(prev, 2),
                    "change_pct": round(change_pct, 2),
                    **TICKERS[ticker],
                }
            except Exception:
                result[ticker] = _fallback(ticker)

    except Exception:
        for t in TICKERS:
            result[t] = _fallback(t)

    return result


def _fallback(ticker: str) -> dict:
    p = FALLBACK_PRICES.get(ticker, 100.0)
    return {"price": p, "prev_close": p, "change_pct": 0.0, **TICKERS[ticker]}


def buy_shares(portfolio: dict, cash: float, ticker: str,
               dollars: float, current_price: float) -> dict:
    if dollars <= 0:
        return {"success": False, "error": "Enter an amount to invest."}
    if dollars > cash:
        return {"success": False, "error": f"Not enough cash. You have ${cash:,.2f}."}
    if current_price <= 0:
        return {"success": False, "error": "Invalid stock price."}

    shares_bought = dollars / current_price
    port = {k: dict(v) for k, v in portfolio.items()}

    if ticker in port:
        old_s, old_b = port[ticker]["shares"], port[ticker]["cost_basis"]
        new_s = old_s + shares_bought
        port[ticker] = {
            "shares":     round(new_s, 6),
            "cost_basis": round((old_b * old_s + dollars) / new_s, 4),
        }
    else:
        port[ticker] = {"shares": round(shares_bought, 6), "cost_basis": round(current_price, 4)}

    return {"success": True, "portfolio": port, "cash": round(cash - dollars, 2)}


def sell_shares(portfolio: dict, cash: float, ticker: str,
                shares_to_sell: float, current_price: float) -> dict:
    port = {k: dict(v) for k, v in portfolio.items()}
    if ticker not in port:
        return {"success": False, "error": "You don't own any shares of this stock."}
    if shares_to_sell <= 0:
        return {"success": False, "error": "Enter a positive number of shares to sell."}

    owned = port[ticker]["shares"]
    if shares_to_sell > owned + 1e-9:
        return {"success": False, "error": f"You only own {owned:.4f} shares."}

    proceeds  = shares_to_sell * current_price
    remaining = owned - shares_to_sell
    cost_basis = port[ticker]["cost_basis"]

    if remaining < 0.0001:
        del port[ticker]
    else:
        port[ticker]["shares"] = round(remaining, 6)

    profit = proceeds - shares_to_sell * cost_basis
    return {
        "success":   True,
        "portfolio": port,
        "cash":      round(cash + proceeds, 2),
        "profit":    round(profit, 2),
    }


def calculate_portfolio_value(portfolio: dict, stock_prices: dict) -> dict:
    total_value = total_cost = 0.0
    holdings = []
    for ticker, pos in portfolio.items():
        if ticker not in stock_prices:
            continue
        price        = stock_prices[ticker]["price"]
        market_value = pos["shares"] * price
        cost_value   = pos["shares"] * pos["cost_basis"]
        pnl          = market_value - cost_value
        pnl_pct      = (pnl / max(cost_value, 0.01)) * 100
        total_value += market_value
        total_cost  += cost_value
        holdings.append({
            "ticker":        ticker,
            "name":          stock_prices[ticker]["name"],
            "emoji":         stock_prices[ticker]["emoji"],
            "color":         stock_prices[ticker]["color"],
            "shares":        round(pos["shares"], 4),
            "cost_basis":    round(pos["cost_basis"], 2),
            "current_price": price,
            "market_value":  round(market_value, 2),
            "pnl":           round(pnl, 2),
            "pnl_pct":       round(pnl_pct, 2),
        })
    return {
        "total_value":    round(total_value, 2),
        "total_cost":     round(total_cost, 2),
        "unrealized_pnl": round(total_value - total_cost, 2),
        "holdings":       holdings,
    }
