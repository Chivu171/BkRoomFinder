export interface Listing {
  id: string;
  source_url: string;
  source_name: string;
  title: string;
  price_vnd: number | null;
  area_m2?: number;
  address: string;
  lat?: number;
  lng?: number;
  district?: string;
  ward?: string;
  distance_to_bk_m?: number;
  walk_time_min?: number;
  bus_routes?: string[];
  amenities: string[];
  images: string[];
  phones: string[];
  host_name?: string;
  host_verified: boolean;
  electricity_per_kwh?: number;
  water_per_person?: number;
  wifi_fee?: number;
  parking_fee?: number;
  service_fee?: number;
  total_monthly_cost_vnd?: number;
  verified_score: number;
  scam_flags: string[];
  embedding?: number[];
  crawled_at: string;
  expires_at: string;
  created_at: string;
  updated_at: string;
}

export interface RawListing {
  id: string;
  source_url: string;
  source_name: string;
  raw_html: string;
  raw_json?: Record<string, unknown>;
  crawled_at: string;
  crawl_log_id: string;
  created_at: string;
}

export interface CrawlLog {
  id: string;
  source_name: string;
  status: 'success' | 'partial' | 'failed';
  items_found: number;
  items_new: number;
  items_updated: number;
  error_msg?: string;
  started_at: string;
  completed_at?: string;
  created_at: string;
}

export interface CostRule {
  id: string;
  district: string;
  ward?: string;
  electricity_per_kwh: number;
  water_per_person: number;
  updated_at: string;
}

export interface User {
  id: string;
  email: string;
  preferences: UserPreferences;
  saved_searches: SavedSearch[];
  created_at: string;
  updated_at: string;
}

export interface UserPreferences {
  max_price?: number;
  min_area?: number;
  districts?: string[];
  must_have_amenities?: string[];
  max_distance_to_bk_m?: number;
  notify_new_listings: boolean;
  notify_price_drop: boolean;
}

export interface SavedSearch {
  id: string;
  name: string;
  query: string;
  filters: SearchFilters;
  created_at: string;
}

export interface SearchFilters {
  price_min?: number;
  price_max?: number;
  area_min?: number;
  area_max?: number;
  districts?: string[];
  wards?: string[];
  amenities?: string[];
  max_distance_to_bk_m?: number;
  min_verified_score?: number;
  exclude_scam_flags?: boolean;
}

export interface SearchRequest {
  query: string;  // natural language query
  filters?: SearchFilters;
  limit?: number;
  offset?: number;
}

export interface SearchResponse {
  listings: Listing[];
  total: number;
  query_parsed: ParsedQuery;
  took_ms: number;
}

export interface ParsedQuery {
  original: string;
  filters: SearchFilters;
  intent: 'search' | 'map' | 'cost_estimate';
  confidence: number;
}

export interface TotalCostBreakdown {
  rent: number;
  electricity_estimate: number;
  water_estimate: number;
  wifi_fee: number;
  parking_fee: number;
  service_fee: number;
  total: number;
  assumptions: string[];
}

export interface VerificationResult {
  score: number;  // 0-100
  flags: string[];
  checks: {
    address_valid: boolean;
    phone_format_valid: boolean;
    image_original: boolean;
    price_reasonable: boolean;
    host_verified: boolean;
  };
}

export interface ScamCheckResult {
  is_scam: boolean;
  flags: string[];
  risk_level: 'low' | 'medium' | 'high';
}

export interface MapLayer {
  id: string;
  name: string;
  type: 'building' | 'bus' | 'ktx' | 'amenity';
  geojson: GeoJSON.FeatureCollection;
  visible: boolean;
}

export interface BKBuilding {
  id: string;
  name: string;
  code: string;  // A, B, C, etc.
  lat: number;
  lng: number;
  address: string;
}

export interface BusRoute {
  route_number: string;
  name: string;
  stops: { lat: number; lng: number; name: string }[];
  color: string;
}

export interface KTLocation {
  id: string;
  name: string;
  lat: number;
  lng: number;
  capacity: number;
  university: string;
}

export interface Amenity {
  id: string;
  name: string;
  type: 'market' | 'supermarket' | 'gym' | 'restaurant' | 'cafe' | 'clinic' | 'bank' | 'atm';
  lat: number;
  lng: number;
  address: string;
}