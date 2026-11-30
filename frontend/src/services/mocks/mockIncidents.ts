import { makeField } from '@/lib/incident';
import type { Incident, IncidentEdit } from '@/types/incident';
import { mockStore } from './mockStore';

const wait = (ms: number) => new Promise<void>((resolve) => window.setTimeout(resolve, ms));

export async function mockListIncidents(): Promise<Incident[]> {
  await wait(250);
  return mockStore.listIncidents();
}

export async function mockGetIncident(id: string): Promise<Incident> {
  await wait(180);
  return mockStore.getIncident(id);
}

export async function mockCreateIncident(): Promise<Incident> {
  await wait(350);
  return mockStore.createIncident();
}

export function editToPatch(edit: IncidentEdit): Partial<Incident> {
  const patch: Partial<Incident> = {};
  if (edit.description !== undefined) patch.description = makeField(edit.description, 'user');
  if (edit.occurredAt !== undefined) patch.occurredAt = makeField(edit.occurredAt, 'user');
  if (edit.timeApprox !== undefined) patch.timeApprox = makeField(edit.timeApprox, 'user');
  if (edit.platform !== undefined) patch.platform = makeField(edit.platform, 'user');
  if (edit.suspects !== undefined) patch.suspects = makeField(edit.suspects, 'user');
  if (edit.financialLoss !== undefined) patch.financialLoss = makeField(edit.financialLoss, 'user');
  if (edit.actionsTaken !== undefined) patch.actionsTaken = makeField(edit.actionsTaken, 'user');
  if (edit.category !== undefined) patch.category = makeField(edit.category, 'user');
  return patch;
}

export async function mockUpdateIncident(id: string, edit: IncidentEdit): Promise<Incident> {
  await wait(320);
  return mockStore.patchIncident(id, editToPatch(edit));
}

export async function mockDeleteIncident(id: string): Promise<void> {
  await wait(220);
  mockStore.deleteIncident(id);
}
