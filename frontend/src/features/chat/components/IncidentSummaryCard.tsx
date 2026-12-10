import { useMemo } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileCheck2,
  Paperclip,
  Pencil,
  RefreshCw,
} from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { ProvenanceTag } from '@/features/incidents/components/ProvenanceTag';
import { FIELD_LABELS } from '@/lib/constants';
import { describeFieldValue } from '@/lib/incident';
import { formatDate } from '@/lib/format';
import { detectSensitiveInput } from '@/lib/sensitiveInput';
import type { Incident } from '@/types/incident';

function Fact({
  label,
  value,
  provenance,
}: {
  label: string;
  value: string;
  provenance: Incident['category']['provenance'];
}) {
  return (
    <div className="min-w-0">
      <dt className="flex items-center gap-2 text-[10px] font-medium tracking-[0.1em] text-ink-3 uppercase">
        {label}
        <ProvenanceTag provenance={provenance} showIcon={false} />
      </dt>
      <dd className="mt-1 text-[12.5px] leading-snug break-words text-ink">{value}</dd>
    </div>
  );
}

export function IncidentSummaryCard({
  incident,
  generating,
  onEdit,
  onAttach,
  onGenerate,
  onDownload,
}: {
  incident: Incident;
  generating?: boolean;
  onEdit: () => void;
  onAttach: () => void;
  onGenerate: () => void;
  onDownload: () => void;
}) {
  const generated = incident.status === 'report_generated';
  const description = incident.description.value?.trim() ?? '';
  const sensitive = useMemo(
    () => detectSensitiveInput(`${description}\n${describeFieldValue(incident, 'suspects')}`),
    [description, incident],
  );

  return (
    <section
      aria-labelledby="summary-heading"
      className="rounded-2xl border border-line bg-base-2/60 p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="flex items-center gap-1.5 text-[10px] font-semibold tracking-[0.14em] text-ok uppercase">
            <CheckCircle2 className="size-3.5" aria-hidden="true" />
            {generated ? 'Report generated' : 'Ready for your review'}
          </p>
          <h2 id="summary-heading" className="mt-1.5 text-[16px] font-semibold text-ink">
            {generated ? 'Your report is ready to download' : 'I have enough detail for a report'}
          </h2>
          <p className="mt-1 max-w-xl text-[12px] leading-relaxed text-ink-3">
            {generated
              ? 'Check the facts once more, then download the PDF. Nothing has been sent to any authority.'
              : 'Check every fact below and correct anything the assistant recorded incorrectly. Review and confirm the report before saving a PDF.'}
          </p>
        </div>
        <span className="font-mono text-[10.5px] text-ink-3">{incident.reference}</span>
      </div>

      <dl className="mt-4 grid gap-x-5 gap-y-3.5 border-t border-line pt-4 sm:grid-cols-2">
        <Fact
          label={FIELD_LABELS.category}
          value={incident.category.value?.label ?? 'Not classified'}
          provenance={incident.category.provenance}
        />
        <Fact
          label={FIELD_LABELS.occurredAt}
          value={incident.occurredAt.value ? formatDate(incident.occurredAt.value) : 'Not provided'}
          provenance={incident.occurredAt.provenance}
        />
        <Fact
          label={FIELD_LABELS.platform}
          value={incident.platform.value ?? 'Not provided'}
          provenance={incident.platform.provenance}
        />
        <Fact
          label={FIELD_LABELS.financialLoss}
          value={describeFieldValue(incident, 'financialLoss')}
          provenance={incident.financialLoss.provenance}
        />
        <Fact
          label={FIELD_LABELS.suspects}
          value={describeFieldValue(incident, 'suspects')}
          provenance={incident.suspects.provenance}
        />
        <Fact
          label={FIELD_LABELS.actionsTaken}
          value={describeFieldValue(incident, 'actionsTaken')}
          provenance={incident.actionsTaken.provenance}
        />
      </dl>

      <div className="mt-4 rounded-lg border border-line bg-base-2 p-3">
        <div className="flex items-center justify-between gap-2">
          <p className="text-[10px] font-semibold tracking-[0.12em] text-ink-3 uppercase">
            {FIELD_LABELS.description}
          </p>
          <ProvenanceTag provenance={incident.description.provenance} showIcon={false} />
        </div>
        <p className="mt-1.5 max-h-36 overflow-y-auto text-[12px] leading-relaxed whitespace-pre-line text-ink-2 scroll-thin">
          {description || 'Not provided.'}
        </p>
      </div>

      {sensitive ? (
        <p
          role="alert"
          className="mt-3 flex items-start gap-2 rounded-lg border border-warn/30 bg-warn/[0.06] px-3 py-2 text-[11.5px] leading-relaxed text-warn"
        >
          <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
          Something here looks like a secret. It will be redacted from the downloaded report. Please
          remove it from the conversation as well.
        </p>
      ) : null}

      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-4">
        <Button variant="secondary" size="sm" onClick={onEdit} icon={<Pencil className="size-3.5" />}>
          Edit details
        </Button>
        <Button
          variant="secondary"
          size="sm"
          onClick={onAttach}
          disabled={!incident.capabilities?.uploads && incident.capabilities !== undefined}
          icon={<Paperclip className="size-3.5" />}
        >
          Attach evidence
          {incident.evidence.length > 0 ? (
            <span className="ml-1 rounded-full bg-elevated px-1.5 text-[10px] text-ink-2">
              {incident.evidence.length}
            </span>
          ) : null}
        </Button>

        <div className="ml-auto flex flex-wrap items-center gap-2">
          {generated ? (
            <>
              <Button
                variant="ghost"
                size="sm"
                onClick={onGenerate}
                loading={generating}
                icon={<RefreshCw className="size-3.5" />}
              >
                Regenerate
              </Button>
              <Button size="sm" onClick={onDownload} icon={<Download className="size-3.5" />}>
                Download report
              </Button>
            </>
          ) : (
            <Button
              size="sm"
              onClick={onGenerate}
              disabled={incident.capabilities?.pdf === false}
              loading={generating}
              icon={<FileCheck2 className="size-3.5" />}
            >
              Generate report
            </Button>
          )}
        </div>
      </div>
    </section>
  );
}
