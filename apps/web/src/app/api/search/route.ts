import { createServerClient } from '@bkroomfinder/supabase';
import { OpenAI } from 'openai';
import { NextRequest, NextResponse } from 'next/server';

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

// AI often returns prices in "triệu" (3 = 3 triệu). Normalize to VND.
function normalizePriceFilters(filters: Record<string, unknown>): Record<string, unknown> {
  const out = { ...filters };
  for (const key of ['price_max', 'price_min']) {
    const v = out[key];
    if (typeof v === 'number' && v > 0 && v < 1000) {
      out[key] = v * 1_000_000;
    }
  }
  return out;
}

// Parse natural language query to structured filters
async function parseQuery(query: string): Promise<{
  filters: Record<string, unknown>;
  confidence: number;
  intent: 'search' | 'map' | 'cost_estimate';
}> {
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
  if (aiUnavailable) return { filters: {}, confidence: 0.6, intent: 'search' };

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
      intent: 'search',
    };
  } catch (e) {
    aiUnavailable = true;
    const filters: Record<string, unknown> = {};
    const q = query.toLowerCase();
    
    // Price
    const priceMatch = q.match(/(\d+[\.,]?\d*)\s*(triệu|tr|trieu|trăm|nghìn|k)/);
    if (priceMatch) {
      const val = parseFloat(priceMatch[1].replace(',', '.'));
      const unit = priceMatch[2];
      if (unit.includes('triệu') || unit === 'tr') filters.price_max = val * 1_000_000;
      else if (unit === 'k' || unit.includes('nghìn')) filters.price_max = val * 1_000;
      else filters.price_max = val * 1_000_000;
    }
    
    // Area
    const areaMatch = q.match(/(\d+)\s*(m2|m²|vuông)/);
    if (areaMatch) filters.area_min = parseInt(areaMatch[1]);
    
    // District
    const districts = ['hai bà trưng', 'đống đa', 'cầu giấy', 'thanh xuân', 'hoàng mai', 'long biên', 'bắc từ liêm', 'nam từ liêm'];
    for (const d of districts) {
      if (q.includes(d)) { filters.district = d.charAt(0).toUpperCase() + d.slice(1); break; }
    }
    
    // Amenities
    const amenityKeywords = ['điều hòa', 'wifi', 'máy giặt', 'bếp', 'bảo vệ', 'camera', 'gửi xe', 'ban công', 'thang máy'];
    filters.amenities = amenityKeywords.filter(a => q.includes(a));
    
    // Distance
    const distMatch = q.match(/(\d+)\s*(km|mét|m)/);
    if (distMatch) {
      const val = parseInt(distMatch[1]);
      filters.max_distance_to_bk_m = distMatch[2] === 'km' ? val * 1000 : val;
    }

    return { filters, confidence: 0.6, intent: 'search' };
  }
}

// Generate embedding for semantic search
async function getEmbedding(text: string): Promise<number[]> {
  // Skip the call entirely once we know the AI provider is down.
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
    // Return zero vector as fallback
    return new Array(1536).fill(0);
  }
}

// Cosine similarity between two vectors
function cosineSimilarity(a: number[], b: number[]): number {
  let dot = 0, normA = 0, normB = 0;
  for (let i = 0; i < a.length; i++) {
    dot += a[i] * b[i];
    normA += a[i] * a[i];
    normB += b[i] * b[i];
  }
  if (normA === 0 || normB === 0) return 0;
  return dot / (Math.sqrt(normA) * Math.sqrt(normB));
}

type Listing = {
  id: string;
  source_url: string;
  title: string;
  price_vnd: number | null;
  area_m2: number | null;
  address: string | null;
  lat: number | null;
  lng: number | null;
  district: string | null;
  distance_to_bk_m: number | null;
  amenities: string[] | null;
  images: string[] | null;
  phones: string[] | null;
  host_name: string | null;
  embedding: number[] | null;
  [key: string]: unknown;
};

type RankedListing = Omit<Listing, 'embedding'> & { similarity: number };

// PostgREST returns pgvector as a string like "[0.1,0.2,...]"
function parseEmbedding(raw: unknown): number[] | null {
  if (Array.isArray(raw)) return raw as number[];
  if (typeof raw === 'string') {
    try {
      const arr = JSON.parse(raw);
      if (Array.isArray(arr)) return arr as number[];
    } catch { /* ignore */ }
  }
  return null;
}

