import { Filter, Loader2, Search, X, ChevronDown } from 'lucide-react';
import { cn } from '@/lib/utils';
import { QUICK_SUGGESTIONS } from '@/lib/constants';

interface SearchStageProps {
  query: string;
  loading: boolean;
  error: string | null;
  showFilters: boolean;
  activeFilterCount: number;
  onQueryChange: (value: string) => void;
  onSubmit: () => void;
  onToggleFilters: () => void;
  onClearError: () => void;
}

export default function SearchStage({
  query,
  loading,
  error,
  showFilters,
  activeFilterCount,
  onQueryChange,
  onSubmit,
  onToggleFilters,
  onClearError,
}: SearchStageProps) {
  return (
    <section className="relative overflow-hidden border-b border-line-dark bg-navy-deep">
      <div className="blueprint-grid-major absolute inset-0 opacity-40" aria-hidden />
      <div
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-gold/60 to-transparent"
        aria-hidden
      />

      <div className="relative mx-auto max-w-7xl px-4 py-10 sm:px-6 sm:py-14 lg:px-8">
        <div className="mx-auto max-w-3xl">
          <h1 className="font-display text-2xl font-bold leading-tight tracking-tight text-white sm:text-4xl">
            Tìm phòng trọ gần BK <span className="text-gold-bright">đúng tiêu chí</span>
          </h1>
          <p className="mt-3 max-w-xl text-sm text-steel-bright sm:text-base">
            AI đọc tin từ Phongtro123 và FB groups về một chỗ — lọc theo giá, khoảng cách, quận. Thấy SDT là gọi được ngay, khỏi lướt 2 tiếng.
          </p>

          <form
            className="mt-6"
            onSubmit={(e) => {
              e.preventDefault();
              onSubmit();
            }}
          >
            <div className="relative">
              <Search className="absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-steel" />
              <input
                type="text"
                value={query}
                onChange={(e) => onQueryChange(e.target.value)}
                placeholder="Ví dụ: phòng 3tr gần BK có điều hòa, trong 3km"
                className="w-full rounded-lg border border-white/10 bg-surface py-4 pl-12 pr-24 font-medium text-ink placeholder:text-steel-light focus:border-gold focus:ring-2 focus:ring-gold/60 focus:ring-offset-0"
                autoComplete="off"
                autoFocus
                aria-label="Nhập tiêu chí tìm phòng trọ"
              />
              <div className="absolute right-3 top-1/2 flex -translate-y-1/2 items-center gap-2">
                {loading && <Loader2 className="h-4 w-4 animate-spin text-gold" aria-label="Đang tìm" />}
                <button
                  type="submit"
                  disabled={loading || !query.trim()}
                  className="rounded-md bg-gold px-4 py-2 font-display text-sm font-bold text-navy-deep transition-colors hover:bg-gold-bright disabled:cursor-not-allowed disabled:opacity-50"
                >
                  Tìm ngay
                </button>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={onToggleFilters}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors',
                  activeFilterCount > 0 || showFilters
                    ? 'border-gold/50 bg-gold/10 text-gold-bright'
                    : 'border-white/15 text-steel-bright hover:border-gold/40 hover:text-gold-bright'
                )}
              >
                <Filter className="h-3.5 w-3.5" />
                Bộ lọc
                {activeFilterCount > 0 && (
                  <span className="rounded-full bg-gold px-1.5 py-0.5 font-display text-[10px] font-bold tabular-nums text-navy-deep">
                    {activeFilterCount}
                  </span>
                )}
                <ChevronDown className={cn('h-3.5 w-3.5 transition-transform', showFilters && 'rotate-180')} />
              </button>

              <span className="hidden h-4 w-px bg-white/10 sm:block" aria-hidden />

              <div className="scrollbar-hide flex flex-wrap items-center gap-1.5 overflow-x-auto">
                {QUICK_SUGGESTIONS.map((sug) => (
                  <button
                    key={sug}
                    type="button"
                    onClick={() => onQueryChange(sug)}
                    className="whitespace-nowrap rounded-full border border-white/15 px-2.5 py-1 text-xs text-steel-bright transition-colors hover:border-gold/50 hover:text-gold-bright"
                  >
                    {sug}
                  </button>
                ))}
              </div>
            </div>
          </form>

          {error && (
            <div
              role="alert"
              className="mt-4 flex items-center justify-between gap-3 rounded-md border border-danger/40 bg-danger/10 px-4 py-3 text-sm text-white"
            >
              <span>{error}</span>
              <button onClick={onClearError} className="rounded p-1 text-white/70 hover:text-white" aria-label="Đóng thông báo lỗi">
                <X className="h-4 w-4" />
              </button>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
