import { Badge } from '@/components/ui/Badge';
import { cn } from '@/lib/cn';
import type { CategoryRef } from '@/types/incident';

export function CategoryBadge({ category, className }: { category: CategoryRef | null; className?: string }) {
  if (!category) {
    return (
      <Badge tone="neutral" className={className}>
        Not classified
      </Badge>
    );
  }
  return (
    <Badge tone="info" className={className}>
      {category.label}
    </Badge>
  );
}

export function confidenceBand(confidence: number): {
  label: string;
  tone: 'ok' | 'warn' | 'neutral';
} {
  if (confidence >= 0.75) return { label: 'Likely match', tone: 'ok' };
  if (confidence >= 0.5) return { label: 'Possible match — please confirm', tone: 'warn' };
  return { label: 'Unclear — please choose', tone: 'neutral' };
}

const BAR_TONES = {
  ok: 'bg-ok',
  warn: 'bg-warn',
  neutral: 'bg-ink-3',
} as const;

export function ConfidenceMeter({
  confidence,
  className,
}: {
  confidence: number;
  className?: string;
}) {
  const band = confidenceBand(confidence);
  const filled = Math.max(1, Math.round(confidence * 5));

  return (
    <div className={cn('flex items-center gap-2', className)}>
      <span className="flex gap-0.5" aria-hidden="true">
        {[0, 1, 2, 3, 4].map((index) => (
          <span
            key={index}
            className={cn(
              'h-1.5 w-2.5 rounded-full',
              index < filled ? BAR_TONES[band.tone] : 'bg-line',
            )}
          />
        ))}
      </span>
      <span className="text-[10px] text-ink-3">{band.label}</span>
    </div>
  );
}
