'use client';

import { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { Heart, MapPin, SearchX } from 'lucide-react';
import type { Listing } from '@bkroomfinder/shared-types';
import TopBar from '@/components/TopBar';
import SearchStage from '@/components/SearchStage';
import FilterPanel from '@/components/FilterPanel';
import ListingCard from '@/components/ListingCard';
import MapPanel from '@/components/MapPanel';
import DetailModal from '@/components/DetailModal';
import { SORT_LABELS, DEFAULT_FILTERS, type Filters, type SortOption } from '@/lib/constants';
import { cn } from '@/lib/utils';

interface SearchResult {
  listings: Listing[];
  total: number;
  query_parsed: { filters: Record<string, unknown>; confidence: number };
  took_ms: number;
}

function EmptyState({
  icon,
  title,
  hint,
}: {
  icon: React.ReactNode;
  title: string;
  hint: string;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-line-dark bg-surface/60 py-16 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-md border border-line bg-blueprint/60 text-navy">
        {icon}
      </div>
      <p className="font-display text-lg font-bold text-ink">{title}</p>
      <p className="mt-1 max-w-sm text-sm text-steel">{hint}</p>
    </div>
  );
}

export default function HomePage() {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<Listing[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showFilters, setShowFilters] = useState(false);
  const [filters, setFilters] = useState<Filters>(DEFAULT_FILTERS);
  const [sortBy, setSortBy] = useState<SortOption>('relevance');
  const [favorites, setFavorites] = useState<Set<string>>(new Set());
  const [savedOnly, setSavedOnly] = useState(false);
  const [selectedListing, setSelectedListing] = useState<Listing | null>(null);
  const debounceRef = useRef<NodeJS.Timeout | undefined>(undefined);

  useEffect(() => {
    try {
      const raw = localStorage.getItem('bkroomfinder_favorites');
      if (raw) setFavorites(new Set(JSON.parse(raw)));
    } catch { /* ignore */ }
  }, []);

  const toggleFavorite = useCallback((id: string) => {
    setFavorites((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      try {
        localStorage.setItem('bkroomfinder_favorites', JSON.stringify([...next]));
      } catch { /* ignore */ }
      return next;
    });
  }, []);

  const sortedResults = useMemo(() => {
    const arr = [...results];
    switch (sortBy) {
      case 'price_asc':
        return arr.sort((a, b) => (a.price_vnd || 0) - (b.price_vnd || 0));
      case 'price_desc':
        return arr.sort((a, b) => (b.price_vnd || 0) - (a.price_vnd || 0));
      case 'distance':
        return arr.sort((a, b) => (a.distance_to_bk_m || Infinity) - (b.distance_to_bk_m || Infinity));
      default:
        return arr;
    }
  }, [results, sortBy]);

  const displayedResults = savedOnly ? sortedResults.filter((l) => favorites.has(l.id)) : sortedResults;

  const search = useCallback(async (q: string, activeFilters: Filters = filters) => {
    if (!q.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetch('/api/search', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          query: q,
          limit: 100,
          filters: {
            price_max: activeFilters.price_max || undefined,
            max_distance_to_bk_m: activeFilters.max_distance_to_bk_m || undefined,
            district: activeFilters.district || undefined,
            amenities: activeFilters.amenities.length > 0 ? activeFilters.amenities : undefined,
          },
        }),
      });
      if (!res.ok) throw new Error('Search failed');
      const data: SearchResult = await res.json();
      setResults(data.listings);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Lỗi tìm kiếm');
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleQueryChange = (value: string) => {
    setQuery(value);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => search(value), 400);
  };

  const handleSubmit = () => {
    if (loading) return;
    if (debounceRef.current) clearTimeout(debounceRef.current);
    search(query);
  };

  const applyFilters = (next: Filters) => {
    setFilters(next);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    search(query, next);
  };

  const activeFilterCount =
    (filters.price_max ? 1 : 0) +
    (filters.max_distance_to_bk_m ? 1 : 0) +
    (filters.district ? 1 : 0) +
    (filters.amenities.length > 0 ? 1 : 0);

  const initialQuery = results.length === 0 && !loading && !query;
  const noResults = results.length === 0 && !loading && query && !savedOnly;
  const noSaved = savedOnly && displayedResults.length === 0 && !loading;

  return (
    <div className="min-h-screen">
      <TopBar
        favoritesCount={favorites.size}
        savedOnly={savedOnly}
        onToggleSavedOnly={() => setSavedOnly((v) => !v)}
      />

      <main>
        <SearchStage
          query={query}
          loading={loading}
          error={error}
          showFilters={showFilters}
          activeFilterCount={activeFilterCount}
          onQueryChange={handleQueryChange}
          onSubmit={handleSubmit}
          onToggleFilters={() => setShowFilters((v) => !v)}
          onClearError={() => setError(null)}
        />

        <div className="mx-auto max-w-7xl px-4 pb-16 sm:px-6 lg:px-8">
          {showFilters && (
            <div className="mx-auto mt-5 max-w-3xl">
              <FilterPanel filters={filters} onChange={applyFilters} />
            </div>
          )}

          <div className="mt-8 grid gap-6 lg:grid-cols-3">
            {/* List */}
            <div className="space-y-4 lg:col-span-2">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h2 className="font-display text-sm font-semibold uppercase tracking-wider text-steel">
                  {savedOnly
                    ? `Phòng đã lưu · ${displayedResults.length}`
                    : results.length > 0
                      ? `Tìm thấy · ${displayedResults.length} phòng`
                      : 'Kết quả'}
                  {loading && <span className="ml-2 text-gold">đang tìm…</span>}
                </h2>
                {displayedResults.length > 0 && (
                  <div className="flex items-center gap-2">
                    <label htmlFor="sort" className="text-xs text-steel-light">Sắp xếp</label>
                    <select
                      id="sort"
                      value={sortBy}
                      onChange={(e) => setSortBy(e.target.value as SortOption)}
                      className="rounded-md border border-line bg-surface px-2.5 py-1.5 text-sm text-ink focus:border-gold focus:ring-2 focus:ring-gold/40"
                    >
                      {(Object.keys(SORT_LABELS) as SortOption[]).map((k) => (
                        <option key={k} value={k}>{SORT_LABELS[k]}</option>
                      ))}
                    </select>
                  </div>
                )}
              </div>

              {initialQuery && (
                <EmptyState
                  icon={<MapPin className="h-7 w-7" />}
                  title="Bắt đầu với một tiêu chí"
                  hint='Nhập tiêu chí phòng trọ ở trên — ví dụ "phòng 3 triệu gần Bách Khoa có điều hòa".'
                />
              )}

              {noResults && (
                <EmptyState
                  icon={<SearchX className="h-7 w-7" />}
                  title="Không tìm thấy phòng phù hợp"
                  hint="Thử bỏ bớt tiêu chí, mở rộng khoảng giá, hoặc bỏ lọc quận."
                />
              )}

              {noSaved && (
                <EmptyState
                  icon={<Heart className="h-7 w-7" />}
                  title="Chưa có phòng nào được lưu"
                  hint="Nhấn nút tim trên mỗi phòng để lưu vào danh sách này — không cần đăng nhập."
                />
              )}

              {displayedResults.map((listing, idx) => (
                <ListingCard
                  key={listing.id}
                  listing={listing}
                  index={idx}
                  isFavorite={favorites.has(listing.id)}
                  onToggleFavorite={() => toggleFavorite(listing.id)}
                  onClick={() => setSelectedListing(listing)}
                  style={{ animationDelay: `${Math.min(idx, 8) * 40}ms` }}
                />
              ))}
            </div>

            {/* Map */}
            <div className="lg:col-span-1">
              <div className="sticky top-20 lg:h-[calc(100vh-6rem)]">
                <MapPanel
                  listings={displayedResults}
                  maxRadiusM={filters.max_distance_to_bk_m}
                  onSelect={(id) => {
                    const found = results.find((l) => l.id === id);
                    if (found) setSelectedListing(found);
                  }}
                  className="h-[420px] lg:h-full"
                />
              </div>
            </div>
          </div>

          {total > 0 && (
            <p className="mt-8 text-center text-xs text-steel-light">
              <span className="font-display font-bold text-navy">{total}</span> kết quả · dữ liệu từ Phongtro123 & FB Groups · chỉ mục đích tham khảo
            </p>
          )}
        </div>
      </main>

      <footer className={cn('border-t border-line bg-surface py-8')}>
        <div className="mx-auto max-w-7xl px-4 text-center text-xs text-steel-light sm:px-6 lg:px-8">
          <p className="font-display font-bold text-ink">BkRoomFinder</p>
          <p className="mt-1">Aggregator tìm phòng trọ cho sinh viên Bách Khoa Hà Nội</p>
          <p className="mt-1">Không phải môi giới · Không thu phí · Liên hệ chủ trọ trực tiếp qua SDT</p>
        </div>
      </footer>

      {selectedListing && (
        <DetailModal
          listing={selectedListing}
          isFavorite={favorites.has(selectedListing.id)}
          onToggleFavorite={() => toggleFavorite(selectedListing.id)}
          onClose={() => setSelectedListing(null)}
        />
      )}
    </div>
  );
}
