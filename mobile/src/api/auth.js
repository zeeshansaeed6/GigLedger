import { api } from './api';

export const requestOtp = (destination) =>
  api('/auth/otp/request', { method: 'POST', auth: false, body: { channel: 'email', destination } });

export const verifyOtp = (challengeId, code) =>
  api('/auth/otp/verify', { method: 'POST', auth: false, body: { challengeId, code } });
