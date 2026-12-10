import { EvidencePreview } from '@/features/evidence/EvidencePreview';
import { EvidenceReview } from '@/features/evidence/EvidenceReview';
import { useRef, useState } from 'react';
import {
  Eye,
  FileText,
  Image as ImageIcon,
  Paperclip,
  Trash2,
  Upload,
} from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { ConfirmDialog, Dialog } from '@/components/ui/Dialog';
import { EmptyState, Spinner } from '@/components/ui/Feedback';
import { useToast } from '@/context/ToastContext';
import { evidenceService } from '@/services/evidenceService';
import { env } from '@/lib/env';
import { toUserMessage } from '@/lib/errors';
import { formatBytes, formatDateTime } from '@/lib/format';
import {
  ACCEPT_ATTRIBUTE,
  UPLOAD_HINT,
  validateEvidenceFiles,
} from '@/lib/validation/fileRules';
import { cn } from '@/lib/cn';
import type { EvidenceItem } from '@/types/evidence';

function isImage(item: EvidenceItem): boolean {
  return item.mimeType.startsWith('image/');
}

function isPdf(item: EvidenceItem): boolean {
  return item.mimeType === 'application/pdf';
}

export function EvidencePanel({
  incidentId,
  evidence,
  onChanged,
  className,
}: {
  incidentId: string;
  evidence: EvidenceItem[];
  onChanged: () => Promise<void> | void;
  className?: string;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const { toast } = useToast();
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const [preview, setPreview] = useState<EvidenceItem | null>(null);
  const [pendingRemove, setPendingRemove] = useState<EvidenceItem | null>(null);
  const [removing, setRemoving] = useState(false);

  const [pendingFiles, setPendingFiles] = useState<File[]>([]);
  const [readings, setReadings] = useState<Record<string, import('@/types/evidence').EvidenceItem>>({});
  async function handleFiles(files: File[]) {
    if (files.length === 0) return;
    setErrors([]);
    const { valid, errors: validationErrors } = validateEvidenceFiles(files, evidence.length);
    setErrors(validationErrors);
    if (valid.length === 0) return;

    setUploading(true);
    let uploaded = 0;
    for (const file of valid) {
      try {
        const result = await evidenceService.upload(incidentId, file);
        setReadings(v => ({...v, [result.id]:result}));
        uploaded += 1;
      } catch (error) {
        setErrors((previous) => [...previous, `${file.name}: ${toUserMessage(error)}`]);
      }
    }
    setUploading(false);

    if (uploaded > 0) {
      await onChanged();
      toast({
        tone: 'success',
        title: `${uploaded} file${uploaded === 1 ? '' : 's'} attached`,
        description: 'Remember to keep the original files on your device as well.',
      });
    }
  }

  async function confirmRemove() {
    if (!pendingRemove) return;
    setRemoving(true);
    try {
      await evidenceService.remove(incidentId, pendingRemove.id);
      await onChanged();
      toast({ tone: 'success', title: 'Evidence removed' });
      setPendingRemove(null);
    } catch (error) {
      toast({ tone: 'error', title: 'Could not remove the file', description: toUserMessage(error) });
    } finally {
      setRemoving(false);
    }
  }

  return (
    <section
      aria-labelledby="evidence-heading"
      className={cn('rounded-card border border-line bg-surface', className)}
    >
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h2 id="evidence-heading" className="flex items-center gap-2 text-[13px] font-semibold text-ink">
          <Paperclip className="size-3.5 text-ink-3" aria-hidden="true" />
          Evidence
        </h2>
        <span className="text-[10px] text-ink-3">
          {evidence.length} / {env.maxUploadFiles}
        </span>
      </div>

      <div className="space-y-3 p-4">
        {evidence.filter(e => e.fields).map(e => <EvidenceReview key={e.id} incidentId={incidentId} item={readings[e.id] ?? e} refresh={onChanged}/>)}
        <div
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            setPendingFiles(Array.from(event.dataTransfer.files));
          }}
          className={cn(
            'rounded-xl border border-dashed p-4 text-center transition-colors',
            dragging ? 'border-cyan/60 bg-cyan/[0.06]' : 'border-line bg-base-2',
          )}
        >
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPT_ATTRIBUTE}
            multiple
            className="sr-only"
            onChange={(event) => {
              const files = Array.from(event.target.files ?? []);
              event.target.value = '';
              setPendingFiles(files);
            }}
          />
          <p className="text-[12px] leading-relaxed text-ink-2">
            Drag files here, or{' '}
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              disabled={uploading}
              className="font-medium text-cyan underline decoration-cyan/40 underline-offset-2 hover:decoration-cyan disabled:opacity-50"
            >
              choose files
            </button>
          </p>
          <p className="mt-1 text-[10.5px] leading-relaxed text-ink-3">{UPLOAD_HINT}</p>
          {uploading ? (
            <p className="mt-2 flex items-center justify-center gap-2 text-[11px] text-ink-2">
              <Spinner /> Uploading and checking…
            </p>
          ) : null}
        </div>

        {errors.length > 0 ? (
          <ul className="space-y-1 rounded-lg border border-danger/25 bg-danger/[0.06] px-3 py-2">
            {errors.map((error) => (
              <li key={error} className="text-[11px] leading-relaxed text-danger">
                {error}
              </li>
            ))}
          </ul>
        ) : null}

        {evidence.length === 0 ? (
          <EmptyState
            icon={Upload}
            title="No evidence attached"
            description="Screenshots of messages, transaction receipts and PDFs make a report more useful. Evidence is optional."
            className="border-none px-2 py-6"
          />
        ) : (
          <ul className="divide-y divide-line">
            {evidence.map((item) => (
              <li key={item.id} className="flex items-start gap-3 py-2.5 first:pt-0 last:pb-0">
                <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-lg border border-line bg-base-2 text-ink-3">
                  {isImage(item) ? (
                    <ImageIcon className="size-4" aria-hidden="true" />
                  ) : (
                    <FileText className="size-4" aria-hidden="true" />
                  )}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5 min-w-0">
                    {item.referenceCode ? (
                      <span className="shrink-0 rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-900">
                        {item.referenceCode}
                      </span>
                    ) : null}
                    <p className="truncate text-[12px] font-medium text-ink" title={item.fileName}>
                      {item.fileName}
                    </p>
                  </div>
                  <p className="mt-0.5 text-[10.5px] text-ink-3">
                    {formatBytes(item.sizeBytes)} · {formatDateTime(item.uploadedAt)}
                  </p>
                  <div className="mt-1 flex items-center gap-2">
                    <span
                      title={
                        env.isMock
                          ? 'Demo mode: the scan result is synthetic and no malware scan was performed.'
                          : undefined
                      }
                    >
                      <Badge tone="ok" className="px-1.5 py-0 text-[9px]">
                        {item.fields ? 'Analyzed locally · no malware scan' : item.scanStatus === 'clean' ? 'Checked' : item.scanStatus}
                      </Badge>
                    </span>
                    {item.previewUrl ? (
                      <button
                        type="button"
                        onClick={() => setPreview(item)}
                        className="inline-flex items-center gap-1 text-[10px] text-ink-3 hover:text-cyan"
                      >
                        <Eye className="size-3" aria-hidden="true" />
                        Preview
                      </button>
                    ) : (
                      <span className="text-[10px] text-ink-3">Preview unavailable</span>
                    )}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setPendingRemove(item)}
                  aria-label={`Remove ${item.fileName}`}
                  className="rounded-md p-1.5 text-ink-3 transition-colors hover:bg-elevated hover:text-danger focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan"
                >
                  <Trash2 className="size-3.5" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        )}

        <p className="border-t border-line pt-2.5 text-[10.5px] leading-relaxed text-ink-3">
          Files are private to your report. Never upload a document that shows a password, OTP, PIN
          or full card number — mask those parts first.
        </p>
      </div>

      <EvidencePreview files={pendingFiles} onClose={() => setPendingFiles([])}
        onUpload={() => { setPendingFiles([]); void handleFiles(pendingFiles); }}/>
      <Dialog
        open={Boolean(preview)}
        onClose={() => setPreview(null)}
        title={preview?.fileName ?? 'Evidence preview'}
        description={preview ? `${formatBytes(preview.sizeBytes)} · ${preview.mimeType}` : undefined}
        size="lg"
      >
        {preview?.previewUrl ? (
          isImage(preview) ? (
            <img
              src={preview.previewUrl}
              alt={`Preview of ${preview.fileName}`}
              className="mx-auto max-h-[60dvh] rounded-lg border border-line object-contain"
            />
          ) : isPdf(preview) ? (
            <iframe
              src={preview.previewUrl}
              title={`Preview of ${preview.fileName}`}
              className="h-[60dvh] w-full rounded-lg border border-line bg-white"
            />
          ) : (
            <p className="text-sm text-ink-2">This file type cannot be previewed in the browser.</p>
          )
        ) : (
          <p className="text-sm leading-relaxed text-ink-2">
            The preview link is no longer available. In a real deployment the backend issues a
            short-lived signed URL for each file.
          </p>
        )}
        <div className="mt-4 flex justify-end">
          <Button variant="secondary" onClick={() => setPreview(null)}>
            Close
          </Button>
        </div>
      </Dialog>

      <ConfirmDialog
        open={Boolean(pendingRemove)}
        title="Remove this evidence?"
        description={pendingRemove ? `“${pendingRemove.fileName}” will be removed from this report.` : ''}
        confirmLabel="Remove file"
        tone="danger"
        loading={removing}
        onCancel={() => setPendingRemove(null)}
        onConfirm={() => void confirmRemove()}
      />
    </section>
  );
}
