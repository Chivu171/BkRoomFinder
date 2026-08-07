import { describe, it, expect } from 'vitest';
import {
  normalizePriceFilters,
  parseQueryRegex,
  cosineSimilarity,
  parseEmbedding,
  rankListings,
  listingDistrict,
  type SearchListing,
} from '@/lib/search-utils';

describe('normalizePriceFilters', () => {
  it('should normalize prices in millions to VND', () => {
    const result = normalizePriceFilters({ price_max: 2.5 });
    expect(result.price_max).toBe(2_500_000);
  });

  it('should normalize price_min in millions to VND', () => {
    const result = normalizePriceFilters({ price_min: 1.5 });
    expect(result.price_min).toBe(1_500_000);
  });

  it('should NOT normalize prices already in VND (>= 1000)', () => {
    const result = normalizePriceFilters({ price_max: 2_500_000 });
    expect(result.price_max).toBe(2_500_000);
  });

  it('should handle zero prices', () => {
    const result = normalizePriceFilters({ price_max: 0 });
    expect(result.price_max).toBe(0);
  });

  it('should preserve non-price filters', () => {
    const result = normalizePriceFilters({ price_max: 2, district: 'Đống Đa' });
    expect(result.price_max).toBe(2_000_000);
    expect(result.district).toBe('Đống Đa');
  });
});

describe('parseQueryRegex', () => {
  it('should extract price in "triệu" format', () => {
    const result = parseQueryRegex('phòng 2 triệu gần BK');
    expect(result.filters.price_max).toBe(2_000_000);
  });

  it('should extract price in "tr" shorthand', () => {
    const result = parseQueryRegex('phòng 3tr gần BK');
    expect(result.filters.price_max).toBe(3_000_000);
  });

  it('should extract price in compact "4tr5" format', () => {
    const result = parseQueryRegex('phòng 4tr5 có ac');
    expect(result.filters.price_max).toBe(4_500_000);
  });

  it('should extract district', () => {
    const result = parseQueryRegex('phòng gần Bách Khoa quận Đống Đa');
    expect(result.filters.district).toBe('Đống Đa');
  });

  it('should extract amenities', () => {
    const result = parseQueryRegex('phòng 2tr gần BK có điều hòa wifi');
    expect(result.filters.amenities).toContain('điều hòa');
    expect(result.filters.amenities).toContain('wifi');
  });

  it('should extract area', () => {
    const result = parseQueryRegex('phòng 15m2 gần BK');
    expect(result.filters.area_min).toBe(15);
  });

  it('should extract distance in km', () => {
    const result = parseQueryRegex('phòng trong vòng 5km của BK');
    expect(result.filters.max_distance_to_bk_m).toBe(5000);
  });

  it('should extract distance in meters', () => {
    const result = parseQueryRegex('phòng trong vòng 500m của BK');
    expect(result.filters.max_distance_to_bk_m).toBe(500);
  });

  it('should handle combined query with multiple filters', () => {
    const result = parseQueryRegex('phòng 2tr gần BK quận Đống Đa có điều hòa trong vòng 2km');
    expect(result.filters.price_max).toBe(2_000_000);
    expect(result.filters.district).toBe('Đống Đa');
    expect(result.filters.amenities).toContain('điều hòa');
    expect(result.filters.max_distance_to_bk_m).toBe(2000);
  });

  it('should return confidence 0.6 for regex parse', () => {
    const result = parseQueryRegex('phòng 2 triệu');
    expect(result.confidence).toBe(0.6);
  });

  it('should default to search intent', () => {
    const result = parseQueryRegex('phòng 2 triệu');
    expect(result.intent).toBe('search');
  });
});

describe('cosineSimilarity', () => {
  it('should return 1.0 for identical vectors', () => {
    const vec = [1, 2, 3, 4, 5];
    expect(cosineSimilarity(vec, vec)).toBeCloseTo(1.0, 5);
  });

  it('should return 0 for orthogonal vectors', () => {
    const vec1 = [1, 0];
    const vec2 = [0, 1];
    expect(cosineSimilarity(vec1, vec2)).toBeCloseTo(0, 5);
  });

  it('should return 0 when one vector is all zeros', () => {
    const vec1 = [1, 2, 3];
    const vec2 = [0, 0, 0];
    expect(cosineSimilarity(vec1, vec2)).toBe(0);
  });

  it('should handle empty vectors', () => {
    expect(cosineSimilarity([], [])).toBe(0);
  });

  it('should compute correct similarity for known vectors', () => {
    const vec1 = [3, 0];
    const vec2 = [0, 4];
    // Orthogonal → 0
    expect(cosineSimilarity(vec1, vec2)).toBeCloseTo(0, 5);
  });
});

