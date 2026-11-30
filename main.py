# BTC scalp race — momentum core + regime-split up2 filler, r3 (bars-replay/v1, cbBTC/USDC).
#
# r3 rebuild of the r2 entry (dev +$6.15, 172 trades). r2 is outside the
# prizelist (live rank #1467/3364, prize_rank 1345, live PnL +$6.15 vs the
# top-50 cutoff ~$59.20), so the rebuild bar is: beat r2's +$6.15 on the
# frozen dev window (official grade-local) or do not submit.
#
# What r2 got wrong (measured, not guessed). A sleeve decomposition of r2
# showed the momentum core and the filler are BOTH gross-profitable
# (momentum +$9.54, filler +$7.06 over the dev window, before fees), but
# they fight over the same $1000 of cash: in the rally block the filler
# keeps buying $110 lots on up2 while the momentum core is trying to scale
# into its tranches, so the later momentum buys get capped by whatever
# cash is left ($110-124 instead of $200-300). The filler also keeps
# trading through the trend, paying round-trip cost (~13bps) on lots that
# the momentum core would have ridden further.
#
# r3 change — REGIME SPLIT (the only structural change; everything else is
# the r2 grid optimum, re-verified after the split):
#   * The filler stays out while a momentum trend is on: when the 30-bar
#     momentum is at or above the momentum entry threshold (MOM_T, +28bps)
#     the filler returns no order. The momentum core owns trends and gets
#     the full cash for its tranches; the filler only works the chop, where
#     its job is the 20-trade guardrail. Threshold sweep after the split:
#     20 -> +$8.07, 28 -> +$8.23, 35 -> +$8.23, 40 -> +$7.94, 50 -> +$7.94,
#     60 -> +$7.22. 28 and 35 tie; 28 is used because it is exactly MOM_T,
#     so the filler is blocked precisely when the momentum core's own entry
#     condition is met — one threshold, one regime, no extra parameter.
#   * Blocking the filler on downtrends too (|mom| >= 28) was tried and
#     REJECTED (+$7.56): the 120-bar trend filter already keeps the filler
#     out of the worst of a downtrend, and the extra block removes
#     profitable filler trades in the downtrend recovery.
#   * Filler TP +150 -> +160bps. With the filler now operating only in
#     chop, a slightly wider TP lets its winners run further: 140 -> +$7.65,
#     150 -> +$8.23, 160 -> +$8.61, 165 -> +$8.61, 170 -> +$8.59, 175 ->
#     +$7.14. The 160-170 plateau is BROAD (not the TP170 knife-edge r2
#     rejected in the non-split config, where 165/175 fell to ~+$5.5);
#     160 is the low end of the plateau, the conservative pick.
#   * Re-verified after the split: MOM_L 25/35 lose, MOM_T 26 ties / 30
#     cliffs, larger momentum tranches lose, FILL_MAX 2/3/5 lose, FILL_TIME
#     45/75/90 lose, FILL_SL 30 loses, FILL_COOL 2 loses, FILT120 -50
#     loses, FILL_SIZE 120 loses. The r2 parameters are still the optimum
#     under the split — only the regime gate and the filler TP changed.
#
# Measured (official grade-local, exact final files):
#   dev PnL +$8.61 (r2 +$6.15, +$2.46 / +40%), 160 trades, max drawdown
#   ~1.43%, 0 rejected. Standalone 240-bar chunks (the race-window shape):
#   trades [23, 21, 24, 21, 24, 30] — every chunk clears the 20-trade bar.
#   Per-chunk PnL [-1.90, -2.33, -4.68, -2.63, -10.27, +13.58]. Rally chunk
#   +$13.58 (r2 +$10.66); downtrend chunk -$10.27 (r2 -$10.27, unchanged).
#   At 2x fees the net PnL is still +$0.06 (r2 -$3.32) — more fee-resilient.
#
# Shape of the strategy:
#   * Momentum core: 30-bar momentum >= +28bps with close above EMA(10),
#     entered in three tranches ($300/$250/$200), each exited by its own
#     trailing stop (100bps + 40bps per tranche), TP +250bps, SL -80bps,
#     240-bar time stop. Rides the rally block.
#   * Up2 filler (regime-split): 2 consecutive up closes -> buy $110,
#     exited by a 50bps trailing stop, TP +160bps, SL -25bps, 60-bar time
#     stop, at most 4 concurrent, 3-bar cooldown. A 120-bar trend filter
#     blocks filler buys while the 120-bar return is below -80bps (keeps it
#     from buying into a sustained downtrend). NEW: blocked outright while
#     the 30-bar momentum is >= +28bps — the momentum core owns trends.
#   * FIFO sells: the engine's position is one fungible pool, so a sell is
#     always attributed to the oldest lots. Exits are counted per lot, then
#     that many oldest lots are sold (each as its own order). Selling a
#     newer lot while an older one is held would corrupt the bookkeeping
#     (a partial lot can fall under the $100 min-notional and reject
#     forever), so lots are only ever sold oldest-first, whole.
#   * Lot age is the batch sequence number, NEVER the fill_bar field: the
#     protocol delivers fill_bar as a millisecond timestamp, not a bar
#     index, so using it as an age makes every lot look ancient and the
#     time stops fire immediately.
#
# Costs (from the kit): 4bps fee + 2bps slippage + impact, ~13bps per
# round trip on a $110 lot. The filler's edge (+11.5bps mean forward 60
# bars after the up2 signal) is just under the round-trip cost, so it is
# kept small and rate-limited: its job is the 20-trade guardrail, and the
# wider TP lets its winners run when a trend does develop.
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- momentum core (r2 grid optimum, re-verified under the regime split) ---
MOM_L = 30
MOM_T = 28
MOM_TRANCHES = (300_000_000, 250_000_000, 200_000_000)
MOM_TRAIL = 100
MOM_TRAIL_STEP = 40
MOM_TP = 250
MOM_SL = 80
MOM_TIME = 240
MOM_REENTRY_COOL = 10
MOM_TRANCHE_GAP = 5
EMA_N = 10

