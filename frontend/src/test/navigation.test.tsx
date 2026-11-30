import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ChatHomePage } from '@/pages/ChatHomePage';
import { ToastProvider } from '@/context/ToastContext';
import { mockStore } from '@/services/mocks/mockStore';

describe('ChatHomePage Navigation and Starters', () => {
  beforeEach(() => {
    mockStore.resetAll();
  });

  it('renders welcome screen, heading and all 8 incident starters', () => {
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
    expect(screen.getByText('I lost money through a UPI fraud.')).toBeInTheDocument();
    expect(screen.getByText('I received a suspicious phishing email.')).toBeInTheDocument();
    expect(screen.getByText('Someone accessed or hacked my social media account.')).toBeInTheDocument();
    expect(screen.getByText('I think someone accessed my email account.')).toBeInTheDocument();
    expect(screen.getByText('Someone is misusing my personal information.')).toBeInTheDocument();
    expect(screen.getByText('Someone is threatening or harassing me online.')).toBeInTheDocument();
    expect(screen.getByText('A fake website took my payment.')).toBeInTheDocument();
    expect(screen.getByText('I experienced another type of online incident.')).toBeInTheDocument();
  });

  it('clicking an incident starter populates the composer textarea', async () => {
    render(
      <ToastProvider>
        <MemoryRouter initialEntries={['/']}>
          <Routes>
            <Route path="/" element={<ChatHomePage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>,
    );

    const starterButton = screen.getByText('I lost money through a UPI fraud.');
    fireEvent.click(starterButton);

    const textarea = screen.getByPlaceholderText(/ask anything, or describe what happened…/i);
    expect(textarea).toHaveValue('I lost money through a UPI fraud.');
  });
});
