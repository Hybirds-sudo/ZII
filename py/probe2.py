import MetaTrader5 as mt5
from datetime import datetime
mt5.initialize(path=r"C:\Program Files\GetLeveraged MT5 Terminal\terminal64.exe")
mt5.symbol_select("XAUUSD", True)
for d in (datetime(2024,1,1), datetime(2020,1,1), datetime(2015,1,1), datetime(2010,1,1), datetime(2006,1,1)):
    r = mt5.copy_rates_from("XAUUSD", mt5.TIMEFRAME_M5, d, 50000)
    if r is None:
        print(d.date(), "-> None")
    else:
        import pandas as pd
        t0 = pd.to_datetime(r[0]['time'], unit='s'); t1 = pd.to_datetime(r[-1]['time'], unit='s')
        print(d.date(), "->", len(r), "bars", t0, "..", t1)
mt5.shutdown()