# --- up2 filler (r3: regime split + TP 160) ---
# NOTE: FILL_SIZE must stay above the $100 min-notional by a real margin.
# A $100 lot is worth ~$99.96 after fees, so a partial sell of it is
# rejected (below_min_notional) and the lot jams the position forever.
# $110 is the r1-proven size; $120/$130 measured worse.
FILL_SIZE = 110_000_000
FILL_TRAIL = 50
FILL_TP = 160
FILL_SL = 25
FILL_TIME = 60
FILL_MAX = 4
FILL_COOL = 3
FILT120 = -80

MAX_SLIPPAGE_BPS = 100


class Bot:
    def __init__(self):
        self.closes = []
        self.ema = None
        self.ema_k = 2.0 / (EMA_N + 1)
        # Each lot: qty (base units), price (quote units), bar (batch seq
        # when the fill arrived), peak (highest close since entry),
        # kind ('mom' or 'up2'), tranche (momentum tranche index).
        self.lots = []
        self.next_tranche = 0
        self.last_tranche_bar = -10 ** 9
        self.last_exit_bar = -10 ** 9
        self.last_fill_bar = -10 ** 9
        self.n_orders = 0
        self.order_meta = {}

    def _cid(self, prefix):
        self.n_orders += 1
        return "%s-%d" % (prefix, self.n_orders)

    def _momentum_bps(self, close):
        # 30-bar momentum in bps. Shared by the momentum core's entry
        # condition and the filler's regime gate so both sleeves read the
        # same regime from the same number.
        return (close / self.closes[-1 - MOM_L] - 1.0) * 10000

    def _apply_fills(self, fills, seq):
        for f in fills:
            if f.get("status") != "filled":
                continue
            # The protocol delivers amounts as decimal strings; int() them.
            # NOTE: the protocol's fill_bar is a TIMESTAMP (ms), not a bar
            # index — the lot's bar is the batch seq that carried the fill.
            qty = int(f.get("qty", "0"))
            price = int(f.get("price", "0"))
            if f["side"] == "buy":
                kind, tranche = self.order_meta.get(f.get("client_id", ""), ("up2", 0))
                self.lots.append({
                    "qty": qty, "price": price, "bar": seq,
                    "peak": price, "kind": kind, "tranche": tranche,
                })
            else:
                q = qty
                while q > 0 and self.lots:
                    lot = self.lots[0]
                    take = lot["qty"] if lot["qty"] < q else q
                    lot["qty"] -= take
                    q -= take
                    if lot["qty"] == 0:
                        self.lots.pop(0)
                if not self.lots:
                    self.last_exit_bar = seq
                    self.next_tranche = 0

    def _lot_exit(self, lot, close, seq):
        if close > lot["peak"]:
            lot["peak"] = close
        held = seq - lot["bar"]
        if lot["kind"] == "mom":
            trail = MOM_TRAIL + lot["tranche"] * MOM_TRAIL_STEP
            return (
                close <= lot["peak"] * (1 - trail / 10000.0)
                or close >= lot["price"] * (1 + MOM_TP / 10000.0)
                or close <= lot["price"] * (1 - MOM_SL / 10000.0)
                or held >= MOM_TIME
            )
        return (
            close <= lot["peak"] * (1 - FILL_TRAIL / 10000.0)
            or close >= lot["price"] * (1 + FILL_TP / 10000.0)
            or close <= lot["price"] * (1 - FILL_SL / 10000.0)
            or held >= FILL_TIME
        )

    def _exit_orders(self, close, seq):
        # Exits first: count lots whose stop fired, sell that many oldest.
        # Returns the sell orders, or [] when nothing exits. A non-empty
        # return ends the bar — no buys are placed on an exit bar.
        n_sell = 0
        for lot in self.lots:
            if self._lot_exit(lot, close, seq):
                n_sell += 1
        if not n_sell:
            return []
        orders = []
        for lot in list(self.lots)[:n_sell]:
            orders.append({
                "symbol": SYMBOL, "side": "sell", "qty": str(lot["qty"]),
                "client_id": self._cid("s"),
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            })
        return orders

    def _momentum_order(self, close, seq, cash):
        # Momentum core, tranche by tranche. Returns the buy order, or None.
        if self.next_tranche >= len(MOM_TRANCHES):
            return None
        mom = self._momentum_bps(close)
        if self.next_tranche == 0:
            ok = (
                mom >= MOM_T
                and close > self.ema
                and seq - self.last_exit_bar >= MOM_REENTRY_COOL
            )
        else:
            ok = mom >= MOM_T and seq - self.last_tranche_bar >= MOM_TRANCHE_GAP
        if not ok:
            return None
        amt = MOM_TRANCHES[self.next_tranche]
        if amt > cash:
            amt = cash
        if amt < 100_000_000:
            return None
        tr = self.next_tranche
        self.next_tranche += 1
        self.last_tranche_bar = seq
        cid = self._cid("m%d" % tr)
        self.order_meta[cid] = ("mom", tr)
        return {
            "symbol": SYMBOL, "side": "buy",
            "notional_quote_units": str(amt), "client_id": cid,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def _filler_order(self, close, seq, cash):
        # Up2 filler: two consecutive up closes, trend filter, rate-limited.
        # REGIME SPLIT (r3): stay out while a momentum trend is on
        # (mom >= MOM_T) — the momentum core owns trends and needs the cash
        # for its tranches; the filler only works the chop, where its job
        # is the 20-trade guardrail.
        if self._momentum_bps(close) >= MOM_T:
            return None
        fill_open = sum(1 for lot in self.lots if lot["kind"] == "up2")
        if fill_open >= FILL_MAX:
            return None
        if seq - self.last_fill_bar < FILL_COOL:
            return None
        closes = self.closes
        if len(closes) < 3 or not (closes[-1] > closes[-2] > closes[-3]):
            return None
        if len(closes) > 120:
            ret120 = (close / closes[-1 - 120] - 1.0) * 10000
            if ret120 < FILT120:
                return None
        amt = FILL_SIZE
        if amt > cash:
            amt = cash
        if amt < 100_000_000:
            return None
        self.last_fill_bar = seq
        cid = self._cid("u")
        self.order_meta[cid] = ("up2", 0)
        return {
            "symbol": SYMBOL, "side": "buy",
            "notional_quote_units": str(amt), "client_id": cid,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        bar = state.latest.get(SYMBOL)
        if bar is None:
            return []
        close = int(bar["c"])
        seq = state.seq
        self._apply_fills(batch.get("fills", []), seq)
        self.closes.append(close)
        if self.ema is None:
            self.ema = float(close)
        else:
            self.ema = close * self.ema_k + self.ema * (1.0 - self.ema_k)
        if len(self.closes) < MOM_L + 1:
            return []

        orders = self._exit_orders(close, seq)
        if orders:
            return orders
        order = self._momentum_order(close, seq, state.cash)
        if order is not None:
            return [order]
        order = self._filler_order(close, seq, state.cash)
        if order is not None:
            return [order]
        return []


def on_hello(hello):
    return None


if __name__ == "__main__":
    bot = Bot()
    makefun_bars.run(bot.on_batch, on_hello=on_hello)
