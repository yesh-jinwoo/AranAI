import { useState } from 'react';
import { Link } from 'react-router-dom';
import { FileCheck2, PanelLeftClose, Plus, Trash2, X } from 'lucide-react';
import { DemoModeBadge, Logo } from '@/components/brand/Brand';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { Skeleton } from '@/components/ui/Feedback';
import { ROUTES } from '@/lib/constants';
import { env } from '@/lib/env';
import { cn } from '@/lib/cn';
import { formatRelative } from '@/lib/format';
import { conversationTitle } from '@/lib/incident';
import type { Incident } from '@/types/incident';

interface ChatSidebarProps {
  conversations: Incident[];
  activeId?: string;
  loading?: boolean;
  open: boolean;
  collapsed: boolean;
  onClose: () => void;
  onNewChat: () => void;
  onCollapse: () => void;
  onDeleteConversation?: (incident: Incident) => void | Promise<void>;
  onClearHistory?: () => void | Promise<void>;
}

function groupConversations(conversations: Incident[]) {
  const now = Date.now();
  const groups: Array<{ label: string; items: Incident[] }> = [
    { label: 'Today', items: [] },
    { label: 'Previous 7 days', items: [] },
    { label: 'Earlier', items: [] },
  ];

  for (const incident of conversations) {
    const updated = new Date(incident.updatedAt).getTime();
    const days = Number.isNaN(updated) ? 99 : (now - updated) / 86_400_000;
    if (days < 1) groups[0].items.push(incident);
    else if (days < 7) groups[1].items.push(incident);
    else groups[2].items.push(incident);
  }

  return groups.filter((group) => group.items.length > 0);
}

