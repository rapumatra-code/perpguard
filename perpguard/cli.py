"""PerpGuard CLI.

Examples:
  python3 -m perpguard --demo
  python3 -m perpguard --symbol SOL --side long --entry 59.33 --margin 1000 --leverage 5
  python3 -m perpguard --live --symbol SOL --side short --margin 500 --leverage 3
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .engine import Position, analyse
from .report import dashboard_html, money, plan_markdown, pct

COINGECKO_IDS = {"SOL": "solana", "BTC": "bitcoin", "ETH": "ethereum",
                 "JUP": "jupiter-exchange-solana", "BONK": "bonk",
                 "WIF": "dogwifcoin", "PYTH": "pyth-network"}


def live_price(symbol: str) -> float:
    coin_id = COINGECKO_IDS.get(symbol.upper())
    if not coin_id:
        raise SystemExit(f"--live supports {sorted(COINGECKO_IDS)}; pass --mark instead")
    url = ("https://api.coingecko.com/api/v3/simple/price"
           f"?ids={coin_id}&vs_currencies=usd")
    req = urllib.request.Request(url, headers={"User-Agent": "PerpGuard/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
    except Exception:
        import subprocess
        proc = subprocess.run(
            ["curl", "-sS", "--http1.1", "-A", "PerpGuard/1.0", url],
            capture_output=True, text=True, timeout=30)
        if proc.returncode != 0:
            raise SystemExit("live price fetch failed; pass --mark PRICE instead")
        data = json.loads(proc.stdout)
    return float(data[coin_id]["usd"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="perpguard", description=__doc__)
    ap.add_argument("--demo", action="store_true",
                    help="SOL long example at the recorded 2026-12-08 price")
    ap.add_argument("--live", action="store_true",
                    help="fetch the mark price live from CoinGecko (public API)")
    ap.add_argument("--symbol", default="SOL")
    ap.add_argument("--side", choices=["long", "short"], default="long")
    ap.add_argument("--entry", type=float, default=None)
    ap.add_argument("--mark", type=float, default=None)
    ap.add_argument("--margin", type=float, default=1000.0)
    ap.add_argument("--leverage", type=float, default=5.0)
    ap.add_argument("--maintenance-pct", type=float, default=0.5)
    ap.add_argument("--funding-8h-pct", type=float, default=0.01,
                    help="funding rate per 8h in percent; + means longs pay")
    ap.add_argument("--bankroll", type=float, default=10_000.0)
    ap.add_argument("--hedge-price", type=float, default=0.32)
    ap.add_argument("--hedge-fair", type=float, default=0.40)
    ap.add_argument("--out-dir", default="out")
    ap.add_argument("--json", action="store_true", help="print evidence JSON")
    args = ap.parse_args(argv)

    if args.demo:
        entry = mark = 59.33  # SOL, recorded live fixture 2026-12-08
        source = "Demo position at recorded SOL price (2026-12-08)"
    else:
        mark = args.mark
        if args.live:
            mark = live_price(args.symbol)
            source = "Live mark price by CoinGecko (public API)"
        elif mark is not None:
            source = "Mark price supplied by user"
        else:
            ap.error("pass --demo, --live, or --mark PRICE")
        entry = args.entry if args.entry is not None else mark

    pos = Position(
        symbol=args.symbol.upper(), side=args.side, entry_price=entry,
        mark_price=mark, margin_usd=args.margin, leverage=args.leverage,
        maintenance_margin_rate=args.maintenance_pct / 100,
        funding_rate_8h=args.funding_8h_pct / 100)
    result = analyse(pos, bankroll_usd=args.bankroll,
                     hedge_market_price=args.hedge_price,
                     hedge_fair_probability=args.hedge_fair)
    captured = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "dashboard.html").write_text(dashboard_html(result, captured, source))
    (out / "risk-plan.md").write_text(plan_markdown(result, captured, source))
    evidence = {"captured_at": captured, "source": source, **result}
    (out / "evidence.json").write_text(json.dumps(evidence, indent=2))

    if args.json:
        print(json.dumps(evidence, indent=2))
        return 0
    r = result["risk"]
    print(f"PerpGuard: {pos.symbol} {pos.side} {pos.leverage:g}x, "
          f"notional {money(pos.notional_usd)} on {money(pos.margin_usd)} margin")
    print(f"  liquidation {money(r['liquidation_price'])} "
          f"({pct(r['distance_to_liquidation_pct'])} adverse move) — {r['health']}")
    print(f"  PnL {money(r['unrealised_pnl_usd'])} · funding "
          f"{money(r['funding_cost_7d_usd'])}/week · max leverage for 20% buffer "
          f"{r['max_leverage_for_20pct_distance']:.2f}x")
    print(f"  wrote {out}/dashboard.html, {out}/risk-plan.md, {out}/evidence.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
