import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { flushSync } from 'react-dom';
import { Button } from '@/components/ui/Button';
import { ReportDocument } from './ReportDocument';
import { useFocusTrap } from '@/hooks/useFocusTrap';
import { isApiError } from '@/lib/errors';
import { reportService } from '@/services/reportService';
import type { IncidentReport, ReportChoices } from '@/types/report';

export function ReportPreviewDialog({ report: initial, open, onClose, onChange, onDeleted }: {
  report: IncidentReport | null;
  open: boolean;
  onClose: () => void;
  onChange: (report: IncidentReport) => void;
  onDeleted: () => void;
}) {
  // Keep the server revision separate until the user resolves local edits.
  // Updating the parent early remounts this dialog and loses the draft.
  const [recovered, setRecovered] = useState<IncidentReport | null>(null);
  const [conflict, setConflict] = useState(false);
  const [pending, setPending] = useState<string[]>([]);
  const report = recovered ?? initial;
  const [choices, setChoices] = useState<ReportChoices>({});
  const [changes, setChanges] = useState<Record<string, string>>({});
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [printing, setPrinting] = useState(false);
  const resetEditor = () => {
    if (recovered) onChange(recovered);
    setRecovered(null);
    setConflict(false);
    setPending([]);
    setChoices({});
    setChanges({});
    setEditing(false);
    setNotice('');
  };
  const close = () => {
    if (busy || (Object.keys(changes).length && !window.confirm('Discard unsaved edits?'))) return;
    resetEditor();
    setPrinting(false);
    onClose();
  };
  const ref = useFocusTrap<HTMLDivElement>(open && !!report, close);
  useEffect(() => {
    if (!printing) return;
    const finish = () => {
      document.body.classList.remove('printing-report');
      setPrinting(false);
    };
    window.addEventListener('afterprint', finish);
    return () => {
      window.removeEventListener('afterprint', finish);
      document.body.classList.remove('printing-report');
    };
  }, [printing]);
  if (!open || !report || report.incidentId !== initial?.incidentId) return null;
  const current = report;

  function reviewEdits(latest: IncidentReport) {
    if (latest.incidentId !== current.incidentId) throw new Error('Different incident');
    setRecovered(latest);
    setChoices({});
    setConflict(false);
    if (latest.sourceChanged) {
      setNotice('Update the incident details first. Your unsaved text will be available for review afterward.');
      return;
    }
    const remaining = { ...changes };
    for (const row of latest.sections.flatMap(section => section.rows)) {
      if (row.field && remaining[row.field] === (row.provenance === 'system' ? '' : row.value)) {
        delete remaining[row.field];
      }
    }
    const fields = Object.keys(remaining);
    setChanges(remaining);
    setPending(fields);
    setNotice(fields.length
      ? 'Review your edits against the latest draft before saving.'
      : 'Your edits already match the saved draft.');
  }

  function resolveEdit(field: string, keepLocal: boolean) {
    if (!keepLocal) {
      const next = { ...changes };
      delete next[field];
      setChanges(next);
    }
    setPending(keys => keys.filter(key => key !== field));
  }

  async function refreshDraft() {
    const updated = await reportService.refresh(current, choices);
    if (editing) reviewEdits(updated);
    else onChange(updated);
  }

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setNotice('');
    try { await action(); }
    catch (error) {
      if (isApiError(error) && error.status === 409) {
        if (editing) {
          setConflict(true);
          setChoices({});
          setNotice('The report changed while you were editing. Your unsaved text is still here.');
          return;
        }
        // The incident can change without changing the worksheet revision.
        // Do not carry prior choices forward or automatically retry a write.
        setChoices({});
        try {
          const latest = await reportService.get(current.incidentId);
          onChange(latest);
          setNotice('The details changed again. Review the latest version before continuing.');
          return;
        } catch {
          // A deleted worksheet or expired session cannot be reloaded.
        }
      }
      setNotice(editing ? 'Could not finish. Your edits are still here. Please try again.'
        : 'Could not finish. Reopen the report to load its latest saved revision.');
    }
    finally { setBusy(false); }
  }

  async function verified() {
    const latest = await reportService.get(current.incidentId);
    if (latest.sourceChanged || !latest.confirmed || latest.revision !== current.revision) {
      onChange(latest);
      setChoices({});
      setNotice('The report changed. Review the latest details before exporting.');
      return null;
    }
    return latest;
  }

  async function print() {
    if (!await verified()) return;
    flushSync(() => setPrinting(true));
    document.body.classList.add('printing-report');
    try {
      await document.fonts?.ready;
      window.print();
    } catch (error) {
      document.body.classList.remove('printing-report');
      setPrinting(false);
      throw error;
    }
  }

  async function copy() {
    const latest = await verified();
    if (!latest) return;
    const fields = latest.sections.filter(s => !['assessment', 'official'].includes(s.id))
      .flatMap(s => s.rows.map(r => r.label + ': ' + r.value));
    await navigator.clipboard.writeText([latest.reference, ...fields].join('\n'));
    setNotice('Filing details copied.');
  }

  return createPortal(<>
    <div ref={ref} role="dialog" aria-modal="true" aria-label="Report review" tabIndex={-1}
      className="report-review no-print fixed inset-0 z-[75] flex flex-col bg-base-2">
      <header className="flex flex-wrap items-center gap-2 border-b border-line bg-white p-3">
        <strong className="mr-auto">{report.statusLabel} · {report.reference}</strong>
        {conflict ? (
          <Button disabled={busy} onClick={() => void run(async () => reviewEdits(await reportService.get(current.incidentId)))}>
            Review latest version
          </Button>
        ) : report.sourceChanged ? <>
          <Button disabled={busy || !report.refresh || report.refresh.differences.some(d => !choices[d.field])}
            onClick={() => void run(refreshDraft)}>
            Update draft
          </Button>
        </> : editing ? <>
          <Button disabled={busy || pending.length > 0 || !Object.keys(changes).length} onClick={() => void run(async () => onChange(await reportService.save(current, changes)))}>Save draft</Button>
          <Button disabled={busy} variant="secondary" onClick={resetEditor}>{recovered && !Object.keys(changes).length ? 'Done' : 'Cancel edits'}</Button>
        </> : <>
          <Button disabled={busy} variant="secondary" onClick={() => setEditing(true)}>Edit draft</Button>
          {report.confirmed ? <>
            <Button disabled={busy} onClick={() => void run(print)}>Save as PDF</Button>
            <Button disabled={busy} variant="secondary" onClick={() => void run(copy)}>Copy filing details</Button>
          </> : <Button disabled={busy} onClick={() => void run(async () => onChange(await reportService.confirm(current)))}>Confirm reviewed report</Button>}
          <Button disabled={busy} variant="secondary" onClick={() => {
            if (window.confirm('Delete this saved report? Your incident details will be kept.')) {
              void run(async () => { await reportService.remove(current.incidentId); onDeleted(); });
            }
          }}>Delete report</Button>
        </>}
        <Button disabled={busy} variant="secondary" onClick={close}>Close</Button>
      </header>
      <main className="min-h-0 flex-1 overflow-auto px-3 py-5">
        <div className="mx-auto mb-4 max-w-[820px] space-y-2">
          <p>Review the details in English or Tamil. Leave missing details blank. Confirmation enables local PDF export and copying.</p>
          {report.sourceChanged && <section aria-label="Review incident changes" className="space-y-3 rounded border bg-white p-4">
            <h2 className="font-semibold">Your incident has changed</h2>
            <p>Choose which details to keep. Update the draft, then review it again before confirming. Suggestions stay unconfirmed.</p>
            {report.refresh?.attachmentsChanged && <p>Updating will replace attachment references with the current incident’s references.</p>}
            {report.refresh?.differences.map(({field, label, saved, latest}) => (
              <fieldset key={field} disabled={busy}>
                <legend className="font-medium">{label}</legend>
                {(['keep', 'latest'] as const).map(choice => {
                  const entry = choice === 'keep' ? saved : latest;
                  return <label key={choice} className="flex gap-2 py-1">
                    <input type="radio" name={field} checked={choices[field] === choice}
                      onChange={() => setChoices(prev => ({...prev, [field]: choice}))} />
                    <span className="min-w-0 whitespace-pre-wrap break-words">
                      {choice === 'keep' ? 'Keep draft' : 'Use latest'} · {entry.value ?? 'Unknown'}
                      {entry.suggested && ' (suggestion only)'}
                    </span>
                  </label>;
                })}
              </fieldset>
            ))}
            {report.refresh?.differences.length === 0 && <p>The written details match. Update to review the latest incident version.</p>}
          </section>}
          <p role="status">{notice}</p>
          {editing && !report.sourceChanged && report.sections.flatMap(s => s.rows).map(row => {
            const key = row.field;
            if (!key) return null;
            const suggestion = report.sections.flatMap(s => s.rows).find(r => r.suggestedField === key);
            return <div key={key}><label className="block">{row.label}
              <textarea className="block w-full rounded border bg-white p-2" maxLength={4000}
                disabled={busy} placeholder="Unknown" value={changes[key] ?? (row.provenance === 'system' ? '' : row.value)}
                onChange={e => setChanges({ ...changes, [key]: e.target.value })} />
            </label>
            {pending.includes(key) && <div className="my-2 rounded border border-line bg-white p-3">
              <p className="text-sm font-medium">Latest saved value</p>
              <p className="my-2 whitespace-pre-wrap break-words text-sm">{row.provenance === 'system' ? 'Unknown' : row.value}</p>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" disabled={busy} onClick={() => resolveEdit(key, true)}>Keep my text</Button>
                <Button size="sm" variant="secondary" disabled={busy} onClick={() => resolveEdit(key, false)}>Use saved value</Button>
              </div>
            </div>}
            {suggestion && <button type="button" className="text-sm underline" disabled={busy}
              onClick={() => setChanges({ ...changes, [key]: suggestion.value })}>
              Use suggested value · {suggestion.value}
            </button>}</div>;
          })}
        </div>
        {!editing && <ReportDocument report={report} />}
      </main>
    </div>
    {printing && report.confirmed && <div className="report-print-root"><ReportDocument report={report} /></div>}
  </>, document.body);
}
