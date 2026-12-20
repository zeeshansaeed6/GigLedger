import { test, expect, vi, beforeEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';

const fake = makeFakeDb();
const storage = { deleted: [], fail: new Set() };
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
vi.mock('../src/services/storage.js', () => ({
  deleteImage: async (url) => {
    if (storage.fail.has(url)) throw new Error('storage down');
    storage.deleted.push(url);
  },
}));
const { runPurge } = await import('../src/jobs/purge.js');

const NOW = new Date('2027-02-01T00:00:00Z');
const daysAgo = (d) => new Date(NOW.getTime() - d * 86400000);

beforeEach(() => {
  fake.reset();
  storage.deleted = [];
  storage.fail.clear();
});

test('removes expired OTP rows and old sessions, keeps live ones', async () => {
  const u = await fake.db.user.create({ data: { email: 'a@example.com' } });
  await fake.db.otpChallenge.create({ data: { expiresAt: daysAgo(2) } });
  await fake.db.otpChallenge.create({ data: { expiresAt: daysAgo(0) } });
  await fake.db.refreshToken.create({ data: { userId: u.id, expiresAt: daysAgo(8) } });
  await fake.db.refreshToken.create({
    data: { userId: u.id, expiresAt: new Date(NOW.getTime() + 86400000) },
  });
  const r = await runPurge({ now: NOW });
  expect(r).toMatchObject({ otp: 1, sessions: 1 });
  expect(fake.t.otpChallenge).toHaveLength(1);
  expect(fake.t.refreshToken).toHaveLength(1);
});

test('capture images and raw notification text go after 30 days; the capture row stays', async () => {
  const u = await fake.db.user.create({ data: { email: 'a@example.com' } });
  const old = await fake.db.capture.create({
    data: { userId: u.id, imageUrl: 'https://img/old.png', rawText: 'x', createdAt: daysAgo(31) },
  });
  const old2 = await fake.db.capture.create({
    data: { userId: u.id, imageUrl: null, rawText: 'Earnings Rs 5', createdAt: daysAgo(40) },
  });
  const fresh = await fake.db.capture.create({
    data: { userId: u.id, imageUrl: 'https://img/new.png', createdAt: daysAgo(5) },
  });
  const r = await runPurge({ now: NOW });
  expect(r.captureImages).toBe(2);
  expect(storage.deleted).toEqual(['https://img/old.png']);
  expect(fake.t.capture.find((c) => c.id === old.id)).toMatchObject({
    imageUrl: null,
    rawText: null,
  });
  expect(fake.t.capture.find((c) => c.id === old2.id).rawText).toBeNull();
  expect(fake.t.capture.find((c) => c.id === fresh.id).imageUrl).toBe('https://img/new.png');
});

test('a failed image delete keeps the URL so the next run retries', async () => {
  const u = await fake.db.user.create({ data: { email: 'a@example.com' } });
  const c = await fake.db.capture.create({
    data: { userId: u.id, imageUrl: 'https://img/stuck.png', createdAt: daysAgo(31) },
  });
  storage.fail.add('https://img/stuck.png');
  expect((await runPurge({ now: NOW })).captureImages).toBe(0);
  expect(fake.t.capture.find((x) => x.id === c.id).imageUrl).toBe('https://img/stuck.png');
  storage.fail.clear();
  expect((await runPurge({ now: NOW })).captureImages).toBe(1);
});

const seedAccount = async (email, deletedAt) => {
  const u = await fake.db.user.create({ data: { email, deletedAt } });
  const cap = await fake.db.capture.create({
    data: { userId: u.id, imageUrl: `https://img/${email}.png`, createdAt: daysAgo(1) },
  });
  await fake.db.earning.create({
    data: {
      userId: u.id,
      captureId: cap.id,
      platform: 'swiggy',
      periodType: 'daily',
      dateFrom: '2026-12-01',
      dateTo: '2026-12-01',
      amountInr: 1,
    },
  });
  await fake.db.expense.create({
    data: { userId: u.id, category: 'fuel', amountInr: 1, spentOn: '2026-12-01' },
  });
  await fake.db.incident.create({
    data: { userId: u.id, evidenceUrls: [`https://img/ev-${email}.png`] },
  });
  await fake.db.refreshToken.create({ data: { userId: u.id, expiresAt: daysAgo(-5) } });
  await fake.db.device.create({ data: { userId: u.id } });
  return u;
};
const rowsOf = (id) =>
  Object.entries(fake.t)
    .filter(([, rows]) => rows.some((r) => (r.userId ?? r.id) === id))
    .map(([k]) => k);

test('an account deleted over 30 days ago is erased with its images; others are untouched', async () => {
  const gone = await seedAccount('gone@example.com', daysAgo(31));
  const waiting = await seedAccount('waiting@example.com', daysAgo(10));
  const active = await seedAccount('active@example.com', null);
  const r = await runPurge({ now: NOW });
  expect(r.accounts).toBe(1);
  expect(rowsOf(gone.id)).toEqual([]);
  expect(storage.deleted.sort()).toEqual([
    'https://img/ev-gone@example.com.png',
    'https://img/gone@example.com.png',
  ]);
  expect(rowsOf(waiting.id).length).toBeGreaterThan(5);
  expect(rowsOf(active.id).length).toBeGreaterThan(5);
});

test('an account with an image that will not delete is skipped whole, then erased next run', async () => {
  const u = await seedAccount('gone@example.com', daysAgo(31));
  storage.fail.add('https://img/ev-gone@example.com.png');
  const first = await runPurge({ now: NOW });
  expect(first).toMatchObject({ accounts: 0, accountsSkipped: 1 });
  expect(rowsOf(u.id)).toContain('user');
  storage.fail.clear();
  expect((await runPurge({ now: NOW })).accounts).toBe(1);
  expect(rowsOf(u.id)).toEqual([]);
});

test('dry run reports but changes nothing', async () => {
  await seedAccount('gone@example.com', daysAgo(31));
  const before = JSON.stringify(fake.t);
  const r = await runPurge({ now: NOW, dryRun: true });
  expect(r.accounts).toBe(1);
  expect(JSON.stringify(fake.t)).toBe(before);
  expect(storage.deleted).toEqual([]);
});
