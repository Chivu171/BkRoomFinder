'use client';

import { useEffect, useRef, useState } from 'react';
import { Map, NavigationControl, Marker, Popup, LngLatBounds } from 'mapbox-gl';
import 'mapbox-gl/dist/mapbox-gl.css';
import type { Listing } from '@bkroomfinder/shared-types';
import { cn, formatPriceVND } from '@/lib/utils';
import { escapeHtml } from '@/lib/amenities';
import { BK_CENTER } from '@/lib/constants';
import BlueprintMap from '@/components/BlueprintMap';

const MAPBOX_TOKEN = process.env.NEXT_PUBLIC_MAPBOX_TOKEN;

interface MapPanelProps {
  listings: Listing[];
  maxRadiusM: number | null;
  onSelect: (id: string) => void;
  className?: string;
}

function makeCircle(lng: number, lat: number, radiusM: number) {
  const points = [];
  const d2r = Math.PI / 180;
  const radiusInDeg = radiusM / 111320;
  for (let i = 0; i <= 96; i++) {
    const theta = (i / 96) * Math.PI * 2;
    const dlng = (radiusInDeg * Math.sin(theta)) / Math.max(Math.cos(lat * d2r), 0.01);
    points.push([lng + dlng, lat + radiusInDeg * Math.cos(theta)]);
  }
  return { type: 'Feature' as const, properties: {}, geometry: { type: 'LineString' as const, coordinates: points } };
}

export default function MapPanel({ listings, maxRadiusM, onSelect, className }: MapPanelProps) {
  const mapContainer = useRef<HTMLDivElement>(null);
  const mapRef = useRef<Map | null>(null);
  const markersRef = useRef<Marker[]>([]);
  const circleSourceRef = useRef<string | null>(null);
  const [mapReady, setMapReady] = useState(false);

  const hasToken = Boolean(MAPBOX_TOKEN);

  useEffect(() => {
    if (!hasToken || !mapContainer.current || mapRef.current) return;
    const newMap = new Map({
      container: mapContainer.current,
      accessToken: MAPBOX_TOKEN,
      style: 'mapbox://styles/mapbox/light-v11',
      center: BK_CENTER,
      zoom: 14,
      attributionControl: false,
    });
    newMap.addControl(new NavigationControl({ showCompass: false }), 'top-right');
    mapRef.current = newMap;
    newMap.on('load', () => setMapReady(true));
    return () => {
      mapRef.current?.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hasToken]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    listings.forEach((listing, idx) => {
      if (listing.lat == null || listing.lng == null) return;
      const el = document.createElement('button');
      el.className =
        'flex h-7 w-7 items-center justify-center rounded-full border-2 border-gold-bright bg-navy text-[11px] font-bold text-gold-bright shadow-card cursor-pointer transition-transform hover:scale-110';
      el.textContent = String(idx + 1);
      el.style.fontFamily = 'var(--font-space-grotesk)';
      el.setAttribute('aria-label', listing.title);

      const popup = new Popup({ offset: 20, closeButton: false }).setHTML(`
        <div class="w-56 p-3">
          <p class="truncate font-semibold text-ink">${escapeHtml(listing.title)}</p>
          <p class="mt-1 font-display text-base font-bold text-navy">${formatPriceVND(listing.price_vnd)}</p>
          <p class="truncate text-xs text-steel mt-0.5">${escapeHtml(listing.address || '')}</p>
        </div>
      `);
      const marker = new Marker({ element: el })
        .setLngLat([listing.lng, listing.lat])
        .setPopup(popup)
        .addTo(map);
      el.addEventListener('click', () => onSelect(listing.id));
      markersRef.current.push(marker);
    });

    const coords = listings.filter((l) => l.lat != null && l.lng != null);
    if (coords.length > 0) {
      const bounds = new LngLatBounds();
      coords.forEach((l) => bounds.extend([l.lng!, l.lat!]));
      bounds.extend(BK_CENTER);
      map.fitBounds(bounds, { padding: 60, maxZoom: 16 });
    } else {
      map.flyTo({ center: BK_CENTER, zoom: 14 });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapReady, listings, onSelect]);

  // Gold radius ring around BK
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const radius = maxRadiusM ?? 3000;

    if (circleSourceRef.current) {
      try { map.removeLayer(circleSourceRef.current); } catch { /* noop */ }
      try { map.removeSource(circleSourceRef.current); } catch { /* noop */ }
      circleSourceRef.current = null;
    }
    const id = `bk-radius-${radius}`;
    map.addSource(id, { type: 'geojson', data: makeCircle(BK_CENTER[0], BK_CENTER[1], radius) });
    map.addLayer({
      id,
      type: 'line',
      source: id,
      paint: {
        'line-color': '#F5B50A',
        'line-width': 2,
        'line-dasharray': [2, 2],
        'line-opacity': 0.85,
      },
    });
    circleSourceRef.current = id;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapReady, maxRadiusM]);

  // BK campus marker
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const el = document.createElement('div');
    el.className = 'flex h-8 w-8 items-center justify-center rounded-[4px] bg-navy border-2 border-gold-bright font-bold text-gold-bright shadow-card';
    el.textContent = 'BK';
    el.style.fontFamily = 'var(--font-space-grotesk)';
    new Marker({ element: el })
      .setLngLat(BK_CENTER)
      .setPopup(new Popup({ closeButton: false }).setHTML('<strong class="text-ink">ĐH Bách Khoa Hà Nội</strong>'))
      .addTo(map);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapReady]);

  if (!hasToken) {
    return (
      <div className={cn('relative overflow-hidden rounded-lg border border-line bg-surface', className)}>
        <BlueprintMap listings={listings} maxRadiusM={maxRadiusM ?? 3000} onSelect={onSelect} />
        <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-navy-deep/90 to-transparent px-4 pb-3 pt-8 text-center text-xs text-white/80">
          Chưa cấu hình <code className="rounded bg-white/10 px-1 py-0.5 font-mono text-[10px]">NEXT_PUBLIC_MAPBOX_TOKEN</code> — bản đồ vẽ kiểu bản vẽ kỹ thuật
        </div>
      </div>
    );
  }

  return (
    <div className={cn('relative overflow-hidden rounded-lg border border-line bg-surface', className)}>
      <div ref={mapContainer} className="h-full w-full" />
      {listings.length > 0 && (
        <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-navy-deep/85 to-transparent px-4 pb-3 pt-8">
          <p className="text-center text-xs font-medium text-white">
            <span className="font-display font-bold text-gold-bright">{listings.length}</span> phòng · vòng tròn vàng = bán kính {Math.round((maxRadiusM ?? 3000) / 1000)}km
          </p>
        </div>
      )}
    </div>
  );
}
