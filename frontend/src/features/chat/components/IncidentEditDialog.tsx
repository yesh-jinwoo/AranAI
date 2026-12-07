import { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, Save } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { Field } from '@/components/ui/Field';
import { Input, Select, Textarea } from '@/components/ui/Input';
import { useToast } from '@/context/ToastContext';
import { ProvenanceTag } from '@/features/incidents/components/ProvenanceTag';
import { CATEGORIES, getCategory } from '@/lib/constants';
import { toUserMessage } from '@/lib/errors';
import { detectSensitiveInput } from '@/lib/sensitiveInput';
import { incidentService } from '@/services/incidentService';
import type { Incident, IncidentEdit, SuspectIdentifier } from '@/types/incident';

interface EditValues {
  category: string;
  description: string;
  occurredAt: string;
  timeApprox: string;
  platform: string;
  suspects: string;
  lossAmount: string;
  lossMethod: string;
  actionsTaken: string;
}

function toDateInput(value: string | null): string {
  if (!value) return '';
  if (/^\d{4}-\d{2}-\d{2}/.test(value)) return value.slice(0, 10);
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '' : date.toISOString().slice(0, 10);
}

function fromIncident(incident: Incident): EditValues {
  return {
    category: incident.category.value?.code ?? '',
    description: incident.description.value ?? '',
    occurredAt: toDateInput(incident.occurredAt.value),
    timeApprox: incident.timeApprox.value ?? '',
    platform: incident.platform.value ?? '',
    suspects: (incident.suspects.value ?? []).map((item) => item.value).join('\n'),
    lossAmount: incident.financialLoss.value ? String(incident.financialLoss.value.amount) : '',
    lossMethod: incident.financialLoss.value?.method ?? '',
    actionsTaken: (incident.actionsTaken.value ?? []).join('\n'),
  };
}

function parseSuspects(value: string): SuspectIdentifier[] {
  const seen = new Set<string>();
  return value
    .split(/[\n,;]+/)
    .map((item) => item.trim())
    .filter((item) => {
      if (!item) return false;
      const key = item.toLowerCase();
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    })
    .map((item) => {
      if (/^https?:\/\//i.test(item)) return { type: 'url' as const, value: item };
      if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(item)) return { type: 'email' as const, value: item };
      if (/^[+\d][\d\s()-]{6,}$/.test(item)) return { type: 'phone' as const, value: item };
      if (/^[\w.-]+@[\w.-]+$/.test(item)) return { type: 'account' as const, value: item };
      return { type: 'other' as const, value: item };
    });
}

function validate(values: EditValues): Record<string, string> {
  const errors: Record<string, string> = {};
  if (!values.category) errors.category = 'Choose the closest category';
  if (values.description.trim().length < 15) {
    errors.description = 'Describe what happened in at least 15 characters';
  }
  if (!values.occurredAt) errors.occurredAt = 'Enter the date of the incident';
  if (!values.platform.trim()) errors.platform = 'Enter the platform or service involved';
  if (!values.actionsTaken.trim()) {
    errors.actionsTaken = 'Describe what you have already done, or say that nothing has been done yet';
  }
  if (values.lossAmount.trim()) {
    const amount = Number(values.lossAmount.replace(/[,₹\s]/g, ''));
    if (!Number.isFinite(amount) || amount < 0) {
      errors.lossAmount = 'Enter a valid amount, or 0 if nothing was lost';
    }
  }
  if (getCategory(values.category)?.financial && !values.lossAmount.trim()) {
    errors.lossAmount = 'Enter the amount lost, or 0 if nothing was lost';
  }
  return errors;
}

