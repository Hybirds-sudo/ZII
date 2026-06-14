"""Pull XAUUSD M5 history out of the running GetLeveraged MT5 terminal -> parquet.

Run once (or whenever we want fresh data). The terminal must be open and
logged in. We save raw server-time bars; session/timezone logic happens in
the backtest, exactly like the EA does it.
"""
import sys
from datetime import datetime
import MetaTrader5 as mt5
import pandas as pd

TERMINAL = r"C:\Program Files\GetLeveraged MT5 Terminal\terminal64.exe"
SYMBOL   = "XAUUSD"
OUT      = r"C:\Users\Ego\Desktop\trades\data\xauusd_m5.parquet"

def main():
    if not mt5.initialize(path=TERMINAL):
        print("initialize() FAILED:", mt5.last_error()); sys.exit(1)

    info = mt5.terminal_info()
    acct = mt5.account_info()
    print(f"Connected: {info.name if info else '?'} | account {acct.login if acct else '?'}")

    if not mt5.symbol_select(SYMBOL, True):
        print(f"symbol_select({SYMBOL}) FAILED:", mt5.last_error()); mt5.shutdown(); sys.exit(1)

    # Huge single pulls return None on this build, so page backward in chunks
    # from the most recent bar (pos 0) until the history runs out.
    import numpy as np
    chunk, pos, blocks = 50_000, 0, []
    while True:
        r = mt5.copy_rates_from_pos(SYMBOL, mt5.TIMEFRAME_M5, pos, chunk)
        if r is None or len(r) == 0:
            break
        blocks.append(r)
        pos += len(r)
        print(f"  ...{pos:,} bars", end="\r")
        if len(r) < chunk:
            break
    mt5.shutdown()

    if not blocks:
        print("No rates returned:", mt5.last_error()); sys.exit(1)

    rates = np.concatenate(blocks)
    df = pd.DataFrame(rates)
    df["time"] = pd.to_datetime(df["time"], unit="s")  # server time
    df = df.rename(columns={"tick_volume": "volume"})
    df = df[["time", "open", "high", "low", "close", "volume", "spread"]]
    df = df.drop_duplicates("time").sort_values("time").reset_index(drop=True)
    df.to_parquet(OUT, index=False)

    print(f"Saved {len(df):,} M5 bars")
    print(f"Range: {df['time'].min()}  ->  {df['time'].max()}")
    print(f"File:  {OUT}")

if __name__ == "__main__":
    main()
