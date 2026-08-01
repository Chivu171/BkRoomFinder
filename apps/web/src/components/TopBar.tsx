import { Heart, MapPin } from 'lucide-react';
import { cn } from '@/lib/utils';

export function Wordmark({ className }: { className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-2.5', className)}>
      <span className="relative flex h-8 w-8 items-center justify-center rounded-[3px] bg-gold">
        <span className="absolute inset-0 rounded-[3px] border border-navy/20" />
        <MapPin className="h-5 w-5 text-navy-deep" strokeWidth={2.25} />
      </span>
      <span className="font-display text-lg font-bold tracking-tight text-white">
        Bk<span className="text-gold-bright">Room</span>Finder
      </span>
    </span>
  );
}

interface TopBarProps {
  favoritesCount: number;
  savedOnly: boolean;
  onToggleSavedOnly: () => void;
}

export default function TopBar({ favoritesCount, savedOnly, onToggleSavedOnly }: TopBarProps) {
  return (
    <header className="sticky top-0 z-40 border-b border-navy/40 bg-navy-deep">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex h-16 items-center justify-between">
          <a href="#" className="flex items-center" aria-label="BkRoomFinder - về đầu trang">
            <Wordmark />
          </a>

          <div className="flex items-center gap-2 sm:gap-4">
            <span className="hidden items-center gap-1.5 text-xs font-medium text-steel-bright md:flex">
              <MapPin className="h-3.5 w-3.5" />
              Khu vực quanh ĐH Bách Khoa Hà Nội
            </span>
            <button
              onClick={onToggleSavedOnly}
              className={cn(
                'flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-medium transition-colors sm:text-sm',
                savedOnly
                  ? 'border-gold/60 bg-gold/15 text-gold-bright'
                  : 'border-white/15 text-steel-bright hover:border-gold/40 hover:text-gold-bright'
              )}
              aria-pressed={savedOnly}
            >
              <Heart className={cn('h-4 w-4', savedOnly && 'fill-gold-bright text-gold-bright')} />
              <span>Đã lưu</span>
              {favoritesCount > 0 && (
                <span className="rounded-full bg-gold px-1.5 py-0.5 font-display text-[11px] font-bold tabular-nums text-navy-deep">
                  {favoritesCount}
                </span>
              )}
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
