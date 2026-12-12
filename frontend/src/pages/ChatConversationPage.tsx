import { EvidencePreview } from '@/features/evidence/EvidencePreview';
import { EvidenceReview } from '@/features/evidence/EvidenceReview';
import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { Download, Eraser, ListTree, RotateCcw, ShieldAlert } from 'lucide-react';
import { ChatLayout } from '@/components/chat/ChatLayout';
import { Button } from '@/components/ui/Button';
import { Alert } from '@/components/ui/Alert';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { Skeleton } from '@/components/ui/Feedback';
import { ChatComposer } from '@/features/chat/components/ChatComposer';
import { ChatMessageList } from '@/features/chat/components/ChatMessageList';
import { ClassificationCard } from '@/features/chat/components/ClassificationCard';
import { ConversationProgress } from '@/features/chat/components/ConversationProgress';
import { IncidentDetailsDialog } from '@/features/chat/components/IncidentDetailsDialog';
import { IncidentEditDialog } from '@/features/chat/components/IncidentEditDialog';
import { IncidentSummaryCard } from '@/features/chat/components/IncidentSummaryCard';
import { EvidenceSummaryPanel } from '@/features/report/EvidenceSummaryPanel';
import { ReportDraftDialog } from '@/features/report/ReportDraftDialog';
import { ReportPreviewDialog } from '@/features/report/ReportPreviewDialog';
import { ReportReviewDialog } from '@/features/report/ReportReviewDialog';
import { TimelineList } from '@/features/report/TimelineList';
import { useChatSession } from '@/features/chat/useChatSession';
import { useConversationHistory } from '@/features/incidents/useConversationHistory';
import { useToast } from '@/context/ToastContext';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { ROUTES } from '@/lib/constants';
import { conversationTitle } from '@/lib/incident';
import { toUserMessage } from '@/lib/errors';
import { ACCEPT_ATTRIBUTE, validateEvidenceFiles } from '@/lib/validation/fileRules';
import { evidenceService } from '@/services/evidenceService';
import { reportService } from '@/services/reportService';
import type { IncidentReport } from '@/types/report';

interface LocationState {
  initialMessage?: string;
}

export function ChatConversationPage() {
  const { incidentId = '' } = useParams();
  return <Conversation key={incidentId} incidentId={incidentId} />;
}

