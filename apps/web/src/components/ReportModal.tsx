import { useState } from 'react';
import { Flag, X, CheckCircle2 } from 'lucide-react';
import type { Listing } from '@bkroomfinder/shared-types';
import { cn } from '@/lib/utils';
import { REPORT_REASONS } from '@/lib/constants';

interface ReportModalProps {
  listing: Listing;
  onClose: () => void;
}

export default function ReportModal({ listing, onClose }: ReportModalProps) {
  const [reason, setReason] = useState<string>(REPORT_REASONS[0]);
  const [note, setNote] = useState('');
  const [submitted, setSubmitted] = useState(false);

  const submit = () => {
    try {
      const reports = JSON.parse(localStorage.getItem('bkroomfinder_reports') || '[]');
      reports.push({
        listingId: listing.id,
        title: listing.title,
        url: listing.source_url,
        reason,
        note,
        at: new Date().toISOString(),
      });
      localStorage.setItem('bkroomfinder_reports', JSON.stringify(reports));
      setSubmitted(true);
    } catch { /* ignore */ }
  };

  return (
    <div
      className="fixed inset-0 z-[60] flex items-center justify-center bg-navy-deep/60 p-4 backdrop-blur-sm"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Báo cáo tin đăng"
    >
      <div
        className="animate-pop-in w-full max-w-md rounded-lg bg-surface p-6 shadow-lift"
        onClick={(e) => e.stopPropagation()}
      >
        {submitted ? (
          <div className="py-6 text-center">
            <CheckCircle2 className="mx-auto mb-4 h-14 w-14 text-gold" />
            <h3 className="font-display text-lg font-bold text-ink">Đã gửi báo cáo</h3>
            <p className="mt-1 text-sm text-steel">Cảm ơn bạn! Báo cáo đã được lưu để xem xét.</p>
            <button
              onClick={onClose}
              className="mt-5 rounded-md bg-gold px-6 py-2.5 font-display text-sm font-bold text-navy-deep transition-colors hover:bg-gold-bright"
            >
              Đóng
            </button>
          </div>
        ) : (
          <>
            <div className="mb-4 flex items-start justify-between">
              <div>
                <h3 className="flex items-center gap-2 font-display text-lg font-bold text-ink">
                  <Flag className="h-5 w-5 text-danger" />
                  Báo cáo tin này
                </h3>
                <p className="mt-1 truncate text-sm text-steel">{listing.title}</p>
              </div>
              <button onClick={onClose} className="rounded-md p-1.5 text-steel-light transition-colors hover:bg-blueprint hover:text-ink" aria-label="Đóng">
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="space-y-4">
              <fieldset>
                <legend className="mb-2 text-xs font-semibold uppercase tracking-wider text-steel">Lý do</legend>
                <div className="flex flex-wrap gap-1.5">
                  {REPORT_REASONS.map((r) => (
                    <button
                      key={r}
                      type="button"
                      onClick={() => setReason(r)}
                      className={cn(
                        'rounded-full border px-3 py-1.5 text-xs font-medium transition-colors',
                        reason === r
                          ? 'border-danger bg-danger text-white'
                          : 'border-line bg-surface text-steel hover:border-danger/50'
                      )}
                    >
                      {r}
                    </button>
                  ))}
                </div>
              </fieldset>

              <div>
                <label htmlFor="report-note" className="mb-2 block text-xs font-semibold uppercase tracking-wider text-steel">
                  Ghi chú (không bắt buộc)
                </label>
                <textarea
                  id="report-note"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  rows={2}
                  placeholder="VD: Đã gọi nhưng hết phòng, giá không đúng..."
                  className="w-full rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink placeholder:text-steel-light focus:border-gold focus:ring-2 focus:ring-gold/40"
                />
              </div>

              <button
                onClick={submit}
                className="w-full rounded-md bg-danger px-4 py-2.5 font-display text-sm font-bold text-white transition-colors hover:bg-danger/90"
              >
                Gửi báo cáo
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
