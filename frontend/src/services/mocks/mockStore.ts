import { computeCompleteness, emptyIncident, makeField, makeReference, mergeIncident, nowIso } from '@/lib/incident';
import { ApiError } from '@/lib/errors';
import type { ChatMessage } from '@/types/chat';
import type { EvidenceItem } from '@/types/evidence';
import type { IncidentReport } from '@/types/report';
import type { Incident } from '@/types/incident';

/**
 * In-browser demo store.
 *
 * This exists ONLY so the UI can be demonstrated before the FastAPI service is
 * available. It is selected by VITE_DATA_SOURCE=mock and every screen that uses
 * it shows a "Demo mode" badge.
 *
 * Persistence uses sessionStorage so a page refresh during a demo does not lose
 * the flow. This is acceptable for synthetic demo records only — the real API
 * integration never stores incident content in the browser.
 */

const STORAGE_KEY = 'sentinel.mock.state.v1';

interface MockState {
  incidents: Incident[];
  messages: Record<string, ChatMessage[]>;
}

let state: MockState | null = null;

export function uid(prefix = 'id'): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return `${prefix}_${crypto.randomUUID().slice(0, 13)}`;
  }
  return `${prefix}_${Math.random().toString(36).slice(2, 10)}`;
}

function daysAgo(days: number): string {
  return new Date(Date.now() - days * 86_400_000).toISOString();
}

function buildSeed(): MockState {
  const upi = emptyIncident('inc_demo_upi', makeReference(0));
  upi.createdAt = daysAgo(4);
  upi.updatedAt = daysAgo(1);
  upi.category = makeField({ code: 'upi_fraud', label: 'UPI / Payment Fraud' }, 'ai_confirmed', 0.82);
  upi.description = makeField(
    'I received a UPI collect request for ₹12,500 from a number I do not recognise. I approved it by mistake while trying to receive a payment for an item I was selling online.',
    'user',
  );
  upi.occurredAt = makeField(daysAgo(4).slice(0, 10), 'user');
  upi.timeApprox = makeField('Around 7:30 pm', 'user');
  upi.platform = makeField('Google Pay', 'user');
  upi.suspects = makeField(
    [
      { type: 'phone', value: '+91 98XXXXXX21' },
      { type: 'account', value: 'seller-help@okhdfcbank' },
    ],
    'user',
  );
  upi.financialLoss = makeField({ amount: 12500, currency: 'INR', method: 'UPI' }, 'user');
  upi.actionsTaken = makeField(['Informed my bank', 'Called the 1930 helpline', 'Filed a complaint on cybercrime.gov.in'], 'user');
  upi.completeness = computeCompleteness(upi);
  upi.status = 'ready_for_review';

  const phishing = emptyIncident('inc_demo_phish', makeReference(1));
  phishing.createdAt = daysAgo(1);
  phishing.updatedAt = daysAgo(0);
  phishing.category = makeField({ code: 'phishing', label: 'Phishing / Scam Email' }, 'ai_suggested', 0.64);
  phishing.description = makeField(
    'I got an email that looked like it came from my bank asking me to verify my account by clicking a link. I opened the link but did not enter anything.',
    'user',
  );
  phishing.occurredAt = makeField(daysAgo(1).slice(0, 10), 'user');
  phishing.platform = makeField('Gmail', 'user');
  phishing.completeness = computeCompleteness(phishing);
  phishing.status = 'collecting';

  return {
    incidents: [phishing, upi],
    messages: {
      [upi.id]: [
        {
          id: 'msg_seed_1',
          role: 'assistant',
          kind: 'text',
          content:
            'Thanks for describing this. I have enough detail to prepare a structured report. You can review every field, add evidence and download the PDF whenever you are ready.',
          createdAt: daysAgo(1),
          demo: true,
        },
      ],
    },
  };
}

function persist(): void {
  if (!state) return;
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Storage can be unavailable (private mode / quota). The demo still works in memory.
  }
}

function stripExpiredPreviews(parsed: MockState): MockState {
  for (const incident of parsed.incidents) {
    incident.evidence = incident.evidence.map((item) => {
      if (item.previewUrl?.startsWith('blob:')) {
        const { previewUrl: _previewUrl, ...rest } = item;
        return rest;
      }
      return item;
    });
  }
  return parsed;
}

function load(): MockState {
  if (state) return state;
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (raw) {
      state = stripExpiredPreviews(JSON.parse(raw) as MockState);
      return state;
    }
  } catch {
    // fall through to a fresh seed
  }
  state = buildSeed();
  persist();
  return state;
}

function find(id: string): Incident {
  const incident = load().incidents.find((item) => item.id === id);
  if (!incident) {
    throw new ApiError('Incident not found', { code: 'not_found', status: 404 });
  }
  return incident;
}

const reports = new Map<string, IncidentReport>();

export const mockStore = {
  reports,
  listIncidents(): Incident[] {
    return [...load().incidents].sort(
      (a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime(),
    );
  },

  getIncident(id: string): Incident {
    return structuredClone(find(id));
  },

  createIncident(): Incident {
    const current = load();
    const incident = emptyIncident(uid('inc'), makeReference(current.incidents.length));
    current.incidents.unshift(incident);
    persist();
    return structuredClone(incident);
  },

  patchIncident(id: string, patch: Partial<Incident>): Incident {
    const current = load();
    const index = current.incidents.findIndex((item) => item.id === id);
    if (index === -1) throw new ApiError('Incident not found', { code: 'not_found', status: 404 });
    const merged = mergeIncident(current.incidents[index], patch);
    current.incidents[index] = merged;
    persist();
    return structuredClone(merged);
  },

  addEvidence(id: string, item: EvidenceItem): Incident {
    const current = load();
    const index = current.incidents.findIndex((entry) => entry.id === id);
    if (index === -1) throw new ApiError('Incident not found', { code: 'not_found', status: 404 });
    const incident = current.incidents[index];
    incident.evidence = [...incident.evidence, item];
    incident.updatedAt = nowIso();
    persist();
    return structuredClone(incident);
  },

  removeEvidence(id: string, evidenceId: string): Incident {
    const current = load();
    const index = current.incidents.findIndex((entry) => entry.id === id);
    if (index === -1) throw new ApiError('Incident not found', { code: 'not_found', status: 404 });
    const incident = current.incidents[index];
    incident.evidence = incident.evidence.filter((entry) => entry.id !== evidenceId);
    incident.updatedAt = nowIso();
    persist();
    return structuredClone(incident);
  },

  deleteIncident(id: string): void {
    const current = load();
    const index = current.incidents.findIndex((entry) => entry.id === id);
    if (index === -1) throw new ApiError('Incident not found', { code: 'not_found', status: 404 });
    reports.delete(id);
    current.incidents.splice(index, 1);
    delete current.messages[id];
    persist();
  },

  getMessages(id: string): ChatMessage[] {
    return structuredClone(load().messages[id] ?? []);
  },

  appendMessages(id: string, messages: ChatMessage[]): void {
    const current = load();
    current.messages[id] = [...(current.messages[id] ?? []), ...messages];
    persist();
  },

  clearMessages(id: string): void {
    const current = load();
    current.messages[id] = [];
    persist();
  },

  resetAll(): void {
    reports.clear();
    state = buildSeed();
    persist();
  },
};
