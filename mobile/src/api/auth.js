import { api } from './api';

// channel: 'email' | 'whatsapp'
export const requestOtp = (channel, destination) =>
  api('/auth/otp/request', { method: 'POST', auth: false, body: { channel, destination } });

export const verifyOtp = (challengeId, code) =>
  api('/auth/otp/verify', { method: 'POST', auth: false, body: { challengeId, code } });
