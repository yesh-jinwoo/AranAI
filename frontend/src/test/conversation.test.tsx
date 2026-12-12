import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, fireEvent, waitFor, within } from '@testing-library/react';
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

    // Verify presence of review report button
    expect(screen.getByRole('button', { name: /review report/i })).toBeInTheDocument();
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
      expect(screen.getByRole('button', { name: /review report/i })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /review report/i }));

    await waitFor(() => {
      expect(screen.getByRole('dialog', { name: 'Report review' })).toBeInTheDocument();
      expect(screen.getByRole('button', { name: /^Close$/i })).toBeInTheDocument();
    });

    expect(screen.queryByRole('button', { name: 'Save as PDF' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Edit draft' }));
    fireEvent.change(screen.getByLabelText('Sequence of events'), { target: { value: 'சோதனை நிகழ்வு' } });
    fireEvent.click(screen.getByRole('button', { name: 'Save draft' }));
    await waitFor(() => expect(screen.getByText('சோதனை நிகழ்வு', { selector: 'p' })).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'Confirm reviewed report' }));
    expect(await screen.findByRole('button', { name: 'Save as PDF' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Copy filing details' })).toBeInTheDocument();

    const clipboard = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: clipboard } });
    fireEvent.click(screen.getByRole('button', { name: 'Copy filing details' }));
    await waitFor(() => expect(clipboard).toHaveBeenCalledWith(expect.stringContaining('சோதனை நிகழ்வு')));
    expect(clipboard.mock.calls[0][0]).not.toContain('Provisional classification');
    const print = vi.spyOn(window, 'print').mockImplementation(() => {
      expect(document.body).toHaveClass('printing-report');
      expect(document.querySelector('.report-print-root')).toHaveTextContent('சோதனை நிகழ்வு');
      window.dispatchEvent(new Event('afterprint'));
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save as PDF' }));
    await waitFor(() => expect(print).toHaveBeenCalledOnce());
    await waitFor(() => expect(document.body).not.toHaveClass('printing-report'));
    print.mockRestore();
    const closeBtn = screen.getByRole('button', { name: /^Close$/i });
    fireEvent.click(closeBtn);

    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Report review' })).not.toBeInTheDocument();
    });
  });

  it('can generate and view Phase 6.2 draft report with provenance and regeneration', async () => {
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

    fireEvent.click(screen.getByRole('button', { name: 'Details' }));
    const generateDraftBtn = await screen.findByRole('button', { name: /generate draft/i });
    fireEvent.click(generateDraftBtn);

    const dialog = await screen.findByRole('dialog', { name: 'Draft report preview' });
    expect(dialog).toBeInTheDocument();
    expect(screen.getAllByText('Draft').length).toBeGreaterThan(0);
    expect(screen.getByText(/Deterministic template/i)).toBeInTheDocument();
    expect(screen.getByText(/not an officially registered complaint/i)).toBeInTheDocument();
    expect(screen.getByText('Incident timeline')).toBeInTheDocument();
    expect(screen.getByRole('list', { name: 'Chronological incident events' })).toBeInTheDocument();
    expect(screen.getByText('Evidence summary')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /regenerate draft/i }));
    await waitFor(() => {
      expect(screen.getByRole('dialog', { name: 'Draft report preview' })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /^Close$/i }));
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Draft report preview' })).not.toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /view draft/i })).toBeInTheDocument();
  });

  it('can edit, save, and explicitly approve report in Phase 6.5 interactive review', async () => {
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

    fireEvent.click(screen.getByRole('button', { name: 'Details' }));
    const reviewApproveBtn = await screen.findByRole('button', { name: /review & approve/i });
    fireEvent.click(reviewApproveBtn);

    const dialog = await screen.findByRole('dialog', { name: 'Interactive report review' });
    expect(dialog).toBeInTheDocument();

    // Edit report
    fireEvent.click(screen.getByRole('button', { name: 'Edit report' }));
    expect(screen.getByText('Unsaved changes')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Approve report' })).toBeDisabled();

    fireEvent.change(screen.getByLabelText('Report title'), {
      target: { value: 'Updated UPI Fraud Report' },
    });
    fireEvent.change(screen.getByLabelText('Reported loss (INR)'), {
      target: { value: '4200' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() => {
      expect(screen.getByText('Changes saved and validated.')).toBeInTheDocument();
    });
    expect(screen.getByRole('heading', { name: 'Updated UPI Fraud Report' })).toBeInTheDocument();

    // Explicit approval requires checking the review checkbox
    const approveBtn = screen.getByRole('button', { name: 'Approve report' });
    expect(approveBtn).toBeDisabled();
    expect(screen.getAllByRole('button', { name: 'Download PDF' })[0]).toBeDisabled();
    await waitFor(() => {
      expect(screen.getByText(/Approve the report above to enable PDF download/i)).toBeInTheDocument();
    });

    fireEvent.click(
      screen.getByLabelText(/I have reviewed the facts, timeline, and evidence references/i),
    );
    await waitFor(() => {
      expect(approveBtn).not.toBeDisabled();
    });
    fireEvent.click(approveBtn);

    await waitFor(() => {
      expect(screen.getByText(/Report approved at/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Fingerprint:/i)).toBeInTheDocument();

    // Download PDF becomes enabled and triggers object URL download + cleanup
    const createUrl = vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:mock-pdf');
    const revokeUrl = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {});
    const downloadBtns = within(dialog).getAllByRole('button', { name: 'Download PDF' });
    expect(downloadBtns[0]).not.toBeDisabled();
    fireEvent.click(downloadBtns[0]);
    await waitFor(() => {
      expect(within(dialog).getByText(/Downloaded ARAN_AI_Incident_Report_/i)).toBeInTheDocument();
    });
    expect(createUrl).toHaveBeenCalledOnce();
    expect(revokeUrl).toHaveBeenCalledWith('blob:mock-pdf');
    createUrl.mockRestore();
    revokeUrl.mockRestore();

    // Phase 6.7: Delete persisted report with explicit confirmation while preserving conversation
    fireEvent.click(within(dialog).getByRole('button', { name: 'Delete report' }));
    expect(within(dialog).getByText(/Delete persisted report\?/i)).toBeInTheDocument();
    expect(within(dialog).getByText(/incident conversation and uploaded evidence remain/i)).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Confirm delete report' }));
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Interactive report review' })).not.toBeInTheDocument();
    });
  });
});
