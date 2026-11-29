# BTC scalp race — momentum core + up2 filler (r2)

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/RieryBuild/makefun-btc-race-4h-20261129-1500/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/RieryBuild/makefun-btc-race-4h-20261129-1500/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A trading bot for the make.fun **btc-race-4h-20261129-1500** bounty: it replays
1-minute cbBTC/USDC bars for 4 hours, starting from $1000 USDC, long only,
and is ranked on net PnL in the race window. Pure Python stdlib, no
third-party packages.

## Result (official grade-local, exact final files)

- **Dev PnL +$6.15** (r1 incumbent: +$5.13), 172 trades, max drawdown ~1.46%,
  0 rejected orders.
- Standalone 240-bar chunks (the race-window shape): trades
  **[23, 21, 24, 21, 24, 40]** — every chunk clears the 20-trade guardrail.
- Per-chunk PnL: [-1.90, -2.33, -4.70, -2.63, -10.27, +10.66].

## Strategy

Two components share one FIFO position pool:

**Momentum core** — 30-bar momentum >= +28bps with close above EMA(10),
entered in three tranches ($300/$250/$200). Each tranche exits by its own
trailing stop (100bps + 40bps per tranche), TP +250bps, SL -80bps, 240-bar
time stop. This is the money-maker: it rides the rally block. A full grid
over its threshold, tranches, trail, TP, SL and time stop found the r1
values already optimal (threshold plateau 26–28; trail/TP/SL/time never bind
beyond the trailing stop; larger tranches lose more in the downtrend), so
the core is unchanged from r1.

**Up2 filler** — 2 consecutive up closes -> buy $100, exited by a 50bps
trailing stop, TP +150bps, SL -25bps, 60-bar time stop, at most 4
concurrent, 3-bar cooldown. A 120-bar trend filter blocks filler buys while
the 120-bar return is below -80bps. Its edge (+11.5bps mean forward 60 bars
after the signal) is just under the ~13bps round-trip cost, so it is kept
small and rate-limited: its job is the 20-trade guardrail, and the wider TP
lets its winners run when a trend develops.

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

## r2 changes vs r1

The r1 (dev +$5.13) exited its filler too early and at too large a size.
r2 retunes the filler only:

| Parameter | r1 | r2 |
|---|---|---|
| Filler TP | +100bps | **+150bps** |
| Filler size | $110 | **$110** (unchanged — see below) |
| Filler trailing stop | 40bps | **50bps** |

The higher TP lets filler winners run in a trend (rally-block standalone
PnL +$8.99 -> +$10.12). TP 170 spikes higher on the dev window (+$7.01)
but is a knife-edge level (165 and 175 both fall back to ~+$5.5), so 150
is the robust pick, not the peak. The slightly wider trail cuts whipsaw
exits.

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
