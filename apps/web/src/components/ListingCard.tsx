import { Heart, Home, MapPin, Phone, Ruler, ArrowRight } from 'lucide-react';
import type { Listing } from '@bkroomfinder/shared-types';
import { cn, formatPriceVND } from '@/lib/utils';
import { getAmenityIcon } from '@/lib/amenities';
import { DimensionLine } from '@/components/DimensionLine';

interface ListingCardProps {
  listing: Listing;
  index: number;
  isFavorite: boolean;
  onToggleFavorite: () => void;
  onClick: () => void;
  style?: React.CSSProperties;
}

export default function ListingCard({
  listing,
  index,
  isFavorite,
  onToggleFavorite,
  onClick,
  style,
}: ListingCardProps) {
  const hasGeo = listing.lat != null && listing.lng != null;

  return (
    <article
      onClick={onClick}
      style={style}
      className="group flex cursor-pointer flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-card transition-shadow hover:shadow-lift md:flex-row"
    >
      {/* Image / number plate */}
      <div className="relative h-44 shrink-0 overflow-hidden bg-navy-deep md:h-auto md:w-52">
        {listing.images[0] ? (
          <img
            src={listing.images[0]}
            alt={listing.title}
            loading="lazy"
            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.04]"
          />
        ) : (
          <div className="blueprint-grid flex h-full w-full items-center justify-center">
            <div className="flex flex-col items-center gap-1 text-steel-light">
              <Home className="h-10 w-10" strokeWidth={1.5} />
              <span className="text-[10px] uppercase tracking-wider">No image</span>
            </div>
          </div>
        )}

        <span className="absolute left-2.5 top-2.5 flex items-center gap-1.5 rounded bg-navy-deep/90 px-1.5 py-1 font-display text-[11px] font-bold tabular-nums text-gold-bright">
          <MapPin className="h-3 w-3" />
          {String(index + 1).padStart(2, '0')}
        </span>

        <button
          onClick={(e) => {
            e.stopPropagation();
            onToggleFavorite();
          }}
          aria-label={isFavorite ? 'Bỏ lưu phòng' : 'Lưu phòng'}
          aria-pressed={isFavorite}
          className={cn(
            'absolute right-2.5 top-2.5 flex h-8 w-8 items-center justify-center rounded-full border transition-all',
            isFavorite
              ? 'border-gold bg-gold text-navy-deep'
              : 'border-white/25 bg-navy-deep/70 text-white/85 hover:border-gold hover:text-gold-bright'
          )}
        >
          <Heart className={cn('h-4 w-4', isFavorite && 'fill-navy-deep')} />
        </button>
      </div>

      {/* Body */}
      <div className="flex min-w-0 flex-1 flex-col gap-2.5 p-4 sm:p-5">
        <div>
          <h3 className="truncate font-display text-base font-bold tracking-tight text-ink">
            {listing.title}
          </h3>
          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs text-steel">
            <span className="price-figure text-lg text-navy">{formatPriceVND(listing.price_vnd)}</span>
            <span className="text-steel-light">/ tháng</span>
            {listing.area_m2 && (
              <span className="flex items-center gap-1">
                <Ruler className="h-3.5 w-3.5" />
                {listing.area_m2} m²
              </span>
            )}
          </div>
        </div>

        {hasGeo && listing.distance_to_bk_m != null && (
          <DimensionLine
            distanceM={listing.distance_to_bk_m}
            walkTimeMin={listing.walk_time_min}
            className="self-start"
          />
        )}

        <p className="truncate text-sm text-steel">{listing.address}</p>

        {listing.amenities.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {listing.amenities.slice(0, 4).map((amenity) => {
              const Icon = getAmenityIcon(amenity);
              return (
                <span
                  key={amenity}
                  className="inline-flex items-center gap-1 rounded-full border border-line bg-blueprint/60 px-2 py-0.5 text-[11px] text-steel"
                >
                  <Icon className="h-3 w-3" />
                  {amenity}
                </span>
              );
            })}
            {listing.amenities.length > 4 && (
              <span className="inline-flex items-center px-1 text-[11px] text-steel-light">
                +{listing.amenities.length - 4}
              </span>
            )}
          </div>
        )}

        <div className="mt-auto flex items-center justify-between gap-3 border-t border-line pt-3">
          <div className="flex min-w-0 items-center gap-2">
            {listing.phones.length > 0 && (
              <a
                href={`tel:${listing.phones[0]}`}
                onClick={(e) => e.stopPropagation()}
                className="inline-flex items-center gap-1.5 rounded-md bg-gold px-3 py-1.5 font-display text-sm font-bold tabular-nums text-navy-deep transition-colors hover:bg-gold-bright"
              >
                <Phone className="h-3.5 w-3.5" strokeWidth={2.5} />
                {listing.phones[0]}
              </a>
            )}
            {listing.phones.length > 1 && (
              <span className="hidden text-xs text-steel-light sm:inline">+{listing.phones.length - 1}</span>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-1.5 text-xs">
            <span className="hidden capitalize text-steel-light sm:inline">{listing.source_name}</span>
            <button
              onClick={(e) => {
                e.stopPropagation();
                onClick();
              }}
              className="flex items-center gap-1 font-semibold text-navy transition-colors hover:text-gold"
            >
              Chi tiết
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </article>
  );
}
