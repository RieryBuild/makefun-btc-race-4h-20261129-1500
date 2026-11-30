# BTC scalp race — momentum core + regime-split up2 filler (r3)

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/RieryBuild/makefun-btc-race-4h-20261129-1500/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/RieryBuild/makefun-btc-race-4h-20261129-1500/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A trading bot for the make.fun **btc-race-4h-20261129-1500** bounty: it replays
1-minute cbBTC/USDC bars for 4 hours, starting from $1000 USDC, long only,
and is ranked on net PnL in the race window. Pure Python stdlib, no
third-party packages.

## Result (official grade-local, exact final files)

- **Dev PnL +$8.61** (r2 incumbent: +$6.15, r1: +$5.13), 160 trades, max
  drawdown ~1.43%, 0 rejected orders.
- Standalone 240-bar chunks (the race-window shape): trades
  **[23, 21, 24, 21, 24, 30]** — every chunk clears the 20-trade guardrail.
- Per-chunk PnL: [-1.90, -2.33, -4.68, -2.63, -10.27, +13.58]. Rally chunk
  +$13.58 (r2 +$10.66); downtrend chunk -$10.27 (r2 -$10.27, unchanged).
- At 2x fees the net PnL is still +$0.06 (r2 -$3.32) — more fee-resilient.

## Strategy

Two components share one FIFO position pool:

**Momentum core** — 30-bar momentum >= +28bps with close above EMA(10),
entered in three tranches ($300/$250/$200). Each tranche exits by its own
trailing stop (100bps + 40bps per tranche), TP +250bps, SL -80bps, 240-bar
time stop. This is the money-maker: it rides the rally block. A full grid
over its threshold, tranches, trail, TP, SL and time stop found the r1
values already optimal (threshold plateau 26–28; trail/TP/SL/time never bind
beyond the trailing stop; larger tranches lose more in the downtrend), and
re-verified after the r3 regime split the core is still optimal, so it is
unchanged from r1.

**Up2 filler (regime-split)** — 2 consecutive up closes -> buy $110,
exited by a 50bps trailing stop, TP +160bps, SL -25bps, 60-bar time stop,
at most 4 concurrent, 3-bar cooldown. A 120-bar trend filter blocks filler
buys while the 120-bar return is below -80bps. Its edge (+11.5bps mean
forward 60 bars after the signal) is just under the ~13bps round-trip
cost, so it is kept small and rate-limited: its job is the 20-trade
guardrail, and the wider TP lets its winners run when a trend develops.

**Regime split (r3).** The filler stays out while a momentum trend is on:
when the 30-bar momentum is at or above the momentum entry threshold
(+28bps) the filler places no order. The momentum core owns trends and
gets the full cash for its tranches; the filler only works the chop. A
sleeve decomposition of r2 showed both sleeves are gross-profitable
(momentum +$9.54, filler +$7.06 before fees) but fight over the same
$1000: in the rally the filler kept buying $110 lots while the momentum
core scaled in, so the later momentum buys were capped by leftover cash
($110-124 instead of $200-300). The split frees the cash for the core and
lifts the rally chunk from +$10.66 to +$13.58.

**FIFO sells.** The engine's position is one fungible pool, so a sell is
always attributed to the oldest lots. Exits are counted per lot, then that
many oldest lots are sold (each as its own order). Lots are only ever sold
oldest-first, whole — selling a newer lot while an older one is held would
corrupt the bookkeeping (a partial lot can fall under the $100
min-notional and reject forever).

**Lot age is the batch sequence number, never `fill_bar`.** The protocol
delivers `fill_bar` as a millisecond timestamp, not a bar index, so using
it as an age makes every lot look ancient and the time stops fire
immediately.

## r3 changes vs r2

| Parameter | r2 | r3 |
|---|---|---|
| Filler regime gate | none | **blocked while 30-bar momentum >= +28bps** |
| Filler TP | +150bps | **+160bps** |
| Everything else | — | unchanged (re-verified optimal under the split) |

The regime gate was swept (block at 20/28/35/40/50/60bps -> +$8.07 / +$8.23
/ +$8.23 / +$7.94 / +$7.94 / +$7.22); 28 and 35 tie, and 28 is used
because it is exactly the momentum entry threshold — one threshold, one
regime, no extra parameter. Blocking the filler on downtrends too
(|momentum| >= 28bps) was tried and rejected (+$7.56): the 120-bar filter
already handles downtrends and the extra block removes profitable filler
trades in the recovery. The TP was swept after the split (140/150/160/165/
170/175 -> +$7.65 / +$8.23 / +$8.61 / +$8.61 / +$8.59 / +$7.14); the
160-170 plateau is broad, not the TP170 knife-edge r2 rejected in the
non-split config, and 160 is the low end of the plateau, the conservative
pick.

**Why the filler size stays $110.** A $100 buy is worth ~$99.96 after the
fee, so a partial sell of it while other lots are held is below the $100
min-notional and the engine rejects it (`below_min_notional`) every bar,
forever — the lot can never leave, the position jams, and the dev PnL
collapses to -$12.60 with 1710 rejections (measured on grade-local). The
$110 size keeps a ~$10 buffer so partial sells stay legal through a ~9%
dip. This trap was caught by grade-local, not by a lenient driver that
doesn't enforce the partial-sell min-notional rule.

## How to run

```sh
python3 -P -s main.py
```

The bot speaks the `agent-fun/bars-replay/v1` protocol on stdin/stdout
(see `vendor/makefun_bars.py`, the kit SDK shim). Deterministic: two runs
on the same bars produce byte-identical output.

## Files

- `main.py` — the bot (pure Python stdlib).
- `vendor/makefun_bars.py` — the kit's protocol SDK shim (unmodified).
- `README.md` — this file.
