"""Render PerpGuard screenshots (PNG) from the demo analysis via PIL.

No headless browser is needed; the same data renders as out/dashboard.html
in any browser. Run from the repo root: python3 scripts_make_screenshots.py
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from perpguard.engine import Position, analyse
from perpguard.report import money, pct

BG, CARD, FG, MUT = (11, 18, 32), (17, 28, 48), (226, 232, 240), (148, 163, 184)
GRN, AMB, RED, BLU = (34, 197, 94), (245, 158, 11), (248, 113, 113), (56, 189, 248)


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{name}", size)
    except OSError:
        return ImageFont.load_default()


def canvas(title, sub):
    img = Image.new("RGB", (1280, 800), BG)
    d = ImageDraw.Draw(img)
    d.text((48, 34), title, font=font(34, True), fill=FG)
    d.text((48, 84), sub, font=font(19), fill=MUT)
    return img, d


def card(d, x, y, w, h):
    d.rounded_rectangle([x, y, x + w, y + h], 16, fill=CARD, outline=(30, 41, 59))


pos = Position(symbol="SOL", side="long", entry_price=59.33, mark_price=59.33,
               margin_usd=1000.0, leverage=5.0, funding_rate_8h=0.0001)
a = analyse(pos)
p, r, h = a["position"], a["risk"], a["hedge"]
sub = "Demo: SOL long 5x, $1,000 margin at recorded $59.33 (2026-12-08) · read-only"
Path("screenshots").mkdir(exist_ok=True)

# 1 — overview cards + liquidation gauge
img, d = canvas("PerpGuard — will this SOL long survive?", sub)
cards = [
    (money(p["notional_usd"]), "notional (5x)"),
    (money(r["liquidation_price"]), "liquidation price"),
    (pct(r["distance_to_liquidation_pct"]), "adverse move to liq"),
    (r["health"].upper(), "position health"),
    (money(r["funding_cost_7d_usd"]), "funding / 7 days"),
]
for i, (big, small) in enumerate(cards):
    x = 48 + i * 240
    card(d, x, 140, 224, 120)
    d.text((x + 20, 162), big, font=font(30, True),
           fill=AMB if small == "position health" else FG)
    d.text((x + 20, 210), small, font=font(16), fill=MUT)
# gauge: mark -> liquidation distance bar
d.text((48, 310), "Distance to liquidation", font=font(22, True), fill=FG)
card(d, 48, 355, 1184, 90)
frac = min(r["distance_to_liquidation_pct"] / 40, 1.0)
d.rounded_rectangle([68, 390, 68 + int(1144 * frac), 420], 10, fill=AMB)
d.text((68, 360), f"mark {money(p['mark_price'])}", font=font(17), fill=MUT)
d.text((900, 360), f"liquidation {money(r['liquidation_price'])}",
       font=font(17), fill=RED)
notes = [
    f"Max leverage for a 20% liquidation buffer: {r['max_leverage_for_20pct_distance']:.2f}x",
    f"Extra margin to survive a further -20% move: {money(r['extra_margin_to_survive_20pct_usd'])}",
    f"Margin ratio {pct(r['margin_ratio_pct'])} · equity {money(r['equity_usd'])} · "
    f"maintenance {pct(p['maintenance_margin_rate_pct'], 2)} of notional",
    "Isolated-margin maths, stated assumptions, no wallet and no signing.",
]
for i, line in enumerate(notes):
    d.text((48, 500 + i * 52), line, font=font(21), fill=FG if i < 2 else MUT)
img.save("screenshots/01-overview-liquidation.png")

# 2 — stress table as bars
img, d = canvas("Stress test — what each move does to you", sub)
y = 150
for s in a["stress"]:
    colour = RED if s["liquidated"] else (GRN if s["pnl_usd"] >= 0 else AMB)
    d.text((48, y), f"{s['move_pct']:+d}%", font=font(20, True), fill=FG)
    d.text((150, y), money(s["price"]), font=font(20), fill=MUT)
    bar_w = int(min(abs(s["roe_pct"]), 150) / 150 * 520)
    x0 = 640
    if s["pnl_usd"] >= 0:
        d.rounded_rectangle([x0, y + 2, x0 + bar_w, y + 26], 6, fill=colour)
    else:
        d.rounded_rectangle([x0 - bar_w, y + 2, x0, y + 26], 6, fill=colour)
    label = "LIQUIDATED" if s["liquidated"] else f"ROE {pct(s['roe_pct'], 0)}"
    d.text((1020, y), label, font=font(20, True), fill=colour)
    y += 68
img.save("screenshots/02-stress-test.png")

# 3 — funding scenarios + hedge
img, d = canvas("Funding rent + prediction-market hedge", sub)
y = 150
d.text((48, y), "Funding scenarios (cost over 7 days)", font=font(24, True), fill=FG)
y += 56
for f in a["funding_scenarios"]:
    d.text((48, y), f["scenario"], font=font(21), fill=FG)
    d.text((520, y), f"rate {pct(f['funding_rate_8h_pct'], 3)}/8h",
           font=font(21), fill=MUT)
    d.text((860, y), money(f["cost_7d_usd"]), font=font(21, True),
           fill=RED if f["cost_7d_usd"] > 0 else GRN)
    d.text((1050, y), pct(f["cost_7d_pct_of_margin"]) + " of margin",
           font=font(18), fill=MUT)
    y += 52
y += 30
d.text((48, y), "Binary-market hedge (capped Kelly)", font=font(24, True), fill=FG)
y += 56
lines = [
    f"Market {h['market_price']:.2f} implies {pct(h['implied_probability_pct'], 0)} · "
    f"your fair {pct(h['fair_probability_pct'], 0)} · edge {h['edge_pp']:+.0f}pp",
    f"Stake {money(h['stake_usd'])} buys {h['shares']:.1f} shares · "
    f"pays {money(h['payout_if_yes_usd'])} if the bad outcome happens",
    f"Profit if yes {money(h['profit_if_yes_usd'])} "
    f"(covers {pct(h['covers_pct_of_margin'], 0)} of margin) · "
    f"max loss {money(h['max_loss_usd'])}",
    "Hedge can never exceed the margin it protects.",
]
for line in lines:
    d.text((48, y), line, font=font(21), fill=FG)
    y += 52
img.save("screenshots/03-funding-hedge.png")
print("wrote 3 screenshots")
