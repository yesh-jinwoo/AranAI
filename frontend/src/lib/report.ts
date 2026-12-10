import { describeFieldValue } from '@/lib/incident';
import { redactSensitive } from '@/lib/sensitiveInput';
import type { Incident, IncidentFieldKey } from '@/types/incident';
import type { IncidentReport, ReportRow } from '@/types/report';
import { REPORT_DISCLAIMER } from '@/types/report';

export function redactReportValue(value: string): string {
  return redactSensitive(value)
    .replace(/https?:\/\/[^\s<>]+/gi, '[link removed]')
    .replace(/[\w.+-]+@[\w.-]+/g, '[identifier removed]')
    .replace(/(?<!\d)(?:\+?91[ -]?)?[6-9]\d{9}(?!\d)/g, '[phone removed]')
    .replace(/\b(?:access token|refresh token|authentication token|api key|recovery code|bearer)\s*(?:is|was|[:=])?\s*[\w./+=-]{4,}/gi, '[sensitive value removed]')
    .replace(/(?:கடவுச்சொல்|ஓடிபி|ரகசிய எண்)\s*[:=]?\s*\S+/gu, '[sensitive value removed]');
}

function row(incident: Incident, key: IncidentFieldKey, label: string): ReportRow {
  const field = incident[key];
  const provenance = field.provenance;
  const loss = incident.financialLoss.value;
  const value = key === 'financialLoss' && loss ? `INR ${loss.amount}` : describeFieldValue(incident, key);

  if (field.value == null || !['user', 'ai_confirmed'].includes(provenance)) {
    return { field: key, label, value: 'Unknown', provenance: 'system' };
  }
  return { field: key, label, value: redactReportValue(value), provenance };
}

export function buildReport(incident: Incident): IncidentReport {
  const sections = [
    {
      id: 'overview',
      title: 'Incident overview',
      rows: [
        row(incident, 'category', 'Suspected category'),
        row(incident, 'description', 'Description provided by the reporter'),
      ],
    },
    {
      id: 'timeline',
      title: 'Timeline',
      rows: [
        row(incident, 'occurredAt', 'Date of incident'),
        row(incident, 'timeApprox', 'Approximate time'),
        { field: 'timeline', label: 'Sequence of events', value: 'Unknown', provenance: 'system' as const },
      ],
    },
    {
      id: 'context',
      title: 'Affected platform',
      rows: [row(incident, 'platform', 'Platform or service')],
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
      rows: [
        { field: 'evidenceReferences', label: 'Reporter’s redacted references', value: 'Unknown', provenance: 'system' as const },
        ...incident.evidence.map(item => ({ label: 'Attachment reference', value: item.id, provenance: 'system' as const })),
      ],
    },
    {
      id: 'assessment',
      title: 'Assistant assessment',
      rows: [{ label: 'Provisional classification', value: incident.category.provenance.startsWith('ai_') ? redactReportValue(incident.category.value?.label ?? 'Unavailable') : 'Unavailable', provenance: 'ai_suggested' as const }],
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
    confirmed: false,
    revision: crypto.randomUUID(),
    statusLabel: 'Draft',
    categoryLabel: sections[0].rows[0].value === 'Unknown' ? 'Incident report' : sections[0].rows[0].value,
    sections,
    recommendations: [],
    evidence: [],
    disclaimer: REPORT_DISCLAIMER,
  };
}