// Apply filters + ranking (semantic + distance) in JS
function rankListings(
  listings: Listing[],
  filters: Record<string, unknown>,
  queryEmbedding: number[]
): RankedListing[] {
  const priceMax = filters.price_max as number | undefined;
  const priceMin = filters.price_min as number | undefined;
  const areaMin = filters.area_min as number | undefined;
  const district = filters.district as string | undefined;
  const amenities = (filters.amenities as string[]) || [];
  const maxDist = filters.max_distance_to_bk_m as number | undefined;

  const hasQueryVec = queryEmbedding.some(v => v !== 0);

  const KNOWN_DISTRICTS = [
    'Hai Bà Trưng', 'Đống Đa', 'Cầu Giấy', 'Thanh Xuân', 'Hoàng Mai',
    'Long Biên', 'Bắc Từ Liêm', 'Nam Từ Liêm', 'Ba Đình', 'Hoàn Kiếm', 'Tây Hồ',
  ];

  // Addresses store ward (phường) names; map common wards to districts
  const WARD_TO_DISTRICT: Record<string, string> = {
    'bạch mai': 'Hai Bà Trưng', 'bách khoa': 'Hai Bà Trưng', 'bùi thị xuân': 'Hai Bà Trưng',
    'phạm đình hồ': 'Hai Bà Trưng', 'vĩnh tuy': 'Hai Bà Trưng', 'trương định': 'Hai Bà Trưng',
    'thanh nhàn': 'Hai Bà Trưng', 'cầu đất': 'Hai Bà Trưng', 'quỳnh mai': 'Hai Bà Trưng',
    'đống đa': 'Đống Đa', 'kim liên': 'Đống Đa', 'phương mai': 'Đống Đa', 'thổ quan': 'Đống Đa',
    'trung phụng': 'Đống Đa', 'láng hạ': 'Đống Đa', 'ngã tư sở': 'Đống Đa', 'ô chợ dừa': 'Đống Đa',
    'cầu giấy': 'Cầu Giấy', 'nghĩa đô': 'Cầu Giấy', 'nghĩa tân': 'Cầu Giấy',
    'quan hoa': 'Cầu Giấy', 'dịch vọng': 'Cầu Giấy', 'mai dịch': 'Cầu Giấy',
    'thanh xuân': 'Thanh Xuân', 'thanh xuân bắc': 'Thanh Xuân', 'thanh xuân trung': 'Thanh Xuân',
    'thượng đình': 'Thanh Xuân', 'kim giang': 'Thanh Xuân', 'hạ đình': 'Thanh Xuân',
    'hoàng mai': 'Hoàng Mai', 'tương mai': 'Hoàng Mai', 'mai động': 'Hoàng Mai',
    'vĩnh hưng': 'Hoàng Mai', 'hoàng văn thụ': 'Hoàng Mai', 'trần phú': 'Hoàng Mai',
    'long biên': 'Long Biên', 'giang biên': 'Long Biên', 'ngọc thụy': 'Long Biên',
    'phúc đồng': 'Long Biên', 'thạch bàn': 'Long Biên', 'sài đồng': 'Long Biên',
    'bắc từ liêm': 'Bắc Từ Liêm', 'phú diễn': 'Bắc Từ Liêm', 'phúc diễn': 'Bắc Từ Liêm',
    'đông ngạc': 'Bắc Từ Liêm', 'cổ nhuế': 'Bắc Từ Liêm', 'xuân đỉnh': 'Bắc Từ Liêm',
    'nam từ liêm': 'Nam Từ Liêm', 'mễ trì': 'Nam Từ Liêm', 'cầu diễn': 'Nam Từ Liêm',
    'phương canh': 'Nam Từ Liêm', 'trung văn': 'Nam Từ Liêm', 'xuân phương': 'Nam Từ Liêm',
    'ba đình': 'Ba Đình', 'giảng võ': 'Ba Đình', 'ngọc khánh': 'Ba Đình', 'kim mã': 'Ba Đình',
    'hoàn kiếm': 'Hoàn Kiếm', 'trần hưng đạo': 'Hoàn Kiếm', 'hàng bài': 'Hoàn Kiếm',
    'tây hồ': 'Tây Hồ', 'quảng an': 'Tây Hồ', 'xuân la': 'Tây Hồ', 'phú thượng': 'Tây Hồ',
  };

  // district may be null in DB; fall back to matching it inside the address/ward
  const listingDistrict = (l: Listing): string => {
    const d = l.district || '';
    if (d) return d;
    const addr = `${l.address || ''} ${l.ward || ''}`.toLowerCase();
    const found = KNOWN_DISTRICTS.find(k => addr.includes(k.toLowerCase()));
    if (found) return found;
    const byWard = Object.keys(WARD_TO_DISTRICT).find(w => addr.includes(w));
    return byWard ? WARD_TO_DISTRICT[byWard] : '';
  };

  return listings
    .filter(l => {
      if (priceMax != null && (l.price_vnd ?? Infinity) > priceMax) return false;
      if (priceMin != null && (l.price_vnd ?? 0) < priceMin) return false;
      if (areaMin != null && (l.area_m2 ?? 0) < areaMin) return false;
      if (district && listingDistrict(l).toLowerCase() !== district.toLowerCase()) return false;
      if (maxDist != null && (l.distance_to_bk_m ?? Infinity) > maxDist) return false;
      if (amenities.length > 0) {
        const have = new Set((l.amenities || []).map(a => a.toLowerCase()));
        if (!amenities.every(a => have.has(a.toLowerCase()))) return false;
      }
      return true;
    })
    .map(l => {
      const vec = parseEmbedding(l.embedding);
      const semantic = hasQueryVec && vec ? cosineSimilarity(queryEmbedding, vec) : 0;
      // Distance boost: within 2km is best, decays linearly to 0 at 10km
      const dist = l.distance_to_bk_m ?? 10000;
      const distScore = Math.max(0, 1 - dist / 10000);
      // Blend: 65% semantic + 35% distance (distance is a top filter for BK students)
      const score = hasQueryVec
        ? semantic * 0.65 + distScore * 0.35
        : distScore;
      const { embedding: _embedding, ...rest } = l;
      return { ...rest, similarity: Number(score.toFixed(4)) };
    })
    .sort((a, b) => (b.similarity as number) - (a.similarity as number));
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
    const ranked = rankListings((allListings || []) as Listing[], mergedFilters, embedding);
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