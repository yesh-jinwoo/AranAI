import { describeFieldValue } from '@/lib/incident';
import { INCIDENT_STATUS_META } from '@/lib/constants';
import { guidanceFor } from '@/data/safetyGuidance';
import { formatBytes, formatDate, formatDateTime } from '@/lib/format';
import { redactSensitive } from '@/lib/sensitiveInput';
import type { Incident, IncidentFieldKey } from '@/types/incident';
import type { IncidentReport, ReportRow } from '@/types/report';
import { REPORT_DISCLAIMER } from '@/types/report';

function row(incident: Incident, key: IncidentFieldKey, label: string): ReportRow {
  const field = incident[key];
  const provenance = field.provenance;
  let value = describeFieldValue(incident, key);

  if (key === 'category' && field.provenance === 'ai_suggested') {
    value = `${value} (suggested by the assistant — not confirmed)`;
  }
  if (key === 'occurredAt') {
    value = formatDate(incident.occurredAt.value);
  }

  return { label, value: redactSensitive(value), provenance };
}

export function buildReport(incident: Incident): IncidentReport {
  const categoryCode = incident.category.value?.code ?? null;

  const sections = [
    {
      id: 'overview',
      title: 'Incident overview',
      rows: [
        row(incident, 'category', 'Possible category'),
        row(incident, 'description', 'Description provided by the reporter'),
      ],
    },
    {
      id: 'timeline',
      title: 'Timeline',
      rows: [
        row(incident, 'occurredAt', 'Date of incident'),
        row(incident, 'timeApprox', 'Approximate time'),
      ],
    },
    {
      id: 'context',
      title: 'Platform and suspect details',
      rows: [row(incident, 'platform', 'Platform or service'), row(incident, 'suspects', 'Suspect identifiers')],
    },
    {
      id: 'impact',
      title: 'Financial impact',
      rows: [row(incident, 'financialLoss', 'Reported loss')],
    },
    {
      id: 'actions',
      title: 'Actions already taken',
      rows: [row(incident, 'actionsTaken', 'Steps taken by the reporter')],
    },
    {
      id: 'evidence',
      title: 'Evidence attached',
      rows:
        incident.evidence.length === 0
          ? [{ label: 'Evidence', value: 'No evidence attached.', provenance: 'user' as const }]
          : incident.evidence.map((item) => ({
              label: redactSensitive(item.fileName),
              value: `${item.mimeType} · ${formatBytes(item.sizeBytes)} · uploaded ${formatDateTime(item.uploadedAt)}`,
              provenance: 'user' as const,
            })),
    },
    {
      id: 'official',
      title: 'Official reporting channels',
      rows: [
        {
          label: 'National portal',
          value:
            'cybercrime.gov.in — file the complaint yourself. This report has not been submitted anywhere.',
          provenance: 'system' as const,
        },
        {
          label: 'Financial fraud',
          value:
            'Call 1930 as soon as possible if money was lost, and contact your bank or card issuer.',
          provenance: 'system' as const,
        },
        {
          label: 'Immediate danger',
          value: 'Call 112 if there is an ongoing threat or an emergency.',
          provenance: 'system' as const,
        },
      ],
    },
  ];

  return {
    incidentId: incident.id,
    reference: incident.reference,
    generatedAt: new Date().toISOString(),
    statusLabel: INCIDENT_STATUS_META[incident.status].label,
    categoryLabel: incident.category.value?.label ?? 'Not classified',
    sections,
    recommendations: guidanceFor(categoryCode),
    evidence: incident.evidence,
    disclaimer: REPORT_DISCLAIMER,
  };
}
