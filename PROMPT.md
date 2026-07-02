# Reproducing the build with an agentic coding tool

This project can be rebuilt end to end from a coding agent session (Claude
Code, Cursor, Codex, Gemini CLI, ...) with database infrastructure
provisioned through the [Tiger CLI](https://github.com/timescale/tiger-cli)
MCP server. The steps below capture that workflow so it is reproducible.

## 1. Wire up the database MCP server

```bash
# install the CLI (see the tiger-cli README for other install methods)
curl -sSL https://cli.tigerdata.com/install.sh | sh

# authenticate against your cloud account (opens a browser)
tiger auth login

# register the MCP server with your coding agent, e.g. Claude Code
tiger mcp install claude-code
```

Restart the agent afterwards. It can now create database services, run SQL,
and search the TimescaleDB/Postgres docs directly through MCP tools. No
credentials go in the repo — the CLI keeps the auth token locally.

## 2. The one-shot build prompt

> Build a full-stack weather intelligence dashboard.
>
> **Database** — provision a TimescaleDB service. Create a
> `weather_observations` hypertable (time, city, lat, lon, temp_c,
> humidity_pct, wind_kph, weather_code) partitioned by time, a
> `weather_forecast` table, and a `daily_weather` continuous aggregate with
> daily min/avg/max temperature per city and an hourly refresh policy. Seed
> 7 days of hourly history and 3 days of forecast for 10 major cities
> worldwide (25k+ rows).
>
> **Frontend** — an interactive 3D globe (Three.js) with:
> - a day/night terminator computed from the selected time, blending
>   daytime satellite imagery with a night-lights texture on the dark
>   hemisphere;
> - per-city weather icons that switch between sun and moon variants based
>   on each city's local time;
> - a time-travel slider scrubbing the full 10-day window (history +
>   forecast), driving the terminator, the icons, and a per-city
>   temperature chart;
> - click a city to see its details and trend chart.
>
> Serve trend data from the continuous aggregate, not raw rows.

## 3. What lands where

- The schema the agent should produce is checked in at `db/schema.sql`.
- `db/seed.py` is a standalone version of the seeding step (Open-Meteo,
  no API key), with `--csv` and `--db` modes; `--db` reads a `DATABASE_URL`
  env var.
- `index.html` is a standalone, database-free version of the frontend with
  the same globe, terminator, icons, and slider, so the visual layer can be
  demoed without any infrastructure.

## Why a time-series database here

The slider fires a range query on every position change. On vanilla
Postgres that means manual partitioning and index tuning as data grows;
TimescaleDB's hypertables partition by time chunk automatically so each
query touches only the relevant chunks, and continuous aggregates serve the
trend charts from pre-computed rollups instead of rescanning raw rows.
