import { toPaise, toInr } from '../utils/money.js';

const round2 = (n) => Math.round(n * 100) / 100;

// earnings: confirmed rows in range; expenses: rows in range. Pure function, no DB.
export function buildSummary(earnings, expenses) {
  const earned = earnings.reduce((s, e) => s + toPaise(e.amountInr), 0);
  const spent = expenses.reduce((s, e) => s + toPaise(e.amountInr), 0);
  const withHours = earnings.filter((e) => e.onlineHours != null);
  const hours = withHours.reduce((s, e) => s + Number(e.onlineHours), 0);

  const byPlatform = new Map();
  for (const e of earnings) {
    byPlatform.set(e.platform, (byPlatform.get(e.platform) ?? 0) + toPaise(e.amountInr));
  }

  return {
    earningsInr: toInr(earned),
    expensesInr: toInr(spent),
    netInr: toInr(earned - spent),
    trips: earnings.reduce((s, e) => s + (e.trips ?? 0), 0),
    onlineHours: round2(hours),
    // net / hours, as in the guide's example; null when no entry has hours
    trueHourlyInr: hours > 0 ? round2(toInr(earned - spent) / hours) : null,
    coveragePct: earnings.length ? Math.round((withHours.length / earnings.length) * 100) : 0,
    byPlatform: [...byPlatform].map(([platform, p]) => ({ platform, earningsInr: toInr(p) })),
  };
}
