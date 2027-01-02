// The AI service's platform enum; anything else is sent as "other".
const AI_PLATFORMS = ['swiggy', 'zomato', 'uber', 'ola', 'rapido', 'zepto', 'blinkit'];
export const aiPlatform = (p) => (AI_PLATFORMS.includes(p) ? p : 'other');

// Facts from the worker's own confirmed earnings on that platform. Pure function.
export function workerSummary(earnings) {
  if (!earnings.length) return {};
  const months = new Set(earnings.map((e) => e.dateFrom.toISOString().slice(0, 7)));
  const first = Math.min(...earnings.map((e) => e.dateFrom.getTime()));
  const last = Math.max(...earnings.map((e) => e.dateTo.getTime()));
  const weeks = Math.max(1, Math.ceil((last - first + 86400000) / (7 * 86400000)));
  const total = earnings.reduce((s, e) => s + Number(e.amountInr), 0);
  const trips = earnings.reduce((s, e) => s + (e.trips ?? 0), 0);
  return {
    monthsActive: months.size,
    // No recorded trips is unknown, not zero: a letter must not claim "0 trips".
    ...(trips > 0 && { totalTrips: trips }),
    avgWeeklyEarningsInr: Math.round((total / weeks) * 100) / 100,
  };
}
