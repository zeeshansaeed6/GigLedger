import { test, expect } from 'vitest';
import { buildSummary } from '../src/services/summary.js';

// 20 earnings: 10 swiggy @1200.50, 10 rapido @900.25; 16 have 8 h, 4 have none (null / Prisma Decimal-like).
const earnings = Array.from({ length: 20 }, (_, i) => {
  const swiggy = i < 10;
  return {
    platform: swiggy ? 'swiggy' : 'rapido',
    amountInr: swiggy ? '1200.50' : 900.25,
    trips: 10,
    onlineHours: [0, 1, 10, 11].includes(i) ? null : { toString: () => '8', valueOf: () => 8 },
  };
});
const expenses = [{ amountInr: 500.25 }, { amountInr: '1200' }, { amountInr: 299.75 }];

test('summary matches the hand calculation on a 20-row fixture', () => {
  expect(buildSummary(earnings, expenses)).toEqual({
    earningsInr: 21007.5, // 12005.00 + 9002.50
    expensesInr: 2000,
    netInr: 19007.5,
    trips: 200,
    onlineHours: 128, // 16 rows x 8 h
    trueHourlyInr: 148.5, // 19007.5 / 128 = 148.496...
    coveragePct: 80, // 16 / 20
    byPlatform: [
      { platform: 'swiggy', earningsInr: 12005 },
      { platform: 'rapido', earningsInr: 9002.5 },
    ],
  });
});

test('no hours means no hourly rate; empty range is all zero', () => {
  const noHours = buildSummary([{ platform: 'swiggy', amountInr: 100, onlineHours: null }], []);
  expect(noHours.trueHourlyInr).toBeNull();
  expect(noHours.coveragePct).toBe(0);
  expect(buildSummary([], [])).toMatchObject({ netInr: 0, trueHourlyInr: null, coveragePct: 0 });
});

test('cents do not drift (0.1 + 0.2)', () => {
  const s = buildSummary([{ platform: 'x', amountInr: 0.1 }, { platform: 'x', amountInr: 0.2 }], []);
  expect(s.earningsInr).toBe(0.3);
});

test('expenses larger than earnings give a negative net', () => {
  expect(buildSummary([{ platform: 'x', amountInr: 100 }], [{ amountInr: 150 }]).netInr).toBe(-50);
});
