import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { AlertTriangle, CheckCircle2, Download, Pencil, RefreshCw, ShieldAlert, Trash2 } from 'lucide-react';
import { Alert } from '@/components/ui/Alert';
import { Button } from '@/components/ui/Button';
import { EvidenceSummaryPanel } from './EvidenceSummaryPanel';
import { TimelineList } from './TimelineList';
import { useFocusTrap } from '@/hooks/useFocusTrap';
import { ApiError, toUserMessage } from '@/lib/errors';
import { formatDateTime } from '@/lib/format';
import { reportService } from '@/services/reportService';
import type {
  EditableNarrativePatch,
  StructuredFactPatch,
  ReportLifecycleState,
  ReportReviewResponse,
  SupportedLanguage,
} from '@/types/report';

const SECTIONS = [
  { id: 'sec-summary', label: 'Summary' },
  { id: 'sec-details', label: 'Details' },
  { id: 'sec-financial', label: 'Financial' },
  { id: 'sec-timeline', label: 'Timeline' },
  { id: 'sec-evidence', label: 'Evidence' },
  { id: 'sec-actions', label: 'Actions' },
  { id: 'sec-guidance', label: 'Guidance' },
  { id: 'sec-approval', label: 'Review & Approval' },
] as const;

const STATE_BADGES: Record<ReportLifecycleState, { label: string; className: string }> = {
  not_generated: { label: 'Not generated', className: 'border-line bg-base-2 text-ink-3' },
  draft: { label: 'Draft', className: 'border-amber-300 bg-amber-50 text-amber-900' },
  review_required: {
    label: 'Review required',
    className: 'border-amber-300 bg-amber-50 text-amber-900',
  },
  editing: { label: 'Editing (unsaved)', className: 'border-cyan/40 bg-cyan/10 text-ink' },
  validation_failed: {
    label: 'Validation failed',
    className: 'border-red-300 bg-red-50 text-red-900',
  },
  stale: { label: 'Stale', className: 'border-amber-400 bg-amber-100 text-amber-950' },
  approved: {
    label: 'Approved',
    className: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  },
  superseded: { label: 'Superseded', className: 'border-line bg-base-2 text-ink-3' },
};

interface EditFormState {
  title: string;
  executiveSummary: string;
  detailedNarrative: string;
  uncertaintyNotes: string;
  language: SupportedLanguage;
  description: string;
  occurredAt: string;
  platform: string;
  financialLossAmount: string;
  actionsTakenText: string;
}

function formFromReview(review: ReportReviewResponse): EditFormState {
  const c = review.content;
  return {
    title: c.title,
    executiveSummary: c.executiveSummary,
    detailedNarrative: c.detailedNarrative,
    uncertaintyNotes: c.missingAndConflicts.uncertaintyNotes.join('\n'),
    language: review.language,
    description: c.structuredDetails.description ?? '',
    occurredAt: c.structuredDetails.occurredAt ?? '',
    platform: c.structuredDetails.platform ?? '',
    financialLossAmount: c.financialInformation.reportedLoss?.amount ?? '',
    actionsTakenText: c.actionsTaken.join('\n'),
  };
}

