import { Link, isRouteErrorResponse, useRouteError } from 'react-router-dom';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Button, buttonStyles } from '@/components/ui/Button';
import { Container } from '@/components/ui/Layout';
import { ROUTES } from '@/lib/constants';

export function RouteError() {
  const error = useRouteError();
  const status = isRouteErrorResponse(error) ? error.status : null;
  const message =
    isRouteErrorResponse(error) && typeof error.data === 'string'
      ? error.data
      : error instanceof Error
        ? error.message
        : null;

  return (
    <Container className="grid min-h-dvh place-items-center py-16">
      <div className="mx-auto max-w-lg text-center">
        <span className="mx-auto grid size-12 place-items-center rounded-xl border border-danger/30 bg-danger/10 text-danger">
          <AlertTriangle className="size-6" aria-hidden="true" />
        </span>
        <p className="mt-5 font-mono text-[11px] tracking-[0.2em] text-ink-3 uppercase">
          {status ? `Error ${status}` : 'Unexpected error'}
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-ink">
          Something went wrong
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-ink-2">
          Reload the page, or return to the start. Your conversations stay in this browser session.
        </p>
        {message ? (
          <p className="mt-4 rounded-lg border border-line bg-surface px-3 py-2 text-left font-mono text-[11px] leading-relaxed break-words text-ink-3">
            {message}
          </p>
        ) : null}
        <div className="mt-6 flex flex-col justify-center gap-2 sm:flex-row">
          <Button onClick={() => window.location.reload()} icon={<RefreshCw className="size-4" />}>
            Reload page
          </Button>
          <Link to={ROUTES.home} className={buttonStyles('secondary', 'md')}>
            Start a new conversation
          </Link>
        </div>
      </div>
    </Container>
  );
}
