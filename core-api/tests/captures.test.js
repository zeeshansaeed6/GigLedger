import request from 'supertest';
import { test, expect, vi, beforeEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';

const fake = makeFakeDb();
const ai = { fn: null };
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
vi.mock('../src/services/storage.js', () => ({
  uploadImage: async () => 'https://img.example/c.png',
}));
vi.mock('../src/services/aiClient.js', () => ({ extractScreenshot: (a) => ai.fn(a) }));
const { app } = await import('../src/app.js');
const { signAccessToken } = await import('../src/services/tokens.js');

const PNG = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47]), Buffer.alloc(64)]);
const DRAFT = {
  platform: 'swiggy',
  periodType: 'daily',
  dateFrom: '2026-12-22',
  dateTo: '2026-12-22',
  amountInr: 1180.5,
  trips: 21,
  onlineHours: null,
  incentivesInr: 150,
  confidence: { amountInr: 0.97 },
  needsReview: ['onlineHours'],
  model: 'gemini',
  promptVersion: 'v1',
};
const asUser = async (email) => {
  const u = await fake.db.user.create({ data: { email } });
  return { Authorization: `Bearer ${signAccessToken(u.id)}` };
};
const upload = (who, buf = PNG) =>
  request(app).post('/v1/captures/screenshot').set(who).attach('image', buf, 'shot.png');
const confirmBody = {
  platform: 'swiggy',
  periodType: 'daily',
  dateFrom: '2026-12-22',
  dateTo: '2026-12-22',
  amountInr: 1180.5,
  trips: 21,
  onlineHours: 8.5,
};
let a, b;

beforeEach(async () => {
  fake.reset();
  ai.fn = async () => DRAFT;
  a = await asUser('a@example.com');
  b = await asUser('b@example.com');
});

test('screenshot becomes a draft; model fields are not leaked to the app', async () => {
  const r = await upload(a);
  expect(r.status).toBe(200);
  expect(r.body).toMatchObject({
    status: 'drafted',
    draft: { amountInr: 1180.5, needsReview: ['onlineHours'] },
  });
  expect(r.body.draft).not.toHaveProperty('model');
  expect(fake.t.capture[0]).toMatchObject({
    model: 'gemini',
    promptVersion: 'v1',
    source: 'screenshot',
  });
});

test('AI failure keeps the capture pending so the worker can enter it manually', async () => {
  ai.fn = async () => {
    throw new Error('down');
  };
  const r = await upload(a);
  expect(r.status).toBe(200);
  expect(r.body).toMatchObject({ status: 'pending', draft: null });
});

test('rejects non-images by content, empty files and missing token', async () => {
  expect((await upload(a, Buffer.from('<html>not an image</html>'))).body.error.code).toBe(
    'UNSUPPORTED_MEDIA_TYPE',
  );
  expect((await upload(a, Buffer.alloc(0))).status).toBe(422);
  expect((await request(app).post('/v1/captures/screenshot')).status).toBe(401);
  expect(fake.t.capture).toHaveLength(0);
});

test('files over 8 MB are 413', async () => {
  const big = Buffer.concat([PNG, Buffer.alloc(8 * 1024 * 1024)]);
  const r = await upload(a, big);
  expect(r.status).toBe(413);
  expect(r.body.error.code).toBe('IMAGE_TOO_LARGE');
});

test('confirm creates the earning and closes the capture once', async () => {
  const { captureId } = (await upload(a)).body;
  const ok = await request(app).post(`/v1/captures/${captureId}/confirm`).set(a).send(confirmBody);
  expect(ok.status).toBe(200);
  expect(ok.body).toMatchObject({ amountInr: 1180.5, onlineHours: 8.5 });
  expect(fake.t.earning[0]).toMatchObject({ captureId, confirmedAt: expect.any(Date) });
  expect(
    (await request(app).post(`/v1/captures/${captureId}/confirm`).set(a).send(confirmBody)).body
      .error.code,
  ).toBe('CAPTURE_CLOSED');
});

test('a duplicate earning on confirm is 409 and leaves the capture open', async () => {
  await request(app).post('/v1/earnings').set(a).send(confirmBody);
  const { captureId } = (await upload(a)).body;
  const r = await request(app).post(`/v1/captures/${captureId}/confirm`).set(a).send(confirmBody);
  expect(r.body.error.code).toBe('DUPLICATE_EARNING');
  expect(fake.t.capture[0].status).toBe('drafted');
});

test('nobody else can see, confirm or reject my capture', async () => {
  const { captureId } = (await upload(a)).body;
  expect((await request(app).get('/v1/captures').set(b)).body.items).toHaveLength(0);
  expect(
    (await request(app).post(`/v1/captures/${captureId}/confirm`).set(b).send(confirmBody)).status,
  ).toBe(404);
  expect((await request(app).post(`/v1/captures/${captureId}/reject`).set(b)).status).toBe(404);
  const list = await request(app).get('/v1/captures?status=drafted').set(a);
  expect(list.body.items).toHaveLength(1);
  await request(app).post(`/v1/captures/${captureId}/reject`).set(a).expect(204);
  expect((await request(app).get('/v1/captures?status=drafted').set(a)).body.items).toHaveLength(0);
});
