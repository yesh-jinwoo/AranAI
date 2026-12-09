import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import { AlertCircle, Info, RotateCw, ShieldAlert } from 'lucide-react';
import { AiAvatar } from '@/components/brand/Brand';
import { cn } from '@/lib/cn';
import type { ChatMessage } from '@/types/chat';

function formatTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' });
}

function UserBubble({
  message,
  onRetry,
}: {
  message: ChatMessage;
  onRetry?: (message: ChatMessage) => void;
}) {
  return (
    <div className="flex flex-col items-end gap-1">
      <div
        className={cn(
          'max-w-[88%] rounded-2xl px-4 py-2.5 sm:max-w-[78%]',
          message.failed ? 'bg-danger/[0.07]' : 'bg-elevated',
        )}
      >
        <p className="text-[14px] leading-relaxed whitespace-pre-line text-ink">
          {message.content}
        </p>
      </div>
      <div className="flex items-center gap-2 pr-1">
        {message.failed ? (
          <>
            <span className="inline-flex items-center gap-1 text-[10px] text-danger">
              <AlertCircle className="size-3" aria-hidden="true" />
              Not sent
            </span>
            {onRetry ? (
              <button
                type="button"
                onClick={() => onRetry(message)}
                className="inline-flex items-center gap-1 text-[10px] font-medium text-ink-2 underline decoration-line-strong underline-offset-2 hover:text-ink"
              >
                <RotateCw className="size-2.5" aria-hidden="true" />
                Retry
              </button>
            ) : null}
          </>
        ) : (
          <span className="text-[10px] text-ink-3">{formatTime(message.createdAt)}</span>
        )}
      </div>
    </div>
  );
}

const officialHosts = new Set(['www.cybercrime.gov.in','cybercrime.gov.in','www.pib.gov.in','www.npci.org.in','support.google.com','support.microsoft.com','www.instagram.com','about.fb.com','consumer.ftc.gov','upload.indiacode.nic.in','www.esafety.gov.au','www.rbi.org.in','mha.gov.in','www.cert-in.org.in']);
function OfficialLinks({text}: {text: string}) {
  return text.split(/(https:\/\/[^\s]+)/g).map((part,i) => {
    if (!part.startsWith('https://')) return part;
    const link = part.replace(/[.,)]+$/, '');
    try {
      const url = new URL(link);
      if (officialHosts.has(url.host) && !url.username && !url.password) return <span key={i}><a className="underline break-all" target="_blank" rel="noopener noreferrer" href={link}>{link}</a>{part.slice(link.length)}</span>;
    } catch { /* Render malformed text literally. */ }
    return part;
  });
}

function InlineText({ text }: { text: string }) {
  return text.split(/(\*\*[^*\n]+\*\*)/).map((part, index) =>
    part.startsWith('**') && part.endsWith('**')
      ? <strong key={index}><OfficialLinks text={part.slice(2, -2)} /></strong>
      : <OfficialLinks key={index} text={part} />,
  );
}

function AssistantText({ text }: { text: string }) {
  return text.split(/\n\n+/).map((block, index) => {
    const lines = block.split('\n');
    if (lines.every(line => /^\d+\.\s+/.test(line))) {
      return <ol key={index} start={Number.parseInt(lines[0], 10)} className="list-decimal pl-5">
        {lines.map((line, i) => <li key={i}><InlineText text={line.replace(/^\d+\.\s+/, '')} /></li>)}
      </ol>;
    }
    return <p key={index}><InlineText text={block} /></p>;
  });
}

function AssistantBubble({ message }: { message: ChatMessage }) {
  if (message.kind === 'notice') {
    return (
      <p className="flex items-center justify-center gap-1.5 text-center text-[11.5px] leading-relaxed text-ink-3">
        <Info className="size-3 shrink-0" aria-hidden="true" />
        {message.content}
      </p>
    );
  }

  if (message.kind === 'safety') {
    return (
      <div className="flex gap-3">
        <AiAvatar />
        <div className="min-w-0 max-w-[92%] rounded-xl border border-warn/20 bg-warn/[0.04] px-4 py-3">
          <p className="flex items-center gap-1.5 text-[10px] font-semibold tracking-[0.14em] text-warn uppercase">
            <ShieldAlert className="size-3.5" aria-hidden="true" />
            Safety guidance
          </p>
          <p className="mt-1.5 text-[13px] leading-relaxed whitespace-pre-line text-ink-2">
            {message.content}
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex gap-3">
      <AiAvatar />
      <div className="min-w-0 max-w-[92%] sm:max-w-[88%]">
        <div className="space-y-2 text-[14px] leading-7 whitespace-pre-line text-ink"><AssistantText text={message.content} /></div>
        <p className="mt-1 text-[10px] text-ink-3">
          {formatTime(message.createdAt)}
          {message.demo ? ' · demo engine reply' : ''}
        </p>
      </div>
    </div>
  );
}

export function WelcomeMessage({ incidentReference }: { incidentReference?: string }) {
  return (
    <div className="flex gap-3">
      <AiAvatar />
      <div className="min-w-0 max-w-[92%]">
        {incidentReference ? (
          <p className="mb-1.5 font-mono text-[10px] tracking-wide text-ink-3">
            {incidentReference}
          </p>
        ) : null}
        <p className="text-[14px] leading-7 text-ink">
          Tell me what happened, in your own words. An approximate date or amount is fine.
        </p>
        <p className="mt-2 text-[13px] leading-6 text-ink-2">
          I will ask a few follow-up questions, suggest a possible category for you to confirm, and
          organize the incident details for your review.
        </p>
        <p className="mt-2 text-[11.5px] leading-relaxed text-ink-3">
          Please do not type passwords, OTPs, UPI PINs, CVVs or full card numbers.
        </p>
      </div>
    </div>
  );
}

export function TypingIndicator() {
  return (
    <div className="flex gap-3" aria-live="polite">
      <AiAvatar />
      <div className="flex h-7 items-center">
        <span className="sr-only">The assistant is preparing a reply</span>
        <span className="flex items-center gap-1" aria-hidden="true">
          {[0, 1, 2].map((index) => (
            <span
              key={index}
              className="size-1.5 rounded-full bg-ink-3 animate-dot"
              style={{ animationDelay: `${index * 0.14}s` }}
            />
          ))}
        </span>
      </div>
    </div>
  );
}

export function ChatMessageList({
  messages,
  sending,
  incidentReference,
  onRetry,
  footer,
  scrollSignal,
}: {
  messages: ChatMessage[];
  sending: boolean;
  incidentReference?: string;
  onRetry?: (message: ChatMessage) => void;
  footer?: ReactNode;
  scrollSignal?: string | number;
}) {
  const endRef = useRef<HTMLDivElement>(null);
  const count = messages.length;

  useEffect(() => {
    if (typeof endRef.current?.scrollIntoView === 'function') {
      endRef.current.scrollIntoView({ block: 'end', behavior: 'smooth' });
    }
  }, [count, sending, scrollSignal]);

  return (
    <div className="space-y-5">
      {messages.length === 0 ? <WelcomeMessage incidentReference={incidentReference} /> : null}

      {messages.map((message) =>
        message.role === 'user' ? (
          <UserBubble key={message.id} message={message} onRetry={onRetry} />
        ) : message.role === 'assistant' ? (
          <AssistantBubble key={message.id} message={message} />
        ) : (
          <p key={message.id} className="text-center text-[11px] text-ink-3">
            {message.content}
          </p>
        ),
      )}

      {sending ? <TypingIndicator /> : null}
      {footer}
      <div ref={endRef} />
    </div>
  );
}
