# Silver Bullet → Real Algorithm Roadmap

Our plan to turn the Silver Bullet EA from a simple "robot" into a real,
proven algorithm. **One rule above all: nothing moves to the next phase
until it PASSES its gate. No skipping. No fooling ourselves.**

Symbol focus: XAUUSD (gold). Risk: 1% per trade. Window: 10–11 AM New York.

---

## Phase 0 — Foundation  ✅ DONE
- [x] Build the EA (FVG + sweep + trend filter, 1:2 R:R, 1% risk)
- [x] Get backtesting working in MT5 Strategy Tester
- [x] Confirm trade timing lands in the 10–11 NY window

## Phase 1 — PROVE THE EDGE  🔄 IN PROGRESS
Goal: find out if we have a real edge, not luck.
- [x] First test (both directions) → breakeven (no edge)
- [x] Long-only + trend slope → profitable in-sample (PF 1.53)
- [ ] Test on **entire 22-year history** (all market types)
- [ ] Confirm it survives down & sideways markets too
- **GATE:** Profit Factor > 1.3 AND positive across the full history.
  If it only works in the 2024–26 bull run → it's overfit, go back.

## Phase 2 — SHARPEN QUALITY
Goal: take fewer, better trades. Test ONE change at a time, same dates.
- [ ] Decide breakeven stop: keep or drop (compare cleanly)
- [ ] Build a **setup quality score** (trend strength + sweep depth + FVG size)
- [ ] Only take trades scoring above a threshold
- [ ] Tune SL buffer & sweep lookback for gold
- **GATE:** Higher expectancy per trade, still positive on full history.

## Phase 3 — MAKE IT ADAPTIVE
Goal: react to market conditions like a real algo.
- [ ] Regime detection: trade in trend, stand aside in chop
- [ ] Liquidity-target exit (aim TP at London / prev-day high-low)
- [ ] MSS confirmation before entry
- **GATE:** Each addition survives an out-of-sample test.

## Phase 4 — PROVE IT'S ROBUST (the truth test)
Goal: make sure it's real, not curve-fit.
- [ ] Walk-forward optimization (optimize on past, test on unseen)
- [ ] Monte Carlo (shuffle trades, see worst-case drawdown)
- [ ] Out-of-sample 70/30 split
- **GATE:** Holds up on data it never saw. Worst-case drawdown acceptable.

## Phase 5 — DIVERSIFY (build the team)
Goal: more than one edge so no single failure hurts.
- [x] Validated Silver Bullet out-of-sample on 16yr independent data (Dukascopy)
- [x] FINDING: SB edge DECAYED — strong 2010-18, flat/losing 2019-26 (crowded).
      Regime filter only salvages to ~breakeven. → PARKED as minor diversifier.
- [x] Strategy #2: VWAP (order-flow-lite) — REJECTED. Real edge but ~270 trades/yr,
      realistic spread eats it (PF 1.31→0.56). High-frequency trap.
- [x] Strategy #3: Daily TREND-FOLLOWING (Donchian + EMA + ATR trail) — WINNER (gold).
      Gold: PF ~2.0, +46%, 5.8% DD, works recently, survives costs, ~8 trades/yr.
- [x] Multi-market portfolio — breakeven (trend works in gold/energy/softs, NOT FX).
- [x] CONCLUSION: best validated edge = **GOLD daily trend-following.**
- **GATE:** Every strategy passes Phases 1–4 on its own — INCLUDING recent years.

## Phase 5b — LOCK THE WINNER (gold trend-following)  [parked]
- [x] + Markov HMM regime filter — improves it, holds OOS (needs causal re-check)
- [ ] Walk-forward validate gold trend-following
- [ ] Then → Phase 7 (build MT5 EA, demo forward-test)
- NOTE: this is a SWING strategy (~8 trades/yr). User wants DAY-TRADING → Phase 5c.

## Phase 5c — DAY-TRADE SCANNER (user's main need: daily income)  ← ACTIVE
Goal: scan MANY pairs each session, surface the 2-4 best intraday setups.
Discipline: target moves >> spread (no scalping — the VWAP cost-trap), test recent + costs.
- [x] Opening Range Breakout (plain) on gold — NO edge (PF ~0.9-1.0). Clue: NY 9:30
      open best; higher RR + recent less bad. Pure breakout needs a filter.
- [x] ORB + VOLUME confirmation (causal) — EDGE: PF ~1.7 full, ~2.2 recent, ~24 trd/yr
- [x] Value-Area / volume-cluster breakout — EDGE: PF ~1.5 both eras, ~1 trade/day (clean causal)
- [x] Confirmed: volume/order-flow confirmation is the edge; plain breakout is not
- [ ] Validate BOTH setups on other pairs (silver/oil/eurusd) — do they generalise? ← NEXT
- [ ] Walk-forward the day-trade setups
- [ ] Build multi-pair scanner: rank setups across pairs, output top 2-4/day
- **GATE:** profitable after costs, INCLUDING recent years, before any live use.
- Reality: no setup wins every day; judge over a month, not a day.

## Phase 6 — PORTFOLIO + RISK
Goal: run strategies together, safely.
- [ ] Combine strategies into one portfolio
- [ ] Portfolio-level risk: max daily loss, max open risk
- **GATE:** Smoother combined equity curve than any single strategy.

## Phase 7 — DEMO FORWARD TEST
Goal: prove it on live (fake money) market conditions.
- [ ] Run on a DEMO account for 1–3 months
- **GATE:** Live demo behavior matches the backtest. No surprises.

## Phase 8 — LIVE, TINY
Goal: real money, smallest possible size.
- [ ] Smallest lot, real account
- [ ] Scale up slowly ONLY as results confirm
- **GATE:** Consistent over months → increase size step by step.

## Ongoing — MONITOR FOREVER
- [ ] Track every trade vs expectation
- [ ] Re-validate regularly — edges decay and die
- [ ] Retire or rebuild any strategy that stops working

---

### The discipline (never break these)
1. One change at a time, same symbol & dates.
2. Nothing passes a gate without proof on unseen data.
3. Risk 1% max. Survival first, profit second.
4. Judge by averages over many trades, never one trade.
5. Kill bad ideas fast — no emotional attachment.
