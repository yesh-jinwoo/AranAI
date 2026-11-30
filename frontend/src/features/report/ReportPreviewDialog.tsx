import { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { Download, X } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { ReportDocument } from '@/features/report/ReportDocument';
import { useFocusTrap } from '@/hooks/useFocusTrap';
import type { IncidentReport } from '@/types/report';

function printReport() {
  document.body.classList.add('printing-report');
  const cleanup = () => {
    document.body.classList.remove('printing-report');
    window.removeEventListener('afterprint', cleanup);
  };
  window.addEventListener('afterprint', cleanup);
  window.print();
  // Some browsers do not fire afterprint reliably; the class is harmless but
  // remove it as a fallback so the screen layout is restored.
  window.setTimeout(cleanup, 1500);
}

export function ReportPreviewDialog({
  report,
  open,
  onClose,
}: {
  report: IncidentReport | null;
  open: boolean;
  onClose: () => void;
}) {
  const trapRef = useFocusTrap<HTMLDivElement>(open, onClose);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  useEffect(() => {
    if (!open) return;
    const before = () => document.body.classList.add('printing-report');
    const after = () => document.body.classList.remove('printing-report');
    window.addEventListener('beforeprint', before);
    window.addEventListener('afterprint', after);
    return () => {
      window.removeEventListener('beforeprint', before);
      window.removeEventListener('afterprint', after);
      document.body.classList.remove('printing-report');
    };
  }, [open]);

  if (!open || !report) return null;

  return createPortal(
    <>
      <div className="no-print fixed inset-0 z-[75] flex flex-col bg-base-2">
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-line bg-white px-4 py-3">
          <div className="min-w-0">
            <p className="text-[10px] font-semibold tracking-[0.16em] text-ink-3 uppercase">
              Report preview
            </p>
            <p className="mt-0.5 truncate text-sm font-medium text-ink">
              {report.categoryLabel}{' '}
              <span className="font-mono text-[11px] font-normal text-ink-3">
                · {report.reference}
              </span>
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              onClick={printReport}
              icon={<Download className="size-3.5" />}
              aria-label="Print or save the report as a PDF"
            >
              Save as PDF
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={onClose}
              icon={<X className="size-3.5" />}
            >
              Close
            </Button>
          </div>
        </div>

        <div
          ref={trapRef}
          role="dialog"
          aria-modal="true"
          aria-label="Generated report preview"
          tabIndex={-1}
          className="min-h-0 flex-1 overflow-y-auto scroll-thin px-3 py-5 sm:px-6 sm:py-8"
        >
          <p className="mx-auto mb-4 max-w-[820px] text-[11px] leading-relaxed text-ink-3">
            This document was generated locally and has not been submitted anywhere. Use
            <span className="mx-1 font-medium text-ink-2">Save as PDF</span>
            and choose “Save as PDF” in the print dialog. Check every field first — anything marked
            as an AI suggestion should be confirmed by you.
          </p>
          <ReportDocument report={report} />
        </div>
      </div>

      <div className="report-print-root" aria-hidden="true">
        <ReportDocument report={report} />
      </div>
    </>,
    document.body,
  );
}
