"""Fetch complete UTC days of 2025 in independent four-day batches."""
import csv
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlencode

DATA = Path(__file__).resolve().parent / "data"
START = datetime(2025, 1, 1, tzinfo=timezone.utc)
END = START.replace(year=2026)
INDEX = "https://indexer.dydx.trade/v4/"
POOL = "aa70268e-4b52-42bf-a116-608b370f9501"


def get(url, **params):
    address = url + ("?" + urlencode(params) if params else "")
    return json.loads(subprocess.check_output(
        ["curl", "--fail", "--silent", "--show-error", "--retry", "5",
         "--max-time", "60", address]))


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def chunk(start):
    end = min(start + timedelta(days=4), END)
    funding = get(INDEX + "historicalFunding/BTC-USD", effectiveBeforeOrAt=iso(end), limit=100)["historicalFunding"]
    perp = get(INDEX + "candles/perpetualMarkets/BTC-USD", resolution="1HOUR", toISO=iso(end), limit=100)["candles"]
    spot = get("https://api.exchange.coinbase.com/products/BTC-USD/candles",
               granularity=3600, start=iso(start), end=iso(end))
    candles = {x["startedAt"][:13]: x for x in perp}
    cash = {int(x[0]): x for x in spot}
    events = {}
    for x in funding:
        events.setdefault(x["effectiveAt"][:13], []).append(x)
    rows = []
    t = start
    while t < end:
        key = iso(t)[:13]
        candle = candles.get(key)
        s = cash.get(int(t.timestamp()))
        fs = events.get(key, [])
        rows.append([iso(t), s[4] if s else "", s[5] if s else "",
                     candle["close"] if candle else "", candle["high"] if candle else "",
                     candle["baseTokenVolume"] if candle else "", len(fs),
                     sum(float(x["rate"]) for x in fs),
                     sum(float(x["rate"])*float(x["price"]) for x in fs)])
        t += timedelta(hours=1)
    return rows


def write(name, fields, rows):
    with (DATA / name).open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    starts = [START + timedelta(days=i) for i in range(0, (END-START).days, 4)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        batches = list(pool.map(chunk, starts))
    write("hourly.csv", ["start","spot","spot_volume","perp","high","perp_volume","events","rate","funding_usd_per_btc"],
          [row for batch in batches for row in batch])
    series = get("https://yields.llama.fi/chart/" + POOL)["data"]
    write("lending.csv", ["timestamp","apy_percent"],
          [(x["timestamp"],x["apyBase"]) for x in series if "2024-12-20" <= x["timestamp"] < "2026-01-01" and x["apyBase"] is not None])
