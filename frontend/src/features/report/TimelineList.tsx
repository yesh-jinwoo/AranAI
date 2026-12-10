import { AlertTriangle, Clock, RefreshCw } from 'lucide-react';
import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { cn } from '@/lib/cn';
import type { IncidentTimeline, TimelineEvent } from '@/types/report';

type StatusBadgeKey = 'confirmed' | 'provisional' | 'conflicting' | 'unknown_time';

const STATUS_BADGE: Record<StatusBadgeKey, { label: string; className: string }> = {
  confirmed: {
    label: 'confirmed',
    className: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  },
  provisional: {
    label: 'provisional',
    className: 'border-amber-300 bg-amber-50 text-amber-900',
  },
  conflicting: {
    label: 'conflicting',
    className: 'border-red-300 bg-red-50 text-red-900',
  },
  unknown_time: {
    label: 'unknown_time',
    className: 'border-line bg-base-2 text-ink-3',
  },
};

function badgeFor(event: TimelineEvent, forceUnknownTime = false): StatusBadgeKey {
  if (event.confirmationStatus === 'conflicting') return 'conflicting';
  if (forceUnknownTime || event.precision === 'unknown') return 'unknown_time';
  if (event.confirmationStatus === 'confirmed') return 'confirmed';
  return 'provisional';
}

function formatWhen(event: TimelineEvent): string {
  const parts: string[] = [];
  if (event.occurredDate) parts.push(event.occurredDate);
  if (event.occurredTime) parts.push(event.occurredTime);
  if (parts.length > 0) {
    return event.timezone ? `${parts.join(' ')} (${event.timezone})` : parts.join(' ');
  }
  if (event.timeDescription) return event.timeDescription;
  if (event.originalExpression) return event.originalExpression;
  return 'Time unknown';
}

function TimelineItem({
  event,
  forceUnknownTime = false,
  onSelectReference,
}: {
  event: TimelineEvent;
  forceUnknownTime?: boolean;
  onSelectReference?: (referenceCode: string) => void;
}) {
  const badge = STATUS_BADGE[badgeFor(event, forceUnknownTime)];
  const isApprox =
    event.uncertain ||
    event.precision === 'approximate_datetime' ||
    event.precision === 'approximate_date' ||
    event.precision === 'date_range' ||
    event.precision === 'relative_sequence';

  return (
    <li className="relative pl-6 pb-4 last:pb-0">
      <span
        aria-hidden="true"
        className="absolute left-0 top-1.5 size-2.5 rounded-full border-2 border-ink-2 bg-white"
      />
      <div className="rounded-lg border border-line bg-white p-3 text-[12px] space-y-1.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="inline-flex items-center gap-1 font-mono text-[11px] font-medium text-ink">
              <Clock className="size-3 text-ink-3" aria-hidden="true" />
              {formatWhen(event)}
            </span>
            {isApprox ? (
              <span className="rounded border border-line bg-base-2 px-1.5 py-0.5 text-[10px] text-ink-3">
                {event.precision.replace(/_/g, ' ')}
              </span>
            ) : null}
          </div>
          <span
            className={cn(
              'inline-flex rounded border px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wide',
              badge.className,
            )}
          >
            {badge.label}
          </span>
        </div>

        <p className="font-medium text-ink">{event.title}</p>
        <p className="text-ink-2 leading-relaxed whitespace-pre-line">{event.description}</p>

        {event.originalExpression && event.occurredDate ? (
          <p className="text-[11px] text-ink-3">Reported as: “{event.originalExpression}”</p>
        ) : null}

        <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-ink-3">
          {event.amount ? (
            <span>
              Amount: {event.amount.currency} {event.amount.amount}
            </span>
          ) : null}
          {event.platform ? <span>Platform: {event.platform}</span> : null}
          {event.evidenceReferences && event.evidenceReferences.length > 0 ? (
            <span className="inline-flex flex-wrap items-center gap-1">
              {event.evidenceReferences.map((ref) =>
                onSelectReference ? (
                  <button
                    key={ref}
                    type="button"
                    onClick={() => onSelectReference(ref)}
                    className="rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-900 hover:bg-slate-200"
                  >
                    {ref}
                  </button>
                ) : (
                  <span
                    key={ref}
                    className="rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-900"
                  >
                    {ref}
                  </span>
                ),
              )}
            </span>
          ) : event.evidenceId ? (
            <span className="font-mono text-[10.5px]">Evidence: {event.evidenceId}</span>
          ) : null}
        </div>

        {event.conflictReason ? (
          <p className="flex items-start gap-1.5 rounded border border-red-200 bg-red-50/70 px-2 py-1 text-[11px] text-red-900">
            <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
            <span>{event.conflictReason}</span>
          </p>
        ) : null}
      </div>
    </li>
  );
}

