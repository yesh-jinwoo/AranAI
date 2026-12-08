import { useState } from 'react';
import { Check, ChevronDown, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { Select } from '@/components/ui/Input';
import { ConfidenceMeter } from '@/features/incidents/components/CategoryBadge';
import { CATEGORIES } from '@/lib/constants';
import type { ClassificationProposal } from '@/types/chat';

export function ClassificationCard({
  classification,
  busy,
  onConfirm,
}: {
  classification: ClassificationProposal;
  busy: boolean;
  onConfirm: (categoryCode: string) => void | Promise<void>;
}) {
  const [changing, setChanging] = useState(false);
  const [selected, setSelected] = useState(classification.category.code);

  return (
    <section
      aria-labelledby="classification-heading"
      className="rounded-2xl border border-line bg-base-2/70 p-4 sm:p-5"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="flex items-center gap-1.5 text-[10px] font-semibold tracking-[0.14em] text-ink-3 uppercase">
            <Sparkles className="size-3" aria-hidden="true" />
            Suggested category
          </p>
          <h2 id="classification-heading" className="mt-1.5 text-[15px] font-semibold text-ink">
            {classification.category.label}
          </h2>
          {classification.confidence !== null ? <ConfidenceMeter confidence={classification.confidence} className="mt-2" /> : <p className="mt-2 text-xs text-ink-3">{classification.rationale[0] ?? 'Please confirm this suggestion.'}</p>}
        </div>
      </div>

      <p className="mt-3 text-[12px] leading-relaxed text-ink-3">
        This is a suggestion, not a confirmed classification. Confirm it to continue, or choose the
        category that fits best.
      </p>

      {changing ? (
        <div className="mt-3 space-y-2.5">
          <label htmlFor="classification-select" className="sr-only">
            Choose a category
          </label>
          <Select
            id="classification-select"
            value={selected}
            onChange={(event) => setSelected(event.target.value)}
          >
            {CATEGORIES.map((category) => (
              <option key={category.code} value={category.code}>
                {category.label}
              </option>
            ))}
          </Select>
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              loading={busy}
              onClick={() => void onConfirm(selected)}
              icon={<Check className="size-3.5" />}
            >
              Use this category
            </Button>
            <Button size="sm" variant="quiet" onClick={() => setChanging(false)} disabled={busy}>
              Cancel
            </Button>
          </div>
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap gap-2">
          <Button
            size="sm"
            loading={busy}
            onClick={() => void onConfirm(classification.category.code)}
            icon={<Check className="size-3.5" />}
          >
            Looks right
          </Button>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => setChanging(true)}
            disabled={busy}
            icon={<ChevronDown className="size-3.5" />}
          >
            Change category
          </Button>
        </div>
      )}
    </section>
  );
}
