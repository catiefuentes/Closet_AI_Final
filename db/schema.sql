-- Items you own
CREATE TABLE IF NOT EXISTS item (
  id SERIAL PRIMARY KEY,
  name TEXT NOT NULL,
  category TEXT NOT NULL,  -- top/bottom/dress/outerwear/shoes/bag/accessory
  color TEXT,
  season TEXT,             -- all/spring/summer/fall/winter
  warmth INT DEFAULT 0,    -- 0-3
  style TEXT,
  fit TEXT,
  tags TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Photo paths
CREATE TABLE IF NOT EXISTS item_image (
  id SERIAL PRIMARY KEY,
  item_id INT REFERENCES item(id) ON DELETE CASCADE,
  file_path TEXT NOT NULL
);

-- Saved outfits (optional)
CREATE TABLE IF NOT EXISTS outfit (
  id SERIAL PRIMARY KEY,
  name TEXT,
  occasion TEXT,
  weather_note TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS outfit_item (
  outfit_id INT REFERENCES outfit(id) ON DELETE CASCADE,
  item_id INT REFERENCES item(id) ON DELETE CASCADE,
  role TEXT,
  PRIMARY KEY (outfit_id, item_id)
);

-- Wish list (from shopping)
CREATE TABLE IF NOT EXISTS wish_item (
  id SERIAL PRIMARY KEY,
  title TEXT NOT NULL,
  attrs TEXT,
  best_url TEXT,
  vendor TEXT,
  image_url TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Weather cache (optional)
CREATE TABLE IF NOT EXISTS weather_cache (
  id SERIAL PRIMARY KEY,
  the_date DATE,
  location_key TEXT,
  t_min DOUBLE PRECISION,
  t_max DOUBLE PRECISION,
  precip_prob DOUBLE PRECISION,
  cached_at TIMESTAMPTZ DEFAULT NOW()
);
