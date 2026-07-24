"""
MarketShark Stock Market Engine
Fetches real-time prices via yfinance with offline fallback.
Manages portfolio positions, cost basis, and P&L calculations.
"""

TICKERS = {
    "AMZN": {"name": "Amazon", "emoji": "📦", "sector": "E-Commerce"},
    "NVDA": {"name": "NVIDIA", "emoji": "🎮", "sector": "AI / Chips"},
    "RBLX": {"name": "Roblox", "emoji": "🎲", "sector": "Gaming"},
    "NKE":  {"name": "Nike",   "emoji": "👟", "sector": "Sportswear"},
    "SONY": {"name": "Sony",   "emoji": "🎵", "sector": "Entertainment"},
}

# Offline fallback prices (approximate July 2026 levels)
FALLBACK_PRICES = {
    "AMZN": 213.00,
    "NVDA": 135.00,
    "RBLX":  37.50,
    "NKE":   72.00,
    "SONY":  19.20,
}


def fetch_stock_market_data() -> dict:
    """
    Returns current price + daily change for each tracked ticker.
    Falls back gracefully to FALLBACK_PRICES if yfinance is unavailable.
    """
    result = {}
    try:
        import yfinance as yf

        tickers_str = " ".join(TICKERS.keys())
        data = yf.download(tickers_str, period="2d", progress=False, auto_adjust=True)
        closes = data.get("Close", data)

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
                    raise ValueError("No price data")

                change_pct = ((current - prev) / prev) * 100 if prev > 0 else 0.0
                result[ticker] = {
                    "price":      round(current, 2),
                    "prev_close": round(prev, 2),
                    "change_pct": round(change_pct, 2),
                    **TICKERS[ticker],
                }
            except Exception:
                result[ticker] = _fallback_entry(ticker)

    except Exception:
        for ticker in TICKERS:
            result[ticker] = _fallback_entry(ticker)

    return result


def _fallback_entry(ticker: str) -> dict:
    price = FALLBACK_PRICES.get(ticker, 100.0)
    return {
        "price":      price,
        "prev_close": price,
        "change_pct": 0.0,
        **TICKERS[ticker],
    }


def buy_shares(portfolio: dict, cash: float, ticker: str, dollars: float, current_price: float) -> dict:
    """Purchase `dollars` worth of `ticker`. Uses dollar-cost averaging for cost basis."""
    if dollars <= 0:
        return {"success": False, "error": "Enter an amount to invest."}
    if dollars > cash:
        return {"success": False, "error": f"Not enough cash. You have ${cash:,.2f}."}
    if current_price <= 0:
        return {"success": False, "error": "Invalid stock price."}

    shares_bought = dollars / current_price
    port = {k: dict(v) for k, v in portfolio.items()}

    if ticker in port:
        old_shares = port[ticker]["shares"]
        old_basis  = port[ticker]["cost_basis"]
        new_shares = old_shares + shares_bought
        new_basis  = (old_basis * old_shares + dollars) / new_shares
        port[ticker] = {"shares": round(new_shares, 6), "cost_basis": round(new_basis, 4)}
    else:
        port[ticker] = {"shares": round(shares_bought, 6), "cost_basis": round(current_price, 4)}

    return {"success": True, "portfolio": port, "cash": round(cash - dollars, 2)}


def sell_shares(portfolio: dict, cash: float, ticker: str, shares_to_sell: float, current_price: float) -> dict:
    """Sell a specific number of shares, adding proceeds to cash."""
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

    if remaining < 0.0001:
        del port[ticker]
    else:
        port[ticker]["shares"] = round(remaining, 6)

    return {"success": True, "portfolio": port, "cash": round(cash + proceeds, 2)}


def calculate_portfolio_value(portfolio: dict, stock_prices: dict) -> dict:
    """Compute total market value, cost basis, unrealized P&L, and per-holding breakdown."""
    total_value = 0.0
    total_cost  = 0.0
    holdings    = []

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
            "shares":        round(pos["shares"], 4),
            "cost_basis":    round(pos["cost_basis"], 2),
            "current_price": price,
            "market_value":  round(market_value, 2),
            "pnl":           round(pnl, 2),
            "pnl_pct":       round(pnl_pct, 2),
        })

    return {
        "total_value":   round(total_value, 2),
        "total_cost":    round(total_cost, 2),
        "unrealized_pnl": round(total_value - total_cost, 2),
        "holdings":      holdings,
    }
