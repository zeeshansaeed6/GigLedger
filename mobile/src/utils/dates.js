const pad = (n) => String(n).padStart(2, '0');
export const toDay = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

// '' if fine, else the error key. Rejects 31 Feb and dates after today.
export function dayError(s, now = new Date()) {
  const [y, m, d] = s.split('-').map(Number);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s) || toDay(new Date(y, m - 1, d)) !== s) return 'date';
  return s > toDay(now) ? 'future' : '';
}

// Today, and the week from Monday to today, in the phone's local time.
export function todayAndWeek(now = new Date()) {
  const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7));
  const today = toDay(now);
  return { today: { from: today, to: today }, week: { from: toDay(monday), to: today } };
}

// Amounts come from the API in rupees; show them the Indian way.
export const inr = (n) => `₹${Number(n).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
