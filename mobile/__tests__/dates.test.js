const { todayAndWeek, inr } = require('../src/utils/dates');

test('week runs from Monday to today', () => {
  const wed = new Date(2026, 11, 16); // Wed 16 Dec 2026
  expect(todayAndWeek(wed)).toEqual({
    today: { from: '2026-12-16', to: '2026-12-16' },
    week: { from: '2026-12-14', to: '2026-12-16' },
  });
});

test('Sunday belongs to the week that started the Monday before', () => {
  expect(todayAndWeek(new Date(2026, 11, 20)).week.from).toBe('2026-12-14');
});

test('week crosses a month boundary', () => {
  expect(todayAndWeek(new Date(2026, 0, 1)).week).toEqual({ from: '2025-12-29', to: '2026-01-01' });
});

test('formats rupees the Indian way', () => {
  expect(inr(1234567.4)).toBe('₹12,34,567');
});
