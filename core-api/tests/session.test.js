import request from 'supertest';
import { test, expect, vi, beforeEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';

const fake = makeFakeDb();
const sent = [];
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
vi.mock('../src/services/email.js', () => ({
  sendEmailOtp: async (to, code) => sent.push({ to, code }),
}));
const { app } = await import('../src/app.js');

const login = async (email) => {
  const r = await request(app).post('/v1/auth/otp/request').send({ channel: 'email', destination: email });
  const code = sent.at(-1).code;
  return (await request(app).post('/v1/auth/otp/verify').send({ challengeId: r.body.challengeId, code })).body;
};
const bearer = (s) => ({ Authorization: `Bearer ${s.accessToken}` });

beforeEach(() => {
  fake.reset();
  sent.length = 0;
});

test('refresh rotates the token and the old one is dead', async () => {
  const s = await login('a@example.com');
  const r1 = await request(app).post('/v1/auth/refresh').send({ refreshToken: s.refreshToken });
  expect(r1.status).toBe(200);
  expect(r1.body.refreshToken).not.toBe(s.refreshToken);
  const reuse = await request(app).post('/v1/auth/refresh').send({ refreshToken: s.refreshToken });
  expect(reuse.body.error.code).toBe('REFRESH_REUSED');
});

test('reusing an old refresh token revokes the whole family', async () => {
  const s = await login('a@example.com');
  const r1 = await request(app).post('/v1/auth/refresh').send({ refreshToken: s.refreshToken });
  await request(app).post('/v1/auth/refresh').send({ refreshToken: s.refreshToken }); // attacker replay
  const latest = await request(app).post('/v1/auth/refresh').send({ refreshToken: r1.body.refreshToken });
  expect(latest.status).toBe(401);
});

test('expired or unknown refresh tokens are rejected', async () => {
  const s = await login('a@example.com');
  fake.t.refreshToken[0].expiresAt = new Date(Date.now() - 1000);
  expect((await request(app).post('/v1/auth/refresh').send({ refreshToken: s.refreshToken })).status).toBe(401);
  const bad = await request(app).post('/v1/auth/refresh').send({ refreshToken: 'x'.repeat(43) });
  expect(bad.body.error.code).toBe('REFRESH_INVALID');
});

test('logout revokes the family; cannot revoke someone else\'s token', async () => {
  const a = await login('a@example.com');
  const b = await login('b@example.com');
  await request(app).post('/v1/auth/logout').set(bearer(a)).send({ refreshToken: b.refreshToken }).expect(204);
  expect((await request(app).post('/v1/auth/refresh').send({ refreshToken: b.refreshToken })).status).toBe(200);
  await request(app).post('/v1/auth/logout').set(bearer(a)).send({ refreshToken: a.refreshToken }).expect(204);
  expect((await request(app).post('/v1/auth/refresh').send({ refreshToken: a.refreshToken })).status).toBe(401);
});

test('/me needs a valid token and only returns public fields', async () => {
  expect((await request(app).get('/v1/me')).body.error.code).toBe('UNAUTHORIZED');
  expect((await request(app).get('/v1/me').set('Authorization', 'Bearer junk')).status).toBe(401);
  const s = await login('a@example.com');
  const me = await request(app).get('/v1/me').set(bearer(s));
  expect(me.body.id).toBe(s.user.id);
  expect(me.body).not.toHaveProperty('email');
});

test('PATCH /me updates own profile only; user id in the body is rejected', async () => {
  const a = await login('a@example.com');
  const b = await login('b@example.com');
  const p = await request(app).patch('/v1/me').set(bearer(a)).send({ language: 'te', poolOptIn: true });
  expect(p.body).toMatchObject({ id: a.user.id, language: 'te', poolOptIn: true });
  expect(fake.t.user.find((u) => u.id === b.user.id).language).toBe('en');
  const evil = await request(app).patch('/v1/me').set(bearer(a)).send({ id: b.user.id });
  expect(evil.status).toBe(422);
  expect((await request(app).patch('/v1/me').set(bearer(a)).send({ language: 'fr' })).status).toBe(422);
});

test('PATCH /me can clear name, city and area with null', async () => {
  const a = await login('a@example.com');
  await request(app).patch('/v1/me').set(bearer(a)).send({ name: 'Ravi', city: 'Hyderabad', areaCode: 'Madhapur' });
  const p = await request(app).patch('/v1/me').set(bearer(a)).send({ name: null, city: null, areaCode: null });
  expect(p.status).toBe(200);
  expect(p.body).toMatchObject({ name: null, city: null, areaCode: null });
});

test('DELETE /me soft-deletes and kills every session', async () => {
  const s = await login('a@example.com');
  await request(app).delete('/v1/me').set(bearer(s)).expect(204);
  expect(fake.t.user[0].deletedAt).toBeInstanceOf(Date);
  expect((await request(app).get('/v1/me').set(bearer(s))).status).toBe(401);
  expect((await request(app).post('/v1/auth/refresh').send({ refreshToken: s.refreshToken })).status).toBe(401);
});
