import { useEffect, useState } from 'react';
import { apiClient } from '@/services/apiClient';
import { endpoints } from '@/services/endpoints';
import { env } from '@/lib/env';
import { Dialog } from '@/components/ui/Dialog';
import { EvidencePanel } from '@/features/evidence/EvidencePanel';
import { FactsPanel } from '@/features/chat/components/FactsPanel';
import { ProgressRail } from '@/features/chat/components/ProgressRail';
import type { ChatProgress } from '@/types/chat';
import type { Incident } from '@/types/incident';

interface Review {
  incidentId: string;
  revision: number;
  conflicts: { reason: string }[];
  completeness: { draftReady: boolean; reasons: string[]; unknown: string[]; skipped: string[] };
}

export function IncidentDetailsDialog({
  incident,
  progress,
  open,
  generating,
  generatingDraft,
  openingReview,
  onClose,
  onEdit,
  onGenerate,
  onGenerateDraft,
  onOpenReview,
  onDownload,
  onEvidenceChanged,
}: {
  incident: Incident;
  progress: ChatProgress;
  open: boolean;
  generating?: boolean;
  generatingDraft?: boolean;
  openingReview?: boolean;
  onClose: () => void;
  onEdit: () => void;
  onGenerate: () => void;
  onGenerateDraft?: () => void;
  onOpenReview?: () => void;
  onDownload: () => void;
  onEvidenceChanged: () => Promise<void>;
}) {
  const [review, setReview] = useState<Review | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!open || env.isMock) return;
    const controller = new AbortController();
    setReview(null);
    setFailed(false);
    apiClient.get<Review>(endpoints.incidents.consolidated(incident.id), { signal: controller.signal })
      .then(record => { if (!controller.signal.aborted) setReview(record); })
      .catch(() => { if (!controller.signal.aborted) setFailed(true); });
    return () => controller.abort();
  }, [incident.id, incident.version, open]);
  const current = review?.incidentId === incident.id && review.revision >= incident.version ? review : null;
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
          generatingDraft={generatingDraft}
          openingReview={openingReview}
          onEdit={onEdit}
          onGenerate={onGenerate}
          onGenerateDraft={onGenerateDraft}
          onOpenReview={onOpenReview}
          onDownload={onDownload}
        />
        {current && (
          <section aria-label="Incident review" className="rounded-lg border border-line p-3 text-sm">
            <p>{current.completeness.draftReady ? 'A draft can be prepared.' : 'Add an incident description to start a draft.'}</p>
            {[...new Set([...current.completeness.reasons, ...current.conflicts.map(c => c.reason)])]
              .map(reason => <p key={reason}>{reason}</p>)}
          </section>
        )}
        {failed && <p role="status">The current incident review could not be loaded.</p>}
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
