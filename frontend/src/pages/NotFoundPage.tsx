import { Link } from 'react-router-dom';
import { ArrowLeft, Compass } from 'lucide-react';
import { buttonStyles } from '@/components/ui/Button';
import { Container } from '@/components/ui/Layout';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { ROUTES } from '@/lib/constants';

export function NotFoundPage() {
  useDocumentTitle('Page not found');

  return (
    <Container className="grid min-h-dvh place-items-center py-16">
      <div className="mx-auto max-w-lg text-center">
        <span className="mx-auto grid size-12 place-items-center rounded-xl border border-line bg-surface text-ink-3">
          <Compass className="size-6" aria-hidden="true" />
        </span>
        <p className="mt-5 font-mono text-[11px] tracking-[0.2em] text-ink-3 uppercase">Error 404</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-ink">
          This conversation does not exist
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-ink-2">
          The address may be mistyped, or the conversation may have been removed from this browser
          session. Nothing has been submitted anywhere.
        </p>
        <div className="mt-6 flex justify-center">
          <Link to={ROUTES.home} className={buttonStyles('primary', 'md')}>
            <ArrowLeft className="size-4" aria-hidden="true" />
            Start a new conversation
          </Link>
        </div>
      </div>
    </Container>
  );
}
