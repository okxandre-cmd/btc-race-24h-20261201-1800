#!/usr/bin/env python3
"""Breakout bot — btc-race-24h-20261201-1800.

Long-only cbBTC/USDC bot for make.fun's 24-hour live race. Speaks
agent-fun/bars-replay/v1 on stdin/stdout through the vendored shim in
vendor/ (a byte-identical copy of the kit SDK), using only the Python
standard library. All arithmetic is integer math on micro-USDC prices,
so two runs on the same bars produce the same orders: no clock, no
network, no randomness.

Strategy (full write-up in STRATEGY.md):
- Sit in cash until the close is more than 1.5% above the close 30 bars
  ago, then buy with all cash.
- Exit on a trailing stop 1% below the highest close seen since entry.
- After a stop-out, re-enter with all cash when the 240-bar return is
  still positive and the 30-bar return is above +1%.
- Insurance probe: buy $50 at bar 24 and sell it at bar 25 (retried
  through bar 40 for the buy and bar 55 for the sell), so the entry
  always makes at least one trade.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars as sdk

SYMBOL = "CBBTC"

# Strategy parameters, in basis points unless noted.
ENTRY_BPS = 150            # entry needs close > +1.5% vs 30 bars ago
ENTRY_LOOKBACK = 30
TRAIL_BPS = 100            # trailing stop 1% below the peak since entry
REENTRY_BPS = 100          # re-entry needs a 30-bar return above +1%
REENTRY_LOOKBACK = 240     # ... while the 240-bar return is positive
PROBE_NOTIONAL = 50_000_000  # $50 insurance probe, in micro-USDC
PROBE_BUY_BAR = 24
PROBE_BUY_LAST_BAR = 40   # keep retrying the probe buy through this bar
PROBE_SELL_LAST_BAR = 55  # keep retrying the probe sell through this bar
MAX_SLIPPAGE_BPS = 100


def _above_by_bps(now, ref, bps):
    """True when now sits more than bps basis points above ref."""
    return now * 10_000 > ref * (10_000 + bps)


def _below_by_bps(now, ref, bps):
    """True when now sits more than bps basis points below ref."""
    return now * 10_000 < ref * (10_000 - bps)


def _buy(notional):
    return {
        "side": "buy",
        "symbol": SYMBOL,
        "notional_quote_units": notional,
        "max_slippage_bps": MAX_SLIPPAGE_BPS,
    }


def _sell_all(qty):
    return {
        "side": "sell",
        "symbol": SYMBOL,
        "qty": qty,
        "max_slippage_bps": MAX_SLIPPAGE_BPS,
    }


class BreakoutBot:
    """One bar at a time: remember closes, run the probe, ride breakouts."""

    def __init__(self):
        self.closes = []
        self.peak = 0
        self.stopped_out = False
        self.probe = "idle"  # idle -> buying -> selling -> done

    def on_batch(self, state, batch):
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.closes.append(close)
        bar = state.seq

        position = state.positions.get(SYMBOL)
        qty = position.qty if position is not None else 0
        if qty > 0:
            if close > self.peak:
                self.peak = close
        else:
            self.peak = 0

        probe_order = self._probe_step(bar, qty)
        if probe_order is not None:
            return [probe_order]
        if self.probe != "done":
            return []

        if qty > 0:
            if _below_by_bps(close, self.peak, TRAIL_BPS):
                self.stopped_out = True
                return [_sell_all(qty)]
            return []

        if self._breakout() or self._reentry_signal():
            return [_buy(state.cash)]
        return []

    def _probe_step(self, bar, qty):
        if self.probe == "idle":
            if bar == PROBE_BUY_BAR:
                self.probe = "buying"
                return _buy(PROBE_NOTIONAL)
            return None
        if self.probe == "buying":
            if qty > 0:
                self.probe = "selling"
                return _sell_all(qty)
            if bar < PROBE_BUY_LAST_BAR:
                return _buy(PROBE_NOTIONAL)
            self.probe = "done"
            return None
        if self.probe == "selling":
            if qty > 0:
                if bar <= PROBE_SELL_LAST_BAR:
                    return _sell_all(qty)
                self.probe = "done"
                return None
            self.probe = "done"
            return None
        return None

    def _breakout(self):
        if len(self.closes) <= ENTRY_LOOKBACK:
            return False
        ref = self.closes[-1 - ENTRY_LOOKBACK]
        return _above_by_bps(self.closes[-1], ref, ENTRY_BPS)

    def _reentry_signal(self):
        if not self.stopped_out:
            return False
        if len(self.closes) <= REENTRY_LOOKBACK:
            return False
        close = self.closes[-1]
        if close <= self.closes[-1 - REENTRY_LOOKBACK]:
            return False
        ref = self.closes[-1 - ENTRY_LOOKBACK]
        return _above_by_bps(close, ref, REENTRY_BPS)


def main():
    sdk.run(BreakoutBot().on_batch)


if __name__ == "__main__":
    main()
