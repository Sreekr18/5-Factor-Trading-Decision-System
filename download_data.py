"""
Optional: refresh data/reliance_daily.csv from Yahoo Finance.

You do NOT need this file to run the backtest - the data is already
included. It is here so anyone can see where the data came from and
download a fresh copy.

Needs one install:  py -3.11 -m pip install yfinance
Then run:           py -3.11 download_data.py
"""

import csv
from pathlib import Path

try:
    import yfinance as yf
except ImportError:
    raise SystemExit("yfinance is not installed. Run: py -3.11 -m pip install yfinance")

# auto_adjust=True gives prices adjusted for splits, bonus issues and
# dividends, so old and new prices can be compared fairly.
data = yf.download("RELIANCE.NS", start="2022-10-01", end="2026-12-25",
                   auto_adjust=True, progress=False)
data.columns = [c[0] if isinstance(c, tuple) else c for c in data.columns]
data = data.reset_index()

out = Path(__file__).parent / "data" / "reliance_daily.csv"
rows = 0
with open(out, "w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(["Date", "Open", "High", "Low", "Close", "Volume"])
    for _, r in data.iterrows():
        if r["Volume"] <= 0:
            continue  # skip zero-volume placeholder rows
        writer.writerow([r["Date"].strftime("%Y-%m-%d"),
                         round(r["Open"], 2), round(r["High"], 2),
                         round(r["Low"], 2), round(r["Close"], 2),
                         int(r["Volume"])])
        rows += 1

print(f"Saved {rows} rows to {out}")
