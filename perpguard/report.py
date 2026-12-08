"""Render PerpGuard analysis as a self-contained HTML dashboard + markdown."""
from __future__ import annotations

import html


def money(x: float) -> str:
    sign = "-" if x < 0 else ""
    return f"{sign}${abs(x):,.2f}"


def pct(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}%"


HEALTH_COLOUR = {"healthy": "#22c55e", "watch": "#84cc16", "fragile": "#f59e0b",
                 "critical": "#f87171", "liquidated": "#ef4444"}


def dashboard_html(a: dict, captured_at: str, source: str) -> str:
    p, r, h = a["position"], a["risk"], a["hedge"]
    colour = HEALTH_COLOUR.get(r["health"], "#94a3b8")
    stress_rows = "".join(
        f"<tr class='{'liq' if s['liquidated'] else ''}'>"
        f"<td>{s['move_pct']:+d}%</td><td>{money(s['price'])}</td>"
        f"<td>{money(s['pnl_usd'])}</td><td>{money(s['equity_usd'])}</td>"
        f"<td>{pct(s['roe_pct'])}</td>"
        f"<td>{'LIQUIDATED' if s['liquidated'] else 'alive'}</td></tr>"
        for s in a["stress"])
    funding_rows = "".join(
        f"<tr><td>{html.escape(f['scenario'])}</td>"
        f"<td>{pct(f['funding_rate_8h_pct'], 3)}</td>"
        f"<td>{money(f['cost_24h_usd'])}</td><td>{money(f['cost_7d_usd'])}</td>"
        f"<td>{pct(f['cost_7d_pct_of_margin'])}</td></tr>"
        for f in a["funding_scenarios"])
    dist = r["distance_to_liquidation_pct"]
    dist_txt = "no liquidation above $0" if dist == float("inf") else pct(dist)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>PerpGuard — {html.escape(p['symbol'])} {p['side']} risk</title>
