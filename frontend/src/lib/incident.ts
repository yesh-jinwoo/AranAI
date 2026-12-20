import { getCategory, isFinancialCategory } from '@/lib/constants';
import type {
  Completeness,
  Incident,
  IncidentField,
  IncidentFieldKey,
  IncidentStatus,
  Provenance,
} from '@/types/incident';

export function nowIso(): string {
  return new Date().toISOString();
}

export function makeField<T>(
  value: T | null,
  provenance: Provenance = 'user',
  confidence?: number,
): IncidentField<T> {
  return { value, provenance, confidence, updatedAt: nowIso() };
}

export function requiredFieldKeys(categoryCode: string | null | undefined): IncidentFieldKey[] {
  const required: IncidentFieldKey[] = [
    'category',
    'description',
    'occurredAt',
    'platform',
    'suspects',
    'actionsTaken',
  ];
  if (isFinancialCategory(categoryCode)) {
    required.push('financialLoss');
  }
  return required;
}

function hasText(value: string | null | undefined): boolean {
  return Boolean(value && value.trim().length > 0);
}

export function isFieldFilled(incident: Incident, key: IncidentFieldKey): boolean {
  switch (key) {
    case 'category':
      return Boolean(incident.category.value?.code);
    case 'description':
      return hasText(incident.description.value);
    case 'occurredAt':
      return hasText(incident.occurredAt.value);
    case 'timeApprox':
      return hasText(incident.timeApprox.value);
    case 'platform':
      return hasText(incident.platform.value);
    case 'suspects':
      return (incident.suspects.value?.length ?? 0) > 0;
    case 'financialLoss':
      return incident.financialLoss.value !== null;
    case 'actionsTaken':
      return (incident.actionsTaken.value?.length ?? 0) > 0;
    default:
      return false;
  }
}

export function computeCompleteness(incident: Incident): Completeness {
  const required = requiredFieldKeys(incident.category.value?.code);
  const completed = required.filter((key) => isFieldFilled(incident, key));
  const percent = required.length === 0 ? 0 : Math.round((completed.length / required.length) * 100);
  return { required, completed, percent };
}

export function deriveStatus(incident: Incident): IncidentStatus {
  if (incident.status === 'report_generated') return 'report_generated';
  if (incident.completeness.percent >= 100) return 'ready_for_review';
  if (incident.completeness.percent > 0) return 'collecting';
  return 'draft';
}

/**
 * Merge a partial update into an incident and recompute derived state.
 * Used by both the mock services and the chat hook so behaviour stays identical.
 */
export function mergeIncident(base: Incident, patch: Partial<Incident>): Incident {
  const merged: Incident = {
    ...base,
    ...patch,
    version: base.version + 1,
    updatedAt: nowIso(),
  };
  merged.completeness = computeCompleteness(merged);
  merged.status = patch.status ?? deriveStatus(merged);
  return merged;
}

export function makeReference(existingCount = 0): string {
  const year = new Date().getFullYear();
  const sequence = String(existingCount + 1).padStart(4, '0');
  return `CCR-${year}-${sequence}`;
}

export function emptyIncident(id: string, reference: string): Incident {
  return {
    id,
    reference,
    status: 'draft',
    version: 1,
    createdAt: nowIso(),
    updatedAt: nowIso(),
    category: makeField<{ code: string; label: string }>(null, 'system'),
    description: makeField<string>(null, 'system'),
    occurredAt: makeField<string>(null, 'system'),
    timeApprox: makeField<string>(null, 'system'),
    platform: makeField<string>(null, 'system'),
    suspects: makeField<{ type: 'url' | 'email' | 'phone' | 'account' | 'other'; value: string }[]>(
      null,
      'system',
    ),
    financialLoss: makeField<{ amount: number; currency: 'INR'; method?: string }>(null, 'system'),
    actionsTaken: makeField<string[]>(null, 'system'),
    evidence: [],
    completeness: { required: requiredFieldKeys(null), completed: [], percent: 0 },
  };
}

export function categoryLabel(code: string | null | undefined): string {
  return getCategory(code)?.label ?? 'Not classified';
}

/**
 * Short, human title for a conversation in the sidebar. Prefer the confirmed
 * category, then the first line of the description, then the reference.
 */
export function conversationTitle(incident: Incident): string {
  const category = incident.category.value?.label;
  if (category) return category;

  const description = incident.description.value?.trim();
  if (description) {
    const firstLine = description.split(/\n/)[0]?.trim() ?? '';
    if (firstLine.length > 46) return `${firstLine.slice(0, 45).trimEnd()}…`;
    if (firstLine) return firstLine;
  }

  return `New conversation ${incident.reference.split('-').pop() ?? ''}`.trim();
}

export function describeFieldValue(incident: Incident, key: IncidentFieldKey): string {
  switch (key) {
    case 'category':
      return incident.category.value?.label ?? 'Not provided';
    case 'description':
      return incident.description.value ?? 'Not provided';
    case 'occurredAt':
      return incident.occurredAt.value ?? 'Not provided';
    case 'timeApprox':
      return incident.timeApprox.value ?? 'Not provided';
    case 'platform':
      return incident.platform.value ?? 'Not provided';
    case 'suspects': {
      const suspects = incident.suspects.value ?? [];
      if (suspects.length === 0) return incident.suspects.provenance === 'user' ? 'No identifier provided' : 'Not provided';
      return suspects
        .map((item) => (item.type === 'other' ? item.value : `${item.type}: ${item.value}`))
        .join(' · ');
    }
    case 'financialLoss': {
      const loss = incident.financialLoss.value;
      if (!loss) return 'Not provided';
      if (loss.amount <= 0) return 'No financial loss reported';
      return `${new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(loss.amount)}${loss.method ? ` · ${loss.method}` : ''}`;
    }
    case 'actionsTaken': {
      const actions = incident.actionsTaken.value ?? [];
      if (actions.length > 0) return actions.join('; ');
      return incident.actionsTaken.value !== null && incident.actionsTaken.provenance === 'user'
        ? 'No actions reported' : 'Not provided';
    }
    default:
      return 'Not provided';
  }
}
