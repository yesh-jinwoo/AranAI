import { Link } from 'react-router-dom';
import { FlaskConical } from 'lucide-react';
import { APP_NAME, ROUTES } from '@/lib/constants';
import { env } from '@/lib/env';
import { cn } from '@/lib/cn';

export function ShieldMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path
        d="M12 3 20 5.8v6.1c0 4.9-3.3 8.3-8 9.6-4.7-1.3-8-4.7-8-9.6V5.8L12 3Z"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
      <path
        d="m8.6 11.9 2.3 2.3 4.5-4.6"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Logo({ to = ROUTES.home, compact = false }: { to?: string; compact?: boolean }) {
  return (
    <Link
      to={to}
      className="group inline-flex items-center gap-2.5 rounded-lg focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink"
      aria-label={`${APP_NAME} home`}
    >
      <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-ink text-white transition-opacity group-hover:opacity-85">
        <ShieldMark className="size-[18px]" />
      </span>
      {!compact ? (
        <span className="flex flex-col leading-none">
          <span className="text-[14px] font-semibold tracking-tight text-ink">{APP_NAME}</span>
          <span className="mt-1 text-[9px] font-medium tracking-[0.14em] text-ink-3 uppercase">
            Cyber crime reporting
          </span>
        </span>
      ) : null}
    </Link>
  );
}

export function AiAvatar({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        'grid size-7 shrink-0 place-items-center rounded-full bg-ink text-white',
        className,
      )}
      aria-hidden="true"
    >
      <ShieldMark className="size-3.5" />
    </span>
  );
}

export function DemoModeBadge({ className }: { className?: string }) {
  if (!env.isMock) return null;
  return (
    <span
      title="Responses are produced by a rule-based demo engine, not the trained model."
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border border-line bg-base-2 px-2 py-0.5 text-[10px] font-medium tracking-wide text-ink-3 uppercase',
        className,
      )}
    >
      <FlaskConical className="size-3" aria-hidden="true" />
      Demo mode
    </span>
  );
}
