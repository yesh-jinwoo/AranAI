import type { ReactNode } from 'react';
import { INCIDENT_STATUS_META } from '@/lib/constants';
import { cn } from '@/lib/cn';
import type { IncidentStatus } from '@/types/incident';

export type BadgeTone = 'neutral' | 'info' | 'ok' | 'warn' | 'danger' | 'cyan';

const TONES: Record<BadgeTone, string> = {
  neutral: 'border-line bg-base-2 text-ink-2',
  info: 'border-line bg-base-2 text-ink-2',
  ok: 'border-ok/30 bg-ok/[0.06] text-ok',
  warn: 'border-warn/30 bg-warn/[0.06] text-warn',
  danger: 'border-danger/30 bg-danger/[0.06] text-danger',
  cyan: 'border-line bg-base-2 text-ink',
};

export function Badge({
  tone = 'neutral',
  className,
  children,
}: {
  tone?: BadgeTone;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium whitespace-nowrap',
        TONES[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StatusBadge({ status, className }: { status: IncidentStatus; className?: string }) {
  const meta = INCIDENT_STATUS_META[status];
  return (
    <Badge tone={meta.tone} className={className}>
      <span className="size-1.5 rounded-full bg-current" aria-hidden="true" />
      {meta.label}
    </Badge>
  );
}