describe('parseEmbedding', () => {
  it('should parse JSON string to array', () => {
    const raw = '[0.1, 0.2, 0.3]';
    const result = parseEmbedding(raw);
    expect(result).toEqual([0.1, 0.2, 0.3]);
  });

  it('should return array as-is if already array', () => {
    const arr = [0.1, 0.2, 0.3];
    const result = parseEmbedding(arr);
    expect(result).toEqual(arr);
  });

  it('should return null for invalid JSON string', () => {
    const result = parseEmbedding('not json');
    expect(result).toBeNull();
  });

  it('should return null for non-array types', () => {
    expect(parseEmbedding(42)).toBeNull();
    expect(parseEmbedding(null)).toBeNull();
    expect(parseEmbedding(undefined)).toBeNull();
  });
});

describe('rankListings', () => {
  const mockQueryEmbedding = [0.5, 0.5, 0];

  const createMockListing = (overrides: Partial<SearchListing> = {}): SearchListing => ({
    id: '1',
    source_url: 'https://example.com/1',
    title: 'Test listing',
    price_vnd: 2_000_000,
    area_m2: 15,
    address: '123 Đường ABC, Đống Đa',
    lat: 21.0,
    lng: 105.8,
    district: 'Đống Đa',
    distance_to_bk_m: 500,
    amenities: ['điều hòa', 'wifi'],
    images: ['https://img.com/1.jpg'],
    phones: ['0912345678'],
    host_name: 'Chủ trọ',
    embedding: null,
    ...overrides,
  });

  it('should filter by max price', () => {
    const listings = [
      createMockListing({ id: '1', price_vnd: 1_500_000 }),
      createMockListing({ id: '2', price_vnd: 3_000_000 }),
    ];
    const result = rankListings(listings, { price_max: 2_000_000 }, mockQueryEmbedding);
    expect(result).toHaveLength(1);
    expect(result[0].id).toBe('1');
  });

  it('should filter by min price', () => {
    const listings = [
      createMockListing({ id: '1', price_vnd: 1_500_000 }),
      createMockListing({ id: '2', price_vnd: 3_000_000 }),
    ];
    const result = rankListings(listings, { price_min: 2_000_000 }, mockQueryEmbedding);
    expect(result).toHaveLength(1);
    expect(result[0].id).toBe('2');
  });

  it('should filter by min area', () => {
    const listings = [
      createMockListing({ id: '1', area_m2: 10 }),
      createMockListing({ id: '2', area_m2: 20 }),
    ];
    const result = rankListings(listings, { area_min: 15 }, mockQueryEmbedding);
    expect(result).toHaveLength(1);
    expect(result[0].id).toBe('2');
  });

  it('should filter by district', () => {
    const listings = [
      createMockListing({ id: '1', district: 'Đống Đa', address: '123 Đường ABC' }),
      createMockListing({ id: '2', district: 'Hai Bà Trưng', address: '456 Phố XYZ' }),
    ];
    const result = rankListings(listings, { district: 'Đống Đa' }, mockQueryEmbedding);
    expect(result).toHaveLength(1);
    expect(result[0].id).toBe('1');
  });

  it('should filter by max distance', () => {
    const listings = [
      createMockListing({ id: '1', distance_to_bk_m: 500 }),
      createMockListing({ id: '2', distance_to_bk_m: 5000 }),
    ];
    const result = rankListings(listings, { max_distance_to_bk_m: 2000 }, mockQueryEmbedding);
    expect(result).toHaveLength(1);
    expect(result[0].id).toBe('1');
  });

  it('should filter by amenities (all must match)', () => {
    const listings = [
      createMockListing({ id: '1', amenities: ['điều hòa', 'wifi'] }),
      createMockListing({ id: '2', amenities: ['điều hòa'] }),
    ];
    const result = rankListings(listings, { amenities: ['điều hòa', 'wifi'] }, mockQueryEmbedding);
    expect(result).toHaveLength(1);
    expect(result[0].id).toBe('1');
  });

  it('should rank nearby listings higher even with lower semantic similarity', () => {
    const zeroVec = [0, 0, 0];
    const listings = [
      createMockListing({
        id: '1',
        distance_to_bk_m: 500,
        embedding: zeroVec, // 0-vector = no semantic match
      }),
      createMockListing({
        id: '2',
        distance_to_bk_m: 5000,
        embedding: zeroVec, // 0-vector = no semantic match
      }),
    ];
    const result = rankListings(listings, {}, zeroVec);
    expect(result).toHaveLength(2);
    // Without query vector, ranking is purely distance-based
    expect(result[0].id).toBe('1'); // 500m should rank higher
    expect(result[1].id).toBe('2'); // 5000m should rank lower
  });

  it('should compute correct distance score (decays at 10km)', () => {
    const zeroVec = [0, 0, 0];
    const listings = [
      createMockListing({ id: '1', distance_to_bk_m: 0 }),        // score = 1.0
      createMockListing({ id: '2', distance_to_bk_m: 5000 }),     // score = 0.5
      createMockListing({ id: '3', distance_to_bk_m: 10000 }),    // score = 0
      createMockListing({ id: '4', distance_to_bk_m: 15000 }),    // score = 0 (clamped)
    ];
    const result = rankListings(listings, {}, zeroVec);
    expect(result[0].id).toBe('1');
    expect(result[1].id).toBe('2');
    expect(result[2].id).toBe('3');
    expect(result[3].id).toBe('4'); // 0 distance score, same as id 3
  });

  it('should remove embedding from output', () => {
    const listings = [createMockListing({ id: '1' })];
    const result = rankListings(listings, {}, mockQueryEmbedding);
    expect(result[0]).not.toHaveProperty('embedding');
  });

  it('should handle null/undefined fields gracefully', () => {
    const listings = [
      createMockListing({
        id: '1',
        price_vnd: null,
        area_m2: null,
        distance_to_bk_m: null,
        amenities: null,
      }),
    ];
    const result = rankListings(listings, { price_max: 5_000_000 }, mockQueryEmbedding);
    expect(result).toHaveLength(1);
  });
});

