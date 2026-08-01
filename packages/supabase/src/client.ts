import { createClient, SupabaseClient } from '@supabase/supabase-js';
import type { Database } from './types';

// Lazy initialization - don't throw at module level
let _supabaseUrl: string | null = null;
let _supabaseAnonKey: string | null = null;
let _supabaseServiceKey: string | null = null;

function getSupabaseConfig() {
  if (!_supabaseUrl) {
    _supabaseUrl = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL || null;
    _supabaseAnonKey = process.env.SUPABASE_ANON_KEY || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || null;
    _supabaseServiceKey = process.env.SUPABASE_SERVICE_ROLE_KEY || null;
  }
  return { _supabaseUrl, _supabaseAnonKey, _supabaseServiceKey };
}

function validateConfig() {
  const { _supabaseUrl, _supabaseAnonKey } = getSupabaseConfig();
  if (!_supabaseUrl || !_supabaseAnonKey) {
    throw new Error('Missing Supabase environment variables');
  }
}

// Client for browser/server components (anon key)
export const createBrowserClient = () => {
  validateConfig();
  const { _supabaseUrl, _supabaseAnonKey } = getSupabaseConfig();
  return createClient<Database>(_supabaseUrl!, _supabaseAnonKey!, {
    auth: { persistSession: true, autoRefreshToken: true }
  });
};

// Client for server-side / edge functions (service role)
export const createServerClient = () => {
  validateConfig();
  const { _supabaseUrl, _supabaseServiceKey } = getSupabaseConfig();
  return createClient<Database>(_supabaseUrl!, _supabaseServiceKey!, {
    auth: { persistSession: false, autoRefreshToken: false }
  });
};

// Singleton for edge functions
let serverClient: SupabaseClient<Database> | null = null;
export const getServerClient = () => {
  if (!serverClient) {
    serverClient = createServerClient();
  }
  return serverClient;
};

// Helper: get or create user profile
export async function getOrCreateUserProfile(
  client: SupabaseClient<Database>,
  userId: string,
  email: string
) {
  const { data: profile } = await client
    .from('users')
    .select('*')
    .eq('id', userId)
    .single();

  if (profile) return profile;

  const { data: newProfile, error } = await client
    .from('users')
    .insert({
      id: userId,
      email,
      preferences: {
        notify_new_listings: true,
        notify_price_drop: true
      },
      saved_searches: []
    })
    .select()
    .single();

  if (error) throw error;
  return newProfile;
}

// Helper: upsert listing with embedding
export async function upsertListing(
  client: SupabaseClient<Database>,
  listing: Database['public']['Tables']['listings']['Insert']
) {
  const { data, error } = await client
    .from('listings')
    .upsert(listing, { onConflict: 'source_url' })
    .select()
    .single();

  if (error) throw error;
  return data;
}

// Helper: search listings with vector similarity
export async function searchListingsVector(
  client: SupabaseClient<Database>,
  embedding: number[],
  filters: Record<string, unknown>,
  limit = 20
) {
  const { data, error } = await client.rpc('search_listings', {
    query_embedding: embedding,
    filter_json: filters as Database['public']['Functions']['search_listings']['Args']['filter_json'],
    match_count: limit
  });

  if (error) throw error;
  return data;
}

// Helper: log crawl run
export async function logCrawlRun(
  client: SupabaseClient<Database>,
  log: Database['public']['Tables']['crawl_logs']['Insert']
) {
  const { data, error } = await client
    .from('crawl_logs')
    .insert(log)
    .select()
    .single();

  if (error) throw error;
  return data;
}

// Helper: update crawl log
export async function updateCrawlLog(
  client: SupabaseClient<Database>,
  id: string,
  updates: Partial<Database['public']['Tables']['crawl_logs']['Update']>
) {
  const { data, error } = await client
    .from('crawl_logs')
    .update(updates)
    .eq('id', id)
    .select()
    .single();

  if (error) throw error;
  return data;
}