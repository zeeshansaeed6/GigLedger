import { z } from 'zod';

// Phone numbers are stored as E.164 with +91 as the default country code.
export const normalizePhone = (raw) => {
  const digits = raw.replace(/[^\d+]/g, '');
  if (digits.startsWith('+')) return digits;
  return `+91${digits.replace(/^0+/, '')}`;
};

const e164 = z.string().regex(/^\+[1-9]\d{7,14}$/);
const email = z.string().email().max(254);

export const parseDestination = (channel, raw) => {
  const value = channel === 'email' ? raw.trim().toLowerCase() : normalizePhone(raw);
  const ok = (channel === 'email' ? email : e164).safeParse(value).success;
  return ok ? value : null;
};
