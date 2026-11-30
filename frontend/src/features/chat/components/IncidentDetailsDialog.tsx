import { Dialog } from '@/components/ui/Dialog';
import { EvidencePanel } from '@/features/evidence/EvidencePanel';
import { FactsPanel } from '@/features/chat/components/FactsPanel';
import { ProgressRail } from '@/features/chat/components/ProgressRail';
import type { ChatProgress } from '@/types/chat';
import type { Incident } from '@/types/incident';

export function IncidentDetailsDialog({
  incident,
  progress,
  open,
  generating,
  onClose,
  onEdit,
  onGenerate,
  onDownload,
  onEvidenceChanged,
}: {
  incident: Incident;
  progress: ChatProgress;
  open: boolean;
  generating?: boolean;
  onClose: () => void;
  onEdit: () => void;
  onGenerate: () => void;
  onDownload: () => void;
  onEvidenceChanged: () => Promise<void>;
}) {
  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Incident progress"
      description="What has been collected so far, what is still missing, and the evidence attached to this report."
      size="lg"
    >
      <div className="space-y-5">
        <ProgressRail
          incident={incident}
          progress={progress}
          generating={generating}
          onEdit={onEdit}
          onGenerate={onGenerate}
          onDownload={onDownload}
        />
        <FactsPanel incident={incident} onEdit={onEdit} />
        <EvidencePanel
          incidentId={incident.id}
          evidence={incident.evidence}
          onChanged={onEvidenceChanged}
        />
      </div>
    </Dialog>
  );
}
