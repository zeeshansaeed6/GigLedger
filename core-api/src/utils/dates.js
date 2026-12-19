import { z } from 'zod';

// API dates are YYYY-MM-DD; the DB stores DATE columns.
export const day = z
  .string()
  .regex(/^\d{4}-\d{2}-\d{2}$/)
  .refine((s) => !Number.isNaN(Date.parse(s)), 'Invalid date')
  .transform((s) => new Date(`${s}T00:00:00Z`));

export const toDay = (d) => d.toISOString().slice(0, 10);