describe('listingDistrict', () => {
  it('should return district if directly set', () => {
    const listing: SearchListing = {
      id: '1', source_url: '', title: '', price_vnd: null, area_m2: null,
      address: '', lat: null, lng: null, district: 'Đống Đa',
      distance_to_bk_m: null, amenities: null, images: null, phones: null,
      host_name: null, embedding: null,
    };
    expect(listingDistrict(listing)).toBe('Đống Đa');
  });

  it('should fall back to ward→district mapping', () => {
    const listing: SearchListing = {
      id: '1', source_url: '', title: '', price_vnd: null, area_m2: null,
      address: '123 Ngõ 556', lat: null, lng: null, district: null,
      ward: 'Bạch Mai', distance_to_bk_m: null, amenities: null, images: null,
      phones: null, host_name: null, embedding: null,
    };
    expect(listingDistrict(listing)).toBe('Hai Bà Trưng');
  });

  it('should fall back to address matching', () => {
    const listing: SearchListing = {
      id: '1', source_url: '', title: '', price_vnd: null, area_m2: null,
      address: 'Phòng ở Đống Đa gần Bách Khoa', lat: null, lng: null,
      district: null, distance_to_bk_m: null, amenities: null, images: null,
      phones: null, host_name: null, embedding: null,
    };
    expect(listingDistrict(listing)).toBe('Đống Đa');
  });

  it('should return empty string when no match', () => {
    const listing: SearchListing = {
      id: '1', source_url: '', title: '', price_vnd: null, area_m2: null,
      address: '123 đường xa', lat: null, lng: null, district: null,
      distance_to_bk_m: null, amenities: null, images: null, phones: null,
      host_name: null, embedding: null,
    };
    expect(listingDistrict(listing)).toBe('');
  });
});
