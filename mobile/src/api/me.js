import { api } from './api';

export const getMe = () => api('/me');
export const updateMe = (patch) => api('/me', { method: 'PATCH', body: patch });
export const deleteMe = () => api('/me', { method: 'DELETE' });