function Conversation({ incidentId }: { incidentId: string }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { toast } = useToast();

  const {
    incident,
    messages,
    classification,
    progress,
    conversationState,
    suggestions,
    status,
    loadError,
    sending,
    sendError,
    latestDraft,
    setLatestDraft,
    latestTimeline,
    setLatestTimeline,
    latestEvidenceSummary,
    setLatestEvidenceSummary,
    latestReview,
    setLatestReview,
    reload,
    send,
    retry,
    confirmCategory,
    refreshIncident,
    appendNotice,
    resetConversation,
  } = useChatSession(incidentId);
  const { incidents, status: listStatus, reload: reloadConversations, remove, clear } =
    useConversationHistory();

  const [detailsOpen, setDetailsOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [report, setReport] = useState<IncidentReport | null>(null);
  const [generating, setGenerating] = useState(false);
  const [draftOpen, setDraftOpen] = useState(false);
  const [generatingDraft, setGeneratingDraft] = useState(false);
  const [draftError, setDraftError] = useState<string | null>(null);
  const [timelineLoading, setTimelineLoading] = useState(false);
  const [timelineError, setTimelineError] = useState<string | null>(null);
  const [evidenceSummaryLoading, setEvidenceSummaryLoading] = useState(false);
  const [evidenceSummaryError, setEvidenceSummaryError] = useState<string | null>(null);
  const [selectedEvidenceRef, setSelectedEvidenceRef] = useState<string | null>(null);
  const [reviewOpen, setReviewOpen] = useState(false);
  const [openingReview, setOpeningReview] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [uploadPercent, setUploadPercent] = useState(0);
  const [attaching, setAttaching] = useState(false);
  const [clearChatOpen, setClearChatOpen] = useState(false);
  const [clearing, setClearing] = useState(false);

  const evidenceInputRef = useRef<HTMLInputElement>(null);
  const initialSentRef = useRef(false);
  const lastUpdatedRef = useRef<string | null>(null);

  useDocumentTitle(incident ? conversationTitle(incident) : 'Conversation');

  useEffect(() => {
    if (status !== 'ready' || !incident) return;
    const state = location.state as LocationState | null;
    const initial = state?.initialMessage?.trim();
    if (!initial || initialSentRef.current) return;

    initialSentRef.current = true;
    navigate(location.pathname, { replace: true, state: null });
    void send(initial);
  }, [status, incident, location, navigate, send]);

  useEffect(() => {
    if (!incident) return;
    if (lastUpdatedRef.current === incident.updatedAt) return;
    lastUpdatedRef.current = incident.updatedAt;
    void reloadConversations();
  }, [incident, reloadConversations]);

  const [pendingFiles, setPendingFiles] = useState<File[]>([]);
  const [readings, setReadings] = useState<Record<string, import('@/types/evidence').EvidenceItem>>({});
  async function handleFiles(files: File[]) {
    if (!incident || files.length === 0) return;
    setAttaching(true);
    try {
      const { valid, errors } = validateEvidenceFiles(files, incident.evidence.length);
      if (errors.length > 0) {
        toast({
          tone: 'error',
          title: 'Some files were not attached',
          description: errors.join(' '),
        });
      }

      let uploaded = 0;
      for (const file of valid) {
        try {
          setUploadPercent(0);
          const result = await evidenceService.upload(incident.id, file, setUploadPercent);
          setReadings(v => ({...v, [result.id]:result}));
          uploaded += 1;
        } catch (cause) {
          toast({
            tone: 'error',
            title: `Could not attach ${file.name}`,
            description: toUserMessage(cause),
          });
        }
      }

      if (uploaded > 0) {
        await refreshIncident();
        setReport(null);
        setLatestDraft((d) => (d ? { ...d, stale: true } : null));
        appendNotice(
          `${uploaded} evidence file${uploaded === 1 ? '' : 's'} attached. Keep the originals on your device as well.`,
        );
        toast({
          tone: 'success',
          title: `${uploaded} file${uploaded === 1 ? '' : 's'} attached`,
          description: 'Never upload a document showing an OTP, PIN or full card number.',
        });
      }
    } finally {
      setAttaching(false);
    }
  }

  async function handleGenerate() {
    if (!incident || generating) return;
    setGenerating(true);
    try {
      const result = await reportService.generate(incident.id);
      setReport(result);
      setReportOpen(true);
      setDetailsOpen(false);
      await refreshIncident();
      await reloadConversations();
      toast({
        tone: 'success',
        title: 'Report opened',
        description: 'Review and confirm the filing details before saving a PDF.',
      });
    } catch (cause) {
      toast({
        tone: 'error',
        title: 'Could not generate the report',
        description: toUserMessage(cause),
      });
    } finally {
      setGenerating(false);
    }
  }

  async function handleGenerateDraft() {
    if (!incident || generatingDraft) return;
    setGeneratingDraft(true);
    setDraftError(null);
    try {
      const result = await reportService.generateDraft(incident.id, {
        expectedRevision: incident.version,
      });
      setLatestDraft(result);
      setDraftOpen(true);
      setDetailsOpen(false);
    } catch (cause) {
      const msg = toUserMessage(cause);
      setDraftError(msg);
      toast({
        tone: 'error',
        title: 'Could not generate draft report',
        description: msg,
      });
    } finally {
      setGeneratingDraft(false);
    }
  }

  async function handleRefreshTimeline() {
    if (!incident || timelineLoading) return;
    setTimelineLoading(true);
    setTimelineError(null);
    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
      const result = await reportService.getTimeline(incident.id, tz);
      setLatestTimeline(result);
    } catch (cause) {
      setTimelineError(toUserMessage(cause));
    } finally {
      setTimelineLoading(false);
    }
  }

  async function handleRefreshEvidenceSummary() {
    if (!incident || evidenceSummaryLoading) return;
    setEvidenceSummaryLoading(true);
    setEvidenceSummaryError(null);
    try {
      const result = await reportService.getEvidenceSummary(incident.id);
      setLatestEvidenceSummary(result);
    } catch (cause) {
      setEvidenceSummaryError(toUserMessage(cause));
    } finally {
      setEvidenceSummaryLoading(false);
    }
  }

  async function handleOpenReview() {
    if (!incident || openingReview) return;
    setOpeningReview(true);
    try {
      const result = await reportService.createOrGetReview(incident.id);
      setLatestReview(result);
      setReviewOpen(true);
      setDetailsOpen(false);
    } catch (cause) {
      toast({
        tone: 'error',
        title: 'Could not open report review',
        description: toUserMessage(cause),
      });
    } finally {
      setOpeningReview(false);
    }
  }

  async function handleDownloadReviewPdf() {
    if (!incident || !latestReview || downloadingPdf) return;
    setDownloadingPdf(true);
    try {
      const res = await reportService.downloadReportPdf(incident.id, latestReview.reportId);
      toast({
        tone: 'success',
        title: 'PDF downloaded',
        description: res.filename,
      });
    } catch (cause) {
      toast({
        tone: 'error',
        title: 'Could not download PDF',
        description: toUserMessage(cause),
      });
    } finally {
      setDownloadingPdf(false);
    }
  }

  async function handleEvidenceChanged() {
    await refreshIncident();
    setReport(null);
    setLatestDraft((d) => (d ? { ...d, stale: true } : null));
    await reloadConversations();
  }

  async function handleDeleteConversation(item: (typeof incidents)[number]) {
    await remove(item);
    if (item.id === incidentId) navigate(ROUTES.home);
  }

  async function handleClearHistory() {
    await clear();
    navigate(ROUTES.home);
  }

  async function handleClearChat() {
    if (clearing) return;
    setClearing(true);
    try {
      await resetConversation();
      setReport(null);
      setReportOpen(false);
      setDraftOpen(false);
      setReviewOpen(false);
      setDraftError(null);
      setTimelineError(null);
      setEvidenceSummaryError(null);
      setSelectedEvidenceRef(null);
      setDetailsOpen(false);
      lastUpdatedRef.current = null;
      await reloadConversations();
      setClearChatOpen(false);
      toast({ tone: 'success', title: 'Conversation cleared' });
    } catch (cause) {
      toast({
        tone: 'error',
        title: 'Could not clear the conversation',
        description: toUserMessage(cause),
      });
    } finally {
      setClearing(false);
    }
  }

  const canReport = Boolean(incident && incident.capabilities?.pdf !== false);
  const showSummary =
    Boolean(incident) &&
    (conversationState === 'ready_for_review' || incident?.status === 'report_generated');
  const showClassification =
    !messages.filter(m => m.role === 'assistant').at(-1)?.guidance &&
    conversationState === 'awaiting_confirmation' &&
    classification !== null &&
    classification.status === 'proposed';

  const scrollSignal = `${conversationState}-${incident?.status ?? ''}-${incident?.evidence.length ?? 0}`;

  if (status === 'error' || (!incident && status === 'ready')) {
    return (
      <ChatLayout
        conversations={incidents}
        conversationsLoading={listStatus === 'loading'}
        onNewChat={() => navigate(ROUTES.home)}
        onDeleteConversation={handleDeleteConversation}
        onClearHistory={handleClearHistory}
        header={
          <span className="text-[13px] font-medium text-ink">Conversation unavailable</span>
        }
      >
        <div className="mx-auto max-w-lg px-4 py-16">
          <Alert tone="danger" title="We could not load this conversation">
            <p>{loadError ?? 'This conversation no longer exists in this browser session.'}</p>
          </Alert>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button onClick={() => void reload()} icon={<RotateCcw className="size-4" />}>
              Try again
            </Button>
            <Button variant="secondary" onClick={() => navigate(ROUTES.home)}>
              Start a new conversation
            </Button>
          </div>
        </div>
      </ChatLayout>
    );
  }

  return (
    <ChatLayout
      conversations={incidents}
      activeId={incidentId}
      conversationsLoading={listStatus === 'loading'}
      onNewChat={() => navigate(ROUTES.home)}
      onDeleteConversation={handleDeleteConversation}
      onClearHistory={handleClearHistory}
      header={
        <div className="flex items-center gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <h1 className="truncate text-[13px] font-medium text-ink">
                {incident ? conversationTitle(incident) : 'Conversation'}
              </h1>
              {incident ? (
                <span className="hidden font-mono text-[10px] text-ink-3 sm:inline">
                  {incident.reference}
                </span>
              ) : null}
            </div>
            {progress ? <ConversationProgress progress={progress} className="mt-1" /> : null}
          </div>

          <div className="flex shrink-0 items-center gap-1.5">
            <Button
              variant="ghost"
              size="sm"
              aria-label="Details"
              onClick={() => setDetailsOpen(true)}
              disabled={!incident}
              icon={<ListTree className="size-4" />}
              className="px-2 sm:px-3"
            >
              <span className="hidden sm:inline">Details</span>
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setClearChatOpen(true)}
              disabled={!incident || messages.length === 0 || sending}
              icon={<Eraser className="size-4" />}
              aria-label="Clear this conversation"
              title="Clear this conversation"
              className="px-2"
            />
            {canReport ? (
              <Button
                size="sm"
                onClick={() => void handleGenerate()}
                loading={generating}
                icon={<Download className="size-4" />}
                className="px-2.5 sm:px-3"
              >
                <span className="hidden sm:inline">Review report</span>
                <span className="sm:hidden">Report</span>
              </Button>
            ) : null}
          </div>
        </div>
      }
      composer={
        <>
          <input
            ref={evidenceInputRef}
            type="file"
            accept={ACCEPT_ATTRIBUTE}
            multiple
            className="sr-only"
            tabIndex={-1}
            aria-hidden="true"
            onChange={(event) => {
              const files = Array.from(event.target.files ?? []);
              event.target.value = '';
              setPendingFiles(files);
            }}
          />
          {attaching && <p role="status" className="text-xs text-ink-3"><progress aria-label="Attachment processing" value={uploadPercent < 100 ? uploadPercent : undefined} max={100} /> {uploadPercent < 100 ? `Uploading ${uploadPercent}%` : 'Analyzing evidence…'}</p>}
      <EvidencePreview files={pendingFiles} onClose={() => setPendingFiles([])}
        onUpload={() => { setPendingFiles([]); void handleFiles(pendingFiles); }}/>
          <ChatComposer
            onSend={send}
            suggestions={conversationState === 'ready_for_review' ? [] : suggestions}
            disabled={sending || status !== 'ready'}
            placeholder={
              conversationState === 'ready_for_review'
                ? 'Add a detail, or ask what to do next…'
                : 'Describe what happened, or answer the question above…'
            }
            onAttach={incident && incident.capabilities?.uploads !== false ? () => evidenceInputRef.current?.click() : undefined}
            attaching={attaching}
            attachedCount={incident?.evidence.length}
          />
        </>
      }
    >
      <div className="mx-auto w-full max-w-3xl px-3 py-6 sm:px-6 sm:py-8">
        {status === 'loading' || !incident ? (
          <div className="space-y-5">
            <div className="flex gap-3">
              <Skeleton className="size-8 shrink-0 rounded-[10px]" />
              <div className="w-full space-y-2">
                <Skeleton className="h-16 w-[85%] rounded-2xl" />
                <Skeleton className="h-3 w-24" />
              </div>
            </div>
            <div className="ml-auto w-[70%] space-y-2">
              <Skeleton className="h-12 w-full rounded-2xl" />
              <Skeleton className="ml-auto h-3 w-16" />
            </div>
          </div>
        ) : (
          <>
            <ChatMessageList
              messages={messages}
              sending={sending}
              incidentReference={incident.reference}
              onRetry={(message) => void retry(message.id, message.content)}
              scrollSignal={scrollSignal}
              footer={
                <>
                  {incident.evidence.filter(e => e.fields).map(e => <EvidenceReview key={e.id} incidentId={incident.id} knownAmount={incident.financialLoss.value?.amount} item={readings[e.id]?.revision === e.revision ? readings[e.id] : {...e,fields:e.fields?.map((f,i)=>({...f,value:f.value ?? readings[e.id]?.fields?.[i]?.value}))}} refresh={refreshIncident}/> )}
                  {showClassification && classification ? (
                    <ClassificationCard
                      classification={classification}
                      busy={sending}
                      onConfirm={confirmCategory}
                    />
                  ) : null}
                  {showSummary ? (
                    <IncidentSummaryCard
                      incident={incident}
                      generating={generating}
                      onEdit={() => setEditOpen(true)}
                      onAttach={() => evidenceInputRef.current?.click()}
                      onGenerate={() => void handleGenerate()}
                      onDownload={() => void handleGenerate()}
                    />
                  ) : null}
                  {latestDraft && latestDraft.metadata.incidentId === incident.id ? (
                    <section
                      aria-label="Draft report ready"
                      className="rounded-xl border border-line bg-base-2/80 p-3.5 text-[12.5px]"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="inline-flex items-center rounded border border-amber-300 bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold tracking-wide text-amber-900 uppercase">
                            Draft
                          </span>
                          <span className="font-medium text-ink">{latestDraft.title}</span>
                          {latestDraft.stale || latestDraft.metadata.sourceRevision !== incident.version ? (
                            <span className="text-[11px] text-amber-800">(Needs regeneration)</span>
                          ) : null}
                        </div>
                        <div className="flex items-center gap-2">
                          <Button size="sm" variant="secondary" onClick={() => setDraftOpen(true)}>
                            View draft
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            loading={generatingDraft}
                            onClick={() => void handleGenerateDraft()}
                          >
                            Regenerate
                          </Button>
                        </div>
                      </div>
                    </section>
                  ) : null}
                  {latestTimeline && latestTimeline.incidentId === incident.id ? (
                    <section
                      aria-label="Incident timeline"
                      className="rounded-xl border border-line bg-base-2/80 p-3.5 text-[12.5px] space-y-2.5"
                    >
                      <h3 className="text-[11px] font-semibold tracking-[0.12em] text-ink-3 uppercase">
                        Incident timeline
                      </h3>
                      <TimelineList
                        timeline={latestTimeline}
                        loading={timelineLoading}
                        error={timelineError}
                        onRefresh={() => void handleRefreshTimeline()}
                        onSelectReference={(code) => setSelectedEvidenceRef(code)}
                      />
                    </section>
                  ) : null}
                  {latestEvidenceSummary && latestEvidenceSummary.incidentId === incident.id ? (
                    <section
                      aria-label="Evidence summary"
                      className="rounded-xl border border-line bg-base-2/80 p-3.5 text-[12.5px] space-y-2.5"
                    >
                      <h3 className="text-[11px] font-semibold tracking-[0.12em] text-ink-3 uppercase">
                        Evidence summary
                      </h3>
                      <EvidenceSummaryPanel
                        summary={latestEvidenceSummary}
                        loading={evidenceSummaryLoading}
                        error={evidenceSummaryError}
                        selectedReferenceCode={selectedEvidenceRef}
                        onSelectReference={(code) => setSelectedEvidenceRef(code)}
                        onRefresh={() => void handleRefreshEvidenceSummary()}
                      />
                    </section>
                  ) : null}
                  {(!latestReview || latestReview.incidentId !== incident.id) &&
                  incident.latestReport ? (
                    <section
                      aria-label="Persisted report status"
                      className="rounded-xl border border-line bg-base-2/80 p-3.5 text-[12.5px]"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="inline-flex items-center rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold tracking-wide text-slate-900 uppercase">
                            {incident.latestReport.stale
                              ? 'stale'
                              : incident.latestReport.lifecycleState.replace(/_/g, ' ')}
                          </span>
                          <span className="font-mono text-[11px] text-ink-3">
                            {incident.latestReport.reportReference}
                          </span>
                          <span className="text-ink-2">v{incident.latestReport.reportRevision}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => {
                              const lr = incident.latestReport;
                              if (!lr) return;
                              void reportService
                                .getReview(incident.id, lr.reportId)
                                .then((rev) => {
                                  setLatestReview(rev);
                                  setReviewOpen(true);
                                })
                                .catch(() => {
                                  void handleOpenReview();
                                });
                            }}
                          >
                            Open report
                          </Button>
                          {incident.latestReport.exportEligible && !incident.latestReport.stale ? (
                            <Button
                              size="sm"
                              loading={downloadingPdf}
                              icon={<Download className="size-3.5" />}
                              onClick={() => {
                                const lr = incident.latestReport;
                                if (!lr) return;
                                void reportService.downloadReportPdf(incident.id, lr.reportId);
                              }}
                            >
                              Download PDF
                            </Button>
                          ) : null}
                        </div>
                      </div>
                    </section>
                  ) : null}
                  {latestReview && latestReview.incidentId === incident.id ? (
                    <section
                      aria-label="Report review ready"
                      className="rounded-xl border border-line bg-base-2/80 p-3.5 text-[12.5px]"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="inline-flex items-center rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold tracking-wide text-slate-900 uppercase">
                            {latestReview.lifecycleState.replace(/_/g, ' ')}
                          </span>
                          <span className="font-medium text-ink">{latestReview.content.title}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <Button size="sm" variant="secondary" onClick={() => setReviewOpen(true)}>
                            Open review
                          </Button>
                          {latestReview.lifecycleState === 'approved' &&
                          !latestReview.stale &&
                          latestReview.sourceIncidentRevision === incident.version ? (
                            <Button
                              size="sm"
                              loading={downloadingPdf}
                              icon={<Download className="size-3.5" />}
                              onClick={() => void handleDownloadReviewPdf()}
                            >
                              Download PDF
                            </Button>
                          ) : null}
                        </div>
                      </div>
                    </section>
                  ) : null}
                </>
              }
            />

            {sendError ? (
              <Alert tone="danger" title="Your message was not sent" className="mt-5">
                <div className="flex flex-wrap items-center gap-3">
                  <span>{sendError}</span>
                  <button
                    type="button"
                    onClick={() => void reload()}
                    className="inline-flex items-center gap-1 text-[11px] font-medium text-ink-2 underline decoration-line-strong underline-offset-2 hover:text-ink"
                  >
                    <RotateCcw className="size-3" aria-hidden="true" />
                    Reload conversation
                  </button>
                </div>
              </Alert>
            ) : null}

            {progress && progress.percent < 100 && incident.description?.value && messages.length > 0 ? (
              <p className="mt-5 flex items-start gap-2 rounded-lg border border-line bg-base-2 px-3 py-2 text-[10.5px] leading-relaxed text-ink-3">
                <ShieldAlert className="mt-0.5 size-3.5 shrink-0 text-ink-3" aria-hidden="true" />
                You can stop at any time. If money was lost, call 1930 and contact your bank as soon
                as possible — do not wait for this report.
              </p>
            ) : null}
          </>
        )}
      </div>

      {incident && progress ? (
        <>
          <IncidentDetailsDialog
            incident={incident}
            progress={progress}
            open={detailsOpen}
            generating={generating}
            generatingDraft={generatingDraft}
            openingReview={openingReview}
            onClose={() => setDetailsOpen(false)}
            onEdit={() => {
              setDetailsOpen(false);
              setEditOpen(true);
            }}
            onGenerate={() => void handleGenerate()}
            onGenerateDraft={() => void handleGenerateDraft()}
            onOpenReview={() => void handleOpenReview()}
            onDownload={() => void handleGenerate()}
            onEvidenceChanged={handleEvidenceChanged}
          />
          <IncidentEditDialog
            incident={incident}
            open={editOpen}
            onClose={() => setEditOpen(false)}
            onSaved={() => {
              setReport(null);
              setLatestDraft((d) => (d ? { ...d, stale: true } : null));
              void refreshIncident();
              void reloadConversations();
            }}
          />
          <ReportDraftDialog
            draft={latestDraft?.metadata.incidentId === incident.id ? latestDraft : null}
            open={draftOpen}
            currentRevision={incident.version}
            regenerating={generatingDraft}
            error={draftError}
            onClose={() => setDraftOpen(false)}
            onRegenerate={() => void handleGenerateDraft()}
          />
          <ReportReviewDialog
            review={latestReview?.incidentId === incident.id ? latestReview : null}
            open={reviewOpen}
            currentIncidentVersion={incident.version}
            onClose={() => setReviewOpen(false)}
            onChange={setLatestReview}
            onIncidentChanged={async () => {
              await refreshIncident();
              await reloadConversations();
            }}
            onDeleted={async () => {
              setLatestReview(null);
              await refreshIncident();
              await reloadConversations();
            }}
          />
          <ReportPreviewDialog
            key={report?.revision}
            report={report?.incidentId === incident.id ? report : null}
            onChange={setReport}
            onDeleted={() => { setReport(null); setReportOpen(false); }}
            open={reportOpen}
            onClose={() => setReportOpen(false)}
          />
          <ConfirmDialog
            open={clearChatOpen}
            title="Clear this conversation?"
            description="The messages in this conversation will be deleted. The incident details and any report already downloaded to your device are kept."
            confirmLabel="Clear conversation"
            tone="danger"
            loading={clearing}
            onConfirm={() => void handleClearChat()}
            onCancel={() => setClearChatOpen(false)}
          />
        </>
      ) : null}
    </ChatLayout>
  );
}
