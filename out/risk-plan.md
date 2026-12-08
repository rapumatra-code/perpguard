# PerpGuard risk plan — SOL long 5x

Demo position at recorded SOL price (2026-12-08) · 2026-12-08T11:46:01Z · isolated margin · read-only

- Notional $5,000.00 on $1,000.00 margin; entry $59.33, mark $59.33
- Liquidation $47.70 (19.6% adverse move away) — health: **watch**
- Unrealised PnL $0.00; equity $1,000.00; margin ratio 20.0%
- Funding at current rate: $1.50/day, $10.50/week
- Max leverage for a 20% liquidation buffer: 4.90x; extra margin to survive -20% adverse: $20.00

## Stress test

| Move | Price | PnL | Equity | ROE | Status |
|---|---|---|---|---|---|
| -30% | $41.53 | -$1,500.00 | $0.00 | -150.0% | LIQUIDATED |
| -20% | $47.46 | -$1,000.00 | $0.00 | -100.0% | LIQUIDATED |
| -10% | $53.40 | -$500.00 | $500.00 | -50.0% | alive |
| -5% | $56.36 | -$250.00 | $750.00 | -25.0% | alive |
| +0% | $59.33 | $0.00 | $1,000.00 | 0.0% | alive |
| +5% | $62.30 | $250.00 | $1,250.00 | 25.0% | alive |
| +10% | $65.26 | $500.00 | $1,500.00 | 50.0% | alive |
| +20% | $71.20 | $1,000.00 | $2,000.00 | 100.0% | alive |
| +30% | $77.13 | $1,500.00 | $2,500.00 | 150.0% | alive |

## Prediction-market hedge

Market 0.32 (implied 32%) vs your fair 40%: stake $294.12, pays $919.12 if yes, max loss $294.12. capped-Kelly hedge sized; max loss is the stake.

Planning tool only, not financial advice. Venue liquidation rules differ.
