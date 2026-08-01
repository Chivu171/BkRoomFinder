import { RotateCcw, SlidersHorizontal } from 'lucide-react';
import { cn } from '@/lib/utils';
import {
  AMENITIES,
  DISTANCE_OPTIONS,
  DISTRICTS,
  PRICE_OPTIONS,
  type Filters,
} from '@/lib/constants';

interface FilterPanelProps {
  filters: Filters;
  onChange: (f: Filters) => void;
}

function Chip({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        'rounded-full border px-2.5 py-1 text-xs font-medium tabular-nums transition-colors',
        active
          ? 'border-gold bg-gold text-navy-deep'
          : 'border-line bg-surface text-steel hover:border-navy/40 hover:text-navy'
      )}
    >
      {children}
    </button>
  );
}

export default function FilterPanel({ filters, onChange }: FilterPanelProps) {
  const toggle = <T,>(key: keyof Filters, value: T, current: T | null) =>
    onChange({ ...filters, [key]: current === value ? null : value });

  const toggleAmenity = (a: string) =>
    onChange({
      ...filters,
      amenities: filters.amenities.includes(a)
        ? filters.amenities.filter((x) => x !== a)
        : [...filters.amenities, a],
    });

  const isDirty =
    filters.price_max !== null ||
    filters.max_distance_to_bk_m !== null ||
    filters.district !== null ||
    filters.amenities.length > 0;

  return (
    <div className="animate-pop-in mt-5 rounded-lg border border-line bg-surface p-5 shadow-card">
      <div className="mb-4 flex items-center justify-between">
        <p className="flex items-center gap-2 font-display text-sm font-semibold text-ink">
          <SlidersHorizontal className="h-4 w-4 text-navy" />
          Bộ lọc
        </p>
        {isDirty && (
          <button
            type="button"
            onClick={() => onChange({ price_max: null, max_distance_to_bk_m: null, district: null, amenities: [] })}
            className="flex items-center gap-1.5 text-xs font-medium text-steel hover:text-danger"
          >
            <RotateCcw className="h-3 w-3" />
            Xóa bộ lọc
          </button>
        )}
      </div>

      <div className="space-y-5">
        <fieldset>
          <legend className="mb-2 text-xs font-semibold uppercase tracking-wider text-steel">
            Giá tối đa / tháng
          </legend>
          <div className="flex flex-wrap gap-1.5">
            {PRICE_OPTIONS.map((p) => (
              <Chip
                key={p}
                active={filters.price_max === p}
                onClick={() => toggle('price_max', p, filters.price_max)}
              >
                ≤ {p / 1000000}tr
              </Chip>
            ))}
          </div>
        </fieldset>

        <fieldset>
          <legend className="mb-2 text-xs font-semibold uppercase tracking-wider text-steel">
            Khoảng cách đến BK
          </legend>
          <div className="flex flex-wrap gap-1.5">
            {DISTANCE_OPTIONS.map((d) => (
              <Chip
                key={d}
                active={filters.max_distance_to_bk_m === d}
                onClick={() => toggle('max_distance_to_bk_m', d, filters.max_distance_to_bk_m)}
              >
                ≤ {d / 1000}km
              </Chip>
            ))}
          </div>
        </fieldset>

        <fieldset>
          <legend className="mb-2 text-xs font-semibold uppercase tracking-wider text-steel">Quận</legend>
          <div className="flex flex-wrap gap-1.5">
            {DISTRICTS.map((d) => (
              <Chip
                key={d}
                active={filters.district === d}
                onClick={() => toggle('district', d, filters.district)}
              >
                {d}
              </Chip>
            ))}
          </div>
        </fieldset>

        <fieldset>
          <legend className="mb-2 text-xs font-semibold uppercase tracking-wider text-steel">Tiện nghi</legend>
          <div className="flex flex-wrap gap-1.5">
            {AMENITIES.map((a) => (
              <Chip key={a} active={filters.amenities.includes(a)} onClick={() => toggleAmenity(a)}>
                {a}
              </Chip>
            ))}
          </div>
        </fieldset>
      </div>
    </div>
  );
}
