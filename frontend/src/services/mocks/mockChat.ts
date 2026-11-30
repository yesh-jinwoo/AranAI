import { CATEGORIES, getCategory } from '@/lib/constants';
import {
  computeCompleteness,
  isFieldFilled,
  makeField,
  mergeIncident,
  nowIso,
  requiredFieldKeys,
} from '@/lib/incident';
import { formatDate, formatINR } from '@/lib/format';
import { guidanceFor } from '@/data/safetyGuidance';
import type {
  ChatMessage,
  ChatProgress,
  ChatTurnResult,
  ClassificationProposal,
  ConversationState,
  ExtractedField,
  SendMessageRequest,
} from '@/types/chat';
import type {
  CategoryRef,
  FinancialLoss,
  Incident,
  IncidentFieldKey,
  SuspectIdentifier,
} from '@/types/incident';import { mockStore, uid } from './mockStore';

/**
 * Deterministic rule-based demo engine.
 *
 * This is NOT the trained ML model. It exists so the interface can be exercised
 * before FastAPI is connected, it is selected only in mock mode, and the UI
 * labels its output as a demo/sample response.
 */

const wait = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

/* ------------------------------------------------------------------ */
/* Classification signals                                              */
/* ------------------------------------------------------------------ */

const SIGNALS: Record<string, string[]> = {
  phishing: [
    'phishing',
    'fake email',
    'email claiming',
    'suspicious email',
    'clicked the link',
    'verification link',
    'kyc',
    'impersonat',
    'scam call',
    'otp',
  ],
  upi_fraud: [
    'upi',
    'gpay',
    'google pay',
    'phonepe',
    'paytm',
    'collect request',
    'payment request',
    'qr code',
    'sent money',
    'transferred',
    'debited',
  ],
  financial_fraud: [
    'credit card',
    'debit card',
    'net banking',
    'investment',
    'trading app',
    'loan',
    'refund',
    'unauthorised transaction',
    'unauthorized transaction',
    'bank account',
    'money was deducted',
    'fraud',
  ],
  social_media_hacking: [
    'instagram',
    'facebook',
    'whatsapp',
    'snapchat',
    'telegram',
    'linkedin',
    'account hacked',
    'hacked',
    'followers',
    'profile',
  ],
  email_hacking: ['gmail', 'outlook', 'email account', 'email hacked', 'inbox', 'mail account', 'recovery email', 'hacked'],
  identity_theft: [
    'identity',
    'aadhaar',
    'aadhar',
    'pan card',
    'documents',
    'fake profile',
    'photos',
    'impersonating me',
  ],
  cyberstalking: ['stalking', 'stalking me', 'tracking', 'following me', 'monitoring', 'spying', 'location'],
  online_harassment: [
    'harass',
    'abuse',
    'abusive',
    'threat',
    'threatening',
    'bully',
    'morphed',
    'obscene',
    'blackmail',
  ],
  fake_website: [
    'fake website',
    'fake site',
    'shopping site',
    'order',
    'delivery',
    'lookalike',
    'domain',
    'website',
    'url',
  ],
};

interface Detection {
  code: string;
  confidence: number;
  matched: string[];
  alternatives: Array<{ code: string; label: string; confidence: number }>;
}

function classifyText(text: string): Detection | null {
  const lower = text.toLowerCase();
  const scored = Object.entries(SIGNALS)
    .map(([code, terms]) => {
      const matched: string[] = [];
      let score = 0;
      for (const term of terms) {
        if (lower.includes(term)) {
          matched.push(term);
          score += term.includes(' ') ? 2 : 1;
        }
      }
      return { code, score, matched };
    })
    .filter((entry) => entry.score > 0)
    .sort((a, b) => b.score - a.score);

  const best = scored[0];
  if (!best) return null;

  const confidence = Math.min(0.9, 0.42 + best.score * 0.11);

  return {
    code: best.code,
    confidence: Math.round(confidence * 100) / 100,
    matched: best.matched.slice(0, 3),
    alternatives: scored
      .slice(1, 3)
      .map((entry) => {
        const category = getCategory(entry.code);
        return {
          code: entry.code,
          label: category?.label ?? entry.code,
          confidence: Math.round(Math.min(0.9, 0.42 + entry.score * 0.11) * 100) / 100,
        };
      }),
  };
}

function rationaleSentence(detection: Detection): string {
  if (detection.matched.length === 0) return '';
  const terms = detection.matched.map((term) => `“${term}”`).join(', ');
  return `This suggestion is based on wording in your description: ${terms}.`;
}

