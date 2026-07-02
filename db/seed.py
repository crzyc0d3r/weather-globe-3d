"""Seed real weather data: 7 days of history + 3 days of forecast per city.

Pulls hourly data from the free Open-Meteo API (no API key required) and
either writes CSVs or inserts straight into a TimescaleDB/Postgres database.

Usage:
    python db/seed.py --csv              # write data/observations.csv + data/forecast.csv
    DATABASE_URL=postgres://... python db/seed.py --db
                                         # insert into the schema from db/schema.sql

DATABASE_URL is a placeholder env var for your Postgres/TimescaleDB
connection string (e.g. from a managed service) -- never hardcode it.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

import requests

CITIES = [
    ("New York", 40.71, -74.01), ("London", 51.51, -0.13),
    ("Tokyo", 35.68, 139.69), ("Sydney", -33.87, 151.21),
    ("São Paulo", -23.55, -46.63), ("Cairo", 30.04, 31.24),
    ("Moscow", 55.76, 37.62), ("Mumbai", 19.08, 72.88),
    ("Anchorage", 61.22, -149.90), ("Cape Town", -33.92, 18.42),
]

API = "https://api.open-meteo.com/v1/forecast"
HOURLY = "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code"


def fetch_city(name: str, lat: float, lon: float) -> list[dict]:
    resp = requests.get(API, params={
        "latitude": lat, "longitude": lon,
        "hourly": HOURLY, "past_days": 7, "forecast_days": 3,
        "timezone": "UTC",
    }, timeout=30)
    resp.raise_for_status()
    h = resp.json()["hourly"]
    rows = []
    for i, ts in enumerate(h["time"]):
        rows.append({
            "time": ts + ":00Z" if len(ts) == 16 else ts,
            "city": name, "lat": lat, "lon": lon,
            "temp_c": h["temperature_2m"][i],
            "humidity_pct": h["relative_humidity_2m"][i],
            "wind_kph": h["wind_speed_10m"][i],
            "weather_code": h["weather_code"][i],
        })
    return rows


def split_past_future(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Open-Meteo returns past+future in one series; split at the boundary."""
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()
    past = [r for r in rows if r["time"] <= now]
    future = [r for r in rows if r["time"] > now]
    return past, future


def write_csv(observations: list[dict], forecast: list[dict]) -> None:
    out = Path(__file__).resolve().parent.parent / "data"
    out.mkdir(exist_ok=True)
    for name, rows in (("observations", observations), ("forecast", forecast)):
        path = out / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {len(rows):6d} rows -> {path}")


def write_db(observations: list[dict], forecast: list[dict]) -> None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("Set DATABASE_URL (postgres://user:pass@host:port/db) first.")
    try:
        import psycopg
    except ImportError:
        sys.exit("pip install 'psycopg[binary]' to use --db mode.")

    cols = ("time", "city", "lat", "lon", "temp_c",
            "humidity_pct", "wind_kph", "weather_code")
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        for table, rows in (("weather_observations", observations),
                            ("weather_forecast", forecast)):
            cur.execute(f"TRUNCATE {table}")
            with cur.copy(f"COPY {table} ({', '.join(cols)}) FROM STDIN") as cp:
                for r in rows:
                    cp.write_row([r[c] for c in cols])
            print(f"inserted {len(rows):6d} rows into {table}")
        conn.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--csv", action="store_true", help="write CSV files to data/")
    mode.add_argument("--db", action="store_true", help="insert into DATABASE_URL")
    args = parser.parse_args()

    observations: list[dict] = []
    forecast: list[dict] = []
    for name, lat, lon in CITIES:
        print(f"fetching {name} ...")
        past, future = split_past_future(fetch_city(name, lat, lon))
        observations.extend(past)
        forecast.extend(future)

    if args.csv:
        write_csv(observations, forecast)
    else:
        write_db(observations, forecast)


if __name__ == "__main__":
    main()
