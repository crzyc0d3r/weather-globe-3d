# weather-globe-3d

An interactive 3D weather globe — day/night terminator over satellite
imagery, city lights on the dark hemisphere, per-city weather icons that
swap between sun and moon by local time, and a time-travel slider scrubbing
10 days of data (7 days of history + a 3-day forecast) — plus the
time-series database schema and seed pipeline that back the full-stack
version of the same dashboard.

## What it does

**`index.html` (zero-install demo).** A single-file Three.js app:

- Earth rendered with a custom shader that blends NASA blue-marble daytime
  imagery into a night-lights texture across a terminator computed from the
  real subsolar point (solar declination + hour angle) for the selected time.
- 10 cities carry emoji weather sprites; clear skies show ☀️ on the lit
  hemisphere and 🌙 on the dark one, decided per city per timestep.
- The bottom slider scrubs an 81-step, 3-hour-resolution timeline; the
  right panel charts the selected city's full 10-day temperature series
  with the forecast region shaded. Weather series are generated
  deterministically in the browser so the demo needs no backend.

**`db/` (the production data layer).** The same dashboard backed by real
data and a real time-series database:

- `schema.sql` — a TimescaleDB hypertable for hourly observations
  (automatic time partitioning, so slider-driven range queries touch only
  relevant chunks), a forecast table, and a `daily_weather` continuous
  aggregate with a refresh policy so trend charts read pre-computed rollups
  instead of rescanning raw rows.
- `seed.py` — pulls 7 past + 3 forecast days of hourly weather for the same
  10 cities from the free [Open-Meteo](https://open-meteo.com/) API (no key
  needed) and writes CSVs or COPYs straight into the database.

**`PROMPT.md`** captures the reproducible agent workflow: wiring a coding
agent to database infrastructure via the Tiger CLI MCP server and the
one-shot prompt that builds the whole stack.

## Code map

| File | Responsibility |
| --- | --- |
| `index.html` | Self-contained Three.js globe: day/night shader, star field, atmosphere rim, city sprites, raycast selection, time slider + play mode, canvas trend chart |
| `db/schema.sql` | TimescaleDB schema: `weather_observations` hypertable, `weather_forecast`, `daily_weather` continuous aggregate + refresh policy |
| `db/seed.py` | Open-Meteo fetcher; `--csv` writes to `data/`, `--db` COPYs into Postgres via `DATABASE_URL` |
| `PROMPT.md` | Reproducible agent-driven build: MCP setup commands + the one-shot build prompt |
| `requirements.txt` | `requests` for seeding (frontend has no dependencies) |

## Architecture

```mermaid
flowchart LR
    OM[Open-Meteo API] --> S[db/seed.py]
    S -->|COPY| H[(weather_observations<br/>hypertable)]
    S -->|COPY| F[(weather_forecast)]
    H -->|hourly refresh policy| CA[(daily_weather<br/>continuous aggregate)]
    H --> Q[time-range queries<br/>per slider position]
    CA --> T[trend charts]
    subgraph Browser["index.html (standalone demo)"]
        G[Three.js globe<br/>day/night shader] --- SL[time slider]
        SL --- P[city panel + chart]
    end
    Q -. full-stack variant .-> SL
    T -. full-stack variant .-> P
```

## Run it

**Globe demo** — no build step, no server:

```
open index.html        # or double-click; three.js + textures load from CDN
```

**Data layer** (optional):

```bash
pip install -r requirements.txt
python db/seed.py --csv                  # writes data/observations.csv + data/forecast.csv

# with a TimescaleDB instance (any provider, or self-hosted):
psql "$DATABASE_URL" -f db/schema.sql
pip install "psycopg[binary]"
DATABASE_URL=postgres://user:pass@host:5432/db python db/seed.py --db
```

`DATABASE_URL` is a placeholder environment variable — keep real connection
strings out of the repo.

## Upstream projects

- [Three.js](https://github.com/mrdoob/three.js) (rendering) and
  [three-globe](https://github.com/vasturiano/three-globe) (source of the
  public earth textures used by the demo)
- [TimescaleDB](https://github.com/timescale/timescaledb) — hypertables and
  continuous aggregates
- [Tiger CLI](https://github.com/timescale/tiger-cli) — Apache-2.0 CLI with
  an MCP server that lets coding agents provision and query managed
  Postgres/TimescaleDB
- [Open-Meteo](https://github.com/open-meteo/open-meteo) — free weather API
  used for seeding
