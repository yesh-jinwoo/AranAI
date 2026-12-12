import type { AnchorHTMLAttributes, ReactNode } from 'react';
import { ArrowUpRight } from 'lucide-react';
import { cn } from '@/lib/cn';

interface ExternalLinkProps extends AnchorHTMLAttributes<HTMLAnchorElement> {
  children: ReactNode;
  showIcon?: boolean;
}

export function ExternalLink({ href, children, className, showIcon = true, ...props }: ExternalLinkProps) {
  const safeHref = href && /^(https?:\/\/|\/|#)/i.test(href.trim()) ? href.trim() : undefined;
  const isExternal = Boolean(safeHref && /^https?:\/\//i.test(safeHref));

  return (
    <a
      href={safeHref}
      target={isExternal ? '_blank' : undefined}
      rel={isExternal ? 'noopener noreferrer' : undefined}
      className={cn(
        'inline-flex items-center gap-1.5 underline decoration-line-strong underline-offset-4 transition-colors hover:text-cyan hover:decoration-cyan/60',
        className,
      )}
      {...props}
    >
      {children}
      {isExternal && showIcon ? (
        <>
          <ArrowUpRight className="size-3.5 shrink-0" aria-hidden="true" />
          <span className="sr-only">(opens in a new tab)</span>
        </>
      ) : null}
    </a>
  );
}
