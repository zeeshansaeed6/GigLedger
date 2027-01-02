import request from 'supertest';
import { test, expect, vi, beforeEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';

const fake = makeFakeDb();
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
const { app } = await import('../src/app.js');
const { signAccessToken } = await import('../src/services/tokens.js');

const asUser = async (email) => {
  const u = await fake.db.user.create({ data: { email } });
  return { Authorization: `Bearer ${signAccessToken(u.id)}` };
};
let a, b;
const earning = (o = {}) => ({
  platform: 'swiggy',
  periodType: 'daily',
  dateFrom: '2026-12-22',
  dateTo: '2026-12-22',
  amountInr: 1180.5,
  trips: 21,
  onlineHours: 8.5,
  ...o,
});

beforeEach(async () => {
  fake.reset();
  a = await asUser('a@example.com');
  b = await asUser('b@example.com');
});

test('every money route needs a token', async () => {
  for (const path of [
    '/v1/earnings',
    '/v1/expenses',
    '/v1/summary?from=2026-12-01&to=2026-12-31',
  ]) {
    expect((await request(app).get(path)).status).toBe(401);
  }
});

test('create earning returns the API shape; duplicate day and platform is 409', async () => {
  const r = await request(app).post('/v1/earnings').set(a).send(earning());
  expect(r.status).toBe(201);
  expect(r.body).toMatchObject({ dateFrom: '2026-12-22', amountInr: 1180.5, trips: 21 });
  expect(r.body).not.toHaveProperty('userId');
  const dup = await request(app).post('/v1/earnings').set(a).send(earning());
  expect(dup.status).toBe(409);
  expect(dup.body.error.code).toBe('DUPLICATE_EARNING');
  expect((await request(app).post('/v1/earnings').set(b).send(earning())).status).toBe(201);
});

test('earning validation: bad dates, negative amount and userId in body', async () => {
  const post = (o) => request(app).post('/v1/earnings').set(a).send(earning(o));
  expect((await post({ dateTo: '2026-12-21' })).status).toBe(422);
  expect((await post({ amountInr: -1 })).status).toBe(422);
  expect((await post({ dateFrom: '22-12-2026' })).status).toBe(422);
  expect((await post({ userId: 'someone-else' })).status).toBe(422);
  expect((await post({ dateFrom: '2026-02-31', dateTo: '2026-02-31' })).status).toBe(422);
  expect((await post({ dateFrom: '2099-01-01', dateTo: '2099-01-01' })).status).toBe(422);
});

test('list is scoped to the caller, filtered and paginated', async () => {
  for (const d of ['21', '22', '23']) {
    await request(app)
      .post('/v1/earnings')
      .set(a)
      .send(earning({ dateFrom: `2026-12-${d}`, dateTo: `2026-12-${d}` }));
  }
  await request(app).post('/v1/earnings').set(b).send(earning());
  const p1 = await request(app).get('/v1/earnings?limit=2').set(a);
  expect(p1.body.items.map((e) => e.dateFrom)).toEqual(['2026-12-23', '2026-12-22']);
  const p2 = await request(app).get(`/v1/earnings?limit=2&cursor=${p1.body.nextCursor}`).set(a);
  expect(p2.body.items.map((e) => e.dateFrom)).toEqual(['2026-12-21']);
  expect(p2.body.nextCursor).toBeNull();
  const range = await request(app).get('/v1/earnings?from=2026-12-22&to=2026-12-22').set(a);
  expect(range.body.items).toHaveLength(1);
});

test('another user cannot read, edit or delete my earning', async () => {
  const mine = (await request(app).post('/v1/earnings').set(a).send(earning())).body;
  expect(
    (await request(app).patch(`/v1/earnings/${mine.id}`).set(b).send({ amountInr: 1 })).status,
  ).toBe(404);
  expect((await request(app).delete(`/v1/earnings/${mine.id}`).set(b)).status).toBe(404);
  expect((await request(app).get('/v1/earnings').set(b)).body.items).toHaveLength(0);
  const ok = await request(app).patch(`/v1/earnings/${mine.id}`).set(a).send({ amountInr: 1500 });
  expect(ok.body.amountInr).toBe(1500);
  await request(app).delete(`/v1/earnings/${mine.id}`).set(a).expect(204);
});

test('expenses: create, list by range, delete own only', async () => {
  const mk = (o) =>
    request(app)
      .post('/v1/expenses')
      .set(a)
      .send({ category: 'fuel', amountInr: 400, spentOn: '2026-12-22', ...o });
  const e = (await mk()).body;
  await mk({ spentOn: '2026-11-01' });
  expect((await mk({ category: 'beer' })).status).toBe(422);
  expect(
    (await request(app).get('/v1/expenses?from=2026-12-01&to=2026-12-31').set(a)).body.items,
  ).toHaveLength(1);
  expect((await request(app).delete(`/v1/expenses/${e.id}`).set(b)).status).toBe(404);
  await request(app).delete(`/v1/expenses/${e.id}`).set(a).expect(204);
});

test('summary uses only my confirmed rows in range', async () => {
  await request(app).post('/v1/earnings').set(a).send(earning());
  await request(app)
    .post('/v1/earnings')
    .set(a)
    .send(earning({ platform: 'rapido', amountInr: 800, onlineHours: null }));
  await request(app)
    .post('/v1/earnings')
    .set(a)
    .send(earning({ platform: 'zomato', dateFrom: '2026-11-01', dateTo: '2026-11-01' }));
  await request(app)
    .post('/v1/earnings')
    .set(b)
    .send(earning({ amountInr: 99999 }));
  fake.t.earning.push({ ...fake.t.earning[0], id: 'draft', platform: 'ola', confirmedAt: null });
  await request(app)
    .post('/v1/expenses')
    .set(a)
    .send({ category: 'fuel', amountInr: 400, spentOn: '2026-12-22' });
  const r = await request(app).get('/v1/summary?from=2026-12-01&to=2026-12-31').set(a);
  expect(r.body).toMatchObject({
    earningsInr: 1980.5,
    expensesInr: 400,
    netInr: 1580.5,
    trips: 42,
    onlineHours: 8.5,
    trueHourlyInr: 185.94,
    coveragePct: 50,
  });
  expect((await request(app).get('/v1/summary?from=2026-12-31&to=2026-12-01').set(a)).status).toBe(
    422,
  );
  expect((await request(app).get('/v1/summary').set(a)).status).toBe(422);
});
