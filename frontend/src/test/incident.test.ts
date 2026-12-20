import { describe, it, expect } from 'vitest';
import {
  computeCompleteness,
  emptyIncident,
  makeField,
  mergeIncident,
  deriveStatus,
  describeFieldValue,
} from '@/lib/incident';
import { detectSensitiveInput, redactSensitive } from '@/lib/sensitiveInput';
import { buildReport } from '@/lib/report';

describe('Incident domain logic', () => {
  it('distinguishes an empty action list from an unanswered question', () => {
    const incident = emptyIncident('review', 'CR-0001');
    expect(describeFieldValue(incident, 'actionsTaken')).toBe('Not provided');
    incident.actionsTaken = makeField<string[]>([]);
    expect(describeFieldValue(incident, 'actionsTaken')).toBe('No actions reported');
  });

  it('initializes empty incident with correct default values and zero completeness', () => {
    const inc = emptyIncident('test_1', 'CR-0001');
    expect(inc.id).toBe('test_1');
    expect(inc.reference).toBe('CR-0001');
    expect(inc.category.value).toBeNull();
    expect(inc.completeness.percent).toBe(0);
    expect(inc.status).toBe('draft');
  });

  it('computes completeness accurately when required fields are filled', () => {
    let inc = emptyIncident('test_2', 'CR-0002');
    inc = mergeIncident(inc, {
      category: makeField({ code: 'upi_fraud', label: 'UPI Fraud' }, 'ai_confirmed', 0.9),
      description: makeField('Lost money via UPI transfer', 'user'),
      occurredAt: makeField('2026-11-25', 'user'),
      platform: makeField('Google Pay', 'user'),
      suspects: makeField([{ type: 'phone', value: '+91 9999999999' }], 'user'),
      actionsTaken: makeField(['Called bank'], 'user'),
      financialLoss: makeField({ amount: 5000, currency: 'INR', method: 'UPI' }, 'user'),
    });

    expect(inc.completeness.completed.length).toBe(inc.completeness.required.length);
    expect(inc.completeness.percent).toBe(100);
    expect(deriveStatus(inc)).toBe('ready_for_review');
  });

  it('merges incident patches correctly', () => {
    const inc = emptyIncident('test_3', 'CR-0003');
    const patched = mergeIncident(inc, {
      description: makeField('New description', 'user'),
      status: 'ready_for_review',
    });
    expect(patched.description.value).toBe('New description');
    expect(patched.status).toBe('ready_for_review');
  });
});

describe('Privacy and Sensitive Data Protection', () => {
  it('detects OTPs in user input', () => {
    expect(detectSensitiveInput('My OTP was 123456')).not.toBeNull();
    expect(detectSensitiveInput('one-time password: 987654')).not.toBeNull();
  });

  it('detects passwords in user input', () => {
    expect(detectSensitiveInput('My password is secretPass123')).not.toBeNull();
  });

  it('detects credit and debit card numbers', () => {
    expect(detectSensitiveInput('Card: 4111 2222 3333 4444')).not.toBeNull();
  });

  it('detects bank accounts and aadhaar numbers with keywords', () => {
    expect(detectSensitiveInput('bank account 123456789012')).not.toBeNull();
    expect(detectSensitiveInput('aadhaar is 123456789012')).not.toBeNull();
  });

  it('allows normal non-sensitive messages', () => {
    expect(detectSensitiveInput('I lost 5000 rupees yesterday on Google Pay.')).toBeNull();
  });

  it('warns and redacts disclosed verification codes including separated digits', () => {
    for (const value of ['482937', '482-937']) {
      const text = `My one-time verification code is: ${value}`;
      expect(detectSensitiveInput(text)?.kind).toBe('otp');
      expect(redactSensitive(text)).not.toContain(value);
    }
  });

  it('redacts sensitive information in reports', () => {
    const textWithCard = 'Transaction from 4111222233334444 on yesterday.';
    const redactedCard = redactSensitive(textWithCard);
    expect(redactedCard).toContain('[card number removed]');
    expect(redactedCard).not.toContain('4111222233334444');

    const textWithOtp = 'My otp was 456789';
    const redactedOtp = redactSensitive(textWithOtp);
    expect(redactedOtp).toContain('[removed]');
    expect(redactedOtp).not.toContain('456789');
  });

  it('generates a report with sensitive data redacted', () => {
    const inc = emptyIncident('test_sec', 'CR-SEC');
    inc.category = makeField({ code: 'upi_fraud', label: 'UPI Fraud' }, 'ai_confirmed');
    inc.description = makeField('My otp is 889900 and lost 5000 to card 4111 2222 3333 4444', 'user');
    inc.occurredAt = makeField('2026-11-20', 'user');
    inc.platform = makeField('PhonePe', 'user');

    const rep = buildReport(inc);
    const descRow = rep.sections[0].rows.find((r) => r.label.includes('Description'));
    expect(descRow?.value).not.toContain('889900');
    expect(descRow?.value).not.toContain('4111 2222 3333 4444');
    expect(descRow?.value).toContain('[removed]');
    expect(descRow?.value).toContain('[card number removed]');
  });
});

describe('Phase 7.7 multilingual privacy', () => {
  it.each([
    ["My password is 'Amber Synthetic Canary'", 'Canary'],
    ['ஓடிபி எண்: 6 0 4 2 9 1', '9 1'],
    ['Ennoda PIN vanthu: 6 0 4 2', '4 2'],
    ['ＯＴＰ：６０４２９１', '604291'],
    ['என் கடவுச்சொல்: TestCanary77', 'TestCanary77'],
  ])('blocks synthetic credential case %#', (sample, marker) => {
    expect(detectSensitiveInput(sample)).not.toBeNull();
    expect(redactSensitive(sample).normalize('NFKC')).not.toContain(marker);
  });
  it('preserves ordinary reported amounts', () => {
    const statement = 'நேற்று ₹670 இழந்தேன்.';
    expect(detectSensitiveInput(statement)).toBeNull();
    expect(redactSensitive(statement)).toBe(statement);
  });
});
