"""Pull 2024..2026 XAUUSD M5 month-by-month with a hard per-month timeout, then
rebuild the full dataset (2010-2026) by combining every duka_*.parquet."""
import subprocess, os, glob, datetime as dt
import pandas as pd

PY = r"C:\Users\Ego\AppData\Local\Programs\Python\Python312\python.exe"
DATA = r"C:\Users\Ego\Desktop\trades\data"
WORKER = r"C:\Users\Ego\Desktop\trades\py\duka_month.py"
END = dt.date(2026, 6, 1)        # up to (not incl.) June 2026

targets = [(y, m) for y in (2024, 2025, 2026) for m in range(1, 13)
           if dt.date(y, m, 1) < END]

for y, m in targets:
    out = os.path.join(DATA, f"duka_{y}_{m:02d}.parquet")
    if os.path.exists(out):
        print(f"{y}-{m:02d}: skip", flush=True); continue
    try:
        r = subprocess.run([PY, WORKER, str(y), str(m), out],
                           timeout=120, capture_output=True, text=True)
        print(f"{y}-{m:02d}: {'ok '+r.stdout.strip() if r.returncode==0 else 'FAIL '+r.stderr.strip()[:80]}", flush=True)
    except subprocess.TimeoutExpired:
        print(f"{y}-{m:02d}: TIMEOUT (skipped)", flush=True)

# rebuild full dataset from all yearly + monthly files
frames = [pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(DATA, "duka_*.parquet")))]
full = pd.concat(frames).drop_duplicates("time").sort_values("time").reset_index(drop=True)
out = os.path.join(DATA, "xauusd_m5_duka.parquet")
full.to_parquet(out, index=False)
print(f"\nFULL {len(full):,} bars  {full['time'].min()} -> {full['time'].max()}")
