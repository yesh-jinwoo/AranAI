import { useEffect } from 'react';
import { APP_NAME } from '@/lib/constants';

export function useDocumentTitle(title?: string) {
  useEffect(() => {
    const previous = document.title;
    document.title = title ? `${title} · ${APP_NAME}` : `${APP_NAME} · Cyber Crime Reporting Assistant`;
    return () => {
      document.title = previous;
    };
  }, [title]);
}
