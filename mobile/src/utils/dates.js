const pad = (n) => String(n).padStart(2, '0');
export const toDay = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

// Today, and the week from Monday to today, in the phone's local time.
export function todayAndWeek(now = new Date()) {
  const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7));
  const today = toDay(now);
  return { today: { from: today, to: today }, week: { from: toDay(monday), to: today } };
}

// Amounts come from the API in rupees; show them the Indian way.
export const inr = (n) => `₹${Number(n).toLocaleString('en-IN', { maximumFractionDigits: 0 })}`;
