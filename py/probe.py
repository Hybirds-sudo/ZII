import MetaTrader5 as mt5
from datetime import datetime
mt5.initialize(path=r"C:\Program Files\GetLeveraged MT5 Terminal\terminal64.exe")
mt5.symbol_select("XAUUSD", True)
for c in (1000, 20000, 50000, 100000, 150000):
    r = mt5.copy_rates_from_pos("XAUUSD", mt5.TIMEFRAME_M5, 0, c)
    print(f"from_pos count={c:>7}:", None if r is None else len(r))
# date-range per year probe
for y in (2024, 2020, 2015, 2010, 2005):
    r = mt5.copy_rates_range("XAUUSD", mt5.TIMEFRAME_M5, datetime(y,1,1), datetime(y,12,31))
    print(f"range {y}:", None if r is None else len(r))
mt5.shutdown()
