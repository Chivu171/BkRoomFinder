-- 001_initial_schema.sql
-- Core tables for BkRoomFinder

-- Enable extensions
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS postgis;

-- Raw listings (immutable crawled data)
CREATE TABLE raw_listings (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  source_url TEXT NOT NULL UNIQUE,
  source_name TEXT NOT NULL,
  raw_html TEXT NOT NULL,
  raw_json JSONB,
  crawled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  crawl_log_id UUID REFERENCES crawl_logs(id) ON DELETE SET NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_raw_listings_source ON raw_listings(source_name);
CREATE INDEX idx_raw_listings_crawled_at ON raw_listings(crawled_at DESC);

-- Cleaned, enriched listings
CREATE TABLE listings (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  source_url TEXT NOT NULL UNIQUE,
  source_name TEXT NOT NULL,
  title TEXT NOT NULL,
  price_vnd BIGINT NOT NULL,
  area_m2 NUMERIC(6,2),
  address TEXT NOT NULL,
  lat NUMERIC(10,7),
  lng NUMERIC(10,7),
  district TEXT,
  ward TEXT,
  distance_to_bk_m INTEGER,
  walk_time_min INTEGER,
  bus_routes TEXT[],
  amenities TEXT[] NOT NULL DEFAULT '{}',
  images TEXT[] NOT NULL DEFAULT '{}',
  phones TEXT[] NOT NULL DEFAULT '{}',
  host_name TEXT,
  host_verified BOOLEAN NOT NULL DEFAULT FALSE,
  electricity_per_kwh NUMERIC(6,2),
  water_per_person BIGINT,
  wifi_fee BIGINT,
  parking_fee BIGINT,
  service_fee BIGINT,
  total_monthly_cost_vnd BIGINT,
  verified_score SMALLINT NOT NULL DEFAULT 0 CHECK (verified_score >= 0 AND verified_score <= 100),
  scam_flags TEXT[] NOT NULL DEFAULT '{}',
  embedding VECTOR(1536),
  crawled_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_listings_source ON listings(source_name);
CREATE INDEX idx_listings_district ON listings(district);
CREATE INDEX idx_listings_price ON listings(price_vnd);
CREATE INDEX idx_listings_total_cost ON listings(total_monthly_cost_vnd);
CREATE INDEX idx_listings_verified ON listings(verified_score DESC);
CREATE INDEX idx_listings_expires ON listings(expires_at);
CREATE INDEX idx_listings_location ON listings USING GIST (
  ll_to_earth(lat, lng)
);
-- Vector index for semantic search (create after data exists)
-- CREATE INDEX idx_listings_embedding ON listings USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Crawl monitoring
CREATE TABLE crawl_logs (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  source_name TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('success', 'partial', 'failed')),
  items_found INTEGER NOT NULL DEFAULT 0,
  items_new INTEGER NOT NULL DEFAULT 0,
  items_updated INTEGER NOT NULL DEFAULT 0,
  error_msg TEXT,
  started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_crawl_logs_source ON crawl_logs(source_name);
CREATE INDEX idx_crawl_logs_started ON crawl_logs(started_at DESC);

-- Cost rules per district/ward
CREATE TABLE cost_rules (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  district TEXT NOT NULL,
  ward TEXT,
  electricity_per_kwh NUMERIC(6,2) NOT NULL,
  water_per_person BIGINT NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(district, ward)
);

-- Users (extends auth.users)
CREATE TABLE users (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email TEXT NOT NULL,
  preferences JSONB NOT NULL DEFAULT '{
    "notify_new_listings": true,
    "notify_price_drop": true
  }'::jsonb,
  saved_searches JSONB NOT NULL DEFAULT '[]'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enable RLS
ALTER TABLE raw_listings ENABLE ROW LEVEL SECURITY;
ALTER TABLE listings ENABLE ROW LEVEL SECURITY;
ALTER TABLE crawl_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE cost_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

-- Policies: public read for listings, cost_rules
CREATE POLICY "Public read listings" ON listings FOR SELECT USING (true);
CREATE POLICY "Public read cost_rules" ON cost_rules FOR SELECT USING (true);

-- Policies: authenticated users manage their own profile
CREATE POLICY "Users read own profile" ON users FOR SELECT USING (auth.uid() = id);
CREATE POLICY "Users update own profile" ON users FOR UPDATE USING (auth.uid() = id);
CREATE POLICY "Users insert own profile" ON users FOR INSERT WITH CHECK (auth.uid() = id);

-- Policies: service role full access (for edge functions/crawler)
CREATE POLICY "Service role all" ON raw_listings FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service role all" ON listings FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service role all" ON crawl_logs FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service role all" ON cost_rules FOR ALL USING (auth.role() = 'service_role');
CREATE POLICY "Service role all" ON users FOR ALL USING (auth.role() = 'service_role');

-- Updated_at trigger
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_listings_updated_at BEFORE UPDATE ON listings
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_cost_rules_updated_at BEFORE UPDATE ON cost_rules
  FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Vector search function (requires pgvector)
CREATE OR REPLACE FUNCTION search_listings(
  query_embedding VECTOR(1536),
  filter_json JSONB DEFAULT '{}'::jsonb,
  match_count INT DEFAULT 20
)
RETURNS TABLE (
  id UUID,
  source_url TEXT,
  source_name TEXT,
  title TEXT,
  price_vnd BIGINT,
  area_m2 NUMERIC,
  address TEXT,
  lat NUMERIC,
  lng NUMERIC,
  district TEXT,
  ward TEXT,
  distance_to_bk_m INTEGER,
  walk_time_min INTEGER,
  bus_routes TEXT[],
  amenities TEXT[],
  images TEXT[],
  phones TEXT[],
  host_name TEXT,
  host_verified BOOLEAN,
  electricity_per_kwh NUMERIC,
  water_per_person BIGINT,
  wifi_fee BIGINT,
  parking_fee BIGINT,
  service_fee BIGINT,
  total_monthly_cost_vnd BIGINT,
  verified_score SMALLINT,
  scam_flags TEXT[],
  crawled_at TIMESTAMPTZ,
  similarity FLOAT
) LANGUAGE plpgsql AS $$
DECLARE
  filter_district TEXT;
  filter_price_max BIGINT;
  filter_verified_min SMALLINT;
  filter_exclude_scam BOOLEAN;
BEGIN
  -- Extract filters from JSON
  filter_district := filter_json->>'district';
  filter_price_max := (filter_json->>'price_max')::BIGINT;
  filter_verified_min := (filter_json->>'verified_min')::SMALLINT;
  filter_exclude_scam := (filter_json->>'exclude_scam')::BOOLEAN;

  RETURN QUERY
  SELECT
    l.id,
    l.source_url,
    l.source_name,
    l.title,
    l.price_vnd,
    l.area_m2,
    l.address,
    l.lat,
    l.lng,
    l.district,
    l.ward,
    l.distance_to_bk_m,
    l.walk_time_min,
    l.bus_routes,
    l.amenities,
    l.images,
    l.phones,
    l.host_name,
    l.host_verified,
    l.electricity_per_kwh,
    l.water_per_person,
    l.wifi_fee,
    l.parking_fee,
    l.service_fee,
    l.total_monthly_cost_vnd,
    l.verified_score,
    l.scam_flags,
    l.crawled_at,
    1 - (l.embedding <=> query_embedding) AS similarity
  FROM listings l
  WHERE l.embedding IS NOT NULL
    AND l.expires_at > NOW()
    AND (filter_district IS NULL OR l.district = filter_district)
    AND (filter_price_max IS NULL OR l.total_monthly_cost_vnd <= filter_price_max)
    AND (filter_verified_min IS NULL OR l.verified_score >= filter_verified_min)
    AND (NOT filter_exclude_scam OR l.scam_flags = '{}')
  ORDER BY l.embedding <=> query_embedding
  LIMIT match_count;
END;
$$;