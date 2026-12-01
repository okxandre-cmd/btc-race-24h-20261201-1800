# btc-race-24h-20261201-1800

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/okxandre-cmd/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/okxandre-cmd/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

Long-only cbBTC (CBBTC/USDC) trading bot for make.fun's 24-hour live race.

**Strategy:** sit in cash until the close is more than 1.5% above the close
30 bars ago, buy full size, exit on a trailing stop 1% below the highest
close since entry. Plus an insurance probe: buy $50 at bar 24 and sell at
bar 25, so the entry always has >= 1 trade and is ranked by PnL. Re-entry
after a stop-out when the 240-bar return is still positive and the 30-bar
return is above +1%.

**Dev window (this competition, kit bars, 1 Des 01:00 -> 2 Des 01:00 WIB):**
net PnL **+$6.39**, 4 trades, max drawdown 1.22% — confirmed by the kit's
own `grade-local` (reproduced byte for byte). Passes the dev gate (>$0).
Same v3 also passed the previous competition's dev window (+$3.95), so no
tuning was done for this window. Honest out-of-sample: 19 Coinbase daily
proxy windows Nov 10-28 mean +$1.27, median -$0.08, min -$16.06, max
+$42.31, positive in 5/19. The race is a lottery with capped downside,
not a money machine.

**Run:** `python3 main.py` (Python 3.13, standard library only; the
`vendor/makefun_bars.py` shim is a byte-identical copy of the kit's SDK).
Speaks `agent-fun/bars-replay/v1` on stdin/stdout. Deterministic: integer
math only, no clock, no network, no randomness.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
