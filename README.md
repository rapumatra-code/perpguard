# PerpGuard — will this Solana perp position survive?

Perpetuals on Solana are easy to open and brutal to size. Most traders pick
leverage by feel, discover their liquidation price from the liquidation
itself, and never price the funding rent they are paying to stay in the
trade. **PerpGuard** is a read-only risk terminal that answers, before you
sign anything:

- **Where exactly do I get liquidated?** Liquidation price and the adverse
  move (in %) that gets you there, with a plain-language health band.
- **What leverage keeps me safe?** The maximum leverage whose liquidation
  sits at least 20% away from entry — the sizing question traders actually
  ask, solved directly instead of guessed.
- **What does each move do to me?** A stress table from −30% to +30%:
  price, PnL, equity, ROE, and the exact row where you are liquidated.
- **What is the rent?** Funding cost over 24h and 7 days, under four
  scenarios: rate halves, persists, flips sign, or spikes ×3.
- **How do I hedge the tail?** A prediction-market hedge planner: binary
  market price → implied probability, your edge vs your fair probability,
  and a capped-Kelly stake that can never exceed the margin it protects.

Python standard library only, zero dependencies, no wallet, no signing, no
transactions. PerpGuard plans and warns; your venue executes.

![Overview and liquidation distance](screenshots/01-overview-liquidation.png)
![Stress test](screenshots/02-stress-test.png)
![Funding scenarios and hedge](screenshots/03-funding-hedge.png)

## Quick start

```bash
python3 -m perpguard --demo                       # SOL long 5x example, offline
python3 -m perpguard --live --symbol SOL --side long --margin 1000 --leverage 5
python3 -m perpguard --symbol SOL --side short --entry 62 --mark 60.4 \
    --margin 500 --leverage 3 --funding-8h-pct -0.02
python3 -m perpguard --demo --json                # evidence JSON to stdout
python3 -m unittest discover -s tests             # 27 tests, no network
```

Outputs land in `out/`: `dashboard.html` (self-contained, open in any
browser), `risk-plan.md`, and `evidence.json`.

Example (demo, SOL $59.33 recorded 2026-12-08): a $1,000-margin 5x long is
a $5,000 notional position that liquidates at **$47.70** — a 19.6% adverse
move, health **watch**. Funding at 0.01%/8h costs $10.50/week. Keeping
liquidation a full 20% away caps leverage at **4.90x**, and surviving a
further −20% move needs only $20.00 of extra margin today — the kind of
number that is cheap to know before the move and impossible to buy after it.

## How it works

Isolated-margin maths with stated assumptions, all in
`perpguard/engine.py` and covered by tests:

- **Liquidation price** solves `margin + direction × size × (p − entry)
  = maintenance_rate × size × p` exactly for longs and shorts (default
  maintenance 0.5% of notional, configurable per venue with
  `--maintenance-pct`).
- **Max leverage for a target buffer** inverts the same equation, so the
  answer round-trips: at that leverage, distance-to-liquidation equals the
  target to six decimal places (tested).
- **Funding** is notional × rate per 8h, signed by side: longs pay a
  positive rate, shorts receive it.
- **Hedge sizing** is Kelly on the stated edge (`(fair − price) / (1 −
  price)`), quarter-Kelly by default, hard-capped at the position margin so
  the hedge can never become a bigger bet than the position it protects.
  With no edge at your fair probability, it says so and stakes $0.

Live mark prices come from CoinGecko's public API (`--live`, SOL/BTC/ETH/
JUP/BONK/WIF/PYTH); `--demo` and the tests run fully offline. Data by
CoinGecko.

## Why Solana

Perps and prediction markets already trade on Solana at retail scale, and
their users are exactly the people who size by feel on a phone. PerpGuard
is built for that flow: one command (or one dashboard) between "I want 5x"
and a signed transaction, in SOL-denominated markets, with the hedge leg
priced the way Solana binary markets price it — as a probability you can
buy. It is venue-agnostic by design: maintenance rate and funding rate are
inputs, so the same plan works across Solana perp venues.

## Roadmap

- Venue presets (maintenance tiers and funding intervals per Solana perp
  venue) and live funding-rate feeds.
- Portfolio mode: correlated stress across several positions at once.
- Alerts when distance-to-liquidation crosses a threshold.
- A mobile-first web UI wrapping the same engine.

## Disclaimer

Planning tool only, not financial advice. Liquidation maths assumes
isolated margin and the stated maintenance rate; venue rules (oracle
price, partial liquidation, fees, funding caps) differ. Check your venue
before trading.

## License

MIT — see `LICENSE`.
