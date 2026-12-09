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
import { ReportPreviewDialog } from '@/features/report/ReportPreviewDialog';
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
        title: 'Report generated',
        description: 'Review the preview, then save it as a PDF. Nothing has been submitted.',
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

  async function handleDownload() {
    if (!incident || generating) return;
    if (report) {
      setReportOpen(true);
      return;
    }

    if (incident.status === 'report_generated') {
      setGenerating(true);
      try {
        const result = await reportService.get(incident.id);
        setReport(result);
        setReportOpen(true);
      } catch (cause) {
        toast({
          tone: 'error',
          title: 'Could not open the report',
          description: toUserMessage(cause),
        });
      } finally {
        setGenerating(false);
      }
      return;
    }

    await handleGenerate();
  }

  async function handleEvidenceChanged() {
    await refreshIncident();
    setReport(null);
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

  const canReport = Boolean(progress && progress.percent >= 100 && incident?.capabilities?.pdf !== false);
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
                onClick={() => void handleDownload()}
                loading={generating}
                icon={<Download className="size-4" />}
                className="px-2.5 sm:px-3"
              >
                <span className="hidden sm:inline">Download report</span>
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
                      onDownload={() => void handleDownload()}
                    />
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
            onClose={() => setDetailsOpen(false)}
            onEdit={() => {
              setDetailsOpen(false);
              setEditOpen(true);
            }}
            onGenerate={() => void handleGenerate()}
            onDownload={() => void handleDownload()}
            onEvidenceChanged={handleEvidenceChanged}
          />
          <IncidentEditDialog
            incident={incident}
            open={editOpen}
            onClose={() => setEditOpen(false)}
            onSaved={() => {
              setReport(null);
              void refreshIncident();
              void reloadConversations();
            }}
          />
          <ReportPreviewDialog
            report={report}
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
