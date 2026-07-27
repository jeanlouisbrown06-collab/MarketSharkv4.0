"""
lib_daytrading.py – Intra-turn day trading with real-time price fluctuations.
Players can buy/sell stocks multiple times per turn with fees.
"""

import random
from datetime import datetime


# ── Configuration ─────────────────────────────────────────────────────────────

TRADING_FEE_PCT = 0.001  # 0.1% per trade
MIN_POSITION_SIZE = 0.50  # Minimum $0.50 per trade
MAX_POSITION_PERCENT = 0.30  # Max 30% of cash per single position


# ── Price Movement Simulation ─────────────────────────────────────────────────

def generate_intraday_prices(base_price: float, num_ticks: int = 10) -> list:
    """
    Generate simulated intraday price movements.
    Returns list of dicts: {"timestamp": str, "price": float, "change": float}
    """
    prices = []
    current_price = base_price
    
    for i in range(num_ticks):
        # Random walk with slight upward bias
        change_pct = random.uniform(-0.03, 0.035)  # -3% to +3.5% per tick
        
        # Add volatility clustering
        if prices and abs(prices[-1]["change"]) > 0.02:
            change_pct *= 1.3  # More volatility follows volatility
        
        change_amount = round(current_price * change_pct, 2)
        current_price = round(current_price + change_amount, 2)
        current_price = max(current_price, 0.01)  # Never negative
        
        prices.append({
            "tick": i + 1,
            "price": current_price,
            "change": change_amount,
            "change_pct": round(change_pct * 100, 2)
        })
    
    return prices


def get_current_tick_price(intraday_data: list, tick_index: int) -> float:
    """Get price at specific tick, or latest if out of range."""
    if not intraday_data:
        return 0.0
    if tick_index >= len(intraday_data):
        return intraday_data[-1]["price"]
    return intraday_data[tick_index]["price"]


# ── Day Trading Operations ────────────────────────────────────────────────────

def validate_buy_order(symbol: str, quantity: int, price: float, cash: float) -> tuple:
    """
    Validate a buy order.
    Returns (success: bool, error_message: str or None)
    """
    if quantity <= 0:
        return False, "Quantity must be positive"
    
    cost = quantity * price
    fee = cost * TRADING_FEE_PCT
    total_cost = cost + fee
    
    if total_cost < MIN_POSITION_SIZE:
        return False, f"Position too small (min ${MIN_POSITION_SIZE})"
    
    if total_cost > cash:
        return False, f"Insufficient cash (need ${total_cost:.2f})"
    
    max_allowed = cash * MAX_POSITION_PERCENT
    if cost > max_allowed:
        return False, f"Position too large (max {MAX_POSITION_PERCENT*100}% of cash)"
    
    return True, None


def execute_buy(symbol: str, quantity: int, price: float, cash: float) -> dict:
    """
    Execute a buy order.
    Returns dict with trade details and updated cash.
    """
    cost = quantity * price
    fee = round(cost * TRADING_FEE_PCT, 2)
    total_cost = round(cost + fee, 2)
    
    new_cash = round(cash - total_cost, 2)
    
    return {
        "success": True,
        "action": "BUY",
        "symbol": symbol,
        "quantity": quantity,
        "price": price,
        "cost": cost,
        "fee": fee,
        "total_cost": total_cost,
        "new_cash": new_cash,
        "timestamp": datetime.now().strftime("%H:%M:%S")
    }


def validate_sell_order(symbol: str, quantity: int, position_qty: int) -> tuple:
    """
    Validate a sell order.
    Returns (success: bool, error_message: str or None)
    """
    if quantity <= 0:
        return False, "Quantity must be positive"
    
    if quantity > position_qty:
        return False, f"Insufficient shares (you have {position_qty})"
    
    return True, None


