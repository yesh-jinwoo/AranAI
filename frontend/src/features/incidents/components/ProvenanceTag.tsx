import { Check, Cpu, Sparkles, User } from 'lucide-react';
import { PROVENANCE_META } from '@/lib/constants';
import { cn } from '@/lib/cn';
import type { Provenance } from '@/types/incident';

const ICONS = {
  user: User,
  ai_suggested: Sparkles,
  ai_confirmed: Check,
  system: Cpu,
} as const;

export function ProvenanceTag({
  provenance,
  className,
  showIcon = true,
}: {
  provenance: Provenance;
  className?: string;
  showIcon?: boolean;
}) {
  const meta = PROVENANCE_META[provenance];
  const Icon = ICONS[provenance];

  return (
    <span
      title={meta.description}
      className={cn(
        'inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium whitespace-nowrap',
        meta.className,
        className,
      )}
    >
      {showIcon ? <Icon className="size-2.5" aria-hidden="true" /> : null}
      {meta.short}
    </span>
  );
}
