import { api } from './api';

export const getSummary = ({ from, to }) => api(`/summary?from=${from}&to=${to}`);
