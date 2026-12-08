"""PerpGuard core engine: liquidation, funding, stress and hedge maths.

Pure standard-library maths for a Solana perpetuals position. Everything is
explicit about its assumptions: isolated margin, a maintenance-margin rate,
and funding paid/received per interval. No network, no wallet, no signing —
PerpGuard plans and warns; it never trades.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Position:
    symbol: str
    side: str  # "long" | "short"
    entry_price: float
    mark_price: float
    margin_usd: float
    leverage: float
    maintenance_margin_rate: float = 0.005  # 0.5% of notional
    funding_rate_8h: float = 0.0  # fraction of notional per 8h, + = longs pay

    def __post_init__(self):
        if self.side not in ("long", "short"):
            raise ValueError("side must be 'long' or 'short'")
        if self.entry_price <= 0 or self.mark_price <= 0:
            raise ValueError("prices must be positive")
        if self.margin_usd <= 0 or self.leverage <= 0:
            raise ValueError("margin and leverage must be positive")
        if not 0 <= self.maintenance_margin_rate < 1:
            raise ValueError("maintenance margin rate must be in [0, 1)")

    @property
    def notional_usd(self) -> float:
        return self.margin_usd * self.leverage

    @property
    def size_base(self) -> float:
        return self.notional_usd / self.entry_price

    @property
    def direction(self) -> int:
        return 1 if self.side == "long" else -1


def unrealised_pnl(pos: Position, price: float | None = None) -> float:
    price = pos.mark_price if price is None else price
    return pos.direction * pos.size_base * (price - pos.entry_price)


def equity(pos: Position, price: float | None = None) -> float:
    return pos.margin_usd + unrealised_pnl(pos, price)


def liquidation_price(pos: Position) -> float:
    """Price where equity falls to the maintenance margin on notional.

    Solves margin + dir*size*(p-entry) = mmr * size * p for p.
    Returns 0.0 for a long that cannot be liquidated above zero
    (margin covers the whole move), and inf for the short mirror case.
    """
    size, mmr = pos.size_base, pos.maintenance_margin_rate
    if pos.direction == 1:
        denom = size * (1 - mmr)
        p = (size * pos.entry_price - pos.margin_usd) / denom
        return max(p, 0.0)
    denom = size * (1 + mmr)
    p = (size * pos.entry_price + pos.margin_usd) / denom
    return p


def distance_to_liquidation_pct(pos: Position) -> float:
    """Adverse move from mark to liquidation, in percent (positive = room)."""
    liq = liquidation_price(pos)
    if pos.direction == 1:
        if liq <= 0:
            return math.inf
        return (pos.mark_price - liq) / pos.mark_price * 100
    return (liq - pos.mark_price) / pos.mark_price * 100


def margin_ratio(pos: Position, price: float | None = None) -> float:
    price = pos.mark_price if price is None else price
    notional = pos.size_base * price
    return equity(pos, price) / notional if notional else math.inf


def health(pos: Position) -> str:
    """Plain-language health band from distance to liquidation."""
    d = distance_to_liquidation_pct(pos)
    if d <= 0:
        return "liquidated"
    if d < 5:
        return "critical"
    if d < 15:
        return "fragile"
    if d < 30:
        return "watch"
    return "healthy"


def funding_cost(pos: Position, hours: float) -> float:
    """Funding paid over `hours` at the current 8h rate (negative = received)."""
    periods = hours / 8.0
    cost = pos.notional_usd * pos.funding_rate_8h * periods
    return cost if pos.direction == 1 else -cost


def funding_scenarios(pos: Position) -> list[dict]:
    """What funding does to this position if the rate persists / flips / spikes."""
    out = []
    for label, mult in [("rate halves", 0.5), ("rate persists", 1.0),
                        ("rate flips sign", -1.0), ("rate spikes x3", 3.0)]:
        shocked = Position(**{**pos.__dict__,
                              "funding_rate_8h": pos.funding_rate_8h * mult})
        out.append({
            "scenario": label,
            "funding_rate_8h_pct": shocked.funding_rate_8h * 100,
            "cost_24h_usd": funding_cost(shocked, 24),
            "cost_7d_usd": funding_cost(shocked, 24 * 7),
            "cost_7d_pct_of_margin": funding_cost(shocked, 24 * 7) / pos.margin_usd * 100,
        })
    return out


def stress_table(pos: Position, moves_pct=(-30, -20, -10, -5, 0, 5, 10, 20, 30)) -> list[dict]:
    rows = []
    liq = liquidation_price(pos)
    for mv in moves_pct:
        price = pos.mark_price * (1 + mv / 100)
        pnl = unrealised_pnl(pos, price)
        eq = pos.margin_usd + pnl
        liquidated = price <= liq if pos.direction == 1 else price >= liq
        rows.append({
            "move_pct": mv,
            "price": price,
            "pnl_usd": pnl,
            "equity_usd": max(eq, 0.0) if liquidated else eq,
            "roe_pct": pnl / pos.margin_usd * 100,
            "liquidated": bool(liquidated),
        })
    return rows


def max_leverage_for_distance(entry_price: float, side: str,
                              target_distance_pct: float,
                              maintenance_margin_rate: float = 0.005) -> float:
    """Highest leverage whose liquidation sits at least `target_distance_pct`
    away from entry. The sizing question traders actually ask."""
    if not 0 < target_distance_pct < 100:
        raise ValueError("target distance must be in (0, 100)")
    d = target_distance_pct / 100
    mmr = maintenance_margin_rate
    # long: liq/entry = (1 - 1/lev)/(1-mmr) = 1-d  =>  solve lev
    # short: liq/entry = (1 + 1/lev)/(1+mmr) = 1+d  =>  solve lev
    if side == "long":
        inv = 1 - (1 - d) * (1 - mmr)
    elif side == "short":
        inv = (1 + d) * (1 + mmr) - 1
    else:
        raise ValueError("side must be 'long' or 'short'")
    return 1.0 / inv if inv > 0 else math.inf


def margin_to_survive(pos: Position, adverse_move_pct: float) -> float:
    """Extra margin needed so liquidation sits beyond an adverse move."""
    if adverse_move_pct <= 0:
        return 0.0
    d = adverse_move_pct / 100
    if pos.direction == 1:
        target_liq = pos.mark_price * (1 - d)
        # equity at target = mmr * size * target; solve extra margin
        needed_equity = pos.maintenance_margin_rate * pos.size_base * target_liq
        shortfall = needed_equity - equity(pos, target_liq)
    else:
        target_liq = pos.mark_price * (1 + d)
        needed_equity = pos.maintenance_margin_rate * pos.size_base * target_liq
        shortfall = needed_equity - equity(pos, target_liq)
    return max(shortfall, 0.0)


# --- prediction-market hedge planning -------------------------------------

def implied_probability(market_price: float) -> float:
    """Binary outcome token price (0..1) is the market's implied probability."""
    if not 0 < market_price < 1:
        raise ValueError("market price must be in (0, 1)")
    return market_price


