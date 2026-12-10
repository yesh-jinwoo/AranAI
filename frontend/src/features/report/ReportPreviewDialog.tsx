import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { flushSync } from 'react-dom';
import { Button } from '@/components/ui/Button';
import { ReportDocument } from './ReportDocument';
import { useFocusTrap } from '@/hooks/useFocusTrap';
import { reportService } from '@/services/reportService';
import type { IncidentReport } from '@/types/report';

export function ReportPreviewDialog({ report, open, onClose, onChange, onDeleted }: {
  report: IncidentReport | null;
  open: boolean;
  onClose: () => void;
  onChange: (report: IncidentReport) => void;
  onDeleted: () => void;
}) {
  const [changes, setChanges] = useState<Record<string, string>>({});
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [printing, setPrinting] = useState(false);
  const close = () => {
    if (busy || (Object.keys(changes).length && !window.confirm('Discard unsaved edits?'))) return;
    setChanges({});
    setEditing(false);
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
  if (!open || !report) return null;
  const current = report;

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setNotice('');
    try { await action(); }
    catch { setNotice('Could not finish. Reopen the report to load its latest saved revision.'); }
    finally { setBusy(false); }
  }

  async function verified() {
    const latest = await reportService.get(current.incidentId);
    if (!latest.confirmed || latest.revision !== current.revision) throw new Error('Review required');
    return latest;
  }

  async function print() {
    await verified();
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
        {editing ? <>
          <Button disabled={busy} onClick={() => void run(async () => onChange(await reportService.save(current, changes)))}>Save draft</Button>
          <Button disabled={busy} variant="secondary" onClick={() => { setChanges({}); setEditing(false); }}>Cancel edits</Button>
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
          {report.sourceChanged && <p>The incident details have changed since this report was created. Review this snapshot or delete it and reopen the report to start from the latest details.</p>}
          <p role="status">{notice}</p>
          {editing && report.sections.flatMap(s => s.rows).map(row => {
            const key = row.field;
            if (!key) return null;
            const suggestion = report.sections.flatMap(s => s.rows).find(r => r.suggestedField === key);
            return <div key={key}><label className="block">{row.label}
              <textarea className="block w-full rounded border bg-white p-2" maxLength={4000}
                disabled={busy} placeholder="Unknown" value={changes[key] ?? (row.provenance === 'system' ? '' : row.value)}
                onChange={e => setChanges({ ...changes, [key]: e.target.value })} />
            </label>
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
