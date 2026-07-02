-- Time-series schema for the weather globe.
-- Requires TimescaleDB (self-hosted or a managed service such as Tiger Cloud).

CREATE EXTENSION IF NOT EXISTS timescaledb;

-- raw observations: one row per city per hour
CREATE TABLE IF NOT EXISTS weather_observations (
    time         TIMESTAMPTZ       NOT NULL,
    city         TEXT              NOT NULL,
    lat          DOUBLE PRECISION  NOT NULL,
    lon          DOUBLE PRECISION  NOT NULL,
    temp_c       DOUBLE PRECISION,
    humidity_pct DOUBLE PRECISION,
    wind_kph     DOUBLE PRECISION,
    weather_code INTEGER
);

-- hypertable: automatic partitioning by time chunk, so the time-travel
-- slider's range queries only ever touch the relevant chunks
SELECT create_hypertable('weather_observations', 'time', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_obs_city_time
    ON weather_observations (city, time DESC);

-- forecast rows live in their own table so they can be replaced wholesale
CREATE TABLE IF NOT EXISTS weather_forecast (
    time         TIMESTAMPTZ       NOT NULL,
    city         TEXT              NOT NULL,
    lat          DOUBLE PRECISION  NOT NULL,
    lon          DOUBLE PRECISION  NOT NULL,
    temp_c       DOUBLE PRECISION,
    humidity_pct DOUBLE PRECISION,
    wind_kph     DOUBLE PRECISION,
    weather_code INTEGER
);
CREATE INDEX IF NOT EXISTS idx_fc_city_time
    ON weather_forecast (city, time DESC);

-- continuous aggregate: daily rollups served from pre-computed buckets
-- instead of rescanning raw rows on every trend-chart request
CREATE MATERIALIZED VIEW IF NOT EXISTS daily_weather
WITH (timescaledb.continuous) AS
SELECT
    city,
    time_bucket('1 day', time) AS day,
    avg(temp_c)  AS avg_temp_c,
    min(temp_c)  AS min_temp_c,
    max(temp_c)  AS max_temp_c,
    avg(wind_kph) AS avg_wind_kph
FROM weather_observations
GROUP BY city, day
WITH NO DATA;

SELECT add_continuous_aggregate_policy('daily_weather',
    start_offset      => INTERVAL '30 days',
    end_offset        => INTERVAL '1 hour',
    schedule_interval => INTERVAL '1 hour',
    if_not_exists     => TRUE);
