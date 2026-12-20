import request from 'supertest';
import { test, expect, vi, beforeEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';

const fake = makeFakeDb();
const ai = { fn: null };
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
vi.mock('../src/services/aiClient.js', () => ({
  extractScreenshot: async () => null,
  extractNotification: (n) => ai.fn(n),
}));
const { app } = await import('../src/app.js');
const { signAccessToken } = await import('../src/services/tokens.js');

const DRAFT = {
  platform: 'swiggy',
  periodType: 'daily',
  dateFrom: '2026-12-22',
  dateTo: '2026-12-22',
  amountInr: 640,
  confidence: {},
  needsReview: [],
  model: 'm',
  promptVersion: 'v1',
};
const note = {
  package: 'in.swiggy.deliveryapp',
  title: 'Earnings',
  text: 'You earned Rs 640 today',
  postedAt: '2026-12-22T18:30:00+05:30',
};
const post = (who, body = note) =>
  request(app).post('/v1/captures/notification').set(who).send(body);
let a, b;
const asUser = async (email) => {
  const u = await fake.db.user.create({ data: { email } });
  return { Authorization: `Bearer ${signAccessToken(u.id)}` };
};

beforeEach(async () => {
  fake.reset();
  delete process.env.NOTIFICATION_PACKAGES;
  ai.fn = async () => DRAFT;
  a = await asUser('a@example.com');
  b = await asUser('b@example.com');
});

test('an allow-listed notification becomes a draft and keeps the text for 30 days', async () => {
  const r = await post(a);
  expect(r.status).toBe(200);
  expect(r.body).toMatchObject({ status: 'drafted', draft: { amountInr: 640 } });
  expect(r.body.model).toBeUndefined();
  expect(fake.t.capture[0]).toMatchObject({
    source: 'notification',
    packageName: note.package,
    rawText: 'Earnings\nYou earned Rs 640 today',
  });
});

test('other apps are refused and nothing is stored or sent to the AI', async () => {
  ai.fn = vi.fn();
  const r = await post(a, { ...note, package: 'com.whatsapp' });
  expect(r.status).toBe(422);
  expect(r.body.error.code).toBe('PACKAGE_NOT_ALLOWED');
  expect(fake.t.capture).toHaveLength(0);
  expect(ai.fn).not.toHaveBeenCalled();
});

test('the allow-list can be replaced with NOTIFICATION_PACKAGES', async () => {
  process.env.NOTIFICATION_PACKAGES = 'com.rapido.captain, in.swiggy.deliveryapp';
  expect((await post(a, { ...note, package: 'com.rapido.captain' })).status).toBe(200);
  process.env.NOTIFICATION_PACKAGES = 'com.rapido.captain';
  expect((await post(a)).status).toBe(422);
});

test('AI failure leaves a pending capture and never blocks the worker', async () => {
  ai.fn = async () => {
    throw new Error('down');
  };
  const r = await post(a);
  expect(r.status).toBe(200);
  expect(r.body).toEqual({ captureId: fake.t.capture[0].id, status: 'pending', draft: null });
});

test('the same notification posted twice returns the same capture; another worker gets their own', async () => {
  const one = await post(a);
  const two = await post(a);
  expect(two.body.captureId).toBe(one.body.captureId);
  const other = await post(b);
  expect(other.body.captureId).not.toBe(one.body.captureId);
  expect(fake.t.capture).toHaveLength(2);
});

test('validates the body: strict keys, a real timestamp, some text, and a login', async () => {
  expect((await post(a, { ...note, userId: 'x' })).status).toBe(422);
  expect((await post(a, { ...note, postedAt: 'yesterday' })).status).toBe(422);
  expect((await post(a, { package: note.package, postedAt: note.postedAt })).status).toBe(422);
  expect((await request(app).post('/v1/captures/notification').send(note)).status).toBe(401);
});

test('a notification draft can be confirmed like any other', async () => {
  const { body } = await post(a);
  const ok = await request(app)
    .post(`/v1/captures/${body.captureId}/confirm`)
    .set(a)
    .send({
      platform: 'swiggy',
      periodType: 'daily',
      dateFrom: '2026-12-22',
      dateTo: '2026-12-22',
      amountInr: 640,
    });
  expect(ok.status).toBe(200);
});
