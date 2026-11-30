import { useCallback, useEffect, useState } from 'react';
import { incidentService } from '@/services/incidentService';
import { toUserMessage } from '@/lib/errors';
import type { Incident } from '@/types/incident';

export function useIncident(incidentId: string) {
  const [incident, setIncident] = useState<Incident | null>(null);
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setStatus('loading');
    setError(null);
    try {
      const result = await incidentService.get(incidentId);
      setIncident(result);
      setStatus('ready');
    } catch (cause) {
      setError(toUserMessage(cause));
      setStatus('error');
    }
  }, [incidentId]);

  useEffect(() => {
    void load();
  }, [load]);

  return { incident, status, error, reload: load, setIncident };
}
