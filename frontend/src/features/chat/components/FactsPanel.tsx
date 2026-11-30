import { Pencil } from 'lucide-react';
import { ProvenanceTag } from '@/features/incidents/components/ProvenanceTag';
import { FIELD_LABELS } from '@/lib/constants';
import { describeFieldValue } from '@/lib/incident';
import { formatDate } from '@/lib/format';
import type { Incident, IncidentFieldKey, Provenance } from '@/types/incident';

interface Row {
  key: IncidentFieldKey;
  label: string;
  value: string;
  provenance: Provenance;
}

function buildRows(incident: Incident): Row[] {
  const rows: Row[] = [];

  rows.push({
    key: 'category',
    label: FIELD_LABELS.category,
    value: incident.category.value?.label ?? 'Not classified yet',
    provenance: incident.category.provenance,
  });

  rows.push({
    key: 'occurredAt',
    label: FIELD_LABELS.occurredAt,
    value: incident.occurredAt.value ? formatDate(incident.occurredAt.value) : 'Not provided yet',
    provenance: incident.occurredAt.provenance,
  });

  if (incident.timeApprox.value) {
    rows.push({
      key: 'timeApprox',
      label: FIELD_LABELS.timeApprox,
      value: incident.timeApprox.value,
      provenance: incident.timeApprox.provenance,
    });
  }

  rows.push({
    key: 'platform',
    label: FIELD_LABELS.platform,
    value: incident.platform.value ?? 'Not provided yet',
    provenance: incident.platform.provenance,
  });

  rows.push({
    key: 'suspects',
    label: FIELD_LABELS.suspects,
    value: describeFieldValue(incident, 'suspects'),
    provenance: incident.suspects.provenance,
  });

  rows.push({
    key: 'financialLoss',
    label: FIELD_LABELS.financialLoss,
    value: describeFieldValue(incident, 'financialLoss'),
    provenance: incident.financialLoss.provenance,
  });

  rows.push({
    key: 'actionsTaken',
    label: FIELD_LABELS.actionsTaken,
    value: describeFieldValue(incident, 'actionsTaken'),
    provenance: incident.actionsTaken.provenance,
  });

  return rows;
}

export function FactsPanel({ incident, onEdit }: { incident: Incident; onEdit?: () => void }) {
  const rows = buildRows(incident);
  const description = incident.description.value?.trim();

  return (
    <section aria-labelledby="facts-heading" className="rounded-card border border-line bg-surface">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h2 id="facts-heading" className="text-[13px] font-semibold text-ink">
          Incident details
        </h2>
        <span className="text-[10px] text-ink-3">{incident.completeness.percent}% complete</span>
      </div>

      <div className="space-y-3 p-4">
        <div className="rounded-lg border border-line bg-base-2 p-3">
          <div className="flex items-center justify-between gap-2">
            <p className="text-[10px] font-semibold tracking-[0.12em] text-ink-3 uppercase">
              {FIELD_LABELS.description}
            </p>
            <ProvenanceTag provenance={incident.description.provenance} showIcon={false} />
          </div>
          <p className="mt-1.5 line-clamp-6 text-[12px] leading-relaxed whitespace-pre-line text-ink-2">
            {description || 'Nothing described yet. Tell the assistant what happened.'}
          </p>
        </div>

        <dl className="divide-y divide-line">
          {rows.map((row) => {
            const empty = row.value.startsWith('Not ');
            return (
              <div key={row.key} className="py-2.5 first:pt-0 last:pb-0">
                <dt className="flex items-center justify-between gap-2">
                  <span className="text-[10.5px] text-ink-3">{row.label}</span>
                  {empty ? null : <ProvenanceTag provenance={row.provenance} showIcon={false} />}
                </dt>
                <dd
                  className={
                    empty
                      ? 'mt-1 text-[12px] leading-snug text-ink-3'
                      : 'mt-1 text-[12.5px] leading-snug text-ink'
                  }
                >
                  {row.value}
                </dd>
              </div>
            );
          })}
        </dl>

        {onEdit ? (
          <button
            type="button"
            onClick={onEdit}
            className="inline-flex items-center gap-1.5 text-[11px] font-medium text-ink-3 transition-colors hover:text-cyan"
          >
            <Pencil className="size-3" aria-hidden="true" />
            Review and edit details
          </button>
        ) : null}
      </div>
    </section>
  );
}
