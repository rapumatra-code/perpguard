# PerpGuard — submission pack

Hackathon: Solana Perps and Prediction Markets
(https://hackathons.solana.com/hackathons/perps-and-prediction-markets)
Deadline: **9 Des 2026 04:00 WIB** (8 Des 16:00 ET). Main track pool
US$50,000, 6 winners (1st US$9,900 … 6th US$7,100). Judging through 15 Des.

## Langkah Rama (malam ini, sesi 19:30 WIB — jangan tunggu dini hari)

1. Buat repo GitHub publik baru bernama `perpguard` (kosong, tanpa README),
   lalu perluas token GitHub agar mencakup repo itu. Muse push setelahnya.
2. Register akun di https://hackathons.solana.com (akunmu sendiri).
3. Klik **Submit Project** di halaman hackathon sebelum 04:00 WIB, isi:
   - Project name: `PerpGuard`
   - Link: https://github.com/rapumatra-code/perpguard — syaratnya
     minimal satu link (GitHub/demo/video); repo saja sudah cukup.
   - Description: pakai teks di bawah.
4. Edit masih boleh sampai deadline, jadi submit dulu, sempurnakan kemudian.

## Description (copy-paste)

PerpGuard is a read-only risk terminal for Solana perpetuals traders. Most
retail traders pick leverage by feel and discover their liquidation price
from the liquidation itself. PerpGuard answers, before you sign: where
exactly do I get liquidated, what adverse move (in %) gets me there, what
leverage keeps liquidation at least 20% away, what each −30%…+30% move
does to my equity, what funding rent I pay over 24h/7d under four rate
scenarios, and how to size a prediction-market hedge (implied probability,
edge vs fair probability, capped-Kelly stake that can never exceed the
margin it protects). Isolated-margin maths with stated assumptions, solved
exactly and covered by 27 offline tests; live mark prices from CoinGecko's
public API, fully offline demo included. Python standard library only, no
wallet, no signing, no transactions — PerpGuard plans and warns, the venue
executes. Built during the hackathon (8 Dec 2026). Open-source components:
none beyond the Python standard library and Pillow for screenshots.
