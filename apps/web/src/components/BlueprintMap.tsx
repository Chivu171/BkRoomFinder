import { useMemo } from 'react';
import type { Listing } from '@bkroomfinder/shared-types';
import { BK_CENTER } from '@/lib/constants';

const M_PER_DEG_LAT = 111320;
const M_PER_DEG_LNG = M_PER_DEG_LAT * Math.cos((BK_CENTER[1] * Math.PI) / 180);

interface Point {
  x: number;
  y: number;
  lat: number;
  lng: number;
}

const RING_LABELS = [
  { m: 1000, label: '1 km' },
  { m: 3000, label: '3 km' },
  { m: 5000, label: '5 km' },
];

interface BlueprintMapProps {
  listings: Listing[];
  maxRadiusM: number;
  onSelect?: (id: string) => void;
  className?: string;
}

/**
 * Fallback map — no Mapbox token needed. Draws the campus as a
 * drafting sheet: concentric radius rings around BK, numbered pins
 * for listings, all in the blueprint grid language.
 */
export default function BlueprintMap({ listings, maxRadiusM, onSelect, className }: BlueprintMapProps) {
  const { points, center, ringR } = useMemo(() => {
    const geo = listings
      .filter((l) => l.lat != null && l.lng != null)
      .map((l) => ({ id: l.id, lat: l.lat!, lng: l.lng! }));

    const proj = (lat: number, lng: number): Point => ({
      lat,
      lng,
      x: (lng - BK_CENTER[0]) * M_PER_DEG_LNG,
      y: (BK_CENTER[1] - lat) * M_PER_DEG_LAT,
    });

    const points = geo.map((g) => proj(g.lat, g.lng));
    const maxDist = Math.max(
      maxRadiusM || 3000,
      ...points.map((p) => Math.hypot(p.x, p.y))
    );

    const SIZE = 520;
    const half = SIZE / 2;
    const scale = half * 0.86 / Math.max(maxDist, 1);

    const scaled = points.map((p) => ({ ...p, x: p.x * scale, y: p.y * scale }));
    return {
      points: scaled,
      center: { x: half, y: half },
      ringR: (m: number) => (m * scale),
    };
  }, [listings, maxRadiusM]);

  return (
    <div className={`relative h-full w-full ${className ?? ''}`} role="img" aria-label="Bản đồ vị trí các phòng quanh ĐH Bách Khoa">
      <svg
        viewBox="0 0 520 520"
        preserveAspectRatio="xMidYMid meet"
        className="blueprint-grid-major h-full w-full"
      >
        <defs>
          <radialGradient id="bk-glow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FFC72C" stopOpacity="0.18" />
            <stop offset="100%" stopColor="#FFC72C" stopOpacity="0" />
          </radialGradient>
        </defs>

        <circle cx={center.x} cy={center.y} r="46%" fill="url(#bk-glow)" />

        {RING_LABELS.map((ring) => (
          <g key={ring.m}>
            <circle
              cx={center.x}
              cy={center.y}
              r={ringR(ring.m)}
              fill="none"
              stroke="#003366"
              strokeOpacity="0.28"
              strokeWidth="1"
              strokeDasharray="3 6"
            />
            <text
              x={center.x + ringR(ring.m) * Math.cos(Math.PI / 4)}
              y={center.y - ringR(ring.m) * Math.sin(Math.PI / 4)}
              fill="#42536E"
              fontSize="10"
              fontFamily="var(--font-inter), sans-serif"
            >
              {ring.label}
            </text>
          </g>
        ))}

        {/* Cardinal crosshair */}
        <line x1={center.x} y1={center.y - ringR(5000)} x2={center.x} y2={center.y - 40} stroke="#003366" strokeOpacity="0.15" strokeWidth="1" />
        <line x1={center.x} y1={center.y + 40} x2={center.x} y2={center.y + ringR(5000)} stroke="#003366" strokeOpacity="0.15" strokeWidth="1" />
        <line x1={center.x - ringR(5000)} y1={center.y} x2={center.x - 40} y2={center.y} stroke="#003366" strokeOpacity="0.15" strokeWidth="1" />
        <line x1={center.x + 40} y1={center.y} x2={center.x + ringR(5000)} y2={center.y} stroke="#003366" strokeOpacity="0.15" strokeWidth="1" />

        {/* BK campus marker */}
        <g>
          <rect
            x={center.x - 14}
            y={center.y - 14}
            width="28"
            height="28"
            rx="4"
            fill="#003366"
            stroke="#FFC72C"
            strokeWidth="2"
          />
          <text
            x={center.x}
            y={center.y + 4}
            textAnchor="middle"
            fill="#FFC72C"
            fontSize="11"
            fontFamily="var(--font-space-grotesk), sans-serif"
            fontWeight="700"
          >
            BK
          </text>
        </g>

        {/* Listing pins */}
        {points.map((p, i) => {
          const listing = listings[i];
          return (
            <g
              key={p.lat + ',' + p.lng + i}
              transform={`translate(${p.x}, ${p.y})`}
              className="cursor-pointer"
              onClick={() => onSelect?.(listing.id)}
            >
              <line x1="0" y1="0" x2="0" y2="-18" stroke="#C3CFDF" strokeWidth="1" />
              <circle
                cx="0"
                cy="-14"
                r="12"
                fill="#003366"
                stroke="#FFC72C"
                strokeWidth="1.5"
                className="transition-all hover:r-13 hover:fill-navy-mid"
              />
              <text
                y="-10"
                textAnchor="middle"
                fill="#FFC72C"
                fontSize="10"
                fontFamily="var(--font-space-grotesk), sans-serif"
                fontWeight="700"
              >
                {i + 1}
              </text>
            </g>
          );
        })}
      </svg>

      <div className="pointer-events-none absolute left-3 top-3 rounded border border-line bg-surface/90 px-2.5 py-1.5 text-[11px] font-medium text-steel shadow-card backdrop-blur-sm">
        <span className="mr-1.5 inline-block h-2 w-2 rounded-sm bg-navy align-middle" /> Vị trí phòng
        <span className="mx-1.5 text-line-dark">|</span>
        <span className="font-display font-bold text-navy">BK</span> ĐH Bách Khoa
      </div>
    </div>
  );
}