function SidebarContent({
  conversations,
  activeId,
  loading,
  onClose,
  onNewChat,
  onCollapse,
  onDeleteConversation,
  onClearHistory,
}: Omit<ChatSidebarProps, 'open' | 'collapsed'>) {
  const groups = groupConversations(conversations);
  const [pendingDelete, setPendingDelete] = useState<Incident | null>(null);
  const [clearOpen, setClearOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  async function confirmDelete() {
    if (!pendingDelete || !onDeleteConversation) return;
    setBusy(true);
    try {
      await onDeleteConversation(pendingDelete);
      setPendingDelete(null);
    } catch {
      // The parent surfaces the error toast; keep the dialog open to retry.
    } finally {
      setBusy(false);
    }
  }

  async function confirmClear() {
    if (!onClearHistory) return;
    setBusy(true);
    try {
      await onClearHistory();
      setClearOpen(false);
    } catch {
      // The parent surfaces the error toast; keep the dialog open to retry.
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex h-full flex-col bg-base-2">
      <div className="flex h-14 shrink-0 items-center justify-between gap-2 px-3">
        <div onClick={onClose} className="min-w-0">
          <Logo />
        </div>
        <button
          type="button"
          onClick={onCollapse}
          aria-label="Collapse sidebar"
          className="hidden rounded-lg p-1.5 text-ink-3 transition-colors hover:bg-elevated hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink lg:inline-flex"
        >
          <PanelLeftClose className="size-4" aria-hidden="true" />
        </button>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close conversations"
          className="rounded-lg p-1.5 text-ink-3 transition-colors hover:bg-elevated hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink lg:hidden"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      </div>

      <div className="shrink-0 px-3 pt-1">
        <button
          type="button"
          onClick={onNewChat}
          className="flex w-full items-center gap-2 rounded-xl border border-line bg-white px-3 py-2.5 text-[13px] font-medium text-ink transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink"
        >
          <Plus className="size-4" aria-hidden="true" />
          New chat
        </button>
      </div>

      <nav
        aria-label="Conversation history"
        className="mt-4 min-h-0 flex-1 overflow-y-auto px-2 pb-3 scroll-thin"
      >
        {loading && conversations.length === 0 ? (
          <div className="space-y-3 px-2 py-3">
            {[0, 1, 2, 3].map((index) => (
              <div key={index} className="space-y-1.5">
                <Skeleton className="h-3 w-3/4" />
                <Skeleton className="h-2.5 w-1/2" />
              </div>
            ))}
          </div>
        ) : groups.length === 0 ? (
          <p className="px-2 py-6 text-center text-[11.5px] leading-relaxed text-ink-3">
            Your conversations will appear here.
          </p>
        ) : (
          groups.map((group) => (
            <div key={group.label} className="mb-4">
              <p className="px-2.5 pb-1.5 text-[10.5px] font-medium text-ink-3">{group.label}</p>
              <ul className="space-y-0.5">
                {group.items.map((incident) => {
                  const active = incident.id === activeId;
                  return (
                    <li key={incident.id} className="group/item relative">
                      <Link
                        to={ROUTES.chat(incident.id)}
                        onClick={onClose}
                        aria-current={active ? 'page' : undefined}
                        title={conversationTitle(incident)}
                        className={cn(
                          'flex items-center gap-2 rounded-lg py-2 pr-8 pl-2.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink',
                          active ? 'bg-elevated text-ink' : 'text-ink-2 hover:bg-elevated/70',
                        )}
                      >
                        <span className="min-w-0 flex-1">
                          <span className="flex items-center gap-1.5">
                            <span className="truncate text-[12.5px] leading-snug">
                              {conversationTitle(incident)}
                            </span>
                            {incident.status === 'report_generated' ? (
                              <FileCheck2
                                className="size-3 shrink-0 text-ok"
                                aria-label="Report generated"
                              />
                            ) : null}
                          </span>
                          <span className="mt-0.5 block truncate text-[10px] text-ink-3">
                            {formatRelative(incident.updatedAt)}
                          </span>
                        </span>
                      </Link>
                      {onDeleteConversation ? (
                        <button
                          type="button"
                          onClick={() => setPendingDelete(incident)}
                          aria-label={`Delete conversation: ${conversationTitle(incident)}`}
                          className="absolute top-1.5 right-1.5 rounded-md p-1 text-ink-3 opacity-100 transition-opacity hover:bg-line hover:text-danger focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink lg:opacity-0 lg:group-hover/item:opacity-100"
                        >
                          <Trash2 className="size-3.5" aria-hidden="true" />
                        </button>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            </div>
          ))
        )}
      </nav>

      <div className="shrink-0 border-t border-line/80 px-3 py-3">
        <div className="flex items-center justify-between gap-2">
          <DemoModeBadge />
          {onClearHistory && conversations.length > 0 ? (
            <button
              type="button"
              onClick={() => setClearOpen(true)}
              className="text-[10.5px] text-ink-3 underline decoration-line-strong underline-offset-2 transition-colors hover:text-ink"
            >
              Clear all
            </button>
          ) : null}
        </div>
        {env.isMock ? (
          <p className="mt-2 text-[10.5px] leading-relaxed text-ink-3">
            Demo responses are rule-based, not the trained model. History is stored in this browser
            tab only.
          </p>
        ) : null}
        <p className="mt-1.5 text-[10.5px] leading-relaxed text-ink-3">
          Never share passwords, OTPs, UPI PINs or complete card details. Not an official government
          service.
        </p>
        <a
          href="https://cybercrime.gov.in/"
          target="_blank"
          rel="noopener noreferrer"
          className="mt-1.5 inline-block text-[10.5px] text-ink-3 underline decoration-line-strong underline-offset-2 hover:text-ink"
        >
          Official reporting · cybercrime.gov.in · 1930
        </a>
      </div>

      <ConfirmDialog
        open={pendingDelete !== null}
        title="Delete this conversation?"
        description={
          pendingDelete
            ? `“${conversationTitle(pendingDelete)}” and its locally stored messages will be removed from this browser.`
            : ''
        }
        confirmLabel="Delete conversation"
        tone="danger"
        loading={busy}
        onConfirm={() => void confirmDelete()}
        onCancel={() => setPendingDelete(null)}
      />

      <ConfirmDialog
        open={clearOpen}
        title="Clear all conversations?"
        description="Every conversation stored in this browser will be deleted. Reports already downloaded to your device are not affected."
        confirmLabel="Clear all"
        tone="danger"
        loading={busy}
        onConfirm={() => void confirmClear()}
        onCancel={() => setClearOpen(false)}
      />
    </div>
  );
}

export function ChatSidebar({
  open,
  collapsed,
  onClose,
  ...contentProps
}: ChatSidebarProps) {
  return (
    <>
      <aside
        className="hidden shrink-0 overflow-hidden transition-[width] duration-200 lg:block"
        style={{ width: collapsed ? 0 : 260 }}
        aria-hidden={collapsed || undefined}
        inert={collapsed || undefined}
      >
        <div className="h-full w-[260px]">
          <SidebarContent {...contentProps} onClose={onClose} />
        </div>
      </aside>

      {open ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="absolute inset-0 bg-black/30 backdrop-blur-[1px] animate-fade-in"
            onClick={onClose}
            aria-hidden="true"
          />
          <aside className="absolute inset-y-0 left-0 w-[86%] max-w-[300px] border-r border-line bg-base-2 shadow-[0_0_40px_rgba(0,0,0,0.12)] animate-slide-in">
            <SidebarContent {...contentProps} onClose={onClose} />
          </aside>
        </div>
      ) : null}
    </>
  );
}
