-- db/migrations/001_add_recommend_log.sql
-- Stores both weather-based and trend-based recommendations

CREATE TABLE IF NOT EXISTS recommend_log (
  id            SERIAL PRIMARY KEY,
  kind          TEXT NOT NULL,                      -- 'weather' or 'trend'
  city          TEXT NOT NULL,
  season        TEXT,
  goal          TEXT,

  -- Raw weather snapshot at time of rec
  weather       JSONB,

  -- For /recommend:
  picked_categories JSONB,
  outfit        JSONB,
  rationale     TEXT,
  assistant_note TEXT,

  -- For /trend-recommend:
  trend_keywords JSONB,
  shopping      JSONB,
  image_url     TEXT,

  created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_recommend_log_created_at ON recommend_log(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_recommend_log_kind ON recommend_log(kind);
