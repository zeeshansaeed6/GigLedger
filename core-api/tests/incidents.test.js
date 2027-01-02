import request from 'supertest';
import { test, expect, vi, beforeEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';
import { workerSummary } from '../src/services/appealFacts.js';

const fake = makeFakeDb();
const ai = { draftAppeal: vi.fn(), extractScreenshot: vi.fn() };
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
vi.mock('../src/services/aiClient.js', () => ai);
vi.mock('../src/services/storage.js', () => ({ uploadImage: async () => 'https://img.example/e.png' }));
const { app } = await import('../src/app.js');
const { signAccessToken } = await import('../src/services/tokens.js');

const PNG = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47]), Buffer.alloc(32)]);
const asUser = async (data = {}) => {
  const u = await fake.db.user.create({ data: { email: `${Math.random()}@x.com`, ...data } });
  return { id: u.id, h: { Authorization: `Bearer ${signAccessToken(u.id)}` } };
};
const newIncident = (who, o = {}) =>
  request(app).post('/v1/incidents').set(who.h).send({
    platform: 'swiggy', type: 'deactivation', occurredOn: '2026-12-10', reasonStated: 'Low rating', ...o,
  });
let a, b;

beforeEach(async () => {
  fake.reset();
  ai.draftAppeal.mockReset();
  a = await asUser({ language: 'te' });
  b = await asUser();
});

test('create, list and validation; userId in the body is rejected', async () => {
  const r = await newIncident(a);
  expect(r.status).toBe(201);
  expect(r.body).toMatchObject({ platform: 'swiggy', occurredOn: '2026-12-10', status: 'open', evidenceUrls: [] });
  expect((await request(app).get('/v1/incidents').set(a.h)).body.items).toHaveLength(1);
  expect((await request(app).get('/v1/incidents').set(b.h)).body.items).toHaveLength(0);
  expect((await newIncident(a, { type: 'robbery' })).status).toBe(422);
  expect((await newIncident(a, { userId: b.id })).status).toBe(422);
  expect((await request(app).get('/v1/incidents')).status).toBe(401);
});

test("nobody else can edit, add evidence to or draft for my incident", async () => {
  const { id } = (await newIncident(a)).body;
  expect((await request(app).patch(`/v1/incidents/${id}`).set(b.h).send({ status: 'closed' })).status).toBe(404);
  expect((await request(app).post(`/v1/incidents/${id}/evidence`).set(b.h).attach('image', PNG, 'x.png')).status).toBe(404);
  expect((await request(app).post(`/v1/incidents/${id}/appeal-draft`).set(b.h).send({})).status).toBe(404);
  const ok = await request(app).patch(`/v1/incidents/${id}`).set(a.h).send({ status: 'appealed', appealDraft: 'my edit' });
  expect(ok.body).toMatchObject({ status: 'appealed', appealDraft: 'my edit' });
  expect((await request(app).patch(`/v1/incidents/${id}`).set(a.h).send({ status: 'nope' })).status).toBe(422);
});

test('evidence: image by content, max 10 files', async () => {
  const { id } = (await newIncident(a)).body;
  const add = (buf = PNG) => request(app).post(`/v1/incidents/${id}/evidence`).set(a.h).attach('image', buf, 'x.png');
  expect((await add(Buffer.from('not an image'))).status).toBe(415);
  for (let n = 0; n < 10; n++) expect((await add()).status).toBe(201);
  const full = await add();
  expect(full.status).toBe(409);
  expect(full.body.error.code).toBe('TOO_MANY_EVIDENCE_FILES');
});

test('appeal draft sends the incident facts and own earnings summary, saves the letter', async () => {
  const { id } = (await newIncident(a, { platform: 'porter' })).body;
  for (const [platform, d, trips, amt] of [['porter', '2026-10-05', 10, 1000], ['porter', '2026-11-20', 20, 2000], ['swiggy', '2026-11-21', 99, 9999]]) {
    await fake.db.earning.create({
      data: { userId: a.id, platform, dateFrom: new Date(d), dateTo: new Date(d), amountInr: amt, trips, confirmedAt: new Date() },
    });
  }
  await fake.db.earning.create({
    data: { userId: b.id, platform: 'porter', dateFrom: new Date('2026-11-01'), dateTo: new Date('2026-11-01'), amountInr: 5555, trips: 5, confirmedAt: new Date() },
  });
  ai.draftAppeal.mockResolvedValue({ subject: 'S', body: 'Dear team', placeholders: ['[Partner ID]'], disclaimer: 'Not legal advice' });

  const r = await request(app).post(`/v1/incidents/${id}/appeal-draft`).set(a.h).send({ workerStatement: 'I was fair' });
  expect(r.status).toBe(200);
  expect(r.body).toMatchObject({ body: 'Dear team', disclaimer: 'Not legal advice' });
  const sent = ai.draftAppeal.mock.calls[0][0];
  expect(sent).toMatchObject({ platform: 'other', occurredOn: '2026-12-10', language: 'te', workerStatement: 'I was fair' });
  expect(sent.workerSummary).toMatchObject({ monthsActive: 2, totalTrips: 30 });
  expect(fake.t.incident[0].appealDraft).toBe('Dear team');
});

test('AI failure is a clean 502 and the incident is untouched', async () => {
  const { id } = (await newIncident(a)).body;
  const { AppError } = await import('../src/utils/errors.js');
  ai.draftAppeal.mockRejectedValue(new AppError('AI_UNAVAILABLE', 502));
  const r = await request(app).post(`/v1/incidents/${id}/appeal-draft`).set(a.h).send({});
  expect(r.status).toBe(502);
  expect(fake.t.incident[0].appealDraft).toBeUndefined();
});

test('workerSummary: empty, and weekly average over the active span', () => {
  expect(workerSummary([])).toEqual({});
  const d = (s) => new Date(s);
  const s = workerSummary([
    { dateFrom: d('2026-12-01'), dateTo: d('2026-12-01'), amountInr: 700, trips: 7 },
    { dateFrom: d('2026-12-14'), dateTo: d('2026-12-14'), amountInr: 700, trips: null },
  ]);
  expect(s).toEqual({ monthsActive: 1, totalTrips: 7, avgWeeklyEarningsInr: 700 }); // 14 days = 2 weeks
  const noTrips = workerSummary([{ dateFrom: d('2026-12-01'), dateTo: d('2026-12-01'), amountInr: 700, trips: null }]);
  expect(noTrips).not.toHaveProperty('totalTrips');
});