export function IncidentEditDialog({
  incident,
  open,
  onClose,
  onSaved,
}: {
  incident: Incident;
  open: boolean;
  onClose: () => void;
  onSaved: (updated: Incident) => void;
}) {
  const { toast } = useToast();
  const [values, setValues] = useState<EditValues>(() => fromIncident(incident));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setValues(fromIncident(incident));
      setErrors({});
    }
  }, [incident, open]);

  const sensitiveWarning = useMemo(
    () => detectSensitiveInput(`${values.description}\n${values.suspects}`),
    [values.description, values.suspects],
  );

  function update<K extends keyof EditValues>(key: K, value: EditValues[K]) {
    setValues((previous) => ({ ...previous, [key]: value }));
    setErrors((previous) => {
      if (!previous[key]) return previous;
      const next = { ...previous };
      delete next[key];
      return next;
    });
  }

  function buildEdit(): IncidentEdit {
    const loss = values.lossAmount.trim()
      ? {
          amount: Math.max(0, Number(values.lossAmount.replace(/[,₹\s]/g, '')) || 0),
          currency: 'INR' as const,
          method: values.lossMethod.trim() || undefined,
        }
      : null;

    return {
      category: {
        code: values.category,
        label: getCategory(values.category)?.label ?? values.category,
      },
      description: values.description.trim(),
      occurredAt: values.occurredAt,
      timeApprox: values.timeApprox.trim(),
      platform: values.platform.trim(),
      suspects: parseSuspects(values.suspects),
      financialLoss: loss,
      actionsTaken: values.actionsTaken
        .split(/\n+/)
        .map((item) => item.trim())
        .filter(Boolean),
    };
  }

  async function save() {
    const validation = validate(values);
    setErrors(validation);
    if (Object.keys(validation).length > 0) return;

    setSaving(true);
    try {
      const updated = await incidentService.update(incident.id, buildEdit(), incident.version);
      onSaved(updated);
      toast({
        tone: 'success',
        title: 'Details updated',
        description: 'Your changes will be used in the report.',
      });
      onClose();
    } catch (cause) {
      toast({
        tone: 'error',
        title: 'Could not save your changes',
        description: toUserMessage(cause),
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Review and correct the details"
      description="Every field below is used in your report. The tag shows where the information came from."
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={saving}>
            Cancel
          </Button>
          <Button
            onClick={() => void save()}
            loading={saving}
            icon={<Save className="size-4" />}
          >
            Save changes
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field
          label="Possible category"
          htmlFor="edit-category"
          error={errors.category}
          hint={<ProvenanceTag provenance={incident.category.provenance} showIcon={false} />}
        >
          <Select
            id="edit-category"
            value={values.category}
            onChange={(event) => update('category', event.target.value)}
            aria-invalid={Boolean(errors.category)}
          >
            <option value="">Choose a category…</option>
            {CATEGORIES.map((category) => (
              <option key={category.code} value={category.code}>
                {category.label}
              </option>
            ))}
          </Select>
        </Field>

        <Field
          label="What happened"
          htmlFor="edit-description"
          error={errors.description}
          hint={<ProvenanceTag provenance={incident.description.provenance} showIcon={false} />}
        >
          <Textarea
            id="edit-description"
            rows={5}
            value={values.description}
            onChange={(event) => update('description', event.target.value)}
            aria-invalid={Boolean(errors.description)}
            placeholder="Describe the incident in your own words."
          />
        </Field>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label="Date of incident"
            htmlFor="edit-occurredAt"
            error={errors.occurredAt}
            hint={<ProvenanceTag provenance={incident.occurredAt.provenance} showIcon={false} />}
          >
            <Input
              id="edit-occurredAt"
              type="date"
              value={values.occurredAt}
              max={new Date().toISOString().slice(0, 10)}
              onChange={(event) => update('occurredAt', event.target.value)}
              aria-invalid={Boolean(errors.occurredAt)}
            />
          </Field>

          <Field
            label="Approximate time"
            htmlFor="edit-timeApprox"
            hint={<ProvenanceTag provenance={incident.timeApprox.provenance} showIcon={false} />}
          >
            <Input
              id="edit-timeApprox"
              placeholder="e.g. around 7:30 pm"
              value={values.timeApprox}
              onChange={(event) => update('timeApprox', event.target.value)}
            />
          </Field>
        </div>

        <Field
          label="Platform or service"
          htmlFor="edit-platform"
          error={errors.platform}
          hint={<ProvenanceTag provenance={incident.platform.provenance} showIcon={false} />}
        >
          <Input
            id="edit-platform"
            placeholder="e.g. Google Pay, Instagram, Gmail"
            value={values.platform}
            onChange={(event) => update('platform', event.target.value)}
            aria-invalid={Boolean(errors.platform)}
          />
        </Field>

        <Field
          label="Suspect identifiers"
          htmlFor="edit-suspects"
          hint={<ProvenanceTag provenance={incident.suspects.provenance} showIcon={false} />}
        >
          <Textarea
            id="edit-suspects"
            rows={3}
            value={values.suspects}
            onChange={(event) => update('suspects', event.target.value)}
            placeholder="One per line: phone number, UPI ID, email address or profile link"
          />
          <button
            type="button"
            onClick={() => update('suspects', 'No identifier available')}
            className="mt-1.5 text-[11px] text-ink-3 underline decoration-line-strong underline-offset-2 hover:text-ink"
          >
            I do not have any suspect details
          </button>
        </Field>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label="Amount lost (₹)"
            htmlFor="edit-lossAmount"
            error={errors.lossAmount}
            hint={<ProvenanceTag provenance={incident.financialLoss.provenance} showIcon={false} />}
          >
            <Input
              id="edit-lossAmount"
              inputMode="numeric"
              placeholder="0 if nothing was lost"
              value={values.lossAmount}
              onChange={(event) => update('lossAmount', event.target.value)}
              aria-invalid={Boolean(errors.lossAmount)}
            />
          </Field>

          <Field label="Payment method" htmlFor="edit-lossMethod" hint="Optional">
            <Input
              id="edit-lossMethod"
              placeholder="e.g. UPI, card, net banking"
              value={values.lossMethod}
              onChange={(event) => update('lossMethod', event.target.value)}
            />
          </Field>
        </div>

        <Field
          label="Actions already taken"
          htmlFor="edit-actionsTaken"
          error={errors.actionsTaken}
          hint={<ProvenanceTag provenance={incident.actionsTaken.provenance} showIcon={false} />}
        >
          <Textarea
            id="edit-actionsTaken"
            rows={3}
            value={values.actionsTaken}
            onChange={(event) => update('actionsTaken', event.target.value)}
            placeholder="One per line: informed my bank, called 1930, blocked my card…"
            aria-invalid={Boolean(errors.actionsTaken)}
          />
          <button
            type="button"
            onClick={() => update('actionsTaken', 'No action taken yet')}
            className="mt-1.5 text-[11px] text-ink-3 underline decoration-line-strong underline-offset-2 hover:text-ink"
          >
            Nothing has been done yet
          </button>
        </Field>

        {sensitiveWarning ? (
          <p
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-warn/30 bg-warn/[0.06] px-3 py-2 text-[11.5px] leading-relaxed text-warn"
          >
            <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
            {sensitiveWarning.label} It will be redacted from the generated report.
          </p>
        ) : null}
      </div>
    </Dialog>
  );
}
