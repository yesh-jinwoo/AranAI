import { useState } from 'react';
import type { ReactNode } from 'react';
import { PanelLeft } from 'lucide-react';
import { ChatSidebar } from '@/components/chat/ChatSidebar';
import { cn } from '@/lib/cn';
import type { Incident } from '@/types/incident';

interface ChatLayoutProps {
  conversations: Incident[];
  activeId?: string;
  conversationsLoading?: boolean;
  onNewChat: () => void;
  onDeleteConversation?: (incident: Incident) => void | Promise<void>;
  onClearHistory?: () => void | Promise<void>;
  header: ReactNode;
  children: ReactNode;
  composer?: ReactNode;
}

const COLLAPSE_KEY = 'cyberai.sidebar.collapsed';

function readCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSE_KEY) === '1';
  } catch {
    return false;
  }
}

export function ChatLayout({
  conversations,
  activeId,
  conversationsLoading,
  onNewChat,
  onDeleteConversation,
  onClearHistory,
  header,
  children,
  composer,
}: ChatLayoutProps) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(readCollapsed);

  function toggleCollapsed() {
    setCollapsed((previous) => {
      const next = !previous;
      try {
        localStorage.setItem(COLLAPSE_KEY, next ? '1' : '0');
      } catch {
        // Sidebar state simply falls back to expanded without storage.
      }
      return next;
    });
  }

  return (
    <div className="flex h-dvh overflow-hidden bg-base text-ink">
      <ChatSidebar
        conversations={conversations}
        activeId={activeId}
        loading={conversationsLoading}
        open={sidebarOpen}
        collapsed={collapsed}
        onClose={() => setSidebarOpen(false)}
        onNewChat={() => {
          setSidebarOpen(false);
          onNewChat();
        }}
        onCollapse={toggleCollapsed}
        onDeleteConversation={onDeleteConversation}
        onClearHistory={onClearHistory}
      />

      <div className="flex min-w-0 flex-1 flex-col bg-white">
        <header className="flex h-14 shrink-0 items-center gap-1.5 bg-white px-2.5 sm:px-4">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open conversations"
            className="rounded-lg p-2 text-ink-3 transition-colors hover:bg-elevated hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink lg:hidden"
          >
            <PanelLeft className="size-4.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={toggleCollapsed}
            aria-label="Expand sidebar"
            className={cn(
              'rounded-lg p-2 text-ink-3 transition-colors hover:bg-elevated hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink',
              collapsed ? 'hidden lg:inline-flex' : 'hidden',
            )}
          >
            <PanelLeft className="size-4.5" aria-hidden="true" />
          </button>
          <div className="min-w-0 flex-1">{header}</div>
        </header>

        <div className="chat-canvas min-h-0 flex-1 overflow-y-auto scroll-thin">{children}</div>

        {composer ? <div className="shrink-0">{composer}</div> : null}
      </div>
    </div>
  );
}
