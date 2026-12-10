import { ClipboardList, Download, FileCheck2, Paperclip, Pencil } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { ProgressBar } from '@/components/ui/Feedback';
import { Stepper } from '@/components/ui/Stepper';
import { CHAT_STAGES, FIELD_LABELS } from '@/lib/constants';
import type { ChatProgress } from '@/types/chat';
import type { Incident } from '@/types/incident';

export function ProgressRail({
  incident,
  progress,
  generating,
  generatingDraft,
  openingReview,
  onEdit,
  onGenerate,
  onGenerateDraft,
  onOpenReview,
  onDownload,
}: {
  incident: Incident;
  progress: ChatProgress;
  generating?: boolean;
  generatingDraft?: boolean;
  openingReview?: boolean;
  onEdit?: () => void;
  onGenerate?: () => void;
  onGenerateDraft?: () => void;
  onOpenReview?: () => void;
  onDownload?: () => void;
}) {
  const currentIndex = Math.max(
    0,
    CHAT_STAGES.findIndex((stage) => stage.id === progress.stage),
  );
  const missing = progress.required.filter((key) => !progress.completed.includes(key));
  const generated = incident.status === 'report_generated';

  return (
    <div className="space-y-5">
      <div>
        <p className="text-[10px] font-semibold tracking-[0.16em] text-ink-3 uppercase">Progress</p>
        <div className="mt-2 flex items-end justify-between">
          <p className="text-2xl font-semibold tracking-tight text-ink">{progress.percent}%</p>
          <p className="pb-1 text-[10px] text-ink-3">
            {progress.completed.length} of {progress.required.length} details
          </p>
        </div>
        <ProgressBar
          value={progress.percent}
          label="Report completeness"
          className="mt-2"
          tone={progress.percent >= 100 ? 'ok' : 'accent'}
        />
      </div>

      <div className="border-t border-line pt-4">
        <Stepper steps={CHAT_STAGES} current={currentIndex} />
      </div>

      {missing.length > 0 ? (
        <div className="rounded-lg border border-line bg-base-2 p-3">
          <p className="flex items-center gap-1.5 text-[10px] font-semibold tracking-[0.12em] text-ink-3 uppercase">
            <ClipboardList className="size-3" aria-hidden="true" />
            Still needed
          </p>
          <ul className="mt-2 space-y-1.5">
            {missing.map((key) => (
              <li key={key} className="flex items-start gap-2 text-[11.5px] leading-snug text-ink-2">
                <span className="mt-1.5 size-1 shrink-0 rounded-full bg-ink-3" aria-hidden="true" />
                {FIELD_LABELS[key]}
              </li>
            ))}
          </ul>
        </div>
      ) : (
        <div className="rounded-lg border border-ok/25 bg-ok/[0.06] p-3 text-[11.5px] leading-relaxed text-ink-2">
          All required details are collected. Review them, then generate your report.
        </div>
      )}

      <div className="rounded-lg border border-line bg-base-2 p-3">
        <p className="flex items-center gap-1.5 text-[10px] font-semibold tracking-[0.12em] text-ink-3 uppercase">
          <Paperclip className="size-3" aria-hidden="true" />
          Evidence
        </p>
        <p className="mt-1.5 text-[11.5px] text-ink-2">
          {incident.evidence.length === 0
            ? 'No files attached yet.'
            : `${incident.evidence.length} file${incident.evidence.length === 1 ? '' : 's'} attached.`}
        </p>
        <p className="mt-1 text-[10.5px] leading-relaxed text-ink-3">
          Optional. Never upload a document showing a password, OTP, PIN or full card number.
        </p>
      </div>

      <div className="flex flex-col gap-2">
        {onEdit ? (
          <Button variant="secondary" onClick={onEdit} icon={<Pencil className="size-4" />}>
            Review and edit details
          </Button>
        ) : null}
        {generated && onDownload ? (
          <Button onClick={onDownload} icon={<Download className="size-4" />}>
            Download report
          </Button>
        ) : onGenerate ? (
          <Button
            onClick={onGenerate}
            loading={generating}
            disabled={incident.capabilities?.pdf === false}
            icon={<FileCheck2 className="size-4" />}
          >
            Review report
          </Button>
        ) : null}
        {onGenerateDraft ? (
          <Button
            variant="secondary"
            onClick={onGenerateDraft}
            loading={generatingDraft}
            icon={<FileCheck2 className="size-4" />}
          >
            Generate draft
          </Button>
        ) : null}
        {onOpenReview ? (
          <Button
            variant="secondary"
            onClick={onOpenReview}
            loading={openingReview}
            icon={<FileCheck2 className="size-4" />}
          >
            Review & approve
          </Button>
        ) : null}
      </div>
    </div>
  );
}
