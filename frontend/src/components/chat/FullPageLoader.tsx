import { ShieldMark } from '@/components/brand/Brand';
import { Spinner } from '@/components/ui/Feedback';

export function FullPageLoader({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="grid min-h-dvh place-items-center bg-base px-6">
      <div className="flex flex-col items-center gap-4 text-center">
        <span className="grid size-11 place-items-center rounded-xl bg-ink text-white">
          <ShieldMark className="size-6" />
        </span>
        <div className="flex items-center gap-2 text-[13px] text-ink-3">
          <Spinner />
          {label}
        </div>
      </div>
    </div>
  );
}
