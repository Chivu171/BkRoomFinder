import { Footprints } from 'lucide-react';
import { formatDistance, formatWalkTime } from '@/lib/utils';

interface DimensionLineProps {
  distanceM: number;
  walkTimeMin?: number;
  className?: string;
}

/**
 * Engineering dimension line — the project signature.
 * A measured line with end ticks and the value plated in the middle,
 * the way a building drawing annotates a span.
 */
export function DimensionLine({ distanceM, walkTimeMin, className }: DimensionLineProps) {
  const label = walkTimeMin != null
    ? `${formatWalkTime(walkTimeMin)} · ${formatDistance(distanceM)}`
    : formatDistance(distanceM);

  return (
    <span className={`inline-flex items-center gap-2 ${className ?? ''}`}>
      <span className="flex items-center gap-0.5" aria-hidden>
        <span className="dim-tick" />
        <span className="h-px w-8 bg-line-dark sm:w-12" />
        <span className="dim-tick" />
      </span>
      <span className="flex items-center gap-1 text-xs font-medium tabular-nums text-steel">
        <Footprints className="h-3.5 w-3.5 text-gold" strokeWidth={2.25} />
        {label}
      </span>
    </span>
  );
}
