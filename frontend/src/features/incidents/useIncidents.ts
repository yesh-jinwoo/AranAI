import { useCallback, useEffect, useState } from 'react';
import { incidentService } from '@/services/incidentService';
import { toUserMessage } from '@/lib/errors';
import type { Incident } from '@/types/incident';

type Status = 'loading' | 'ready' | 'error';

export function useIncidents() {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [status, setStatus] = useState<Status>('loading');
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setStatus('loading');
    setError(null);
    try {
      const items = await incidentService.list();
      setIncidents(items);
      setStatus('ready');
    } catch (cause) {
      setError(toUserMessage(cause));
      setStatus('error');
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return { incidents, status, error, reload: load };
}
