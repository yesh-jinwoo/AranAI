import { ProgressBar } from '@/components/ui/Feedback';
import { CHAT_STAGES } from '@/lib/constants';
import type { ChatProgress } from '@/types/chat';

const STAGE_COPY: Record<ChatProgress['stage'], string> = {
  describe: 'Describe',
  classify: 'Confirm category',
  collect: 'Details',
  evidence: 'Evidence',
  review: 'Review',
};

export function ConversationProgress({
  progress,
  className,
}: {
  progress: ChatProgress;
  className?: string;
}) {
  const stageLabel = STAGE_COPY[progress.stage];
  const currentIndex = Math.max(
    0,
    CHAT_STAGES.findIndex((stage) => stage.id === progress.stage),
  );

  return (
    <div className={className} title={`Stage ${currentIndex + 1} of ${CHAT_STAGES.length}`}>
      <div className="flex items-center gap-2">
        <span className="hidden text-[11px] text-ink-3 sm:inline">Progress</span>
        <ProgressBar
          value={progress.percent}
          label="Incident details collected"
          tone={progress.percent >= 100 ? 'ok' : 'accent'}
          className="w-16 sm:w-24"
        />
        <span className="text-[11px] font-medium text-ink-2">{progress.percent}%</span>
        <span className="hidden text-[11px] text-ink-3 md:inline">· {stageLabel}</span>
      </div>
    </div>
  );
}
