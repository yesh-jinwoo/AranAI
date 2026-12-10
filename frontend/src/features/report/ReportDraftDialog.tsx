import { useState } from 'react';
import { createPortal } from 'react-dom';
import { AlertTriangle, RefreshCw, ShieldAlert } from 'lucide-react';
import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { EvidenceSummaryPanel } from './EvidenceSummaryPanel';
import { TimelineList } from './TimelineList';
import { useFocusTrap } from '@/hooks/useFocusTrap';
import { formatDateTime } from '@/lib/format';
import type { GenerationMethod, ReportDraft, SupportedLanguage } from '@/types/report';

const METHOD_LABELS: Record<GenerationMethod, string> = {
  ollama: 'Local AI (Ollama)',
  deterministic: 'Deterministic template',
  fallback_timeout: 'Deterministic fallback (AI timed out)',
  fallback_validation: 'Deterministic fallback (validation)',
  fallback_unavailable: 'Deterministic fallback (AI unavailable)',
  fallback_busy: 'Deterministic fallback (AI busy)',
  fallback_language: 'Deterministic fallback (language)',
};

const LANGUAGE_LABELS: Record<SupportedLanguage, string> = {
  en: 'English',
  ta: 'Tamil',
  'ta-Latn': 'Tanglish',
};

function formatMoney(money: { amount: string; currency: string }): string {
  return `${money.currency} ${money.amount}`;
}

