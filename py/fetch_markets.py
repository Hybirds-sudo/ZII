"""Pull DAILY history for a diversified trend-following basket (fast)."""
import datetime as dt, os
import pandas as pd
import dukascopy_python as d
import dukascopy_python.instruments as I

DATA = r"C:\Users\Ego\Desktop\trades\data"
START, END = dt.datetime(2010, 1, 1), dt.datetime(2026, 6, 1)

BASKET = {
    "gold":   I.INSTRUMENT_FX_METALS_XAU_USD,
    "silver": I.INSTRUMENT_FX_METALS_XAG_USD,
    "copper": I.INSTRUMENT_CMD_METALS_COPPER_CMD_USD,
    "platinum": I.INSTRUMENT_CMD_METALS_XPT_CMD_USD,
    "wti":    I.INSTRUMENT_CMD_ENERGY_E_LIGHT,
    "brent":  I.INSTRUMENT_CMD_ENERGY_E_BRENT,
    "natgas": I.INSTRUMENT_CMD_ENERGY_GAS_CMD_USD,
    "eurusd": I.INSTRUMENT_FX_MAJORS_EUR_USD,
    "gbpusd": I.INSTRUMENT_FX_MAJORS_GBP_USD,
    "usdjpy": I.INSTRUMENT_FX_MAJORS_USD_JPY,
    "sugar":  I.INSTRUMENT_CMD_AGRICULTURAL_SUGAR_CMD_USD,
    "coffee": I.INSTRUMENT_CMD_AGRICULTURAL_COFFEE_CMD_USX,
}

for name, inst in BASKET.items():
    out = os.path.join(DATA, f"daily_{name}.parquet")
    if os.path.exists(out):
        print(f"{name}: skip", flush=True); continue
    try:
        df = d.fetch(inst, d.INTERVAL_DAY_1, d.OFFER_SIDE_BID, START, END)
        df = df.reset_index().rename(columns={"timestamp": "time"})
        df.to_parquet(out, index=False)
        print(f"{name}: {len(df):,} daily bars  {df['time'].min().date()}..{df['time'].max().date()}", flush=True)
    except Exception as e:
        print(f"{name}: ERROR {e!r}", flush=True)
print("DONE")
