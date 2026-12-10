import { AlertTriangle, FileCheck2, RefreshCw, ShieldAlert } from 'lucide-react';
import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { cn } from '@/lib/cn';
import { formatBytes, formatDateTime } from '@/lib/format';
import type { EvidenceSummaryResponse } from '@/types/report';

function statusTone(status: 'confirmed' | 'partial' | 'unconfirmed' | 'none'): string {
  switch (status) {
    case 'confirmed':
      return 'border-emerald-300 bg-emerald-50 text-emerald-900';
    case 'partial':
      return 'border-amber-300 bg-amber-50 text-amber-900';
    case 'unconfirmed':
      return 'border-amber-200 bg-amber-50/70 text-amber-900';
    default:
      return 'border-line bg-base-2 text-ink-3';
  }
}

export function EvidenceSummaryPanel({
  summary,
  loading,
  error,
  selectedReferenceCode,
  onSelectReference,
  onRefresh,
}: {
  summary: EvidenceSummaryResponse | null | undefined;
  loading?: boolean;
  error?: string | null;
  selectedReferenceCode?: string | null;
  onSelectReference?: (referenceCode: string) => void;
  onRefresh?: () => void;
}) {
  if (loading) {
    return (
      <p role="status" className="text-[12px] text-ink-3">
        Summarizing attached evidence…
      </p>
    );
  }

  if (error) {
    return (
      <Alert tone="danger" title="Could not load evidence summary">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>{error}</span>
          {onRefresh ? (
            <Button size="sm" variant="secondary" onClick={onRefresh}>
              Try again
            </Button>
          ) : null}
        </div>
      </Alert>
    );
  }

  if (!summary || summary.inventory.length === 0) {
    return (
      <div className="space-y-2">
        <p className="text-[12px] text-ink-3">No evidence has been uploaded yet.</p>
        {summary?.completeness.potentiallyUseful.length ? (
          <p className="text-[11px] text-ink-3">
            Potentially useful: {summary.completeness.potentiallyUseful.join(', ')}
          </p>
        ) : null}
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-3">
        <span>
          {summary.completeness.providedCount} item{summary.completeness.providedCount === 1 ? '' : 's'} ·{' '}
          {summary.completeness.confirmedCount} confirmed ·{' '}
          {summary.completeness.unresolvedCount} pending review
        </span>
        {onRefresh ? (
          <Button
            size="sm"
            variant="ghost"
            onClick={onRefresh}
            icon={<RefreshCw className="size-3.5" />}
          >
            Refresh evidence
          </Button>
        ) : null}
      </div>

      {summary.conflicts.length > 0 ? (
        <div className="rounded-lg border border-red-200 bg-red-50/70 p-2.5 text-[12px] text-red-950 space-y-1">
          <p className="flex items-center gap-1.5 font-medium">
            <AlertTriangle className="size-3.5 shrink-0" aria-hidden="true" />
            Evidence conflicts detected
          </p>
          <ul className="list-disc pl-4 space-y-0.5 text-[11.5px]">
            {summary.conflicts.map((c, idx) => (
              <li key={`${c.referenceCode}-${c.field}-${idx}`}>
                <span className="font-mono font-semibold">{c.referenceCode}</span> ({c.field}): {c.reason}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      <ul className="space-y-2.5" aria-label="Evidence summary inventory">
        {summary.inventory.map((item) => {
          const isSelected = selectedReferenceCode === item.referenceCode;
          return (
            <li
              key={item.evidenceId}
              data-reference-code={item.referenceCode}
              className={cn(
                'rounded-lg border bg-white p-3 text-[12px] space-y-2 transition-colors',
                isSelected ? 'border-cyan ring-2 ring-cyan/30' : 'border-line',
              )}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-1.5 min-w-0">
                  <button
                    type="button"
                    onClick={() => onSelectReference?.(item.referenceCode)}
                    className="inline-flex items-center rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 font-mono text-[10.5px] font-semibold text-slate-900 hover:bg-slate-200"
                  >
                    {item.referenceCode}
                  </button>
                  <span className="font-medium text-ink truncate">{item.displayName}</span>
                  <span className="rounded border border-line bg-base-2 px-1.5 py-0.5 text-[10px] text-ink-3">
                    {item.category.replace(/_/g, ' ')}
                  </span>
                </div>
                <div className="flex items-center gap-1.5">
                  <span
                    className={cn(
                      'inline-flex rounded border px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide',
                      statusTone(item.confirmationStatus),
                    )}
                  >
                    {item.lifecycleState.replace(/_/g, ' ')}
                  </span>
                </div>
              </div>

              <p className="text-ink-2 leading-relaxed">
                {item.description}{' '}
                <span className="text-[10.5px] text-ink-3">({item.descriptionMethod})</span>
              </p>

              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-ink-3">
                <span>{item.mimeType}</span>
                <span>{formatBytes(item.sizeBytes)}</span>
                <span>Uploaded {formatDateTime(item.uploadedAt)}</span>
                <span>
                  Confirmed fields: {item.confirmedFields.length} · Pending: {item.pendingCount}
                </span>
              </div>

              {item.confirmedFields.length > 0 ? (
                <ul className="rounded border border-line bg-base-2/50 px-2.5 py-1.5 text-[11.5px] text-ink-2 space-y-0.5">
                  {item.confirmedFields.map((f, i) => (
                    <li key={`${f.key}-${i}`} className="flex items-center gap-1.5">
                      <FileCheck2 className="size-3 text-emerald-700 shrink-0" aria-hidden="true" />
                      <span className="font-medium text-ink">{f.key}:</span>{' '}
                      <span>
                        {typeof f.value === 'string'
                          ? f.value
                          : `${f.value.currency} ${f.value.amount}`}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : null}

              {item.factLinks.length > 0 || item.timelineLinks.length > 0 ? (
                <div className="flex flex-wrap gap-1.5 text-[10.5px]">
                  {item.factLinks.map((fl, i) => (
                    <span
                      key={`${fl.factKey}-${i}`}
                      className="rounded border border-line bg-base-2 px-1.5 py-0.5 text-ink-2"
                    >
                      {fl.relationship.replace(/_/g, ' ')} {fl.factKey}
                    </span>
                  ))}
                  {item.timelineLinks.map((tl, i) => (
                    <span
                      key={`${tl.eventId}-${i}`}
                      className="rounded border border-line bg-base-2 px-1.5 py-0.5 text-ink-2"
                    >
                      timeline: {tl.relationship}
                      {tl.uncertain ? ' (uncertain)' : ''}
                    </span>
                  ))}
                </div>
              ) : null}

              {item.duplicateOf || item.potentialDuplicates.length > 0 ? (
                <p className="flex items-start gap-1.5 rounded border border-amber-200 bg-amber-50/70 px-2 py-1 text-[11px] text-amber-950">
                  <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                  <span>
                    {item.duplicateOf
                      ? `Exact duplicate of ${item.duplicateOf}.`
                      : `Potential duplicate: ${item.potentialDuplicates.map((d) => `${d.referenceCode} (${d.reason})`).join('; ')}`}
                  </span>
                </p>
              ) : null}

              {item.conflicts.length > 0 ? (
                <p className="flex items-start gap-1.5 rounded border border-red-200 bg-red-50/70 px-2 py-1 text-[11px] text-red-900">
                  <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                  <span>{item.conflicts.map((c) => `${c.field}: ${c.reason}`).join('; ')}</span>
                </p>
              ) : null}

              <div className="border-t border-line pt-1.5 text-[10.5px] text-ink-3 space-y-0.5">
                <p className="font-mono break-all">
                  {item.integrity.algorithm}: {item.integrity.sha256 ?? 'not recorded'}
                </p>
                <p>{item.integrity.note}</p>
                {item.limitations.length > 0 ? (
                  <p>Limitations: {item.limitations.join(' ')}</p>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>

      <p className="flex items-start gap-2 rounded border border-line bg-base-2/70 p-2.5 text-[11px] text-ink-2">
        <ShieldAlert className="mt-0.5 size-3.5 shrink-0 text-ink-3" aria-hidden="true" />
        <span>{summary.limitationsStatement}</span>
      </p>
    </div>
  );
}