<style>
body{{background:#0b1220;color:#e2e8f0;font-family:system-ui,sans-serif;margin:0;padding:32px}}
h1{{font-size:30px;margin:0 0 4px}} .sub{{color:#94a3b8;margin-bottom:24px}}
.cards{{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:24px}}
.card{{background:#111c30;border:1px solid #1e293b;border-radius:14px;padding:16px 20px;min-width:150px}}
.card b{{font-size:24px;display:block}} .card span{{color:#94a3b8;font-size:13px}}
table{{border-collapse:collapse;width:100%;margin:8px 0 28px;background:#111c30;border-radius:12px;overflow:hidden}}
th,td{{padding:10px 14px;text-align:right}} th{{color:#94a3b8;font-weight:600}}
td:first-child,th:first-child{{text-align:left}} tr.liq td{{color:#f87171}}
h2{{font-size:20px;margin:24px 0 4px}} .note{{color:#94a3b8;font-size:14px;line-height:1.5}}
.health{{color:{colour};font-weight:700;text-transform:uppercase}}
</style></head><body>
<h1>PerpGuard — will this {html.escape(p['symbol'])} {p['side']} survive?</h1>
<div class="sub">{source} · {captured_at} · isolated margin · read-only, no wallet, no signing</div>
<div class="cards">
<div class="card"><b>{money(p['notional_usd'])}</b><span>notional ({p['leverage']:g}x on {money(p['margin_usd'])})</span></div>
<div class="card"><b>{money(r['liquidation_price'])}</b><span>liquidation price</span></div>
<div class="card"><b>{dist_txt}</b><span>adverse move to liquidation</span></div>
<div class="card"><b class="health">{r['health']}</b><span>position health</span></div>
<div class="card"><b>{money(r['unrealised_pnl_usd'])}</b><span>unrealised PnL at mark {money(p['mark_price'])}</span></div>
<div class="card"><b>{money(r['funding_cost_7d_usd'])}</b><span>funding cost / 7 days at current rate</span></div>
</div>
<p class="note">Entry {money(p['entry_price'])} · mark {money(p['mark_price'])} ·
maintenance margin {pct(p['maintenance_margin_rate_pct'], 2)} of notional ·
margin ratio {pct(r['margin_ratio_pct'])} · equity {money(r['equity_usd'])}.
To keep liquidation at least 20% away from entry, leverage must be at most
<b>{r['max_leverage_for_20pct_distance']:.2f}x</b>; surviving a further 20% adverse
move from here needs <b>{money(r['extra_margin_to_survive_20pct_usd'])}</b> extra margin.</p>
<h2>Stress test — what each move does to you</h2>
<table><tr><th>Move</th><th>Price</th><th>PnL</th><th>Equity</th><th>ROE</th><th>Status</th></tr>
{stress_rows}</table>
<h2>Funding — the rent on this position</h2>
<table><tr><th>Scenario</th><th>Rate / 8h</th><th>Cost 24h</th><th>Cost 7d</th><th>7d as % of margin</th></tr>
{funding_rows}</table>
<h2>Prediction-market hedge</h2>
<p class="note">Binary market at {h['market_price']:.2f} implies
{pct(h['implied_probability_pct'], 0)}; your fair probability
{pct(h['fair_probability_pct'], 0)} is an edge of {h['edge_pp']:+.0f}pp.
Capped-Kelly stake <b>{money(h['stake_usd'])}</b> buys {h['shares']:.1f} shares:
pays {money(h['payout_if_yes_usd'])} if the bad outcome happens
(profit {money(h['profit_if_yes_usd'])}, covering {pct(h['covers_pct_of_margin'], 0)}
of margin), loses at most {money(h['max_loss_usd'])} if it does not.
Verdict: {html.escape(h['verdict'])}.</p>
<p class="note">PerpGuard is a planning tool, not financial advice. Liquidation
maths assumes isolated margin and the stated maintenance rate; venue rules
(oracle, partial liquidation, fees) differ — check your venue before trading.</p>
</body></html>"""


def plan_markdown(a: dict, captured_at: str, source: str) -> str:
    p, r, h = a["position"], a["risk"], a["hedge"]
    lines = [
        f"# PerpGuard risk plan — {p['symbol']} {p['side']} {p['leverage']:g}x",
        "",
        f"{source} · {captured_at} · isolated margin · read-only",
        "",
        f"- Notional {money(p['notional_usd'])} on {money(p['margin_usd'])} margin; "
        f"entry {money(p['entry_price'])}, mark {money(p['mark_price'])}",
        f"- Liquidation {money(r['liquidation_price'])} "
        f"({pct(r['distance_to_liquidation_pct'])} adverse move away) — health: **{r['health']}**",
        f"- Unrealised PnL {money(r['unrealised_pnl_usd'])}; equity {money(r['equity_usd'])}; "
        f"margin ratio {pct(r['margin_ratio_pct'])}",
        f"- Funding at current rate: {money(r['funding_cost_24h_usd'])}/day, "
        f"{money(r['funding_cost_7d_usd'])}/week",
        f"- Max leverage for a 20% liquidation buffer: "
        f"{r['max_leverage_for_20pct_distance']:.2f}x; extra margin to survive "
        f"-20% adverse: {money(r['extra_margin_to_survive_20pct_usd'])}",
        "",
        "## Stress test",
        "",
        "| Move | Price | PnL | Equity | ROE | Status |",
        "|---|---|---|---|---|---|",
    ]
    for s in a["stress"]:
        lines.append(
            f"| {s['move_pct']:+d}% | {money(s['price'])} | {money(s['pnl_usd'])} | "
            f"{money(s['equity_usd'])} | {pct(s['roe_pct'])} | "
            f"{'LIQUIDATED' if s['liquidated'] else 'alive'} |")
    lines += [
        "",
        "## Prediction-market hedge",
        "",
        f"Market {h['market_price']:.2f} (implied {pct(h['implied_probability_pct'], 0)}) "
        f"vs your fair {pct(h['fair_probability_pct'], 0)}: stake {money(h['stake_usd'])}, "
        f"pays {money(h['payout_if_yes_usd'])} if yes, max loss {money(h['max_loss_usd'])}. "
        f"{h['verdict']}.",
        "",
        "Planning tool only, not financial advice. Venue liquidation rules differ.",
    ]
    return "\n".join(lines) + "\n"
