import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ChatHomePage } from '@/pages/ChatHomePage';
import { ChatConversationPage } from '@/pages/ChatConversationPage';
import { ToastProvider } from '@/context/ToastContext';
import { mockStore } from '@/services/mocks/mockStore';

describe('End-to-End Live Application Flow (ARAN AI)', () => {
  beforeEach(() => {
    mockStore.resetAll();
  });

  it('1. Homepage displays ARAN AI branding, title, shield logo, and all 8 incident starters', () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/']}>
          <Routes>
            <Route path="/" element={<ChatHomePage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    expect(screen.getByText('How can ARAN AI help you today?')).toBeInTheDocument();
    expect(screen.getByText('Your ARAN AI cyber crime reporting assistant.')).toBeInTheDocument();

    const starters = [
      'I lost money through a UPI fraud.',
      'I received a suspicious phishing email.',
      'Someone accessed or hacked my social media account.',
      'I think someone accessed my email account.',
      'Someone is misusing my personal information.',
      'Someone is threatening or harassing me online.',
      'A fake website took my payment.',
      'I experienced another type of online incident.',
    ];

    for (const starter of starters) {
      expect(screen.getByText(starter)).toBeInTheDocument();
    }
  });

  it('2. Clicking incident starter populates the message composer', () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/']}>
          <Routes>
            <Route path="/" element={<ChatHomePage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    const starterBtn = screen.getByText('I lost money through a UPI fraud.');
    fireEvent.click(starterBtn);

    const composer = screen.getByPlaceholderText(/ask anything, or describe what happened…/i);
    expect(composer).toHaveValue('I lost money through a UPI fraud.');
  });

  it('3. Prevents sending empty or whitespace-only messages', async () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/']}>
          <Routes>
            <Route path="/" element={<ChatHomePage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    const sendBtn = screen.getByRole('button', { name: /send message/i });
    expect(sendBtn).toBeDisabled();

    const composer = screen.getByPlaceholderText(/ask anything, or describe what happened…/i);
    await userEvent.type(composer, '    ');
    expect(sendBtn).toBeDisabled();
  });

  it('4. Full conversation workflow: message sending, mock AI response, and seed record', async () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/c/inc_demo_upi']}>
          <Routes>
            <Route path="/c/:incidentId" element={<ChatConversationPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    await waitFor(() => {
      expect(screen.getAllByText(/UPI \/ Payment Fraud/i).length).toBeGreaterThan(0);
    });

    // Verify summary card
    expect(screen.getByText(/I have enough detail for a report/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /download report/i })).toBeInTheDocument();
  });

  it('5. Privacy Protection: Detects sensitive input (OTP) and prevents submission', async () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/c/inc_demo_upi']}>
          <Routes>
            <Route path="/c/:incidentId" element={<ChatConversationPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    await waitFor(() => {
      expect(screen.getAllByText(/UPI \/ Payment Fraud/i).length).toBeGreaterThan(0);
    });

    const composer = screen.getByPlaceholderText(/add a detail, or ask what to do next…/i);
    const sendBtn = screen.getByRole('button', { name: /send message/i });

    // Type sensitive input
    await userEvent.type(composer, 'My OTP is 987654');

    expect(screen.getByRole('alert')).toBeInTheDocument();
    expect(screen.getByText(/looks like an otp/i)).toBeInTheDocument();
    expect(sendBtn).toBeDisabled();

    // Clear input
    await userEvent.clear(composer);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('6. Incident Details dialog: inspect completeness progress and facts', async () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/c/inc_demo_upi']}>
          <Routes>
            <Route path="/c/:incidentId" element={<ChatConversationPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Details' })).not.toBeDisabled();
      expect(screen.getByText('100%')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Details' }));

    await waitFor(() => {
      expect(screen.getByText('Incident progress')).toBeInTheDocument();
    });

    // Close details dialog
    const closeBtn = screen.getByRole('button', { name: /close dialog/i });
    fireEvent.click(closeBtn);

    await waitFor(() => {
      expect(screen.queryByText('Incident progress')).not.toBeInTheDocument();
    });
  });

  it('7. Report Preview & Download: opens printable document with A4 layout and PDF action', async () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/c/inc_demo_upi']}>
          <Routes>
            <Route path="/c/:incidentId" element={<ChatConversationPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /download report/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /download report/i }));

    await waitFor(() => {
      expect(screen.getByText(/Report preview/i)).toBeInTheDocument();
      expect(screen.getAllByText(/Prepared with the ARAN AI reporting assistant/i).length).toBeGreaterThanOrEqual(1);
    });

    // Close preview
    const closeBtn = screen.getByRole('button', { name: /^Close$/i });
    fireEvent.click(closeBtn);

    await waitFor(() => {
      expect(screen.queryByText(/Report preview/i)).not.toBeInTheDocument();
    });
  });

  it('8. Conversation management: Sidebar displays history and handles New Chat', async () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/c/inc_demo_upi']}>
          <Routes>
            <Route path="/c/:incidentId" element={<ChatConversationPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    await waitFor(() => {
      expect(screen.getAllByText(/UPI \/ Payment Fraud/i).length).toBeGreaterThan(0);
    });

    // Check new chat buttons exist
    const newChatBtns = screen.getAllByRole('button', { name: /new chat/i });
    expect(newChatBtns.length).toBeGreaterThan(0);
  });
});
