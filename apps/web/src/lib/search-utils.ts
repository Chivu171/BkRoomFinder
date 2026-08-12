export interface ParsedQuery {
  filters: Record<string, unknown>;
  confidence: number;
  intent: 'search' | 'map' | 'cost_estimate';
}

export type SearchListing = {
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
  ward?: string | null;
  [key: string]: unknown;
};

export type SearchRankedListing = Omit<SearchListing, 'embedding'> & { similarity: number };

/**
 * Normalize price values: AI often returns prices in "triệu" (3 = 3 triệu = 3,000,000 VND).
 * If a price value looks like it's in millions (< 1000), multiply by 1,000,000.
 */
export function normalizePriceFilters(filters: Record<string, unknown>): Record<string, unknown> {
  const out = { ...filters };
  for (const key of ['price_max', 'price_min']) {
    const v = out[key];
    if (typeof v === 'number' && v > 0 && v < 1000) {
      out[key] = v * 1_000_000;
    }
  }
  return out;
}

/**
 * Parse natural language Vietnamese query to structured filters.
 * Uses regex-based fallback parsing (LLM parsing is handled separately).
 */
export function parseQueryRegex(query: string): ParsedQuery {
  const filters: Record<string, unknown> = {};
  const q = query.toLowerCase();

  // Price: "2 triệu", "2.5tr", "3tr5", "2.500.000đ"
  // Order matters: compact form "4tr5" before simple "tr"
  const compactTrMatch = q.match(/(\d+)\s*tr\s*([1-9])\b/);
  if (compactTrMatch) {
    const whole = parseInt(compactTrMatch[1]);
    const frac = parseInt(compactTrMatch[2]);
    filters.price_max = (whole + frac / 10) * 1_000_000;
  } else {
    const priceMatch = q.match(/(\d+[\.,]?\d*)\s*(triệu|tr|trieu|trăm|nghìn|k|đ|vnd)/);
    if (priceMatch) {
      const val = parseFloat(priceMatch[1].replace(',', '.'));
      const unit = priceMatch[2];
      if (unit.includes('triệu') || unit === 'tr') filters.price_max = val * 1_000_000;
      else if (unit === 'k' || unit.includes('nghìn')) filters.price_max = val * 1_000;
      else filters.price_max = val * 1_000_000;
    }
  }

  // Area: "15m2", "20 m²"
  const areaMatch = q.match(/(\d+)\s*(m2|m²|vuông)/);
  if (areaMatch) filters.area_min = parseInt(areaMatch[1]);

  // District
  const districts = [
    'hải bà trưng', 'đống đa', 'cầu giấy', 'thanh xuân', 'hoàng mai',
    'long biên', 'bắc từ liêm', 'nam từ liêm',
  ];
  for (const d of districts) {
    if (q.includes(d)) {
      // Capitalize properly: "Hải Bà Trưng" not "Hải bà trưng"
      filters.district = d.split(' ').map(w => w.charAt(0).toUpperCase() + w.slice(1)).join(' ');
      break;
    }
  }

  // Amenities
  const amenityKeywords = [
    'điều hòa', 'wifi', 'máy giặt', 'bếp', 'bảo vệ', 'camera',
    'gửi xe', 'ban công', 'thang máy',
  ];
  filters.amenities = amenityKeywords.filter(a => q.includes(a));

  // Distance: "5km", "2km", "500m"
  const distMatch = q.match(/(\d+)\s*(km|mét|m)/);
  if (distMatch) {
    const val = parseInt(distMatch[1]);
    filters.max_distance_to_bk_m = distMatch[2] === 'km' ? val * 1000 : val;
  }

  return { filters, confidence: 0.6, intent: 'search' };
}

/**
 * Cosine similarity between two vectors.
 * Returns 0 if either vector is zero-length.
 */
export function cosineSimilarity(a: number[], b: number[]): number {
  let dot = 0, normA = 0, normB = 0;
  for (let i = 0; i < a.length; i++) {
    dot += a[i] * b[i];
    normA += a[i] * a[i];
    normB += b[i] * b[i];
  }
  if (normA === 0 || normB === 0) return 0;
  return dot / (Math.sqrt(normA) * Math.sqrt(normB));
}

/**
 * Parse embedding from various formats (array or pgvector string).
 */
export function parseEmbedding(raw: unknown): number[] | null {
  if (Array.isArray(raw)) return raw as number[];
  if (typeof raw === 'string') {
    try {
      const arr = JSON.parse(raw);
      if (Array.isArray(arr)) return arr as number[];
    } catch { /* ignore */ }
  }
  return null;
}

const KNOWN_DISTRICTS = [
  'Hai Bà Trưng', 'Đống Đa', 'Cầu Giấy', 'Thanh Xuân', 'Hoàng Mai',
  'Long Biên', 'Bắc Từ Liêm', 'Nam Từ Liêm', 'Ba Đình', 'Hoàn Kiếm', 'Tây Hồ',
];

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

/**
 * Get district from listing, falling back to address/ward matching.
 * District may be null in DB; falls back to matching ward names.
 */
export function listingDistrict(l: SearchListing): string {
  const d = l.district || '';
  if (d) return d;
  const addr = `${l.address || ''} ${l.ward || ''}`.toLowerCase();
  const found = KNOWN_DISTRICTS.find(k => addr.includes(k.toLowerCase()));
  if (found) return found;
  const byWard = Object.keys(WARD_TO_DISTRICT).find(w => addr.includes(w));
  return byWard ? WARD_TO_DISTRICT[byWard] : '';
}

/**
 * Apply filters + ranking (semantic + distance) in JS.
 * 
 * Blend: 65% semantic cosine similarity + 35% distance score.
 * Distance score: within 2km = best (score 1.0), decays linearly to 0 at 10km.
 */
export function rankListings(
  listings: SearchListing[],
  filters: Record<string, unknown>,
  queryEmbedding: number[]
): SearchRankedListing[] {
  const priceMax = filters.price_max as number | undefined;
  const priceMin = filters.price_min as number | undefined;
  const areaMin = filters.area_min as number | undefined;
  const district = filters.district as string | undefined;
  const amenities = (filters.amenities as string[]) || [];
  const maxDist = filters.max_distance_to_bk_m as number | undefined;

  const hasQueryVec = queryEmbedding.some(v => v !== 0);

  return listings
    .filter(l => {
      if (priceMax != null && l.price_vnd != null && l.price_vnd > priceMax) return false;
      if (priceMin != null && l.price_vnd != null && l.price_vnd < priceMin) return false;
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
      const dist = l.distance_to_bk_m ?? 10000;
      const distScore = Math.max(0, 1 - dist / 10000);
      const score = hasQueryVec
        ? semantic * 0.65 + distScore * 0.35
        : distScore;
      const { embedding, ...rest } = l;
      void embedding;
      return { ...rest, similarity: Number(score.toFixed(4)) };
    })
    .sort((a, b) => (b.similarity as number) - (a.similarity as number));
}
