import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowUpRight, ExternalLink } from 'lucide-react';
import { ChatLayout } from '@/components/chat/ChatLayout';
import { DemoModeBadge, ShieldMark } from '@/components/brand/Brand';
import { ChatComposer } from '@/features/chat/components/ChatComposer';
import { useConversationHistory } from '@/features/incidents/useConversationHistory';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useToast } from '@/context/ToastContext';
import { ROUTES } from '@/lib/constants';
import { toUserMessage } from '@/lib/errors';
import { incidentService } from '@/services/incidentService';

const STARTERS = [
  'I lost money through a UPI fraud.',
  'I received a suspicious phishing email.',
  'Someone accessed or hacked my social media account.',
  'I think someone accessed my email account.',
  'Someone is misusing my personal information.',
  'Someone is threatening or harassing me online.',
  'A fake website took my payment.',
  'I experienced another type of online incident.',
];

export function ChatHomePage() {
  useDocumentTitle('New chat');
  const navigate = useNavigate();
  const { toast } = useToast();
  const history = useConversationHistory();
  const [composerKey, setComposerKey] = useState(0);
  const [draft, setDraft] = useState('');
  const [starting, setStarting] = useState(false);

  async function startConversation(text: string) {
    if (starting) return;
    setStarting(true);
    try {
      const incident = await incidentService.create();
      await history.reload();
      navigate(ROUTES.chat(incident.id), { state: { initialMessage: text } });
    } catch (cause) {
      toast({
        tone: 'error',
        title: 'Could not start the conversation',
        description: toUserMessage(cause),
      });
      setStarting(false);
    }
  }

  return (
    <ChatLayout
      conversations={history.incidents}
      conversationsLoading={history.status === 'loading'}
      onNewChat={() => { setDraft(''); setComposerKey(key => key + 1); }}
      onDeleteConversation={history.remove}
      onClearHistory={history.clear}
      header={
        <div className="flex items-center justify-between gap-3">
          <span className="truncate text-[13px] font-medium text-ink-3">New chat</span>
          <div className="flex shrink-0 items-center gap-3">
            <a
              href="https://cybercrime.gov.in/"
              target="_blank"
              rel="noopener noreferrer"
              className="hidden items-center gap-1 text-[11px] text-ink-3 transition-colors hover:text-ink sm:inline-flex"
            >
              Official portal
              <ExternalLink className="size-3" aria-hidden="true" />
            </a>
            <DemoModeBadge />
          </div>
        </div>
      }
      composer={
        <ChatComposer
          key={composerKey}
          value={draft}
          onValueChange={setDraft}
          onSend={startConversation}
          suggestions={[]}
          disabled={starting}
          placeholder="Ask anything, or describe what happened…"
        />
      }
    >
      <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col justify-center px-4 py-8 sm:px-6 sm:py-12">
        <div className="mx-auto w-full max-w-2xl text-center">
          <span className="mx-auto grid size-11 place-items-center rounded-xl bg-ink text-white">
            <ShieldMark className="size-6" />
          </span>
          <h1 className="mt-5 text-[28px] leading-tight font-semibold tracking-tight text-ink sm:text-[34px]">
            How can ARAN AI help you today?
          </h1>
          <p className="mx-auto mt-3 max-w-md text-[14px] leading-relaxed text-ink-2">
            Your ARAN AI cyber crime reporting assistant.
          </p>
          <p className="mx-auto mt-1.5 max-w-lg text-[12.5px] leading-relaxed text-ink-3">
            Describe what happened. I&apos;ll help you understand the incident, protect yourself,
            and prepare a cybercrime report.
          </p>
        </div>

        <div
          className="mx-auto mt-7 grid w-full max-w-xl gap-2 sm:grid-cols-2"
          aria-label="Example starting points"
        >
          {STARTERS.map((starter) => (
            <button
              key={starter}
              type="button"
              onClick={() => setDraft(starter)}
              className="group flex items-center justify-between gap-3 rounded-xl border border-line bg-white px-3.5 py-2.5 text-left text-[12.5px] leading-snug text-ink-2 transition-colors hover:bg-base-2 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink"
            >
              <span>{starter}</span>
              <ArrowUpRight
                className="size-3.5 shrink-0 text-ink-3 transition-colors group-hover:text-ink"
                aria-hidden="true"
              />
            </button>
          ))}
        </div>

        <p className="mx-auto mt-6 max-w-md text-center text-[10.5px] leading-relaxed text-ink-3">
          No account needed · Review your incident details · Nothing is submitted automatically
        </p>
        <p className="mx-auto mt-2 max-w-md text-center text-[10.5px] leading-relaxed text-ink-3">
          In an emergency call 1930. For financial fraud, call 1930 and contact your bank. Official
          complaints are filed at{' '}
          <a
            href="https://cybercrime.gov.in/"
            target="_blank"
            rel="noopener noreferrer"
            className="text-ink-2 underline decoration-line-strong underline-offset-2 hover:text-ink"
          >
            cybercrime.gov.in
          </a>
          .
        </p>
      </div>
    </ChatLayout>
  );
}
