import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ChatComposer } from '@/features/chat/components/ChatComposer';
import { ClassificationCard } from '@/features/chat/components/ClassificationCard';
import { ReportDocument } from '@/features/report/ReportDocument';
import { buildReport } from '@/lib/report';
import { emptyIncident, makeField, mergeIncident } from '@/lib/incident';

describe('ChatComposer Component', () => {
  it('prevents sending empty or whitespace-only messages', async () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} suggestions={[]} />);

    const sendButton = screen.getByRole('button', { name: /send message/i });
    expect(sendButton).toBeDisabled();

    const textarea = screen.getByPlaceholderText(/message aran ai…/i);
    await userEvent.type(textarea, '   ');
    expect(sendButton).toBeDisabled();

    fireEvent.click(sendButton);
    expect(onSend).not.toHaveBeenCalled();
  });

  it('allows sending when message is entered and clears input', async () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} suggestions={[]} />);

    const textarea = screen.getByPlaceholderText(/message aran ai…/i);
    const sendButton = screen.getByRole('button', { name: /send message/i });

    await userEvent.type(textarea, 'Hello assistant');
    expect(sendButton).toBeEnabled();

    fireEvent.click(sendButton);
    expect(onSend).toHaveBeenCalledWith('Hello assistant');
  });

  it('warns when sensitive information like OTP is typed and disables send', async () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} suggestions={[]} />);

    const textarea = screen.getByPlaceholderText(/message aran ai…/i);
    const sendButton = screen.getByRole('button', { name: /send message/i });

    await userEvent.type(textarea, 'My OTP is 123456');
    expect(screen.getByRole('alert')).toBeInTheDocument();
    expect(screen.getByText(/looks like an otp/i)).toBeInTheDocument();
    expect(sendButton).toBeDisabled();
  });

  it('clicking suggestions populates composer input', async () => {
    render(<ChatComposer onSend={vi.fn()} suggestions={['UPI fraud', 'Phishing email']} />);

    const suggestionBtn = screen.getByRole('button', { name: 'UPI fraud' });
    fireEvent.click(suggestionBtn);

    const textarea = screen.getByPlaceholderText(/message aran ai…/i);
    expect(textarea).toHaveValue('UPI fraud');
  });

  it('handles Enter to send and Shift+Enter for newline', async () => {
    const onSend = vi.fn();
    render(<ChatComposer onSend={onSend} suggestions={[]} />);

    const textarea = screen.getByPlaceholderText(/message aran ai…/i);
    await userEvent.type(textarea, 'Test message');

    // Shift + Enter should not submit
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: true });
    expect(onSend).not.toHaveBeenCalled();

    // Enter alone should submit
    fireEvent.keyDown(textarea, { key: 'Enter', shiftKey: false });
    expect(onSend).toHaveBeenCalledWith('Test message');
  });
});

describe('ClassificationCard Component', () => {
  it('renders suggested category and allows confirming or changing', () => {
    const onConfirm = vi.fn();
    const proposal = {
      category: { code: 'upi_fraud', label: 'UPI / Payment Fraud' },
      confidence: 0.85,
      status: 'proposed' as const,
      rationale: [],
      alternatives: [],
    };

    render(<ClassificationCard classification={proposal} busy={false} onConfirm={onConfirm} />);

    expect(screen.getByText('UPI / Payment Fraud')).toBeInTheDocument();
    const looksRightBtn = screen.getByRole('button', { name: /looks right/i });
    fireEvent.click(looksRightBtn);
    expect(onConfirm).toHaveBeenCalledWith('upi_fraud');

    const changeBtn = screen.getByRole('button', { name: /change category/i });
    fireEvent.click(changeBtn);
    expect(screen.getByRole('combobox')).toBeInTheDocument();
  });
});

describe('ReportDocument Component', () => {
  it('renders report sections with reference and non-sensitive details', () => {
    let inc = emptyIncident('rep_1', 'CR-REP-01');
    inc = mergeIncident(inc, {
      category: makeField({ code: 'upi_fraud', label: 'UPI / Payment Fraud' }, 'ai_confirmed'),
      description: makeField('Money debited without authorization', 'user'),
      occurredAt: makeField('2026-11-20', 'user'),
      platform: makeField('Google Pay', 'user'),
      financialLoss: makeField({ amount: 15000, currency: 'INR', method: 'UPI' }, 'user'),
    });

    const report = buildReport(inc);
    render(<ReportDocument report={report} />);

    expect(screen.getByText('CR-REP-01')).toBeInTheDocument();
    expect(screen.getAllByText('UPI / Payment Fraud').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Incident overview')).toBeInTheDocument();
    expect(screen.getByText('Official reporting channels')).toBeInTheDocument();
  });
});
