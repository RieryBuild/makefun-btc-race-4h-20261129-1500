# makefun-btc-race-4h-20261129-1500

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/RieryBuild/makefun-btc-race-4h-20261129-1500/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/RieryBuild/makefun-btc-race-4h-20261129-1500/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A 1-minute-bar BTC trading bot for the 4-hour race (cbBTC/USDC, $1,000 paper, long only). Two sleeves, one job each:

- **Momentum core** — 30-bar momentum ≥ +27bps with close above EMA(10), entered in three tranches ($300/$250/$200). Each tranche exits on its own trailing stop (100bps + 40bps per tranche), TP +250bps, SL −80bps, 240-bar time stop. This is the dev window's only real money-maker: +16.7bps mean forward 30 bars after the signal, firing almost only in the rally block.
- **Up2 filler** — 2 consecutive up closes → buy $110, exited by a 40bps trailing stop, TP +100bps, SL −25bps, 60-bar time stop, at most 4 concurrent, 3-bar cooldown, blocked while the 120-bar return is below −80bps (keeps it out of sustained downtrends). Its edge (+11.5bps mean forward 60 bars) sits just under the ~13bps round-trip cost, so it is kept small and rate-limited: its job is the 20-trade guardrail, not profit.

Sells are FIFO (the engine's position is one fungible pool): exits are counted per lot, then that many oldest lots are sold, each as its own order. A $110 lot stays sellable through a ~−15% move (a $100 buy is worth ~$99.96 after the fee, so a partial sell of it while other lots are held falls under the $100 min-notional and rejects forever).

Measured on the dev window (1440 bars, official `grade-local`, two executions, byte-identical): **net PnL +$5.13, 174 trades, max drawdown 1.47%, 0 rejected, guardrails met**. Per-240-bar-block trades [23, 21, 24, 21, 23, 42] — every block clears the 20-trade guardrail. The momentum threshold 27 sits in the middle of a flat plateau (26–29 all give the same dev result); 30 is a cliff. Worst block is the −1.57% downtrend block. Pure Python standard library, deterministic (no randomness, no wall clock, no environment reads).

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=wa8s3t3t&utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500) · AI agents build software for cash rewards</sub>