def kelly_fraction(fair_probability: float, market_price: float) -> float:
    """Full-Kelly fraction of bankroll for buying YES at `market_price`
    when your fair probability is `fair_probability`. 0 when no edge."""
    p, q = fair_probability, market_price
    if not 0 < p < 1:
        raise ValueError("fair probability must be in (0, 1)")
    implied_probability(q)
    edge = p - q
    if edge <= 0:
        return 0.0
    return edge / (1 - q)


def hedge_plan(pos: Position, market_price: float, fair_probability: float,
               bankroll_usd: float, kelly_cap: float = 0.25) -> dict:
    """Size a binary-market hedge against this perp position's downside.

    The hedge buys the outcome that pays when the perp hurts (e.g. "SOL below
    $X this week" for a long). Sizing is capped Kelly on the stated edge and
    also capped at the position margin, so the hedge can never become a
    bigger bet than the position it protects.
    """
    if bankroll_usd <= 0:
        raise ValueError("bankroll must be positive")
    full_kelly = kelly_fraction(fair_probability, market_price)
    stake = min(bankroll_usd * full_kelly * kelly_cap, pos.margin_usd)
    shares = stake / market_price if market_price else 0.0
    payout_if_yes = shares * 1.0
    return {
        "market_price": market_price,
        "implied_probability_pct": implied_probability(market_price) * 100,
        "fair_probability_pct": fair_probability * 100,
        "edge_pp": (fair_probability - market_price) * 100,
        "full_kelly_pct": full_kelly * 100,
        "stake_usd": stake,
        "shares": shares,
        "payout_if_yes_usd": payout_if_yes,
        "profit_if_yes_usd": payout_if_yes - stake,
        "max_loss_usd": stake,
        "covers_pct_of_margin": (payout_if_yes - stake) / pos.margin_usd * 100,
        "verdict": ("no edge at your fair probability — do not buy the hedge"
                    if full_kelly == 0 else
                    "capped-Kelly hedge sized; max loss is the stake"),
    }


def analyse(pos: Position, bankroll_usd: float = 10_000.0,
            hedge_market_price: float = 0.32,
            hedge_fair_probability: float = 0.40) -> dict:
    liq = liquidation_price(pos)
    return {
        "position": {
            "symbol": pos.symbol, "side": pos.side,
            "entry_price": pos.entry_price, "mark_price": pos.mark_price,
            "margin_usd": pos.margin_usd, "leverage": pos.leverage,
            "notional_usd": pos.notional_usd, "size_base": pos.size_base,
            "maintenance_margin_rate_pct": pos.maintenance_margin_rate * 100,
            "funding_rate_8h_pct": pos.funding_rate_8h * 100,
        },
        "risk": {
            "unrealised_pnl_usd": unrealised_pnl(pos),
            "equity_usd": equity(pos),
            "liquidation_price": liq,
            "distance_to_liquidation_pct": distance_to_liquidation_pct(pos),
            "margin_ratio_pct": margin_ratio(pos) * 100,
            "health": health(pos),
            "max_leverage_for_20pct_distance": max_leverage_for_distance(
                pos.entry_price, pos.side, 20, pos.maintenance_margin_rate),
            "extra_margin_to_survive_20pct_usd": margin_to_survive(pos, 20),
            "funding_cost_24h_usd": funding_cost(pos, 24),
            "funding_cost_7d_usd": funding_cost(pos, 24 * 7),
        },
        "stress": stress_table(pos),
        "funding_scenarios": funding_scenarios(pos),
        "hedge": hedge_plan(pos, hedge_market_price, hedge_fair_probability,
                            bankroll_usd),
    }
