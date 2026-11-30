import { useCallback } from 'react';
import { useIncidents } from '@/features/incidents/useIncidents';
import { useToast } from '@/context/ToastContext';
import { toUserMessage } from '@/lib/errors';
import { incidentService } from '@/services/incidentService';
import type { Incident } from '@/types/incident';

/**
 * Conversation history actions shared by the home and conversation screens.
 * The data itself still comes from the incident service, so the same calls will
 * work against FastAPI later.
 */
export function useConversationHistory() {
  const { incidents, status, error, reload } = useIncidents();
  const { toast } = useToast();

  const remove = useCallback(
    async (incident: Incident) => {
      try {
        await incidentService.remove(incident.id);
        await reload();
        toast({ tone: 'success', title: 'Conversation deleted' });
      } catch (cause) {
        toast({
          tone: 'error',
          title: 'Could not delete the conversation',
          description: toUserMessage(cause),
        });
        throw cause;
      }
    },
    [reload, toast],
  );

  const clear = useCallback(async () => {
    if (incidents.length === 0) return;
    try {
      for (const incident of incidents) {
        await incidentService.remove(incident.id);
      }
      await reload();
      toast({
        tone: 'success',
        title: 'Conversation history cleared',
        description: 'Reports already saved to your device are not affected.',
      });
    } catch (cause) {
      toast({
        tone: 'error',
        title: 'Could not clear all conversations',
        description: toUserMessage(cause),
      });
      throw cause;
    }
  }, [incidents, reload, toast]);

  return {
    incidents,
    status,
    error,
    reload,
    remove,
    clear,
  };
}
