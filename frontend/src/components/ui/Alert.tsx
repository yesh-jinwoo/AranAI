import type { ReactNode } from 'react';
import { AlertTriangle, CheckCircle2, Info, ShieldAlert } from 'lucide-react';
import { cn } from '@/lib/cn';

type AlertTone = 'info' | 'success' | 'warning' | 'danger';

const TONES: Record<AlertTone, { wrapper: string; icon: string; Icon: typeof Info }> = {
  info: { wrapper: 'border-line bg-base-2', icon: 'text-ink-3', Icon: Info },
  success: { wrapper: 'border-ok/25 bg-ok/[0.05]', icon: 'text-ok', Icon: CheckCircle2 },
  warning: { wrapper: 'border-warn/25 bg-warn/[0.05]', icon: 'text-warn', Icon: AlertTriangle },
  danger: { wrapper: 'border-danger/25 bg-danger/[0.05]', icon: 'text-danger', Icon: ShieldAlert },
};

export function Alert({
  tone = 'info',
  title,
  children,
  className,
}: {
  tone?: AlertTone;
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  const config = TONES[tone];
  const Icon = config.Icon;

  return (
    <div
      className={cn('flex gap-3 rounded-xl border px-4 py-3', config.wrapper, className)}
      role={tone === 'danger' ? 'alert' : undefined}
    >
      <Icon className={cn('mt-0.5 size-4 shrink-0', config.icon)} aria-hidden="true" />
      <div className="min-w-0 space-y-1">
        {title ? <p className="text-sm font-medium text-ink">{title}</p> : null}
        <div className="text-sm leading-relaxed text-ink-2">{children}</div>
      </div>
    </div>
  );
}
