import { toDay } from './dates';

export const PLATFORMS = ['swiggy', 'zomato', 'uber', 'ola', 'rapido', 'zepto', 'blinkit', 'other'];
export const PERIODS = ['daily', 'weekly', 'monthly'];

const str = (v) => (v == null ? '' : String(v));

// Turns an AI draft (or nothing, for manual entry) into text the worker can edit.
export function draftToForm(draft, now = new Date()) {
  const today = toDay(now);
  const d = draft ?? {};
  return {
    platform: d.platform ?? '',
    periodType: d.periodType ?? 'daily',
    dateFrom: d.dateFrom ?? today,
    dateTo: d.dateTo ?? d.dateFrom ?? today,
    amountInr: str(d.amountInr),
    trips: str(d.trips),
    onlineHours: str(d.onlineHours),
    incentivesInr: str(d.incentivesInr),
  };
}

const isDay = (s) => /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(Date.parse(s));
const num = (s) => (s.trim() === '' ? null : Number(s.trim().replace(/,/g, '')));

// Returns { body } ready for the API, or { errors } keyed by field.
export function formToBody(f) {
  const errors = {};
  const amount = num(f.amountInr);
  const trips = num(f.trips);
  const hours = num(f.onlineHours);
  const incentives = num(f.incentivesInr);

  if (!PLATFORMS.includes(f.platform)) errors.platform = 'required';
  if (!isDay(f.dateFrom)) errors.dateFrom = 'date';
  if (!isDay(f.dateTo)) errors.dateTo = 'date';
  else if (isDay(f.dateFrom) && f.dateTo < f.dateFrom) errors.dateTo = 'order';
  if (amount == null || !Number.isFinite(amount) || amount < 0) errors.amountInr = 'amount';
  if (trips != null && !(Number.isInteger(trips) && trips >= 0)) errors.trips = 'whole';
  if (hours != null && !(Number.isFinite(hours) && hours >= 0 && hours <= 744)) errors.onlineHours = 'hours';
  if (incentives != null && !(Number.isFinite(incentives) && incentives >= 0)) errors.incentivesInr = 'amount';

  if (Object.keys(errors).length) return { errors };
  return {
    body: {
      platform: f.platform,
      periodType: f.periodType,
      dateFrom: f.dateFrom,
      dateTo: f.dateTo,
      amountInr: amount,
      trips,
      onlineHours: hours,
      incentivesInr: incentives,
    },
  };
}
