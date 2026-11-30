import { Check } from 'lucide-react';
import { cn } from '@/lib/cn';

export interface Step {
  id: string;
  label: string;
}

export function Stepper({ steps, current }: { steps: readonly Step[]; current: number }) {
  return (
    <ol className="space-y-0">
      {steps.map((step, index) => {
        const done = index < current;
        const active = index === current;
        const last = index === steps.length - 1;

        return (
          <li key={step.id} className="relative flex gap-3 pb-5 last:pb-0">
            {!last ? (
              <span
                aria-hidden="true"
                className={cn(
                  'absolute top-6 left-[11px] h-full w-px',
                  done ? 'bg-cyan/40' : 'bg-line',
                )}
              />
            ) : null}
            <span
              className={cn(
                'relative z-10 mt-0.5 grid size-6 shrink-0 place-items-center rounded-full border text-[11px] font-semibold',
                done
                  ? 'border-cyan/40 bg-cyan/15 text-cyan'
                  : active
                    ? 'border-cyan bg-cyan/10 text-cyan'
                    : 'border-line bg-base-2 text-ink-3',
              )}
              aria-hidden="true"
            >
              {done ? <Check className="size-3.5" /> : index + 1}
            </span>
            <div className="min-w-0">
              <p
                className={cn(
                  'text-[13px] leading-6',
                  active ? 'font-medium text-ink' : done ? 'text-ink-2' : 'text-ink-3',
                )}
              >
                {step.label}
              </p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
