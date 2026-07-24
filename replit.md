# MarketShark 🦈

An educational, interactive web-based E-Commerce & Stock Trading Simulator built with Python/Flask.

## What It Does

Players manage a virtual business starting with **$10,000 cash**. Each "day" (turn) you:
1. **Browse & Buy** wholesale products from the Amazon catalog at ~50% of retail price
2. **Set retail prices** and allocate marketing budgets per product
3. **Simulate a sales day** — AI buyer personas (Bargain Hunters, Quality Seekers, Impulse Shoppers) purchase your products using a Poisson demand model
4. **Trade stocks** — invest profits into AMZN, NVDA, RBLX, NKE, or SONY using real-time prices
5. **Level up** via XP earned from profits, unlocking new features over time

## Tech Stack

- **Backend:** Python 3 / Flask
- **Sessions:** Flask-Session (filesystem backend — handles large game state)
- **Data:** pandas, numpy, scikit-learn
- **Stocks:** yfinance (real-time prices with offline fallback)
- **Frontend:** Bootstrap 5 dark theme, Chart.js, vanilla JS

## How to Run

```bash
python app.py
```

Runs on port 5000.

## File Structure

| File | Purpose |
|------|---------|
| `app.py` | Flask routes, session management, game turn logic |
| `lib_ecom.py` | E-commerce engine: catalog loader, sales simulation, event system, XP/leveling |
| `lib_stocks.py` | Stock market engine: yfinance fetch, buy/sell, portfolio P&L |
| `templates/game.html` | Full dark-mode game UI |
| `amazon_products.csv` | Product catalog (wholesale source data) |

## Level Progression

| Level | Name | XP Required | Unlocks |
|-------|------|-------------|---------|
| 1 | 🏠 Garage Reseller | 0 | Basic buy/sell |
| 2 | 📊 Market Analyst | 500 | Opportunity Scores, Analytics tab |
| 3 | 🦈 Product Shark | 2,000 | AI Demand Simulator, Batch editing |
| 4 | 💰 E-Com Tycoon | 5,000 | 30% bulk discount, Advanced trading |

## Sales Simulation Model

Each product's sales are driven by a **hidden Opportunity Score** (0–100) computed from star ratings, review count, discount depth, and market velocity. This score sets base demand (never visible to the player). Three buyer personas then modify it:

- **Bargain Hunters (25%)** — prefer low markup over wholesale
- **Quality Seekers (40%)** — love high star ratings and many reviews
- **Impulse Shoppers (35%)** — respond to marketing budget spend

Actual units sold are drawn from a **Poisson distribution**, making each day feel different.

## User Preferences

- Keep the dark blue/cyan game aesthetic (`#070d1a` background, `#00d4ff` accent)
- The opportunity score must remain hidden from the player in the UI
- Session data stored server-side (filesystem) to avoid cookie size limits
