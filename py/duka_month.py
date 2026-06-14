"""Worker: fetch ONE month of XAUUSD M5 from Dukascopy and save. Run as subprocess
so the orchestrator can enforce a timeout (the lib hangs on some recent months)."""
import sys, datetime as dt
import dukascopy_python
from dukascopy_python.instruments import INSTRUMENT_FX_METALS_XAU_USD

y, m, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
a = dt.datetime(y, m, 1)
b = dt.datetime(y + (m // 12), (m % 12) + 1, 1)
df = dukascopy_python.fetch(
    INSTRUMENT_FX_METALS_XAU_USD, dukascopy_python.INTERVAL_MIN_5,
    dukascopy_python.OFFER_SIDE_BID, a, b)
df = df.reset_index().rename(columns={"timestamp": "time"})
df.to_parquet(out, index=False)
print(len(df))