export function ReportDraftDialog({
  draft,
  open,
  currentRevision,
  regenerating,
  error,
  onClose,
  onRegenerate,
}: {
  draft: ReportDraft | null;
  open: boolean;
  currentRevision?: number;
  regenerating?: boolean;
  error?: string | null;
  onClose: () => void;
  onRegenerate: () => void;
}) {
  const [selectedRef, setSelectedRef] = useState<string | null>(null);
  const ref = useFocusTrap<HTMLDivElement>(open && !!draft, onClose);
  if (!open || !draft) return null;

  const isStale = draft.stale || (currentRevision !== undefined && draft.metadata.sourceRevision !== currentRevision);
  const { missingAndConflicts: mc, financialInformation: fin, structuredDetails: details } = draft;
  const hasMissing =
    mc.essentialMissing.length > 0 ||
    mc.optionalMissing.length > 0 ||
    mc.unknown.length > 0 ||
    mc.skipped.length > 0 ||
    mc.unconfirmed.length > 0;
  const hasConflicts = mc.conflicts.length > 0 || fin.hasAmountConflict;

  return createPortal(
    <div
      ref={ref}
      role="dialog"
      aria-modal="true"
      aria-label="Draft report preview"
      tabIndex={-1}
      className="fixed inset-0 z-[75] flex flex-col bg-base-2"
    >
      <header className="flex flex-wrap items-center gap-2 border-b border-line bg-white px-4 py-3">
        <span className="inline-flex items-center rounded border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold tracking-wide text-amber-900 uppercase">
          Draft
        </span>
        <strong className="mr-auto text-[14px] text-ink">{draft.title}</strong>
        <Button
          variant="secondary"
          size="sm"
          loading={regenerating}
          onClick={onRegenerate}
          icon={<RefreshCw className="size-3.5" />}
        >
          Regenerate draft
        </Button>
        <Button variant="secondary" size="sm" disabled={regenerating} onClick={onClose}>
          Close
        </Button>
      </header>

      <main className="min-h-0 flex-1 overflow-auto px-4 py-5">
        <div className="mx-auto max-w-[820px] space-y-4">
          {error ? (
            <Alert tone="danger" title="Could not update draft">
              <p>{error}</p>
            </Alert>
          ) : null}

          {isStale ? (
            <Alert tone="warning" title="Incident details changed">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p>
                  This draft was generated from revision {draft.metadata.sourceRevision}. Regenerate it to reflect your latest corrections or evidence.
                </p>
                <Button size="sm" loading={regenerating} onClick={onRegenerate}>
                  Regenerate now
                </Button>
              </div>
            </Alert>
          ) : null}

          <section className="rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-[12px] text-amber-950">
            <p className="flex items-start gap-2 font-medium">
              <ShieldAlert className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <span>{draft.disclaimer}</span>
            </p>
          </section>

          <article className="rounded-card border border-line bg-white p-6 shadow-sm space-y-5">
            <header className="border-b border-line pb-4 flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-[10px] font-semibold tracking-[0.16em] text-ink-3 uppercase">
                  Draft Incident Report · Not Submitted
                </p>
                <h1 className="mt-1 text-[20px] font-semibold text-ink">{draft.title}</h1>
                <p className="mt-1 text-[12px] text-ink-2">{draft.classification.uncertaintyWording}</p>
              </div>
              <div className="text-right text-[11px] text-ink-3 space-y-0.5">
                <p>
                  <span className="font-medium text-ink">Method:</span>{' '}
                  {METHOD_LABELS[draft.metadata.generationMethod]}
                </p>
                <p>
                  <span className="font-medium text-ink">Language:</span>{' '}
                  {LANGUAGE_LABELS[draft.metadata.language]}
                </p>
                <p>Generated {formatDateTime(draft.metadata.generatedAt)}</p>
                <p className="font-mono text-[10px]">Revision {draft.metadata.sourceRevision}</p>
              </div>
            </header>

            {draft.metadata.fallbackReason ? (
              <p className="rounded border border-line bg-base-2 px-3 py-2 text-[11.5px] text-ink-2">
                Fallback note: {draft.metadata.fallbackReason}
              </p>
            ) : null}

            <section>
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Executive summary
              </h2>
              <p className="mt-1.5 text-[13px] leading-relaxed text-ink whitespace-pre-line">
                {draft.executiveSummary}
              </p>
            </section>

            <section>
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Detailed narrative
              </h2>
              <p className="mt-1.5 text-[13px] leading-relaxed text-ink whitespace-pre-line">
                {draft.detailedNarrative}
              </p>
            </section>

            <section>
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Structured details
              </h2>
              <dl className="mt-2 divide-y divide-line border-y border-line text-[12.5px]">
                <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                  <dt className="text-ink-3">Classification</dt>
                  <dd className="text-ink">
                    {draft.classification.categoryLabel ?? draft.classification.suggestedLabel ?? 'Unclassified'} ({draft.classification.confirmationStatus})
                  </dd>
                </div>
                <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                  <dt className="text-ink-3">Date / Time</dt>
                  <dd className="text-ink">
                    {details.occurredAt ?? 'Unspecified'}
                    {details.timeApprox ? ` · ${details.timeApprox}` : ''}
                    {details.occurredAtPrecision ? ` (${details.occurredAtPrecision})` : ''}
                  </dd>
                </div>
                <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                  <dt className="text-ink-3">Platform</dt>
                  <dd className="text-ink">{details.platform ?? 'Unspecified'}</dd>
                </div>
                {details.timeline ? (
                  <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                    <dt className="text-ink-3">Timeline</dt>
                    <dd className="text-ink whitespace-pre-line">{details.timeline}</dd>
                  </div>
                ) : null}
              </dl>
            </section>

            {draft.timeline ? (
              <section>
                <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                  Incident timeline
                </h2>
                <div className="mt-2">
                  <TimelineList
                    timeline={draft.timeline}
                    onSelectReference={(code) => setSelectedRef(code)}
                  />
                </div>
              </section>
            ) : null}

            {draft.evidenceSummary ? (
              <section>
                <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                  Evidence summary
                </h2>
                <div className="mt-2">
                  <EvidenceSummaryPanel
                    summary={draft.evidenceSummary}
                    selectedReferenceCode={selectedRef}
                    onSelectReference={(code) => setSelectedRef(code)}
                  />
                </div>
              </section>
            ) : null}

            <section>
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Financial information
              </h2>
              <dl className="mt-2 divide-y divide-line border-y border-line text-[12.5px]">
                <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                  <dt className="text-ink-3">Reported loss</dt>
                  <dd className="text-ink">
                    {fin.reportedLoss ? formatMoney(fin.reportedLoss) : 'None recorded'}
                    {fin.reportedLossOrigin ? ` (${fin.reportedLossOrigin})` : ''}
                  </dd>
                </div>
                <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                  <dt className="text-ink-3">Confirmed evidence amounts</dt>
                  <dd className="text-ink">
                    {fin.confirmedTransactionAmounts.length === 0 ? (
                      'None'
                    ) : (
                      <ul className="space-y-1">
                        {fin.confirmedTransactionAmounts.map((entry, idx) => (
                          <li key={`${entry.evidenceId}-${idx}`}>
                            {formatMoney(entry.amount)}
                            {entry.page ? ` (page ${entry.page})` : ''}
                          </li>
                        ))}
                      </ul>
                    )}
                  </dd>
                </div>
              </dl>
              {fin.hasAmountConflict || fin.conflictNote ? (
                <p className="mt-2 flex items-start gap-2 rounded border border-amber-300 bg-amber-50 p-2.5 text-[12px] text-amber-950">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                  <span>{fin.conflictNote ?? 'Reported loss differs from confirmed transaction amount in evidence.'}</span>
                </p>
              ) : null}
            </section>

            {draft.preliminaryEvidenceReferences.length > 0 ? (
              <section>
                <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                  Preliminary evidence references
                </h2>
                <ul className="mt-2 space-y-2 text-[12px]">
                  {draft.preliminaryEvidenceReferences.map((ev) => (
                    <li key={ev.attachmentId} className="rounded border border-line bg-base-2/60 p-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-[11px] text-ink">{ev.attachmentId}</span>
                        <span className="text-ink-3">
                          {ev.mimeType} · {ev.confirmationStatus}
                          {ev.pendingCount > 0 ? ` (${ev.pendingCount} pending review)` : ''}
                        </span>
                      </div>
                      {ev.confirmedFields.length > 0 ? (
                        <ul className="mt-1.5 space-y-0.5 text-ink-2">
                          {ev.confirmedFields.map((f, i) => (
                            <li key={`${f.key}-${i}`}>
                              {f.key}: {typeof f.value === 'string' ? f.value : formatMoney(f.value)}
                            </li>
                          ))}
                        </ul>
                      ) : null}
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}

            <section className="grid gap-4 sm:grid-cols-2">
              <div>
                <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                  Actions already taken
                </h2>
                {draft.actionsTaken.length === 0 ? (
                  <p className="mt-1.5 text-[12px] text-ink-3">None recorded yet.</p>
                ) : (
                  <ul className="mt-1.5 list-disc pl-4 space-y-1 text-[12.5px] text-ink">
                    {draft.actionsTaken.map((act) => (
                      <li key={act}>{act}</li>
                    ))}
                  </ul>
                )}
              </div>

              <div>
                <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                  Recommended next actions
                </h2>
                {draft.recommendedNextActions.length === 0 ? (
                  <p className="mt-1.5 text-[12px] text-ink-3">No additional actions listed.</p>
                ) : (
                  <ol className="mt-1.5 list-decimal pl-4 space-y-1 text-[12.5px] text-ink">
                    {draft.recommendedNextActions.map((rec, i) => (
                      <li key={`${rec.action}-${i}`}>
                        {rec.priority === 'urgent' ? (
                          <span className="mr-1.5 font-semibold text-red-700 uppercase text-[10px]">[Urgent]</span>
                        ) : null}
                        {rec.action}
                      </li>
                    ))}
                  </ol>
                )}
              </div>
            </section>

            {hasMissing || hasConflicts || mc.uncertaintyNotes.length > 0 || mc.followUpQuestions.length > 0 ? (
              <section className="rounded-lg border border-amber-200 bg-amber-50/50 p-3.5 space-y-2 text-[12px]">
                <h2 className="text-[11px] font-semibold tracking-[0.14em] text-amber-900 uppercase">
                  Missing information & conflicts
                </h2>
                {mc.essentialMissing.length > 0 ? (
                  <p><strong className="text-ink">Essential missing:</strong> {mc.essentialMissing.join(', ')}</p>
                ) : null}
                {mc.optionalMissing.length > 0 ? (
                  <p><strong className="text-ink">Optional missing:</strong> {mc.optionalMissing.join(', ')}</p>
                ) : null}
                {mc.unconfirmed.length > 0 ? (
                  <p><strong className="text-ink">Unconfirmed:</strong> {mc.unconfirmed.join(', ')}</p>
                ) : null}
                {mc.unknown.length > 0 ? (
                  <p><strong className="text-ink">Marked unknown:</strong> {mc.unknown.join(', ')}</p>
                ) : null}
                {mc.conflicts.length > 0 ? (
                  <div>
                    <strong className="text-ink">Conflicts:</strong>
                    <ul className="mt-1 list-disc pl-4 space-y-0.5">
                      {mc.conflicts.map((c, idx) => (
                        <li key={`${c.field}-${idx}`}>
                          {c.field} vs {c.evidenceField}: {c.reason}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {mc.uncertaintyNotes.length > 0 ? (
                  <ul className="list-disc pl-4 space-y-0.5 text-ink-2">
                    {mc.uncertaintyNotes.map((n, i) => (
                      <li key={i}>{n}</li>
                    ))}
                  </ul>
                ) : null}
                {mc.followUpQuestions.length > 0 ? (
                  <div>
                    <strong className="text-ink">Helpful follow-up questions:</strong>
                    <ul className="mt-1 list-disc pl-4 space-y-0.5">
                      {mc.followUpQuestions.map((q, i) => (
                        <li key={i}>{q}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </section>
            ) : null}

            {draft.officialReferences.length > 0 ? (
              <section>
                <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                  Official references
                </h2>
                <ul className="mt-1.5 space-y-1 text-[12px] text-ink-2">
                  {draft.officialReferences.map((refItem) => (
                    <li key={`${refItem.sourceId}-${refItem.sectionId}`}>
                      <span className="font-medium text-ink">{refItem.title}</span> — {refItem.publisher} ({refItem.url})
                    </li>
                  ))}
                </ul>
              </section>
            ) : null}
          </article>
        </div>
      </main>
    </div>,
    document.body,
  );
}
