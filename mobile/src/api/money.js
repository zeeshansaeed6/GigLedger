import { api } from './api';

export const listEarnings = (cursor) => api(`/earnings?limit=30${cursor ? `&cursor=${cursor}` : ''}`);
export const deleteEarning = (id) => api(`/earnings/${id}`, { method: 'DELETE' });

export const listExpenses = () => api('/expenses');
export const createExpense = (expense) => api('/expenses', { method: 'POST', body: expense });
export const deleteExpense = (id) => api(`/expenses/${id}`, { method: 'DELETE' });