def execute_sell(symbol: str, quantity: int, price: float, avg_buy_price: float, cash: float) -> dict:
    """
    Execute a sell order.
    Returns dict with trade details, P&L, and updated cash.
    """
    proceeds = quantity * price
    fee = round(proceeds * TRADING_FEE_PCT, 2)
    net_proceeds = round(proceeds - fee, 2)
    
    cost_basis = quantity * avg_buy_price
    profit = round(net_proceeds - cost_basis, 2)
    profit_pct = round((profit / cost_basis) * 100, 2) if cost_basis > 0 else 0
    
    new_cash = round(cash + net_proceeds, 2)
    
    return {
        "success": True,
        "action": "SELL",
        "symbol": symbol,
        "quantity": quantity,
        "price": price,
        "proceeds": proceeds,
        "fee": fee,
        "net_proceeds": net_proceeds,
        "profit": profit,
        "profit_pct": profit_pct,
        "new_cash": new_cash,
        "timestamp": datetime.now().strftime("%H:%M:%S")
    }


# ── Position Management ───────────────────────────────────────────────────────

def add_to_position(positions: dict, symbol: str, quantity: int, price: float) -> dict:
    """
    Add shares to a position (or create new position).
    Updates average buy price.
    Returns updated positions dict.
    """
    if symbol not in positions:
        positions[symbol] = {
            "quantity": quantity,
            "avg_price": price,
            "total_cost": round(quantity * price, 2)
        }
    else:
        pos = positions[symbol]
        new_qty = pos["quantity"] + quantity
        new_cost = pos["total_cost"] + (quantity * price)
        pos["quantity"] = new_qty
        pos["total_cost"] = round(new_cost, 2)
        pos["avg_price"] = round(new_cost / new_qty, 2)
    
    return positions


def remove_from_position(positions: dict, symbol: str, quantity: int) -> dict:
    """
    Remove shares from a position.
    Deletes position if quantity reaches 0.
    Returns updated positions dict.
    """
    if symbol not in positions:
        return positions
    
    pos = positions[symbol]
    pos["quantity"] -= quantity
    
    if pos["quantity"] <= 0:
        del positions[symbol]
    else:
        # Recalculate total cost proportionally
        pos["total_cost"] = round(pos["quantity"] * pos["avg_price"], 2)
    
    return positions


def calculate_position_pnl(position: dict, current_price: float) -> dict:
    """
    Calculate current P&L for a position.
    Returns dict with market_value, unrealized_pnl, unrealized_pnl_pct.
    """
    qty = position["quantity"]
    avg_price = position["avg_price"]
    
    market_value = round(qty * current_price, 2)
    cost_basis = round(qty * avg_price, 2)
    unrealized_pnl = round(market_value - cost_basis, 2)
    unrealized_pnl_pct = round((unrealized_pnl / cost_basis) * 100, 2) if cost_basis > 0 else 0
    
    return {
        "market_value": market_value,
        "cost_basis": cost_basis,
        "unrealized_pnl": unrealized_pnl,
        "unrealized_pnl_pct": unrealized_pnl_pct
    }


# ── Stats Tracking ────────────────────────────────────────────────────────────

def init_daytrading_stats() -> dict:
    """Initialize day trading statistics."""
    return {
        "total_trades": 0,
        "winning_trades": 0,
        "losing_trades": 0,
        "total_profit": 0.0,
        "total_fees_paid": 0.0,
        "best_trade": 0.0,
        "worst_trade": 0.0,
        "current_positions": {},
        "trade_history": []
    }


def update_stats(stats: dict, trade_result: dict) -> dict:
    """Update statistics after a trade."""
    stats["total_trades"] += 1
    
    if trade_result["action"] == "BUY":
        stats["total_fees_paid"] = round(stats["total_fees_paid"] + trade_result["fee"], 2)
    
    elif trade_result["action"] == "SELL":
        profit = trade_result["profit"]
        stats["total_profit"] = round(stats["total_profit"] + profit, 2)
        stats["total_fees_paid"] = round(stats["total_fees_paid"] + trade_result["fee"], 2)
        
        if profit > 0:
            stats["winning_trades"] += 1
        elif profit < 0:
            stats["losing_trades"] += 1
        
        if profit > stats["best_trade"]:
            stats["best_trade"] = profit
        if profit < stats["worst_trade"]:
            stats["worst_trade"] = profit
    
    # Add to history (keep last 20)
    stats["trade_history"].append(trade_result)
    if len(stats["trade_history"]) > 20:
        stats["trade_history"] = stats["trade_history"][-20:]
    
    return stats
