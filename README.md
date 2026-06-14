# Silver Bullet EA (ICT) — v1

An automated MetaTrader 5 Expert Advisor for the **ICT Silver Bullet (NY AM, 10:00–11:00 New York)** setup.

> ⚠️ **Reality check.** This is a v1 *framework* for testing an idea. No EA guarantees profit, and "win rate" is not the same as profitability. The goal of v1 is to get **hard backtest numbers** so we know whether the strategy has a real edge before risking a cent. Only after it proves out should we consider live trading or a learning/optimization layer.

---

## What it does

- Only looks for trades during the **NY AM Silver Bullet window** (10:00–11:00 New York time).
- **Bias:** trades *with* the higher-timeframe trend — long only when price is above the H1 50-EMA, short only when below.
- **Entry:** on a fresh **5-minute Fair Value Gap (FVG)** in the bias direction, via a pending limit order placed at the gap's midpoint.
- **Liquidity sweep filter (optional, on by default):** only takes the FVG if a recent swing low/high was run first.
- **Stop loss:** beyond the swing that was swept (+ a buffer).
- **Take profit:** fixed reward:risk (default **1:2**).
- **Position size:** auto-calculated to risk a fixed **% of the account** per trade (default 1%), using each symbol's tick value — so gold and oil are both sized correctly.
- Takes at most **one trade per symbol per window**; deletes the pending order if it isn't filled by the time the window closes.

Attach it to **one chart per symbol** (e.g. XAUUSD and USOIL). It reads M5 and H1 data itself, so it works no matter what timeframe the chart is set to.

---

## Install

1. In MT5: **File → Open Data Folder**.
2. Copy `SilverBulletEA.mq5` into `MQL5\Experts\`.
3. Open **MetaEditor** (F4 in MT5), find the file in the Navigator, press **Compile** (F7). It should compile with 0 errors.
4. Back in MT5, the EA appears under **Navigator → Expert Advisors**.

---

## ⏰ The one setting you MUST get right: server time → New York time

This strategy is defined by the clock, so the EA has to know your broker's time vs. New York time.

- Find your **broker's server GMT offset in winter** (most are GMT+2 → set `InpServerGMTOffset = 2`). You can check in MT5 under the Market Watch time vs. your knowledge of GMT, or ask your broker.
- Leave `InpServerUsesDST = true` if your broker shifts the clock +1h in summer (almost all do). The EA then handles US daylight-saving automatically so 10:00–11:00 NY stays correct year-round.
- **Easiest alternative:** set `InpManualServerToNYOffset` to a fixed number of hours (e.g. `-7` if your broker is 7 hours ahead of New York). Any non-zero value here overrides the auto-DST logic. Use this if you already know your exact offset.

**Sanity check:** run a quick backtest and look at the trade times in the report — every entry should fall between 10:00 and 11:00 New York. If they're off by a clean number of hours, fix the offset.

---

## How to backtest (do this first!)

1. MT5 → **View → Strategy Tester** (Ctrl+R).
2. **Expert:** `SilverBulletEA`.
3. **Symbol:** `XAUUSD` (then repeat for your oil symbol, e.g. `USOIL`/`XTIUSD`).
4. **Period:** `M5`. (The EA still reads H1 internally for bias.)
5. **Modeling:** **"Every tick based on real ticks"** — most accurate; important for gold/oil.
6. **Date range:** at least 1–2 years.
7. **Inputs tab:** set the time offset (above), risk %, R:R, etc.
8. Run. Then read the **Backtest report**.

### What to look at (NOT win rate alone)

| Metric | What it means | Rough target |
|---|---|---|
| **Profit factor** | gross profit ÷ gross loss | > 1.3 is interesting, > 1.5 is good |
| **Expected payoff** | average $ per trade | must be clearly positive |
| **Max drawdown %** | worst peak-to-trough drop | the lower the better; can you stomach it? |
| **Total trades** | sample size | want 100+ for confidence |
| Win rate | % winners | informative, but secondary to the above |

A 40% win rate at 1:2 R:R is a **winning** system. Don't chase win rate — chase profit factor and a drawdown you can survive.

---

## Input reference

| Input | Default | Notes |
|---|---|---|
| `InpManualServerToNYOffset` | 0 | Fixed hrs server→NY; non-zero overrides auto DST |
| `InpServerGMTOffset` | 2 | Broker GMT offset in winter |
| `InpServerUsesDST` | true | Broker shifts +1h in summer |
| `InpWindowStartHour/Min` | 10 / 0 | Window start (NY) |
| `InpWindowEndHour/Min` | 11 / 0 | Window end (NY) |
| `InpBiasTF` | H1 | Trend timeframe |
| `InpEmaPeriod` | 50 | Trend EMA period |
| `InpUseSweepFilter` | true | Require liquidity sweep before FVG |
| `InpSweepLookback` | 12 | Bars checked for the sweep |
| `InpRiskReward` | 2.0 | TP as multiple of stop distance |
| `InpRiskPercent` | 1.0 | % of balance risked per trade |
| `InpSLBufferPoints` | 20 | Buffer beyond swing for the stop |
| `InpUseMinLotIfTooSmall` | false | If true, uses min lot even if it raises risk above your % |
| `InpMaxSpreadPoints` | 0 | Skip if spread too wide (0 = off) |
| `InpMagic` | 778899 | Unique EA id |
| `InpDeviation` | 20 | Max slippage (points) |

---

## Roadmap (after v1 proves out)

1. **Backtest & measure** gold + oil → decide if the edge is real.
2. **Optimize** key inputs with walk-forward testing (this is the legit "self-adjusting" step — guards against overfitting).
3. **Demo / forward test** on a live demo account for a few weeks.
4. Only then: consider a live deployment with small size, and/or an adaptive layer.

---

*Built with Claude Code. Not financial advice. Trading leveraged instruments carries substantial risk of loss.*
