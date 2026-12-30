import { z } from 'zod';

// API dates are YYYY-MM-DD; the DB stores DATE columns.
// Date.parse rolls 31 Feb into 3 Mar, so check the date survives a round trip.
const isRealDay = (s) => {
  const d = new Date(`${s}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().startsWith(s);
};

export const day = z
  .string()
  .regex(/^\d{4}-\d{2}-\d{2}$/)
  .refine(isRealDay, 'Invalid date')
  .transform((s) => new Date(`${s}T00:00:00Z`));

// For things that already happened. "Today" is India's date, which is ahead of the server's UTC.
const IST_OFFSET_MS = 5.5 * 60 * 60 * 1000;
export const pastDay = day.refine((d) => d.getTime() <= Date.now() + IST_OFFSET_MS, 'Date is in the future');

export const toDay = (d) => d.toISOString().slice(0, 10);