export function ReportReviewDialog({
  review,
  open,
  currentIncidentVersion,
  onClose,
  onChange,
  onIncidentChanged,
  onDeleted,
}: {
  review: ReportReviewResponse | null;
  open: boolean;
  currentIncidentVersion: number;
  onClose: () => void;
  onChange: (next: ReportReviewResponse) => void;
  onIncidentChanged?: () => Promise<void> | void;
  onDeleted?: () => Promise<void> | void;
}) {
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<EditFormState | null>(null);
  const [busy, setBusy] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirmOverwrite, setConfirmOverwrite] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [ackReview, setAckReview] = useState(false);
  const [ackConflicts, setAckConflicts] = useState(false);
  const [selectedRef, setSelectedRef] = useState<string | null>(null);

  useEffect(() => {
    if (!review) return;
    if (!editing) {
      setForm(formFromReview(review));
    }
    setAckReview(false);
    setAckConflicts(false);
    setConfirmOverwrite(false);
    setConfirmDelete(false);
  }, [review?.reportId, review?.reportRevision, editing]);

  const handleClose = () => {
    if (busy) return;
    if (editing && !window.confirm('Discard unsaved edits?')) return;
    setEditing(false);
    setError(null);
    setNotice(null);
    onClose();
  };

  const ref = useFocusTrap<HTMLDivElement>(open && !!review, handleClose);
  if (!open || !review) return null;

  const current = review;
  const draft = current.content;
  const isStale = current.stale || current.sourceIncidentRevision !== currentIncidentVersion;
  const displayState: ReportLifecycleState = editing
    ? 'editing'
    : isStale
      ? 'stale'
      : current.lifecycleState;
  const badge = STATE_BADGES[displayState];

  async function handleSave() {
    if (!form || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const lossNum = form.financialLossAmount.trim()
        ? Number(form.financialLossAmount.trim())
        : null;
      if (lossNum !== null && (Number.isNaN(lossNum) || lossNum < 0)) {
        setError('Reported loss must be a valid non-negative number.');
        setBusy(false);
        return;
      }
      const actions = form.actionsTakenText
        .split('\n')
        .map((s) => s.trim())
        .filter(Boolean);

      const original = formFromReview(current);
      const narrative: EditableNarrativePatch = {};
      for (const key of ['title', 'executiveSummary', 'detailedNarrative', 'uncertaintyNotes'] as const) {
        if (form[key] !== original[key]) narrative[key] = form[key];
      }
      const facts: StructuredFactPatch = {};
      for (const key of ['description', 'occurredAt', 'platform'] as const) {
        if (form[key] !== original[key]) facts[key] = form[key].trim() || null;
      }
      if (form.financialLossAmount !== original.financialLossAmount) {
        facts.financialLoss = lossNum === null ? null : { amount: lossNum, currency: 'INR' };
      }
      if (form.actionsTakenText !== original.actionsTakenText) facts.actionsTaken = actions;
      const changedFacts = Object.keys(facts).length > 0;
      const changedNarrative = Object.keys(narrative).length > 0;
      if (!changedFacts && !changedNarrative) {
        setEditing(false);
        return;
      }
      const updated = await reportService.updateReview(current.incidentId, current.reportId, {
        expectedReportRevision: current.reportRevision,
        expectedIncidentRevision: current.sourceIncidentRevision,
        ...(changedNarrative && { narrative }),
        ...(changedFacts && { facts }),
      });
      onChange(updated);
      setEditing(false);
      setNotice('Changes saved and validated.');
      await onIncidentChanged?.();
    } catch (cause) {
      setError(toUserMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  async function handleRegenerate(overwrite = false) {
    if (busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await reportService.regenerateReview(current.incidentId, current.reportId, {
        expectedReportRevision: current.reportRevision,
        sections: ['all'],
        overwriteManualEdits: overwrite,
        language: form?.language ?? current.language,
      });
      onChange(updated);
      setEditing(false);
      setConfirmOverwrite(false);
      setNotice('Report regenerated from latest incident details.');
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 409 && current.manualEdits.length > 0 && !overwrite) {
        setConfirmOverwrite(true);
        setError('You have manual narrative edits. Confirm overwrite to regenerate edited sections.');
      } else {
        setError(toUserMessage(cause));
      }
    } finally {
      setBusy(false);
    }
  }

  async function handleApprove() {
    if (busy || editing || isStale || !current.validation.approvalEligible) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const approved = await reportService.approveReview(current.incidentId, current.reportId, {
        expectedReportRevision: current.reportRevision,
        expectedIncidentRevision: current.sourceIncidentRevision,
        acknowledgeReview: ackReview,
        acknowledgeConflicts: ackConflicts,
      });
      onChange(approved);
      setNotice('Report approved. Integrity snapshot recorded.');
    } catch (cause) {
      setError(toUserMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  const canApprove =
    !editing &&
    !isStale &&
    current.lifecycleState !== 'approved' &&
    current.validation.approvalEligible &&
    ackReview &&
    (!current.validation.conflictsRemaining || ackConflicts);

  const canDownloadPdf =
    Boolean(current.exportEligible ?? (current.lifecycleState === 'approved' && !current.stale)) &&
    !isStale &&
    !editing;

  async function handleDeleteReport() {
    if (busy || downloading) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await reportService.deleteReview(current.incidentId, current.reportId);
      setConfirmDelete(false);
      await onDeleted?.();
      onClose();
    } catch (cause) {
      setError(toUserMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  async function handleDownloadPdf() {
    if (!canDownloadPdf || busy || downloading) return;
    setDownloading(true);
    setError(null);
    setNotice(null);
    try {
      const res = await reportService.downloadReportPdf(current.incidentId, current.reportId);
      setNotice(`Downloaded ${res.filename}.`);
    } catch (cause) {
      setError(toUserMessage(cause));
    } finally {
      setDownloading(false);
    }
  }

  return createPortal(
    <div
      ref={ref}
      role="dialog"
      aria-modal="true"
      aria-label="Interactive report review"
      tabIndex={-1}
      className="fixed inset-0 z-[75] flex flex-col bg-base-2"
    >
      <header className="flex flex-wrap items-center gap-2 border-b border-line bg-white px-4 py-3">
        <span
          className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-semibold tracking-wide uppercase ${badge.className}`}
        >
          {badge.label}
        </span>
        {current.reportReference ? (
          <span className="font-mono text-[11px] text-ink-3">{current.reportReference}</span>
        ) : null}
        <strong className="mr-auto text-[14px] text-ink truncate">{draft.title}</strong>

        {editing ? (
          <>
            <Button size="sm" loading={busy} onClick={() => void handleSave()}>
              Save changes
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy}
              onClick={() => {
                setForm(formFromReview(current));
                setEditing(false);
                setError(null);
              }}
            >
              Cancel changes
            </Button>
          </>
        ) : (
          <>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy}
              icon={<Pencil className="size-3.5" />}
              onClick={() => {
                setForm(formFromReview(current));
                setEditing(true);
                setError(null);
                setNotice(null);
              }}
            >
              Edit report
            </Button>
            <Button
              size="sm"
              variant="secondary"
              loading={busy}
              icon={<RefreshCw className="size-3.5" />}
              onClick={() => void handleRegenerate(false)}
            >
              Regenerate
            </Button>
            <Button
              size="sm"
              disabled={!canDownloadPdf || busy}
              loading={downloading}
              icon={<Download className="size-3.5" />}
              onClick={() => void handleDownloadPdf()}
            >
              Download PDF
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy || downloading}
              icon={<Trash2 className="size-3.5" />}
              onClick={() => setConfirmDelete(true)}
            >
              Delete report
            </Button>
          </>
        )}
        <Button size="sm" variant="secondary" disabled={busy} onClick={handleClose}>
          Close
        </Button>
      </header>

      <nav
        aria-label="Report sections"
        className="flex items-center gap-1.5 overflow-x-auto border-b border-line bg-white px-4 py-2 text-[11.5px]"
      >
        {SECTIONS.map((s) => (
          <a
            key={s.id}
            href={`#${s.id}`}
            className="shrink-0 rounded-md px-2.5 py-1 text-ink-2 hover:bg-base-2 hover:text-ink"
          >
            {s.label}
          </a>
        ))}
      </nav>

      <main className="min-h-0 flex-1 overflow-auto px-4 py-5">
        <div className="mx-auto max-w-[820px] space-y-4">
          {error ? (
            <Alert tone="danger" title="Action could not be completed">
              <div className="space-y-2">
                <p>{error}</p>
                {confirmOverwrite ? (
                  <Button size="sm" loading={busy} onClick={() => void handleRegenerate(true)}>
                    Overwrite manual edits and regenerate
                  </Button>
                ) : null}
              </div>
            </Alert>
          ) : null}

          {notice ? (
            <p role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-[12px] text-emerald-950">
              {notice}
            </p>
          ) : null}

          {confirmDelete ? (
            <Alert tone="danger" title="Delete persisted report?">
              <div className="space-y-2">
                <p>
                  This will permanently delete persisted report{' '}
                  <span className="font-mono font-medium">
                    {current.reportReference ?? current.reportId}
                  </span>{' '}
                  (v{current.reportRevision}). Your incident conversation and uploaded evidence remain
                  available, and you can generate a new report later. Any PDFs already downloaded to
                  your device will remain on your device.
                </p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    size="sm"
                    variant="danger"
                    loading={busy}
                    onClick={() => void handleDeleteReport()}
                  >
                    Confirm delete report
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={busy}
                    onClick={() => setConfirmDelete(false)}
                  >
                    Keep report
                  </Button>
                </div>
              </div>
            </Alert>
          ) : null}

          {editing ? (
            <Alert tone="warning" title="Unsaved changes">
              <p>Save or cancel your edits before approving this report.</p>
            </Alert>
          ) : null}

          {isStale ? (
            <Alert tone="warning" title="Report is stale">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p>
                  {current.stalenessReasons.length > 0
                    ? current.stalenessReasons.join(' ')
                    : 'Incident details or evidence changed since this review was generated.'}
                </p>
                <Button size="sm" loading={busy} onClick={() => void handleRegenerate(false)}>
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

          <article className="rounded-card border border-line bg-white p-6 shadow-sm space-y-6">
            <section id="sec-summary" className="space-y-3 border-b border-line pb-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-[10px] font-semibold tracking-[0.16em] text-ink-3 uppercase">
                    Report Revision {current.reportRevision} · Incident Revision {current.sourceIncidentRevision}
                  </p>
                  <h1 className="mt-1 text-[20px] font-semibold text-ink">{draft.title}</h1>
                </div>
                <span className="text-[11px] text-ink-3">
                  Updated {formatDateTime(current.updatedAt)}
                </span>
              </div>

              {editing && form ? (
                <div className="space-y-3 rounded-lg border border-line bg-base-2/40 p-3.5 text-[12.5px]">
                  <label className="block">
                    <span className="font-medium text-ink">Report title</span>
                    <input
                      type="text"
                      value={form.title}
                      onChange={(e) => setForm({ ...form, title: e.target.value })}
                      className="mt-1 block w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                    />
                  </label>
                  <label className="block">
                    <span className="font-medium text-ink">Executive summary</span>
                    <textarea
                      rows={3}
                      value={form.executiveSummary}
                      onChange={(e) => setForm({ ...form, executiveSummary: e.target.value })}
                      className="mt-1 block w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                    />
                  </label>
                  <label className="block">
                    <span className="font-medium text-ink">Detailed narrative</span>
                    <textarea
                      rows={5}
                      value={form.detailedNarrative}
                      onChange={(e) => setForm({ ...form, detailedNarrative: e.target.value })}
                      className="mt-1 block w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                    />
                  </label>
                  <label className="block">
                    <span className="font-medium text-ink">Uncertainty notes</span>
                    <textarea
                      rows={2}
                      value={form.uncertaintyNotes}
                      onChange={(e) => setForm({ ...form, uncertaintyNotes: e.target.value })}
                      className="mt-1 block w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                    />
                  </label>
                </div>
              ) : (
                <>
                  <div>
                    <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                      Executive summary
                    </h2>
                    <p className="mt-1 text-[13px] leading-relaxed text-ink whitespace-pre-line">
                      {draft.executiveSummary}
                    </p>
                  </div>
                  <div>
                    <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                      Detailed narrative
                    </h2>
                    <p className="mt-1 text-[13px] leading-relaxed text-ink whitespace-pre-line">
                      {draft.detailedNarrative}
                    </p>
                  </div>
                </>
              )}
            </section>

            <section id="sec-details" className="space-y-2">
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Structured details
              </h2>
              {editing && form ? (
                <div className="grid gap-3 sm:grid-cols-2 rounded-lg border border-line bg-base-2/40 p-3.5 text-[12.5px]">
                  <label className="block sm:col-span-2">
                    <span className="font-medium text-ink">Incident description</span>
                    <textarea
                      rows={3}
                      value={form.description}
                      onChange={(e) => setForm({ ...form, description: e.target.value })}
                      className="mt-1 block w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                    />
                  </label>
                  <label className="block">
                    <span className="font-medium text-ink">Occurred date (YYYY-MM-DD)</span>
                    <input
                      type="text"
                      value={form.occurredAt}
                      onChange={(e) => setForm({ ...form, occurredAt: e.target.value })}
                      className="mt-1 block w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                    />
                  </label>
                  <label className="block">
                    <span className="font-medium text-ink">Platform</span>
                    <input
                      type="text"
                      value={form.platform}
                      onChange={(e) => setForm({ ...form, platform: e.target.value })}
                      className="mt-1 block w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                    />
                  </label>
                </div>
              ) : (
                <dl className="divide-y divide-line border-y border-line text-[12.5px]">
                  <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                    <dt className="text-ink-3">Classification</dt>
                    <dd className="text-ink">
                      {draft.classification.categoryLabel ?? draft.classification.suggestedLabel ?? 'Unclassified'} ({draft.classification.confirmationStatus})
                    </dd>
                  </div>
                  <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                    <dt className="text-ink-3">Date / Time</dt>
                    <dd className="text-ink">
                      {draft.structuredDetails.occurredAt ?? 'Unspecified'}
                      {draft.structuredDetails.timeApprox ? ` · ${draft.structuredDetails.timeApprox}` : ''}
                    </dd>
                  </div>
                  <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                    <dt className="text-ink-3">Platform</dt>
                    <dd className="text-ink">{draft.structuredDetails.platform ?? 'Unspecified'}</dd>
                  </div>
                </dl>
              )}
            </section>

            <section id="sec-financial" className="space-y-2">
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Financial information
              </h2>
              {editing && form ? (
                <div className="rounded-lg border border-line bg-base-2/40 p-3.5 text-[12.5px]">
                  <label className="block max-w-xs">
                    <span className="font-medium text-ink">Reported loss (INR)</span>
                    <input
                      type="text"
                      value={form.financialLossAmount}
                      onChange={(e) => setForm({ ...form, financialLossAmount: e.target.value })}
                      placeholder="e.g. 4200.00"
                      className="mt-1 block w-full rounded border border-line bg-white px-2.5 py-1.5 text-ink"
                    />
                  </label>
                </div>
              ) : (
                <dl className="divide-y divide-line border-y border-line text-[12.5px]">
                  <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                    <dt className="text-ink-3">Reported loss</dt>
                    <dd className="text-ink">
                      {draft.financialInformation.reportedLoss
                        ? `${draft.financialInformation.reportedLoss.currency} ${draft.financialInformation.reportedLoss.amount}`
                        : 'None recorded'}
                    </dd>
                  </div>
                  <div className="grid gap-1 py-2 sm:grid-cols-[180px_1fr]">
                    <dt className="text-ink-3">Confirmed evidence amounts</dt>
                    <dd className="text-ink">
                      {draft.financialInformation.confirmedTransactionAmounts.length === 0
                        ? 'None'
                        : draft.financialInformation.confirmedTransactionAmounts
                            .map((e) => `${e.amount.currency} ${e.amount.amount}`)
                            .join(', ')}
                    </dd>
                  </div>
                </dl>
              )}
              {draft.financialInformation.hasAmountConflict ? (
                <p className="flex items-start gap-2 rounded border border-amber-300 bg-amber-50 p-2.5 text-[12px] text-amber-950">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                  <span>{draft.financialInformation.conflictNote ?? 'Reported loss conflicts with confirmed evidence.'}</span>
                </p>
              ) : null}
            </section>

            <section id="sec-timeline" className="space-y-2">
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Timeline
              </h2>
              <TimelineList
                timeline={draft.timeline}
                onSelectReference={(code) => setSelectedRef(code)}
              />
            </section>

            <section id="sec-evidence" className="space-y-2">
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Evidence
              </h2>
              <EvidenceSummaryPanel
                summary={draft.evidenceSummary}
                selectedReferenceCode={selectedRef}
                onSelectReference={(code) => setSelectedRef(code)}
              />
            </section>

            <section id="sec-actions" className="space-y-2">
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Actions already taken
              </h2>
              {editing && form ? (
                <textarea
                  rows={3}
                  value={form.actionsTakenText}
                  onChange={(e) => setForm({ ...form, actionsTakenText: e.target.value })}
                  placeholder="One action per line"
                  className="block w-full rounded border border-line bg-white px-2.5 py-1.5 text-[12.5px] text-ink"
                />
              ) : draft.actionsTaken.length === 0 ? (
                <p className="text-[12px] text-ink-3">None recorded yet.</p>
              ) : (
                <ul className="list-disc pl-4 space-y-1 text-[12.5px] text-ink">
                  {draft.actionsTaken.map((a) => (
                    <li key={a}>{a}</li>
                  ))}
                </ul>
              )}
            </section>

            <section id="sec-guidance" className="space-y-2">
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Recommended next actions & references
              </h2>
              <ol className="list-decimal pl-4 space-y-1 text-[12.5px] text-ink">
                {draft.recommendedNextActions.map((r, i) => (
                  <li key={`${r.action}-${i}`}>{r.action}</li>
                ))}
              </ol>
              {draft.officialReferences.length > 0 ? (
                <ul className="mt-2 space-y-1 text-[11.5px] text-ink-2">
                  {draft.officialReferences.map((o) => (
                    <li key={`${o.sourceId}-${o.sectionId}`}>
                      <span className="font-medium text-ink">{o.title}</span> — {o.publisher} ({o.url})
                    </li>
                  ))}
                </ul>
              ) : null}
            </section>

            <section id="sec-approval" className="rounded-lg border border-line bg-base-2/60 p-4 space-y-3">
              <h2 className="text-[11px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
                Review & Approval
              </h2>

              {current.validation.errors.length > 0 || current.validation.inconsistencies.length > 0 ? (
                <div className="rounded border border-red-200 bg-red-50 p-2.5 text-[12px] text-red-950 space-y-1">
                  {current.validation.errors.map((e, i) => (
                    <p key={`err-${i}`}>{e}</p>
                  ))}
                  {current.validation.inconsistencies.map((inc, i) => (
                    <p key={`inc-${i}`}>{inc}</p>
                  ))}
                </div>
              ) : null}

              {current.approvedSnapshot ? (
                <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-3.5 text-[12px] text-emerald-950 space-y-1.5">
                  <p className="flex items-center gap-1.5 font-semibold">
                    <CheckCircle2 className="size-4 shrink-0" aria-hidden="true" />
                    Report approved at {formatDateTime(current.approvedSnapshot.approvedAt)}
                  </p>
                  <p className="font-mono text-[11px] break-all">
                    Fingerprint: {current.approvedSnapshot.contentFingerprint}
                  </p>
                  <p className="text-[11px] text-emerald-900">
                    {current.approvedSnapshot.fingerprintNote}
                  </p>
                  {isStale ? (
                    <p className="text-[11.5px] font-medium text-amber-900">
                      This report has changed since your last approval. Please review and approve the updated report before downloading.
                    </p>
                  ) : (
                    <div className="pt-1">
                      <Button
                        size="sm"
                        disabled={!canDownloadPdf || busy}
                        loading={downloading}
                        icon={<Download className="size-3.5" />}
                        onClick={() => void handleDownloadPdf()}
                      >
                        Download PDF
                      </Button>
                    </div>
                  )}
                </div>
              ) : (
                <div className="space-y-2.5 text-[12.5px]">
                  <label className="flex items-start gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={ackReview}
                      onChange={(e) => setAckReview(e.target.checked)}
                      className="mt-1"
                    />
                    <span className="text-ink">
                      I have reviewed the facts, timeline, and evidence references above and confirm they reflect my report.
                    </span>
                  </label>

                  {current.validation.conflictsRemaining ? (
                    <label className="flex items-start gap-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={ackConflicts}
                        onChange={(e) => setAckConflicts(e.target.checked)}
                        className="mt-1"
                      />
                      <span className="text-amber-950">
                        I acknowledge that unresolved discrepancies remain in this draft and wish to approve it as-is.
                      </span>
                    </label>
                  ) : null}

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <Button disabled={!canApprove || busy} loading={busy} onClick={() => void handleApprove()}>
                      Approve report
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={!canDownloadPdf || busy}
                      loading={downloading}
                      icon={<Download className="size-3.5" />}
                      onClick={() => void handleDownloadPdf()}
                    >
                      Download PDF
                    </Button>
                  </div>
                  <p className="text-[11.5px] text-ink-3">
                    {isStale
                      ? 'This report has changed since your last approval. Please review and approve the updated report before downloading.'
                      : 'Approve the report above to enable PDF download.'}
                  </p>
                </div>
              )}
            </section>
          </article>
        </div>
      </main>
    </div>,
    document.body,
  );
}
