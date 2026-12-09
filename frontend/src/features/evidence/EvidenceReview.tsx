import { useState } from 'react';
import { evidenceService } from '@/services/evidenceService';
import type { EvidenceItem } from '@/types/evidence';

export function EvidenceReview({ incidentId, item, refresh, knownAmount }: {
  knownAmount?: number; incidentId: string; item: EvidenceItem; refresh: () => void | Promise<void>;
}) {
  const [fields, setFields] = useState(item.fields ?? []);
  const [revision, setRevision] = useState(item.revision ?? 0);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function decide(index: number, value: string | null) {
    setBusy(true);
    setError('');
    try {
      const updated = await evidenceService.review(incidentId, item.id, { index, value, revision });
      setRevision(updated.revision ?? 0);
      setFields(fields.map((f,i) => i === index ? { ...f, value, confirmed: value !== null } : f));
      await refresh();
    } catch {
      setError('Could not save this field. Check its format or reopen the conversation to see updated details.');
    } finally {
      setBusy(false);
    }
  }
  return <section className="my-3 rounded-xl border border-line p-4 text-sm">
    <strong>{item.fileName} · document review</strong>
    <p>{!fields.length ? 'No supported fields could be read.' : 'Check each value against your original. If this was a payment, tell the chat whether you authorized it. Confirming a receipt amount does not record it as a financial loss.'}</p>
     {knownAmount !== undefined && fields.some(f => f.key === 'amount' && f.value && Number(f.value) !== knownAmount) && <p>The receipt differs from your recorded loss of ₹{knownAmount}. Check whether it is a separate payment. You can correct or reject the receipt amount below.</p>}
    {item.redacted && <p>Sensitive text was filtered.</p>}
    {fields.map((f,i) => <div key={i} className="my-2 flex flex-wrap items-center gap-2">
      <label>{f.key} · page {f.page} ({f.method}) <input aria-label={f.key}
        className="rounded border border-line px-2" value={f.value ?? ''} maxLength={64}
        disabled={busy} onChange={e => setFields(fields.map((field,j) => i===j ? {...field,value:e.target.value,confirmed:false} : field))}/></label>
      <button disabled={busy || !f.value} onClick={() => void decide(i,f.value ?? null)}>{f.confirmed ? 'Confirmed' : 'Confirm'}</button>
      <button disabled={busy} onClick={() => void decide(i,null)}>Reject</button>
    </div>)}
    {error && <p role="alert">{error}</p>}
  </section>;
}
