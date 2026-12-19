import { api } from './api';

export const listIncidents = () => api('/incidents');
export const createIncident = (body) => api('/incidents', { method: 'POST', body });
export const updateIncident = (id, patch) => api(`/incidents/${id}`, { method: 'PATCH', body: patch });
export const draftAppeal = (id, workerStatement) =>
  api(`/incidents/${id}/appeal-draft`, { method: 'POST', body: workerStatement ? { workerStatement } : {} });

export function addEvidence(id, { uri, mimeType }) {
  const body = new FormData();
  body.append('image', { uri, name: 'evidence', type: mimeType || 'image/jpeg' });
  return api(`/incidents/${id}/evidence`, { method: 'POST', body });
}
