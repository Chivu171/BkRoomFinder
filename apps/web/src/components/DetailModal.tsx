import { useState } from 'react';
import { Flag, Heart, Phone, Copy, Check, ExternalLink, X, Home, Ruler } from 'lucide-react';
import type { Listing } from '@bkroomfinder/shared-types';
import { cn, formatPriceVND } from '@/lib/utils';
import { getAmenityIcon } from '@/lib/amenities';
import { DimensionLine } from '@/components/DimensionLine';
import ReportModal from '@/components/ReportModal';
import { DEFAULT_IMG } from '@/lib/constants';

interface DetailModalProps {
  listing: Listing;
  isFavorite: boolean;
  onToggleFavorite: () => void;
  onClose: () => void;
}

function InfoCell({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-md border border-line bg-blueprint/50 px-3 py-2.5">
      <p className="text-[10px] font-semibold uppercase tracking-wider text-steel-light">{label}</p>
      <p className="mt-0.5 font-display text-sm font-bold text-ink">{children}</p>
    </div>
  );
}

export default function DetailModal({ listing, isFavorite, onToggleFavorite, onClose }: DetailModalProps) {
  const [showReport, setShowReport] = useState(false);
  const [copied, setCopied] = useState(false);
  const [activeImage, setActiveImage] = useState(0);
  const [imgFailed, setImgFailed] = useState(false);

  const copyInfo = async () => {
    const text = `${listing.title}\n${listing.address}\n${formatPriceVND(listing.price_vnd)}/tháng\n${listing.phones.join(', ')}\n${listing.source_url}`;
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch { /* ignore */ }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-navy-deep/60 p-4 backdrop-blur-sm"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Chi tiết phòng trọ"
    >
      <div
        className="animate-pop-in max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-lg bg-surface shadow-lift"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="sticky top-0 z-10 flex items-start justify-between gap-3 border-b border-line bg-surface px-5 py-4">
          <div className="min-w-0">
            <h3 className="truncate font-display text-lg font-bold tracking-tight text-ink">{listing.title}</h3>
            <p className="truncate text-sm text-steel">{listing.address}</p>
          </div>
          <button onClick={onClose} className="rounded-md p-1.5 text-steel-light transition-colors hover:bg-blueprint hover:text-ink" aria-label="Đóng">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-6 p-5 sm:p-6">
          <div className="relative aspect-video overflow-hidden rounded-lg">
            <img
              src={imgFailed ? DEFAULT_IMG : (listing.images[activeImage] ?? DEFAULT_IMG)}
              alt={listing.title}
              onError={() => setImgFailed(true)}
              className="h-full w-full object-cover"
            />
            {listing.images.length > 1 && (
                <div className="absolute inset-x-2 bottom-2 flex justify-center gap-1.5">
                  {listing.images.slice(0, 5).map((img, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => setActiveImage(i)}
                      className={cn(
                        'h-12 w-16 shrink-0 cursor-pointer overflow-hidden rounded border-2 object-cover',
                        i === activeImage ? 'border-gold' : 'border-transparent opacity-70 hover:opacity-100'
                      )}
                      aria-label={`Xem ảnh ${i + 1}`}
                    >
                      <img src={img} alt="" className="h-full w-full object-cover" />
                    </button>
                  ))}
                </div>
              )}
            </div>

          {/* Key specs */}
          <div>
            <div className="flex items-end gap-2">
              <span className="price-figure text-3xl text-navy">{formatPriceVND(listing.price_vnd)}</span>
              <span className="pb-1 text-sm text-steel-light">/ tháng</span>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
              <InfoCell label="Diện tích">{listing.area_m2 ? `${listing.area_m2} m²` : '—'}</InfoCell>
              <InfoCell label="Quận">{listing.district || '—'}</InfoCell>
              {listing.distance_to_bk_m != null ? (
                <div className="col-span-2 flex items-center rounded-md border border-line bg-blueprint/50 px-3 py-2.5 sm:col-span-1">
                  <DimensionLine distanceM={listing.distance_to_bk_m} walkTimeMin={listing.walk_time_min} />
                </div>
              ) : null}
            </div>
          </div>

          {/* Contact */}
          {listing.phones.length > 0 && (
            <div>
              <p className="mb-2 flex items-center gap-2 font-display text-sm font-semibold text-ink">
                <Phone className="h-4 w-4 text-gold" />
                Liên hệ chủ trọ — gọi thẳng
              </p>
              <div className="flex flex-wrap gap-2">
                {listing.phones.map((phone, i) => (
                  <a
                    key={i}
                    href={`tel:${phone}`}
                    className="inline-flex items-center gap-2 rounded-md bg-gold px-4 py-2.5 font-display text-base font-bold tabular-nums text-navy-deep transition-colors hover:bg-gold-bright"
                  >
                    <Phone className="h-4 w-4" strokeWidth={2.5} />
                    {phone}
                  </a>
                ))}
                {listing.host_name && <p className="self-center text-sm text-steel">Người đăng: {listing.host_name}</p>}
              </div>
            </div>
          )}

          {/* Amenities */}
          {listing.amenities.length > 0 && (
            <div>
              <p className="mb-2 flex items-center gap-2 font-display text-sm font-semibold text-ink">
                <Home className="h-4 w-4 text-gold" />
                Tiện nghi
              </p>
              <div className="flex flex-wrap gap-1.5">
                {listing.amenities.map((amenity) => {
                  const Icon = getAmenityIcon(amenity);
                  return (
                    <span key={amenity} className="inline-flex items-center gap-1.5 rounded-full border border-line bg-blueprint/60 px-2.5 py-1 text-xs text-steel">
                      <Icon className="h-3.5 w-3.5" />
                      {amenity}
                    </span>
                  );
                })}
              </div>
            </div>
          )}

          {/* Meta */}
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <InfoCell label="Nguồn">{listing.source_name}</InfoCell>
            <InfoCell label="Cập nhật">{new Date(listing.crawled_at).toLocaleDateString('vi-VN')}</InfoCell>
            {listing.ward && <InfoCell label="Phường">{listing.ward}</InfoCell>}
            {listing.area_m2 && (
              <InfoCell label="Diện tích">
                <span className="inline-flex items-center gap-1"><Ruler className="h-3.5 w-3.5 text-steel-light" />{listing.area_m2} m²</span>
              </InfoCell>
            )}
          </div>

          {/* Actions */}
          <div className="flex flex-col gap-2 border-t border-line pt-4 sm:flex-row">
            <a
              href={listing.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-md bg-navy px-4 py-3 font-display text-sm font-bold text-white transition-colors hover:bg-navy-mid"
            >
              <ExternalLink className="h-4 w-4" />
              Xem tin gốc
            </a>
            <button
              onClick={copyInfo}
              className="inline-flex items-center justify-center gap-2 rounded-md border border-line bg-surface px-4 py-3 font-medium text-ink transition-colors hover:border-navy/40"
            >
              {copied ? <Check className="h-4 w-4 text-gold" /> : <Copy className="h-4 w-4" />}
              {copied ? 'Đã copy' : 'Copy thông tin'}
            </button>
            <button
              onClick={onToggleFavorite}
              className={cn(
                'inline-flex items-center justify-center gap-2 rounded-md border px-4 py-3 font-medium transition-colors',
                isFavorite
                  ? 'border-gold bg-gold/10 text-navy-deep'
                  : 'border-line bg-surface text-ink hover:border-navy/40'
              )}
            >
              <Heart className={cn('h-4 w-4', isFavorite && 'fill-gold text-gold')} />
              {isFavorite ? 'Đã lưu' : 'Lưu phòng'}
            </button>
          </div>

          <div className="flex items-center justify-center border-t border-line pt-3">
            <button
              onClick={() => setShowReport(true)}
              className="flex items-center gap-1.5 text-sm font-medium text-steel transition-colors hover:text-danger"
            >
              <Flag className="h-4 w-4" />
              Báo cáo tin này
            </button>
          </div>
        </div>
      </div>

      {showReport && <ReportModal listing={listing} onClose={() => setShowReport(false)} />}
    </div>
  );
}