export function TimelineList({
  timeline,
  loading,
  error,
  onRefresh,
  onSelectReference,
}: {
  timeline: IncidentTimeline | null | undefined;
  loading?: boolean;
  error?: string | null;
  onRefresh?: () => void;
  onSelectReference?: (referenceCode: string) => void;
}) {
  if (loading) {
    return (
      <p role="status" className="text-[12px] text-ink-3">
        Building incident timeline…
      </p>
    );
  }

  if (error) {
    return (
      <Alert tone="danger" title="Could not load timeline">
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

  if (!timeline) {
    return <p className="text-[12px] text-ink-3">No timeline events recorded yet.</p>;
  }

  const isEmpty =
    timeline.events.length === 0 &&
    timeline.undatedEvents.length === 0 &&
    timeline.uncertainOrderEvents.length === 0;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[11px] text-ink-3">
          Extraction: {timeline.extractionMethod === 'ollama_assisted' ? 'AI-assisted + deterministic' : 'Deterministic'}
          {' · '}Revision {timeline.sourceRevision}
        </p>
        {onRefresh ? (
          <Button
            size="sm"
            variant="ghost"
            onClick={onRefresh}
            icon={<RefreshCw className="size-3.5" />}
          >
            Refresh timeline
          </Button>
        ) : null}
      </div>

      {isEmpty ? (
        <p className="text-[12px] text-ink-3">No timeline events recorded yet.</p>
      ) : null}

      {timeline.events.length > 0 ? (
        <ol
          aria-label="Chronological incident events"
          className="relative border-l border-line ml-1 space-y-1"
        >
          {timeline.events.map((event) => (
            <TimelineItem
              key={event.eventId}
              event={event}
              onSelectReference={onSelectReference}
            />
          ))}
        </ol>
      ) : null}

      {timeline.uncertainOrderEvents.length > 0 ? (
        <div className="space-y-2">
          <h3 className="text-[10.5px] font-semibold tracking-[0.12em] text-amber-900 uppercase">
            Uncertain order or approximate timing
          </h3>
          <ol className="relative border-l border-amber-300 ml-1 space-y-1">
            {timeline.uncertainOrderEvents.map((event) => (
              <TimelineItem
                key={event.eventId}
                event={event}
                onSelectReference={onSelectReference}
              />
            ))}
          </ol>
        </div>
      ) : null}

      {timeline.undatedEvents.length > 0 ? (
        <div className="space-y-2">
          <h3 className="text-[10.5px] font-semibold tracking-[0.12em] text-ink-3 uppercase">
            Unknown time / undated events
          </h3>
          <ol className="relative border-l border-dashed border-line ml-1 space-y-1">
            {timeline.undatedEvents.map((event) => (
              <TimelineItem
                key={event.eventId}
                event={event}
                forceUnknownTime
                onSelectReference={onSelectReference}
              />
            ))}
          </ol>
        </div>
      ) : null}

      {timeline.conflicts.length > 0 || timeline.missingTemporalInfo.length > 0 ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50/50 p-3 text-[12px] space-y-1.5">
          {timeline.conflicts.length > 0 ? (
            <div>
              <strong className="text-ink">Timeline conflicts:</strong>
              <ul className="mt-1 list-disc pl-4 space-y-0.5 text-amber-950">
                {timeline.conflicts.map((c, idx) => (
                  <li key={`${c.field}-${idx}`}>
                    {c.field}: {c.reason}
                    {c.values.length > 0 ? ` (${c.values.join(' vs ')})` : ''}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
          {timeline.missingTemporalInfo.length > 0 ? (
            <p className="text-ink-2">
              <strong className="text-ink">Missing date/time details:</strong>{' '}
              {timeline.missingTemporalInfo.join(', ')}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
