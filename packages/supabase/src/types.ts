// Database types - generated from Supabase schema
// Run: supabase gen types typescript --local > packages/supabase/src/types.ts

export type Json =
  | string
  | number
  | boolean
  | null
  | { [key: string]: Json | undefined }
  | Json[];

export interface Database {
  public: {
    Tables: {
      raw_listings: {
        Row: {
          id: string;
          source_url: string;
          source_name: string;
          raw_html: string;
          raw_json: Json | null;
          crawled_at: string;
          crawl_log_id: string | null;
          created_at: string;
        };
        Insert: {
          id?: string;
          source_url: string;
          source_name: string;
          raw_html: string;
          raw_json?: Json | null;
          crawled_at?: string;
          crawl_log_id?: string | null;
          created_at?: string;
        };
        Update: {
          id?: string;
          source_url?: string;
          source_name?: string;
          raw_html?: string;
          raw_json?: Json | null;
          crawled_at?: string;
          crawl_log_id?: string | null;
          created_at?: string;
        };
        Relationships: [
          {
            foreignKeyName: "raw_listings_crawl_log_id_fkey";
            columns: ["crawl_log_id"];
            isOneToOne: false;
            referencedRelation: "crawl_logs";
            referencedColumns: ["id"];
          }
        ];
      };
      listings: {
        Row: {
          id: string;
          source_url: string;
          source_name: string;
          title: string;
          price_vnd: number | null;
          area_m2: number | null;
          address: string;
          lat: number | null;
          lng: number | null;
          district: string | null;
          ward: string | null;
          distance_to_bk_m: number | null;
          walk_time_min: number | null;
          bus_routes: string[] | null;
          amenities: string[];
          images: string[];
          phones: string[];
          host_name: string | null;
          host_verified: boolean;
          electricity_per_kwh: number | null;
          water_per_person: number | null;
          wifi_fee: number | null;
          parking_fee: number | null;
          service_fee: number | null;
          total_monthly_cost_vnd: number | null;
          verified_score: number;
          scam_flags: string[];
          embedding: number[] | null;
          crawled_at: string;
          expires_at: string;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id?: string;
          source_url: string;
          source_name: string;
          title: string;
          price_vnd?: number | null;
          area_m2?: number | null;
          address: string;
          lat?: number | null;
          lng?: number | null;
          district?: string | null;
          ward?: string | null;
          distance_to_bk_m?: number | null;
          walk_time_min?: number | null;
          bus_routes?: string[] | null;
          amenities?: string[];
          images?: string[];
          phones?: string[];
          host_name?: string | null;
          host_verified?: boolean;
          electricity_per_kwh?: number | null;
          water_per_person?: number | null;
          wifi_fee?: number | null;
          parking_fee?: number | null;
          service_fee?: number | null;
          total_monthly_cost_vnd?: number | null;
          verified_score?: number;
          scam_flags?: string[];
          embedding?: number[] | null;
          crawled_at: string;
          expires_at: string;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          id?: string;
          source_url?: string;
          source_name?: string;
          title?: string;
          price_vnd?: number;
          area_m2?: number | null;
          address?: string;
          lat?: number | null;
          lng?: number | null;
          district?: string | null;
          ward?: string | null;
          distance_to_bk_m?: number | null;
          walk_time_min?: number | null;
          bus_routes?: string[] | null;
          amenities?: string[];
          images?: string[];
          phones?: string[];
          host_name?: string | null;
          host_verified?: boolean;
          electricity_per_kwh?: number | null;
          water_per_person?: number | null;
          wifi_fee?: number | null;
          parking_fee?: number | null;
          service_fee?: number | null;
          total_monthly_cost_vnd?: number | null;
          verified_score?: number;
          scam_flags?: string[];
          embedding?: number[] | null;
          crawled_at?: string;
          expires_at?: string;
          created_at?: string;
          updated_at?: string;
        };
        Relationships: [];
      };
      crawl_logs: {
        Row: {
          id: string;
          source_name: string;
          status: string;
          items_found: number;
          items_new: number;
          items_updated: number;
          error_msg: string | null;
          started_at: string;
          completed_at: string | null;
          created_at: string;
        };
        Insert: {
          id?: string;
          source_name: string;
          status: string;
          items_found?: number;
          items_new?: number;
          items_updated?: number;
          error_msg?: string | null;
          started_at?: string;
          completed_at?: string | null;
          created_at?: string;
        };
        Update: {
          id?: string;
          source_name?: string;
          status?: string;
          items_found?: number;
          items_new?: number;
          items_updated?: number;
          error_msg?: string | null;
          started_at?: string;
          completed_at?: string | null;
          created_at?: string;
        };
        Relationships: [];
      };
      cost_rules: {
        Row: {
          id: string;
          district: string;
          ward: string | null;
          electricity_per_kwh: number;
          water_per_person: number;
          updated_at: string;
        };
        Insert: {
          id?: string;
          district: string;
          ward?: string | null;
          electricity_per_kwh: number;
          water_per_person: number;
          updated_at?: string;
        };
        Update: {
          id?: string;
          district?: string;
          ward?: string | null;
          electricity_per_kwh?: number;
          water_per_person?: number;
          updated_at?: string;
        };
        Relationships: [];
      };
      users: {
        Row: {
          id: string;
          email: string;
          preferences: Json;
          saved_searches: Json;
          created_at: string;
          updated_at: string;
        };
        Insert: {
          id: string;
          email: string;
          preferences?: Json;
          saved_searches?: Json;
          created_at?: string;
          updated_at?: string;
        };
        Update: {
          id?: string;
          email?: string;
          preferences?: Json;
          saved_searches?: Json;
          created_at?: string;
          updated_at?: string;
        };
        Relationships: [];
      };
    };
    Views: {
      [_ in never]: never;
    };
    Functions: {
      search_listings: {
        Args: {
          query_embedding: number[];
          filter_json?: Json;
          match_count?: number;
        };
        Returns: {
          id: string;
          source_url: string;
          source_name: string;
          title: string;
          price_vnd: number;
          area_m2: number | null;
          address: string;
          lat: number | null;
          lng: number | null;
          district: string | null;
          ward: string | null;
          distance_to_bk_m: number | null;
          walk_time_min: number | null;
          bus_routes: string[] | null;
          amenities: string[];
          images: string[];
          phones: string[];
          host_name: string | null;
          host_verified: boolean;
          electricity_per_kwh: number | null;
          water_per_person: number | null;
          wifi_fee: number | null;
          parking_fee: number | null;
          service_fee: number | null;
          total_monthly_cost_vnd: number | null;
          verified_score: number;
          scam_flags: string[];
          crawled_at: string;
          similarity: number;
        }[];
      };
    };
    Enums: {
      [_ in never]: never;
    };
    CompositeTypes: {
      [_ in never]: never;
    };
  };
}