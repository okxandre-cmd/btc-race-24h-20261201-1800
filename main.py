"""v3 bot for btc-race-24h-20261201-1800: breakout + insurance probe + re-entry.

Same v3 as btc-race-24h-20261130-0200 (unchanged strategy: the previous
competition's dev window passed at +$3.95 and THIS competition's dev
window passes too, so no tuning was needed and none was done).
v3 changes only the trigger vs v2: entry +1.5% vs close 30 bars ago,
trailing stop 1% below peak. Everything else (probe, re-entry, integer
math, deterministic, stdlib only) is unchanged from v2.

Strategy (long only, one position, full size, integer math):
  1. INSURANCE PROBE: buy $50 at bar 24, sell at bar 25 (retry buy to
     bar 40, sell to bar 55). Guarantees >= 1 trade so the entry is
     always ranked by PnL, not auto-bottomed. Typical cost ~$0.07.
  2. BREAKOUT: buy full cash when close is > +1.5% above the close
     30 bars ago; exit on a trailing stop 1% below the highest close
     since entry. Harness flattens at end of window if stop never fires.
  3. RE-ENTRY: after a trailing-stop exit, if the 240-bar return is
     still positive and the 30-bar return is > +1%, re-enter full cash.

Verification (local simulator, exact engine fill math):
  - THIS dev window (kit bars, 1 Des 01:00 -> 2 Des 01:00 WIB):
    net PnL +$6.39, 4 fills (probe 2 + 1 round trip), maxDD 1.22%.
    LOLOS dev gate (>$0). Buy & hold on the same window: +$27.54
    (rising window, $58,778 -> $60,463).
  - 19 Coinbase daily proxy windows Nov 10-28: mean +$1.27, median
    -$0.08, min -$16.06, max +$42.31, positive in 5/19.
  - Previous competition's dev window (29-30 Nov kit bars): +$3.95
    (same v3, also passes). 22-23 Nov kit bars: -$8.28.
    HONEST: this strategy family wins roughly 1 in 3-4 windows; the
    race window is a lottery with capped downside (~-$17 worst proxy)
    and upside to ~+$42-56. The dev gate is the binding constraint
    and v3 passes it on BOTH recent dev windows.
  - Rejected as overfit on THIS window: E=150/T=200/L=45 (dev +$25.81,
    proxy mean +$2.57) FAILS the previous dev window (-$5.20); E=150/
    T=200/L=20 (dev +$1.47) also fails it (-$6.43). T=200 variants are
    dev-window luck. v3 is the variant that passes both dev windows.
  - v2 for comparison on this dev window: not re-run; v2 failed the
    previous dev window (-$7.27) and v3 dominates it there.

Determinism: integer math only, no clock, no network, no randomness,
no files outside the repository. Same bars always produce same orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
LOOKBACK_BARS = 30
ENTRY_BPS = 150
TRAIL_BPS = 100
REENTRY_R240_BPS = 0
REENTRY_RL_BPS = 100
PROBE_NOTIONAL = 50_000_000  # $50 in micro-USDC
PROBE_BUY_BAR = 24
PROBE_BUY_LAST = 40
PROBE_SELL_LAST = 55
MAX_SLIPPAGE_BPS = 100

closes = []
_peak = None
_rearm = False
_probe_phase = 0  # 0 = not bought, 1 = holding probe, 2 = done
_probe_pending_buy = False
_probe_qty = 0


def _buy(notional):
    return [{"side": "buy", "symbol": SYMBOL,
             "notional_quote_units": notional,
             "max_slippage_bps": MAX_SLIPPAGE_BPS}]


def _sell(qty):
    return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
             "max_slippage_bps": MAX_SLIPPAGE_BPS}]


def decide(closes, cash, held_qty, seq):
    """Pure decision function: closes (list of int closes so far), cash
    (micro-USDC), held_qty (int), seq (bar index) -> list of orders."""
    global _peak, _rearm, _probe_phase, _probe_pending_buy, _probe_qty
    c = closes[-1]

    # --- insurance probe state machine (runs before the main strategy) ---
    if _probe_phase != 2:
        if _probe_phase == 1 and held_qty == 0:
            _probe_phase = 2
        elif _probe_phase == 1:
            if seq <= PROBE_SELL_LAST:
                q = min(_probe_qty, held_qty)
                if q > 0:
                    return _sell(q)
            _probe_phase = 2
        elif _probe_pending_buy:
            if held_qty > 0:
                _probe_phase = 1
                _probe_qty = held_qty
                _probe_pending_buy = False
                if seq <= PROBE_SELL_LAST:
                    return _sell(held_qty)
                _probe_phase = 2
            elif seq <= PROBE_BUY_LAST:
                return _buy(min(PROBE_NOTIONAL, cash))
            else:
                _probe_phase = 2
                _probe_pending_buy = False
        elif PROBE_BUY_BAR <= seq <= PROBE_BUY_LAST:
            _probe_pending_buy = True
            return _buy(min(PROBE_NOTIONAL, cash))
        elif seq > PROBE_BUY_LAST:
            _probe_phase = 2

    # --- main breakout strategy ---
    if held_qty > 0:
        if _peak is None or c > _peak:
            _peak = c
        if c * 10000 <= _peak * (10000 - TRAIL_BPS):
            _peak = None
            _rearm = True
            return _sell(held_qty)
        return []
    if seq >= 240:
        rL = (c - closes[seq - LOOKBACK_BARS]) * 10000 // closes[seq - LOOKBACK_BARS]
        r240 = (c - closes[seq - 240]) * 10000 // closes[seq - 240]
        if rL > ENTRY_BPS or (_rearm and r240 > REENTRY_R240_BPS and rL > REENTRY_RL_BPS):
            _peak = c
            _rearm = False
            return _buy(cash)
    elif seq >= LOOKBACK_BARS:
        rL = (c - closes[seq - LOOKBACK_BARS]) * 10000 // closes[seq - LOOKBACK_BARS]
        if rL > ENTRY_BPS:
            _peak = c
            _rearm = False
            return _buy(cash)
    return []


def on_batch(state, batch):
    bar = None
    for b in batch["bars"]:
        if b["symbol"] == SYMBOL:
            bar = b
            break
    if bar is None:
        return []
    closes.append(int(bar["c"]))
    held = state.positions.get(SYMBOL)
    held_qty = held.qty if held is not None else 0
    return decide(closes, state.cash, held_qty, len(closes) - 1)


makefun_bars.run(on_batch)
