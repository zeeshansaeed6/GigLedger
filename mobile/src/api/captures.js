import { api } from './api';

// uri comes from the photo picker. The server checks the real file type, not this label.
export function uploadScreenshot({ uri, mimeType }) {
  const body = new FormData();
  body.append('image', { uri, name: 'screenshot', type: mimeType || 'image/jpeg' });
  return api('/captures/screenshot', { method: 'POST', body });
}

export const confirmCapture = (id, earning) =>
  api(`/captures/${id}/confirm`, { method: 'POST', body: earning });

export const rejectCapture = (id) => api(`/captures/${id}/reject`, { method: 'POST' });

export const createEarning = (earning) => api('/earnings', { method: 'POST', body: earning });
