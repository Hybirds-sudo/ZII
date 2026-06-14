import MetaTrader5 as mt5
from datetime import datetime
mt5.initialize(path=r"C:\Program Files\GetLeveraged MT5 Terminal\terminal64.exe")
print("symbol_info XAUUSD:", "OK" if mt5.symbol_info("XAUUSD") else None)
t = mt5.symbol_info_tick("XAUUSD")
print("tick:", t.bid if t else None, t.ask if t else None)
print("symbol visible:", mt5.symbol_info("XAUUSD").visible if mt5.symbol_info("XAUUSD") else "n/a")
r = mt5.copy_rates_from_pos("XAUUSD", mt5.TIMEFRAME_M5, 0, 10)
print("from_pos 10:", None if r is None else len(r))
r2 = mt5.copy_rates_from("XAUUSD", mt5.TIMEFRAME_M5, datetime(2026,6,1), 100)
print("from date 100:", None if r2 is None else len(r2))
# list any gold-like symbols
names = [s.name for s in mt5.symbols_get() if "XAU" in s.name.upper() or "GOLD" in s.name.upper()]
print("gold symbols:", names[:10])
print("symbols_total:", mt5.symbols_total())
mt5.shutdown()
