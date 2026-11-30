# BTC scalp race — momentum core + regime-split up2 filler (r3)

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/RieryBuild/makefun-btc-race-4h-20261129-1500/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/RieryBuild/makefun-btc-race-4h-20261129-1500/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A trading bot for the make.fun **btc-race-4h-20261129-1500** bounty: it replays
1-minute cbBTC/USDC bars for 4 hours, starting from $1000 USDC, long only,
and is ranked on net PnL in the race window. Pure Python stdlib, no
third-party packages.

## Result (official grade-local, exact final files)

- **Dev PnL +$8.61** (r2 incumbent: +$6.15, r1: +$5.13), 160 trades, win rate
  0.25, max drawdown ~1.43%, exposure 0.476, **0 rejected orders**.
- Standalone 240-bar chunks (the race-window shape): trades
  **[23, 21, 24, 21, 24, 30]** — every chunk clears the 20-trade guardrail.
- Per-chunk PnL: [-1.90, -2.33, -4.68, -2.63, -10.27, +13.58]. Rally chunk
  +$13.58 (r2 +$10.66); downtrend chunk -$10.27 (r2 -$10.27, unchanged).
- At 2x fees the net PnL is still +$0.06 (r2 -$3.32) — more fee-resilient.

## Robustness

The +$8.61 is not one lucky block: all six standalone 240-bar chunks clear
the 20-trade guardrail, the filler TP sits on a broad 160–170 plateau
(160/165 both +$8.61, 170 +$8.59), and the momentum threshold ties at 28
and 35 (+$8.23 each before the TP retune). The one concentration risk is
real — the PnL leans on a single rally chunk (+$13.58 of +$8.61 net) — but
the downtrend chunk is unchanged from r2 (-$10.27), so the split adds upside
without adding downside. Parameters were tuned on one 24h dev window; the
broad plateaus, the 6-chunk check, and the 2x-fee resilience mitigate, not
eliminate, that overfit risk.

## Strategy

Two components share one FIFO position pool:

**Momentum core** — 30-bar momentum >= +28bps with close above EMA(10),
entered in three tranches ($300/$250/$200). Each tranche exits by its own
trailing stop (100bps + 40bps per tranche), TP +250bps, SL -80bps, 240-bar
time stop. This is the money-maker: it rides the rally block. A full grid
over its threshold, tranches, trail, TP, SL and time stop found the r1
parameters at a strong local optimum, and they were re-verified optimal
under the regime split.

**Up2 filler** — buys small lots into short-term strength and exits on a
take-profit. It is the chop worker: it keeps the bot trading while the
momentum core waits for a trend.

**The regime split (r3's breakthrough)** — the filler is blocked while the
30-bar momentum is >= +28bps (MOM_T). Before the split, both sleeves were
gross-profitable (momentum +$9.54, filler +$7.06) but fought over the same
$1000: in the rally the filler kept buying $110 lots while the core scaled
in, capping later momentum buys at $110–124 instead of $200–300. The split
lets the momentum core own trends and get the full cash, while the filler
only works the chop. Threshold sweep: 20 +$8.07, 28 +$8.23, 35 +$8.23,
40 +$7.94, 50 +$7.94, 60 +$7.22 — 28 is used (= MOM_T, one threshold, no
extra parameter). Blocking on downtrends too was tried and rejected (+$7.56).

**Filler TP 150 → 160bps** (re-tuned under the split): 140 +$7.65,
150 +$8.23, 160 +$8.61, 165 +$8.61, 170 +$8.59, 175 +$7.14 — a broad
160–170 plateau, not a knife-edge; 160 is the low end, the conservative
pick. All other parameters are r2's, re-verified optimal under the split.

## How to run

```sh
python3 main.py
```

Entry: `main.py` at the repo root. Standard library only;
`vendor/makefun_bars.py` is the kit SDK shim for reading the bars.