/* ------------------------------------------------------------------ */
/* Extraction helpers                                                  */
/* ------------------------------------------------------------------ */

const MONTHS = [
  'january',
  'february',
  'march',
  'april',
  'may',
  'june',
  'july',
  'august',
  'september',
  'october',
  'november',
  'december',
];

const pad = (value: number) => String(value).padStart(2, '0');
const isoFromDate = (date: Date) =>
  `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;

function extractDate(text: string): string | null {
  const iso = text.match(/\b(\d{4})-(\d{2})-(\d{2})\b/);
  if (iso) return iso[0];

  const dmy = text.match(/\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})\b/);
  if (dmy) {
    const day = Number(dmy[1]);
    const month = Number(dmy[2]);
    let year = Number(dmy[3]);
    if (year < 100) year += 2000;
    if (month >= 1 && month <= 12 && day >= 1 && day <= 31) {
      return `${year}-${pad(month)}-${pad(day)}`;
    }
  }

  const now = new Date();
  if (/\btoday\b/i.test(text)) return isoFromDate(now);
  if (/\byesterday\b/i.test(text)) {
    const date = new Date(now);
    date.setDate(date.getDate() - 1);
    return isoFromDate(date);
  }
  if (/\blast week\b/i.test(text)) {
    const date = new Date(now);
    date.setDate(date.getDate() - 7);
    return isoFromDate(date);
  }
  if (/\blast month\b/i.test(text)) {
    const date = new Date(now);
    date.setMonth(date.getMonth() - 1);
    return isoFromDate(date);
  }

  const monthMatch = text.match(
    /\b(?:(\d{1,2})(?:st|nd|rd|th)?\s+)?(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+(\d{4}))?\b/i,
  );
  if (monthMatch) {
    const day = monthMatch[1] ? Number(monthMatch[1]) : 1;
    const monthIndex = MONTHS.findIndex((month) =>
      month.startsWith(monthMatch[2].toLowerCase().slice(0, 3)),
    );
    const year = monthMatch[3] ? Number(monthMatch[3]) : now.getFullYear();
    if (monthIndex >= 0) return `${year}-${pad(monthIndex + 1)}-${pad(day)}`;
  }

  return null;
}

function extractAmount(text: string): number | null {
  if (/\b(no|zero)\b[^.]{0,12}\b(loss|money|amount)\b/i.test(text)) return 0;
  if (/^(no loss|none|nothing|no|nil)$/i.test(text.trim())) return 0;

  const patterns = [
    /(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)/i,
    /([\d,]+(?:\.\d{1,2})?)\s*(?:rupees|rs|inr)\b/i,
    /\b(\d{3,}(?:,\d{3})*)\b/,
  ];

  for (const pattern of patterns) {
    const match = text.match(pattern);
    if (match) {
      const value = Number(match[1].replace(/,/g, ''));
      if (Number.isFinite(value)) return value;
    }
  }
  return null;
}

function extractMethod(text: string): string | undefined {
  if (/\b(upi|gpay|google pay|phonepe|paytm)\b/i.test(text)) return 'UPI';
  if (/\b(card|visa|mastercard)\b/i.test(text)) return 'Card';
  if (/\bnet ?banking|internet banking\b/i.test(text)) return 'Net banking';
  if (/\bwallet\b/i.test(text)) return 'Wallet';
  return undefined;
}

function extractSuspects(text: string): SuspectIdentifier[] {
  if (
    /\b(none|nothing|don[’']?t have|do not have|no idea|not sure|skip|no identifier|no details?)\b/i.test(
      text,
    )
  ) {
    return [];
  }

  const found: SuspectIdentifier[] = [];
  const push = (type: SuspectIdentifier['type'], value: string) => {
    const clean = value.trim().replace(/[.,;]$/, '');
    if (clean.length < 3) return;
    if (found.some((item) => item.value.toLowerCase() === clean.toLowerCase())) return;
    found.push({ type, value: clean });
  };

  for (const email of text.match(/[\w.+-]+@[\w-]+\.[\w.-]+/g) ?? []) push('email', email);
  for (const url of text.match(/https?:\/\/[^\s]+|\bwww\.[^\s]+/gi) ?? []) push('url', url);
  for (const phone of text.match(/(?:\+91[\s-]?)?[6-9]\d{9}\b/g) ?? []) push('phone', phone);
  for (const handle of text.match(/(?<![\w.])@[a-zA-Z0-9._]{2,}/g) ?? []) push('account', handle);

  if (found.length === 0 && text.length <= 90) {
    push('other', text);
  }

  return found;
}

const PLATFORM_NAMES = [
  'Instagram',
  'Facebook',
  'WhatsApp',
  'Telegram',
  'Snapchat',
  'LinkedIn',
  'X (Twitter)',
  'Gmail',
  'Outlook',
  'Google Pay',
  'PhonePe',
  'Paytm',
  'Amazon',
  'Flipkart',
  'Netflix',
  'YouTube',
  'Discord',
  'SBI',
  'HDFC Bank',
  'ICICI Bank',
  'Axis Bank',
  'Kotak',
];

function extractPlatform(text: string): string | null {
  const lower = text.toLowerCase();
  const match = PLATFORM_NAMES.find((name) => lower.includes(name.toLowerCase()));
  if (match) return match;
  if (text.length <= 40) return text.replace(/[.]$/, '');
  return null;
}

function extractActions(text: string): string[] {
  if (/^(nothing|none|no action|not yet)$/i.test(text.trim())) return ['No action taken yet'];
  return text
    .split(/,|;|\band\b/i)
    .map((part) => part.trim().replace(/[.]$/, ''))
    .filter((part) => part.length > 1)
    .slice(0, 6);
}

interface Extraction {
  value: string | SuspectIdentifier[] | FinancialLoss | string[];
  confidence: number;
  display: string;
}

const SKIP = /^(skip|not sure|don'?t know|no idea|unknown)$/i;

function extractField(field: IncidentFieldKey, text: string, _incident: Incident): Extraction | null {
  switch (field) {
    case 'occurredAt': {
      if (SKIP.test(text.trim())) return { value: 'Not sure', confidence: 1, display: 'date not certain' };
      const date = extractDate(text);
      if (date) return { value: date, confidence: 1, display: formatDate(date) };
      if (text.length <= 40) return { value: text, confidence: 0.6, display: text };
      return null;
    }
    case 'timeApprox':
      return { value: text, confidence: 1, display: text };
    case 'platform': {
      if (SKIP.test(text.trim())) return { value: 'Not sure', confidence: 1, display: 'platform not certain' };
      const platform = extractPlatform(text);
      if (platform) return { value: platform, confidence: 1, display: platform };
      return null;
    }
    case 'suspects': {
      const suspects = extractSuspects(text);
      if (suspects.length === 0) {
        return {
          value: [{ type: 'other', value: 'No identifier available' }],
          confidence: 1,
          display: 'no identifier available',
        };
      }
      return { value: suspects, confidence: 1, display: suspects.map((item) => item.value).join(', ') };
    }
    case 'financialLoss': {
      const amount = extractAmount(text);
      if (amount === null) return null;
      const value: FinancialLoss = {
        amount,
        currency: 'INR',
        method: amount > 0 ? extractMethod(text) : undefined,
      };
      return {
        value,
        confidence: 1,
        display: amount === 0 ? 'no financial loss' : formatINR(amount),
      };
    }
    case 'actionsTaken': {
      const actions = extractActions(text);
      if (actions.length === 0) return null;
      return { value: actions, confidence: 1, display: actions.join(', ') };
    }
    default:
      return null;
  }
}

function applyExtraction(patch: Partial<Incident>, field: IncidentFieldKey, extraction: Extraction): void {
  switch (field) {
    case 'occurredAt':
      patch.occurredAt = makeField(extraction.value as string, 'user');
      break;
    case 'timeApprox':
      patch.timeApprox = makeField(extraction.value as string, 'user');
      break;
    case 'platform':
      patch.platform = makeField(extraction.value as string, 'user');
      break;
    case 'suspects':
      patch.suspects = makeField(extraction.value as SuspectIdentifier[], 'user');
      break;
    case 'financialLoss':
      patch.financialLoss = makeField(extraction.value as FinancialLoss, 'user');
      break;
    case 'actionsTaken':
      patch.actionsTaken = makeField(extraction.value as string[], 'user');
      break;
    default:
      break;
  }
}

/* ------------------------------------------------------------------ */
/* Conversation helpers                                                */
/* ------------------------------------------------------------------ */

function message(content: string, kind: ChatMessage['kind'] = 'text'): ChatMessage {
  return {
    id: uid('msg'),
    role: 'assistant',
    kind,
    content,
    createdAt: nowIso(),
    demo: true,
  };
}

function safetyMessage(categoryCode: string): ChatMessage {
  const steps = guidanceFor(categoryCode).slice(0, 2);
  const urgent = categoryCode === 'financial_fraud' || categoryCode === 'upi_fraud';
  const intro = urgent
    ? 'Important — act on this today:'
    : 'Before you continue, keep these in mind:';
  return message(`${intro}\n• ${steps.join('\n• ')}`, 'safety');
}

const QUESTIONS: Partial<Record<IncidentFieldKey, { ask: string; retry: string }>> = {
  category: {
    ask: 'Which category fits best? For example: UPI fraud, a hacked account, a phishing email, a fake website, or harassment.',
    retry: 'I did not recognise that. You can say something like “UPI fraud”, “hacked Instagram account”, “phishing email” or “fake shopping website”.',
  },
  occurredAt: {
    ask: 'When did this happen? An approximate date is enough — for example, “12 March” or “yesterday”.',
    retry: 'I could not read a date there. Try “12/03/2026”, “yesterday” or “last week”.',
  },
  timeApprox: {
    ask: 'Roughly what time did it happen?',
    retry: 'An approximate time is fine — for example “around 7 pm”.',
  },
  platform: {
    ask: 'Which platform, app or service was involved? For example Instagram, WhatsApp, Gmail, Google Pay or your bank’s net-banking site.',
    retry: 'Which app or service was it? A name is enough.',
  },
  suspects: {
    ask: 'Do you have any identifier for the suspect — a phone number, email address, UPI ID, profile link or website URL? If not, say “I don’t have one”.',
    retry: 'Any phone number, email, UPI ID or link is useful. If you do not have one, say “I don’t have one”.',
  },
  financialLoss: {
    ask: 'Was any money lost? If yes, tell me the amount in rupees. If not, say “no loss”.',
    retry: 'Just the amount is fine — for example ₹5,000 — or say “no loss”.',
  },
  actionsTaken: {
    ask: 'What have you already done — for example blocked a card, informed your bank, changed a password, or reported it? If nothing yet, say “nothing”.',
    retry: 'A short list is fine, for example: “blocked my card, called my bank”.',
  },
};

function questionFor(field: IncidentFieldKey, retry = false): string {
  const entry = QUESTIONS[field];
  if (!entry) return 'Tell me a little more about what happened.';
  return retry ? entry.retry : entry.ask;
}

function nextMissingField(incident: Incident): IncidentFieldKey | null {
  const required = requiredFieldKeys(incident.category.value?.code);
  return required.find((key) => !isFieldFilled(incident, key)) ?? null;
}

function progressFor(incident: Incident): ChatProgress {
  const completeness = computeCompleteness(incident);
  let stage: ChatProgress['stage'] = 'describe';

  if (incident.category.value) {
    stage = incident.category.provenance === 'ai_suggested' ? 'classify' : 'collect';
  }
  if (completeness.percent >= 100) {
    stage = 'review';
  }

  return {
    stage,
    percent: completeness.percent,
    completed: completeness.completed,
    required: completeness.required,
  };
}

function conversationStateFor(incident: Incident): ConversationState {
  if (!incident.category.value) return 'collecting';
  if (incident.category.provenance === 'ai_suggested') return 'awaiting_confirmation';
  if (incident.completeness.percent >= 100) return 'ready_for_review';
  return 'collecting';
}

function proposalFromIncident(incident: Incident): ClassificationProposal | null {
  const value = incident.category.value;
  if (!value) return null;

  const detection = classifyText(incident.description.value ?? '');
  const confirmed = incident.category.provenance !== 'ai_suggested';

  return {
    category: value,
    confidence:
      incident.category.provenance === 'user'
        ? 1
        : (incident.category.confidence ?? (confirmed ? 1 : 0.5)),
    status: confirmed ? 'confirmed' : 'proposed',
    rationale:
      incident.category.provenance === 'user'
        ? ['Category selected by you.']
        : detection
          ? [rationaleSentence(detection)]
          : [],
    alternatives: detection
      ? detection.alternatives.filter((alternative) => alternative.code !== value.code)
      : [],
  };
}

function suggestionsFor(
  incident: Incident,
  nextField: IncidentFieldKey | null,
  state: ConversationState,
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

const READY_MESSAGE =
  'I have enough detail for a structured report. Review every field, add any evidence you have, and download the PDF when you are ready.\n\nNothing is submitted to any authority from this workspace — you stay in control of what happens next.';

/**
 * Short replies for common actions once the report is ready. These keep the
 * conversation useful without appending command words to the incident
 * description.
 */
function readinessReply(text: string): string | null {
  const lower = text.toLowerCase();
  if (/\b(review|summary|check|details|edit|correct)\b/.test(lower)) {
    return 'Everything collected so far is in the summary below. Use “Edit details” to correct any field — your changes are used in the report.';
  }
  if (/\b(evidence|attach|upload|screenshot|proof|receipt)\b/.test(lower)) {
    return 'Use the paperclip button to attach screenshots, receipts or PDFs. Mask any password, OTP, PIN or full card number first.';
  }
  if (/\b(download|report|pdf|print|generate)\b/.test(lower)) {
    return 'Use “Generate report” to prepare the document, then “Download report” to save it as a PDF. Nothing is submitted automatically.';
  }
  return null;
}

function isAffirmative(text: string): boolean {
  return /^(yes|yeah|yep|correct|right|that'?s right|that is right|sure|it is|exactly)\b/i.test(text.trim());
}

function isNegative(text: string): boolean {
  return /^(no|nope|not really|different|wrong|incorrect|not quite)\b/i.test(text.trim());
}

function parseCategoryChoice(text: string): { code: string; label: string } | null {
  const lower = text.toLowerCase();
  const direct = CATEGORIES.find(
    (category) =>
      lower.includes(category.label.toLowerCase()) || lower.includes(category.shortLabel.toLowerCase()),
  );
  if (direct) return { code: direct.code, label: direct.label };

  const detection = classifyText(text);
  if (detection) {
    const category = getCategory(detection.code);
    if (category) return { code: category.code, label: category.label };
  }
  return null;
}

/* ------------------------------------------------------------------ */
/* Public mock API                                                     */
/* ------------------------------------------------------------------ */

export async function mockGetMessages(incidentId: string): Promise<ChatMessage[]> {
  await wait(120);
  return mockStore.getMessages(incidentId);
}

export async function mockSendMessage(
  incidentId: string,
  input: SendMessageRequest,
): Promise<ChatTurnResult> {
  await wait(650 + Math.round(Math.random() * 500));

  const incident = mockStore.getIncident(incidentId);
  const text = input.content.trim();
  const patch: Partial<Incident> = {};
  const extracted: ExtractedField[] = [];
  const replies: ChatMessage[] = [];
  let nextField: IncidentFieldKey | null = null;
  let acknowledgement: string | null = null;
  let handledIntent = false;

  if (!incident.description.value?.trim()) {
    patch.description = makeField(text, 'user');
    const detection = classifyText(text);

    if (detection) {
      const category = getCategory(detection.code);
      if (category) {
        patch.category = makeField(
          { code: category.code, label: category.label },
          'ai_suggested',
          detection.confidence,
        );
        replies.push(
          message(
            `Thanks for describing this. Based on the wording you used, the closest category is ${category.label}.\n\nI cannot confirm that for you — a suggestion is not a confirmed classification. ${rationaleSentence(detection)}\n\nDoes this match what happened?`,
          ),
        );
        replies.push(safetyMessage(category.code));
      }
    } else {
      replies.push(
        message(
          'Thanks for describing this. I could not confidently identify a category from that description, and I do not want to guess.\n\nWhich is closest: a payment or UPI fraud, a hacked account, a phishing email, a fake website, or online harassment?',
        ),
      );
      nextField = 'category';
    }
  } else if (incident.category.provenance === 'ai_suggested') {
    if (isAffirmative(text)) {
      patch.category = makeField(incident.category.value, 'ai_confirmed', 1);
      acknowledgement = `Confirmed — ${incident.category.value?.label}. I will use that for the report.`;
    } else if (isNegative(text)) {
      patch.category = makeField<CategoryRef>(null, 'system');
      nextField = 'category';
      replies.push(
        message(
          'No problem — I have cleared the suggestion. Which category fits best? Describe it in your own words, or pick one from the list.',
        ),
      );
    } else {
      patch.description = makeField(`${incident.description.value}\n\n${text}`, 'user');
      replies.push(
        message(
          'Thanks — I have added that to your description. Before I continue, please confirm the suggested category, or choose a different one.',
        ),
      );
    }
  } else if (input.pendingField === 'category') {
    const chosen = parseCategoryChoice(text);
    if (chosen) {
      patch.category = makeField(chosen, 'user');
      acknowledgement = `Recorded as ${chosen.label}.`;
    } else {
      nextField = 'category';
      replies.push(message(questionFor('category', true)));
    }
  } else if (input.pendingField) {
    const extraction = extractField(input.pendingField, text, incident);
    if (extraction) {
      applyExtraction(patch, input.pendingField, extraction);
      extracted.push({ field: input.pendingField, value: extraction.value, confidence: extraction.confidence });
      acknowledgement = `Noted — ${extraction.display}.`;
    } else {
      nextField = input.pendingField;
      replies.push(message(questionFor(input.pendingField, true)));
    }
  } else if (!incident.category.value) {
    const detection = classifyText(`${incident.description.value ?? ''} ${text}`);
    if (detection) {
      const category = getCategory(detection.code);
      if (category) {
        patch.category = makeField(
          { code: category.code, label: category.label },
          'ai_suggested',
          detection.confidence,
        );
        replies.push(
          message(
            `That helps. The closest category is now ${category.label}, based on the wording in your description.\n\nPlease confirm it before I continue — a suggestion is not a confirmed classification.`,
          ),
        );
      }
    } else {
      nextField = 'category';
      replies.push(message(questionFor('category', true)));
    }
  } else {
    const intentReply = incident.completeness.percent >= 100 ? readinessReply(text) : null;
    if (intentReply) {
      handledIntent = true;
      replies.push(message(intentReply));
    } else {
      patch.description = makeField(`${incident.description.value}\n\n${text}`, 'user');
      acknowledgement = 'Thanks — I have added that to your description.';
    }
  }

  const after = mergeIncident(incident, patch);
  const awaitingConfirmation = after.category.provenance === 'ai_suggested';

  if (!awaitingConfirmation && nextField === null && !handledIntent) {
    const next = nextMissingField(after);
    if (next) {
      nextField = next;
      replies.push(
        message(`${acknowledgement ? `${acknowledgement}\n\n` : ''}${questionFor(next)}`),
      );
    } else {
      replies.push(message(`${acknowledgement ? `${acknowledgement}\n\n` : ''}${READY_MESSAGE}`));
    }
  }

  const userMessage: ChatMessage = {
    id: input.clientMessageId || uid('msg'),
    role: 'user',
    kind: 'text',
    content: text,
    createdAt: nowIso(),
  };

  mockStore.appendMessages(incidentId, [userMessage, ...replies]);
  if (Object.keys(patch).length > 0) {
    mockStore.patchIncident(incidentId, patch);
  }

  return {
    messages: replies,
    incidentPatch: patch,
    classification: proposalFromIncident(after),
    extracted,
    suggestions: suggestionsFor(after, nextField, conversationStateFor(after)),
    progress: progressFor(after),
    conversationState: conversationStateFor(after),
    nextField,
  };
}

export async function mockConfirmCategory(
  incidentId: string,
  categoryCode: string,
): Promise<ChatTurnResult> {
  await wait(450);

  const incident = mockStore.getIncident(incidentId);
  const category = getCategory(categoryCode) ?? CATEGORIES[CATEGORIES.length - 1];
  const patch: Partial<Incident> = {
    category: makeField({ code: category.code, label: category.label }, 'ai_confirmed', 1),
  };
  const after = mergeIncident(incident, patch);
  const next = nextMissingField(after);

  const replies: ChatMessage[] = [
    message(`Recorded — ${category.label}, confirmed by you. I will mark it as confirmed in the report.`),
  ];

  if (next) {
    replies.push(message(questionFor(next)));
  } else {
    replies.push(message(READY_MESSAGE));
  }

  mockStore.patchIncident(incidentId, patch);

  return {
    messages: replies,
    incidentPatch: patch,
    classification: proposalFromIncident(after),
    extracted: [],
    suggestions: suggestionsFor(after, next, conversationStateFor(after)),
    progress: progressFor(after),
    conversationState: conversationStateFor(after),
    nextField: next,
  };
}

export async function mockResetConversation(incidentId: string): Promise<Incident> {
  await wait(300);
  mockStore.clearMessages(incidentId);
  const reset: Partial<Incident> = {
    category: makeField<{ code: string; label: string }>(null, 'system'),
    description: makeField<string>(null, 'system'),
    occurredAt: makeField<string>(null, 'system'),
    timeApprox: makeField<string>(null, 'system'),
    platform: makeField<string>(null, 'system'),
    suspects: makeField<{ type: 'url' | 'email' | 'phone' | 'account' | 'other'; value: string }[]>(
      null,
      'system',
    ),
    financialLoss: makeField<{ amount: number; currency: 'INR'; method?: string }>(null, 'system'),
    actionsTaken: makeField<string[]>(null, 'system'),
  };
  return mockStore.patchIncident(incidentId, reset);
}
