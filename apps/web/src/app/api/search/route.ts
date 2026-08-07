import { createServerClient } from '@bkroomfinder/supabase';
import { OpenAI } from 'openai';
import { NextRequest, NextResponse } from 'next/server';

// Import pure utility functions from lib (testable independently)
import {
  normalizePriceFilters,
  parseQueryRegex,
  rankListings,
  type SearchListing,
} from '@/lib/search-utils';

// Force dynamic rendering to avoid build-time env var requirements
export const dynamic = 'force-dynamic';

let _openai: OpenAI | null = null;
// Once the AI provider fails (e.g. OpenRouter out of credits), stop calling it so
// search stays snappy — fall back to the keyword parser immediately.
let aiUnavailable = false;
function getOpenAI() {
  if (!_openai) {
    _openai = new OpenAI({
      apiKey: process.env.OPENAI_API_KEY || process.env.OPENROUTER_API_KEY,
      baseURL: process.env.OPENROUTER_BASE_URL || 'https://api.openai.com/v1',
      // Don't let a slow/dead AI provider (e.g. out-of-credit OpenRouter) stall the
      // whole search: fail fast and let the keyword fallback run instead.
      timeout: 5000,
      maxRetries: 0,
    });
  }
  return _openai;
}

const MODEL = process.env.OPENROUTER_MODEL || 'gpt-4o-mini';

/**
 * Parse natural language query to structured filters using LLM (with regex fallback).
 * Returns parsed filters, confidence score, and detected intent.
 */
async function parseQuery(query: string) {
  const systemPrompt = `Bạn là AI parse truy vấn tìm phòng trọ cho sinh viên Bách Khoa Hà Nội.
Trích xuất các filter sau từ câu hỏi tiếng Việt:
- price_max: giá tối đa (triệu VNĐ/tháng)
- price_min: giá tối thiểu
- area_min: diện tích tối thiểu (m²)
- district: quận (Hai Bà Trưng, Đống Đa, Cầu Giấy, Thanh Xuân, Hoàng Mai, Long Biên, Bắc Từ Liêm, Nam Từ Liêm)
- amenities: mảng tiện nghi (điều hòa, wifi, máy giặt, bếp, bảo vệ, camera, gửi xe, ban công, thang máy)
- max_distance_to_bk_m: khoảng cách tối đa đến BK (mét)

Trả về JSON hợp lệ. Nếu không chắc chắn, bỏ qua field đó.`;

  // Skip the AI call entirely once we know it's down (e.g. out of credits).
  // Use regex fallback for immediate parsing.
  if (aiUnavailable) return parseQueryRegex(query);

  try {
    const completion = await getOpenAI().chat.completions.create({
      model: MODEL,
      messages: [
        { role: 'system', content: systemPrompt },
        { role: 'user', content: query },
      ],
      temperature: 0.1,
      response_format: { type: 'json_object' },
    });

    const parsed = JSON.parse(completion.choices[0].message.content || '{}');
    return {
      filters: normalizePriceFilters(parsed),
      confidence: 0.9,
      intent: 'search' as const,
    };
  } catch (e) {
    aiUnavailable = true;
    return parseQueryRegex(query);
  }
}

/** Generate embedding for semantic search (falls back to 0-vector on failure). */
async function getEmbedding(text: string): Promise<number[]> {
  if (aiUnavailable) return new Array(1536).fill(0);
  try {
    const useOpenRouter = !!(process.env.OPENROUTER_API_KEY);
    const response = await getOpenAI().embeddings.create({
      model: useOpenRouter ? 'openai/text-embedding-3-small' : 'text-embedding-3-small',
      input: text,
      dimensions: 1536,
    });
    return response.data[0].embedding;
  } catch {
    aiUnavailable = true;
    return new Array(1536).fill(0);
  }
}

export async function POST(request: NextRequest) {
  const startTime = Date.now();
  
  try {
    const { query, filters: userFilters, limit = 50, offset = 0 } = await request.json();
    
    if (!query || typeof query !== 'string') {
      return NextResponse.json({ error: 'Query is required' }, { status: 400 });
    }

    // Parse natural language query + generate embedding in parallel
    const [{ filters: parsedFilters, confidence }, embedding] = await Promise.all([
      parseQuery(query),
      getEmbedding(query),
    ]);

    // Merge with user-provided filters (user filters take precedence)
    const mergedFilters = { ...parsedFilters, ...userFilters };

    // Fetch all active listings
    const supabase = createServerClient();
    const { data: allListings, error } = await supabase
      .from('listings')
      .select('*')
      .gt('expires_at', new Date().toISOString());

    if (error) throw error;

    // Rank: semantic + distance, then apply filters, then paginate
    const ranked = rankListings((allListings || []) as SearchListing[], mergedFilters, embedding);
    const listings = ranked.slice(offset, offset + limit);

    return NextResponse.json({
      listings,
      total: ranked.length,
      query_parsed: { filters: mergedFilters, confidence },
      took_ms: Date.now() - startTime,
    });
  } catch (error) {
    console.error('Search error:', error);
    return NextResponse.json(
      { error: 'Search failed', details: error instanceof Error ? error.message : 'Unknown error' },
      { status: 500 }
    );
  }
}
