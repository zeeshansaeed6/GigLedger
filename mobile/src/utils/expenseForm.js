import { toDay } from './dates';

export const CATEGORIES = ['fuel', 'emi', 'maintenance', 'data', 'other'];

export const emptyExpense = (now = new Date()) => ({ category: 'fuel', amountInr: '', spentOn: toDay(now), note: '' });

// Returns { body } ready for the API, or { errors } keyed by field.
export function expenseToBody(f) {
  const errors = {};
  const amount = Number(f.amountInr.trim().replace(/,/g, ''));
  if (!f.amountInr.trim() || !Number.isFinite(amount) || amount <= 0) errors.amountInr = 'amount';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(f.spentOn) || Number.isNaN(Date.parse(f.spentOn))) errors.spentOn = 'date';
  if (f.note.length > 200) errors.note = 'note';
  if (Object.keys(errors).length) return { errors };
  const note = f.note.trim();
  return { body: { category: f.category, amountInr: amount, spentOn: f.spentOn, note: note || null } };
}
