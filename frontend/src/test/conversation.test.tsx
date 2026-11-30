import { describe, it, expect, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ChatConversationPage } from '@/pages/ChatConversationPage';
import { ToastProvider } from '@/context/ToastContext';
import { mockStore } from '@/services/mocks/mockStore';

describe('ChatConversationPage Full Flow', () => {
  beforeEach(() => {
    mockStore.resetAll();
  });

  it('loads seed conversation and displays initial state with assistant greeting/summary', async () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/c/inc_demo_upi']}>
          <Routes>
            <Route path="/c/:incidentId" element={<ChatConversationPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    // Wait for incident to load
    await waitFor(() => {
      expect(screen.getAllByText(/UPI \/ Payment Fraud/i).length).toBeGreaterThan(0);
    });

    // Verify presence of download report button
    expect(screen.getByRole('button', { name: /download report/i })).toBeInTheDocument();
    // Verify incident summary card
    expect(screen.getByText(/I have enough detail for a report/i)).toBeInTheDocument();
  });

  it('can open details dialog and see facts', async () => {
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
    });

    // Wait for the full component tree and state to settle
    await waitFor(() => {
      expect(screen.getByText('100%')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Details' }));

    await waitFor(() => {
      expect(screen.getByText('Incident progress')).toBeInTheDocument();
    });
  });

  it('can open report preview and close it', async () => {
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
      expect(screen.getByRole('button', { name: /^Close$/i })).toBeInTheDocument();
    });

    const closeBtn = screen.getByRole('button', { name: /^Close$/i });
    fireEvent.click(closeBtn);

    await waitFor(() => {
      expect(screen.queryByText(/Report preview/i)).not.toBeInTheDocument();
    });
  });
});
