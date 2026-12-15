/**
 * Conservative client-side detector for secrets that should never be typed into
 * the chat. This is a UX warning only — it is not a security control. The
 * backend must redact and reject the same patterns.
 */

export type SensitiveKind = 'card' | 'otp' | 'pin' | 'cvv' | 'password' | 'account';

export interface SensitiveMatch {
  kind: SensitiveKind;
  label: string;
}

function securityText(text: string): string {
  return text.normalize('NFKC').replace(/[\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]/gu, '');
}

const GROUPED_CODE = /(?:ஓடிபி|ஓ\.டி\.பி|யுபிஐ\s*பின்|ஏடிஎம்\s*பின்|பின்\s*எண்|\b(?:otp|pin|cvv)\b)\s*(?:எண்|vanthu|is|was)?\s*[:=-]?\s*\p{Nd}(?:[ -]?\p{Nd}){2,7}(?!\p{Nd})/giu;
const QUOTED_SECRET = /(?:\b(?:password|passcode|recovery code|api key|access token)\b|கடவுச்சொல்|பாஸ்வேர்ட்)\s*(?:is|was|vanthu)?\s*[:=-]?\s*(?:"[^"]*"?|'[^']*'?|“[^”]*”?|‘[^’]*’?)/giu;
const LOCAL_PASSWORD = /(?:கடவுச்சொல்|பாஸ்வேர்ட்|\b(?:password|passcode)\b)\s*(?:is|was|vanthu|[:=-])\s*[:=-]?\s*\S{3,}/giu;

const CARD_NUMBER = /(?<!\d)(?:\d[ -]?){13,19}(?!\d)/;

const VERIFICATION_CODE = /\b(?:(?:one[-\s]?time|verification|authentication|security|login|2fa|mfa)\s+(?:verification\s+)?code|otp)\b\s*(?:(?:is|was)\s*)?[:=\-]?\s*\d(?:[ \-]?\d){3,7}(?!\d)/gi;

const SECRET_WITH_VALUE =
  /\b(otp|one[-\s]?time password|upi pin|atm pin|transaction pin|pin|cvv|password|passcode)\b\s*(?:is|was|:|=|-)?\s*\d{3,8}\b/i;

const PASSWORD_WITH_VALUE =
  /\b(password|passcode)\b\s*(?:is|was|:|=)\s*[^\s,.]{4,}/i;

const ACCOUNT_WITH_VALUE =
  /\b(aadhaar|aadhar|account number|bank account|card number)\b\s*(?:is|was|:|=|-)?\s*\d{8,18}\b/i;

export function detectSensitiveInput(text: string): SensitiveMatch | null {
  text = securityText(text);
  if (text.match(GROUPED_CODE) || text.match(VERIFICATION_CODE) || SECRET_WITH_VALUE.test(text)) {
    return {
      kind: 'otp',
      label:
        'This looks like an OTP, PIN, CVV or password. Remove it before sending — the assistant never needs it.',
    };
  }

  if (text.match(QUOTED_SECRET) || text.match(LOCAL_PASSWORD) || PASSWORD_WITH_VALUE.test(text)) {
    return {
      kind: 'password',
      label: 'This looks like a password. Remove it before sending — the assistant never needs it.',
    };
  }

  if (CARD_NUMBER.test(text)) {
    return {
      kind: 'card',
      label:
        'This looks like a full card number. Remove it before sending. Only the last four digits are ever useful.',
    };
  }

  if (ACCOUNT_WITH_VALUE.test(text)) {
    return {
      kind: 'account',
      label:
        'This looks like an Aadhaar, bank account or card number. Remove it — only the last four digits are useful for a report.',
    };
  }

  return null;
}

/**
 * Remove detected secrets from text before it is written into a generated
 * report. This is deliberately blunt: a redacted number is safer than a leaked
 * one. It is not a substitute for server-side redaction.
 */
export function redactSensitive(text: string): string {
  const cleaned = securityText(text);
  const redacted = cleaned
    .replace(QUOTED_SECRET, '[removed]')
    .replace(LOCAL_PASSWORD, '[removed]')
    .replace(GROUPED_CODE, '[removed]')
    .replace(VERIFICATION_CODE, '[removed]')
    .replace(/(?<!\d)(?:\d[ -]?){13,19}(?!\d)/g, '[card number removed]')
    .replace(
      /\b(otp|one[-\s]?time password|upi pin|atm pin|transaction pin|pin|cvv|password|passcode)\b(\s*(?:is|was|:|=|-)?\s*)\d{3,8}\b/gi,
      '$1$2[removed]',
    )
    .replace(
      /\b(password|passcode)\b(\s*(?:is|was|:|=)\s*)[^\s,.]{4,}/gi,
      '$1$2[removed]',
    )
    .replace(
      /\b(aadhaar|aadhar|account number|bank account|card number)\b(\s*(?:is|was|:|=|-)?\s*)\d{8,18}\b/gi,
      '$1$2[removed]',
    );
  return redacted === cleaned ? text : redacted;
}
