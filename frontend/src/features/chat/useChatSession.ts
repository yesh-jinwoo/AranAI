import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { chatService } from '@/services/chatService';
import { incidentService } from '@/services/incidentService';
import { isFieldFilled, mergeIncident, requiredFieldKeys } from '@/lib/incident';
import { toUserMessage } from '@/lib/errors';
import { env } from '@/lib/env';
import type {
  ChatMessage,
  ChatProgress,
  ChatTurnResult,
  ClassificationProposal,
  ConversationState,
  SendMessageRequest,
} from '@/types/chat';
import type { Incident, IncidentFieldKey } from '@/types/incident';
import type {
  EvidenceSummaryResponse,
  IncidentTimeline,
  ReportDraft,
  ReportReviewResponse,
} from '@/types/report';

type LoadStatus = 'loading' | 'ready' | 'error';

function newId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return `msg_${crypto.randomUUID()}`;
  return `msg_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

function proposalFor(incident: Incident): ClassificationProposal | null {
  if (!env.isMock) return incident.classification ?? null;
  const value = incident.category.value;
  if (!value) return null;
  const confirmed = incident.category.provenance !== 'ai_suggested';
  return {
    category: value,
    confidence: incident.category.confidence ?? (confirmed ? 1 : 0.5),
    status: confirmed ? 'confirmed' : 'proposed',
    rationale: [],
    alternatives: [],
  };
}

function suggestionsFor(
  state: ConversationState,
  nextField: IncidentFieldKey | null,
): string[] {
  if (state === 'awaiting_confirmation') return ['Yes, that’s right', 'No, it’s different'];
  if (state === 'ready_for_review') return ['Review my report', 'Add evidence'];

  switch (nextField) {
    case 'category':
      return ['UPI fraud', 'Hacked social media account', 'Phishing email', 'Fake shopping website'];
    case 'occurredAt':
      return ['Today', 'Yesterday', 'Last week'];
    case 'platform':
      return ['Instagram', 'WhatsApp', 'Google Pay', 'Gmail'];
    case 'suspects':
      return ['I don’t have one', 'It was a phone number'];
    case 'financialLoss':
      return ['No loss', '₹5,000', '₹25,000'];
    case 'actionsTaken':
      return ['Blocked my card', 'Called my bank', 'Nothing yet'];
    default:
      return [];
  }
}

export function useChatSession(incidentId: string) {
  const [incident, setIncident] = useState<Incident | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [classification, setClassification] = useState<ClassificationProposal | null>(null);
  const [status, setStatus] = useState<LoadStatus>('loading');
  const [loadError, setLoadError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [latestDraft, setLatestDraft] = useState<ReportDraft | null>(null);
  const [latestTimeline, setLatestTimeline] = useState<IncidentTimeline | null>(null);
  const [latestEvidenceSummary, setLatestEvidenceSummary] =
    useState<EvidenceSummaryResponse | null>(null);
  const [latestReview, setLatestReview] = useState<ReportReviewResponse | null>(null);
  const sendingRef = useRef(false);

  const load = useCallback(async () => {
    setStatus('loading');
    setLoadError(null);
    try {
      const [loadedIncident, loadedMessages] = await Promise.all([
        incidentService.get(incidentId),
        chatService.getMessages(incidentId),
      ]);
      setIncident(loadedIncident);
      setMessages(loadedMessages);
      setClassification(proposalFor(loadedIncident));
      setStatus('ready');
    } catch (error) {
      setLoadError(toUserMessage(error));
      setStatus('error');
    }
  }, [incidentId]);

  useEffect(() => {
    void load();
  }, [load]);

  const pendingField = useMemo<IncidentFieldKey | null>(() => {
    if (!env.isMock) return incident?.nextField ?? null;
    if (!incident) return null;
    if (incident.category.provenance === 'ai_suggested') return null;
    const required = requiredFieldKeys(incident.category.value?.code);
    return required.find((key) => !isFieldFilled(incident, key)) ?? null;
  }, [incident]);

  const conversationState = useMemo<ConversationState>(() => {
    if (!env.isMock) return incident?.conversationState ?? 'collecting';
    if (!incident?.category.value) return 'collecting';
    if (incident.category.provenance === 'ai_suggested') return 'awaiting_confirmation';
    if (incident.completeness.percent >= 100) return 'ready_for_review';
    return 'collecting';
  }, [incident]);

  const progress = useMemo<ChatProgress | null>(() => {
    if (!env.isMock) return incident?.progress ?? null;
    if (!incident) return null;
    let stage: ChatProgress['stage'] = 'describe';
    if (incident.category.value) {
      stage = incident.category.provenance === 'ai_suggested' ? 'classify' : 'collect';
    }
    if (incident.completeness.percent >= 100) {
      stage = 'review';
    }
    return {
      stage,
      percent: incident.completeness.percent,
      completed: incident.completeness.completed,
      required: incident.completeness.required,
    };
  }, [incident]);

  const applyTurn = useCallback((turn: ChatTurnResult) => {
    setMessages((previous) => [...previous.map(m => m.id === turn.userMessage?.id ? { ...m, content: turn.userMessage.content } : m), ...turn.messages.filter(m => !previous.some(p => p.id === m.id))]);
    setIncident(previous => {
      if (!previous) return previous;
      if (env.isMock) return mergeIncident(previous, turn.incidentPatch);
      if ((turn.incidentPatch.version ?? 0) < previous.version) return previous;
      return { ...previous, ...turn.incidentPatch };
    });
    setClassification(turn.classification);
    if (turn.reportDraft) setLatestDraft(turn.reportDraft);
    if (turn.timeline) setLatestTimeline(turn.timeline);
    if (turn.evidenceSummary) setLatestEvidenceSummary(turn.evidenceSummary);
    if (turn.reportReview) setLatestReview(turn.reportReview);
    setSendError(null);
  }, []);

  const send = useCallback(
    async (content: string, retryId?: string) => {
      const text = content.trim();
      if (!text || sendingRef.current) return;

      const clientMessageId = retryId ?? newId();
      const optimistic: ChatMessage = {
        id: clientMessageId,
        role: 'user',
        kind: 'text',
        content: text,
        createdAt: new Date().toISOString(),
      };

      sendingRef.current = true;
      setSending(true);
      setSendError(null);
      setMessages((previous) => [...previous, optimistic]);

      const payload: SendMessageRequest = { clientMessageId, content: text, pendingField };

      try {
        const turn = await chatService.sendMessage(incidentId, payload);
        applyTurn(turn);
      } catch (error) {
        setSendError(toUserMessage(error));
        setMessages((previous) =>
          previous.map((message) =>
            message.id === clientMessageId ? { ...message, failed: true } : message,
          ),
        );
      } finally {
        sendingRef.current = false;
        setSending(false);
      }
    },
    [applyTurn, incidentId, pendingField],
  );

  const retry = useCallback(
    async (messageId: string, content: string) => {
      setMessages((previous) => previous.filter((message) => message.id !== messageId));
      await send(content, messageId);
    },
    [send],
  );

  const confirmCategory = useCallback(
    async (categoryCode: string) => {
      if (sendingRef.current) return;
      sendingRef.current = true;
      setSending(true);
      setSendError(null);
      try {
        const turn = await chatService.confirmCategory(incidentId, categoryCode);
        applyTurn(turn);
      } catch (error) {
        setSendError(toUserMessage(error));
      } finally {
        sendingRef.current = false;
        setSending(false);
      }
    },
    [applyTurn, incidentId],
  );

  const refreshIncident = useCallback(async () => {
    const refreshed = await incidentService.get(incidentId);
    setIncident(refreshed);
  }, [incidentId]);

  const appendNotice = useCallback((content: string) => {
    setMessages((previous) => [
      ...previous,
      {
        id: newId(),
        role: 'assistant',
        kind: 'notice',
        content,
        createdAt: new Date().toISOString(),
        demo: true,
      },
    ]);
  }, []);

  const resetConversation = useCallback(async () => {
    const reset = await chatService.resetConversation(incidentId);
    setIncident(reset);
    setMessages([]);
    setClassification(null);
    setLatestDraft(null);
    setLatestTimeline(null);
    setLatestEvidenceSummary(null);
    setLatestReview(null);
    setSendError(null);
  }, [incidentId]);

  const suggestions = useMemo(
    () => suggestionsFor(conversationState, pendingField),
    [conversationState, pendingField],
  );

  return {
    incident,
    messages,
    classification: env.isMock ? classification : incident?.classification ?? null,
    progress,
    conversationState,
    pendingField,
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
    reload: load,
    send,
    retry,
    confirmCategory,
    refreshIncident,
    appendNotice,
    resetConversation,
  };
}
