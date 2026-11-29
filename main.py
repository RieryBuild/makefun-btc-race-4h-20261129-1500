# BTC scalp race — momentum core + up2 filler, r2 (bars-replay/v1, cbBTC/USDC).
#
# r2 rebuild of the r1 entry (dev +$5.13, 174 trades). The r1 was a lottery
# ticket: its momentum core rides the one rally block and its up2 filler
# supplies the 20-trade guardrail, but the filler exited too early (TP +100)
# and at $110 it paid more cost than it needed to. r2 retunes the filler
# only — the momentum core is unchanged, because a full grid over its
# threshold, tranches, trail, TP, SL and time stop found the r1 values
# already at the optimum (MOM_T 26-28 plateau, trail/TP/SL/time never bind
# beyond the trailing stop; larger tranches lose in the downtrend).
#
# r2 changes (all measured on the frozen dev window, 1440 bars, with the
# engine's exact decision checks — including the partial-sell min-notional
# rule — not a lenient backtester):
#   * Filler TP +100 -> +150bps. In a trend the filler lots now run further
#     before locking in: rally-block standalone PnL +$8.99 -> +$10.12, and
#     the full-window PnL rises. TP 170 spikes higher (+$7.01) but is a
#     knife-edge level (165 and 175 both fall back to ~+$5.5), so 150 is
#     the robust pick, not the peak.
#   * Filler size stays $110 — DELIBERATELY NOT the $100 minimum. A $100
#     buy is worth ~$99.96 after the fee, so a partial sell of it while
#     other lots are held is below the $100 min-notional and the engine
#     rejects it (below_min_notional) every bar, forever: the lot can never
#     leave, the position jams, and the dev PnL collapses to -$12.60 with
#     1710 rejections (measured on grade-local). $110 keeps a ~$10 buffer
#     so partial sells stay legal through a ~9% dip. This trap was caught
#     by grade-local, not by the lenient driver.
#   * Filler trailing stop 40 -> 50bps. Fewer whipsaw exits, same guardrail.
#
# Measured (official grade-local, exact final files):
#   dev PnL +$6.15 (r1 +$5.13), 172 trades, max drawdown ~1.46%,
#   0 rejected. Standalone 240-bar chunks (the race-window shape):
#   trades [23, 21, 24, 21, 24, 40] — every chunk clears the 20-trade bar.
#   Per-chunk PnL [-1.90, -2.33, -4.70, -2.63, -10.27, +10.66].
#
# Shape of the strategy:
#   * Momentum core: 30-bar momentum >= +28bps with close above EMA(10),
#     entered in three tranches ($300/$250/$200), each exited by its own
#     trailing stop (100bps + 40bps per tranche), TP +250bps, SL -80bps,
#     240-bar time stop. Rides the rally block.
#   * Up2 filler: 2 consecutive up closes -> buy $100, exited by a 50bps
#     trailing stop, TP +150bps, SL -25bps, 60-bar time stop, at most 4
#     concurrent, 3-bar cooldown. A 120-bar trend filter blocks filler
#     buys while the 120-bar return is below -80bps (keeps it from buying
#     into a sustained downtrend).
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
# round trip on a $100 lot. The filler's edge (+11.5bps mean forward 60
# bars after the up2 signal) is just under the round-trip cost, so it is
# kept small and rate-limited: its job is the 20-trade guardrail, and the
# wider TP lets its winners run when a trend does develop.
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- momentum core (unchanged from r1: grid-optimal) ---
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

# --- up2 filler (r2 retune) ---
# NOTE: FILL_SIZE must stay above the $100 min-notional by a real margin.
# A $100 lot is worth ~$99.96 after fees, so a partial sell of it is
# rejected (below_min_notional) and the lot jams the position forever.
# $110 is the r1-proven size; $120/$130 measured worse.
FILL_SIZE = 110_000_000
FILL_TRAIL = 50
FILL_TP = 150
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
        # each lot: qty (base units), price (quote units), bar (batch seq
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
        closes = self.closes
        if self.ema is None:
            self.ema = float(close)
        else:
            self.ema = close * self.ema_k + self.ema * (1.0 - self.ema_k)
        if len(closes) < MOM_L + 1:
            return []

        # Exits first: count lots whose stop fired, sell that many oldest.
        n_sell = 0
        for lot in self.lots:
            if self._lot_exit(lot, close, seq):
                n_sell += 1
        if n_sell:
            orders = []
            for lot in list(self.lots)[:n_sell]:
                orders.append({
                    "symbol": SYMBOL, "side": "sell", "qty": str(lot["qty"]),
                    "client_id": self._cid("s"),
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                })
            return orders

        # Momentum core, tranche by tranche.
        if self.next_tranche < len(MOM_TRANCHES):
            mom = (close / closes[-1 - MOM_L] - 1.0) * 10000
            if self.next_tranche == 0:
                ok = (
                    mom >= MOM_T
                    and close > self.ema
                    and seq - self.last_exit_bar >= MOM_REENTRY_COOL
                )
            else:
                ok = mom >= MOM_T and seq - self.last_tranche_bar >= MOM_TRANCHE_GAP
            if ok:
                amt = MOM_TRANCHES[self.next_tranche]
                if amt > state.cash:
                    amt = state.cash
                if amt >= 100_000_000:
                    tr = self.next_tranche
                    self.next_tranche += 1
                    self.last_tranche_bar = seq
                    cid = self._cid("m%d" % tr)
                    self.order_meta[cid] = ("mom", tr)
                    return [{
                        "symbol": SYMBOL, "side": "buy",
                        "notional_quote_units": str(amt), "client_id": cid,
                        "max_slippage_bps": MAX_SLIPPAGE_BPS,
                    }]

        # Up2 filler: two consecutive up closes, trend filter, rate-limited.
        fill_open = sum(1 for lot in self.lots if lot["kind"] == "up2")
        if fill_open >= FILL_MAX:
            return []
        if seq - self.last_fill_bar < FILL_COOL:
            return []
        if len(closes) < 3 or not (closes[-1] > closes[-2] > closes[-3]):
            return []
        if len(closes) > 120:
            ret120 = (close / closes[-1 - 120] - 1.0) * 10000
            if ret120 < FILT120:
                return []
        amt = FILL_SIZE
        if amt > state.cash:
            amt = state.cash
        if amt < 100_000_000:
            return []
        self.last_fill_bar = seq
        cid = self._cid("u")
        self.order_meta[cid] = ("up2", 0)
        return [{
            "symbol": SYMBOL, "side": "buy",
            "notional_quote_units": str(amt), "client_id": cid,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]


def on_hello(hello):
    return None


if __name__ == "__main__":
    bot = Bot()
    makefun_bars.run(bot.on_batch, on_hello=on_hello)
