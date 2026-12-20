import request from 'supertest';
import { Writable } from 'node:stream';
import jwt from 'jsonwebtoken';
import { pinoHttp } from 'pino-http';
import express from 'express';
import { test, expect, vi, beforeEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';

const fake = makeFakeDb();
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
vi.mock('../src/services/aiClient.js', () => ({
  extractScreenshot: async () => null,
  extractNotification: async () => null,
  draftAppeal: async () => ({ subject: 's', body: 'b', placeholders: [], disclaimer: 'd' }),
}));
const { app } = await import('../src/app.js');
const { signAccessToken, signWebviewToken } = await import('../src/services/tokens.js');
const { parseEnv } = await import('../src/config/env.js');
const { httpLogOptions } = await import('../src/config/logging.js');

let user, h;
beforeEach(async () => {
  fake.reset();
  process.env.RATE_LIMIT_DISABLED = 'true';
  user = await fake.db.user.create({ data: { email: 'a@example.com' } });
  h = { Authorization: `Bearer ${signAccessToken(user.id)}` };
});

test('a portal WebView token cannot be used as an API token', async () => {
  const webview = signWebviewToken(user.id); // travels in a URL, so it must be useless against the API
  const r = await request(app)
    .get('/v1/me')
    .set({ Authorization: `Bearer ${webview}` });
  expect(r.status).toBe(401);
  expect((await request(app).get('/v1/me').set(h)).status).toBe(200);
});

test('a token with no audience, or signed with the wrong key, is refused', async () => {
  const bare = jwt.sign({}, process.env.JWT_PRIVATE_KEY, { algorithm: 'RS256', subject: user.id });
  expect(
    (
      await request(app)
        .get('/v1/me')
        .set({ Authorization: `Bearer ${bare}` })
    ).status,
  ).toBe(401);
  const hs = jwt.sign({ aud: 'api' }, process.env.JWT_PUBLIC_KEY, {
    algorithm: 'HS256',
    subject: user.id,
  });
  expect(
    (
      await request(app)
        .get('/v1/me')
        .set({ Authorization: `Bearer ${hs}` })
    ).status,
  ).toBe(401);
});

test('bad JSON is a 400 and a huge body is a 413, never a 500', async () => {
  const bad = await request(app)
    .post('/v1/expenses')
    .set(h)
    .set('Content-Type', 'application/json')
    .send('{"a":');
  expect(bad.status).toBe(400);
  expect(bad.body.error.code).toBe('INVALID_JSON');
  const big = await request(app)
    .post('/v1/expenses')
    .set(h)
    .send({ note: 'x'.repeat(1_200_000) });
  expect(big.status).toBe(413);
  expect(big.body.error.code).toBe('PAYLOAD_TOO_LARGE');
});

test('responses are never cached', async () => {
  expect((await request(app).get('/v1/me').set(h)).headers['cache-control']).toBe('no-store');
});

test("the AI letter route is limited per worker, and one worker does not use up another worker's turns", async () => {
  process.env.RATE_LIMIT_DISABLED = 'false';
  const inc = await fake.db.incident.create({
    data: { userId: user.id, platform: 'swiggy', type: 'other', occurredOn: new Date() },
  });
  const draft = () => request(app).post(`/v1/incidents/${inc.id}/appeal-draft`).set(h).send({});
  for (let i = 0; i < 10; i++) expect((await draft()).status).toBe(200);
  const blocked = await draft();
  expect(blocked.status).toBe(429);
  expect(blocked.body.error.code).toBe('RATE_LIMITED');
  const other = await fake.db.user.create({ data: { email: 'b@example.com' } });
  const inc2 = await fake.db.incident.create({
    data: { userId: other.id, platform: 'swiggy', type: 'other', occurredOn: new Date() },
  });
  const r = await request(app)
    .post(`/v1/incidents/${inc2.id}/appeal-draft`)
    .set({ Authorization: `Bearer ${signAccessToken(other.id)}` })
    .send({});
  expect(r.status).toBe(200);
});

test('login routes are limited per IP', async () => {
  process.env.RATE_LIMIT_DISABLED = 'false';
  let last;
  for (let i = 0; i < 31; i++) last = await request(app).post('/v1/auth/otp/verify').send({});
  expect(last.status).toBe(429);
});

test('request logs never contain the Authorization header', async () => {
  const lines = [];
  const sink = new Writable({ write: (c, _e, cb) => (lines.push(String(c)), cb()) });
  const a = express();
  a.use(pinoHttp({ ...httpLogOptions }, sink));
  a.get('/x', (_req, res) => res.json({}));
  await request(a)
    .get('/x')
    .set('Authorization', 'Bearer SECRET-TOKEN')
    .set('Cookie', 'sid=SECRET-COOKIE');
  const out = lines.join('');
  expect(out).toContain('"url":"/x"');
  expect(out).not.toContain('SECRET-TOKEN');
  expect(out).not.toContain('SECRET-COOKIE');
});

const prod = {
  NODE_ENV: 'production',
  USE_STUBS: 'false',
  DATABASE_URL: 'postgresql://u:p@h/db',
  JWT_PRIVATE_KEY: 'k',
  JWT_PUBLIC_KEY: 'k',
  OTP_HMAC_SECRET: 'a-long-random-secret',
  AI_INTERNAL_KEY: 'real-key',
  PORTAL_INTERNAL_KEY: 'real-key-2',
};

test('production refuses stubs, missing secrets and placeholder secrets', () => {
  expect(parseEnv(prod).NODE_ENV).toBe('production');
  expect(() => parseEnv({ ...prod, USE_STUBS: 'true' })).toThrow(/USE_STUBS/);
  expect(() => parseEnv({ ...prod, JWT_PRIVATE_KEY: undefined })).toThrow(/JWT_PRIVATE_KEY/);
  expect(() => parseEnv({ ...prod, OTP_HMAC_SECRET: 'change-me-long-random' })).toThrow(
    /OTP_HMAC_SECRET/,
  );
  expect(() => parseEnv({ ...prod, PORTAL_INTERNAL_KEY: 'change-me' })).toThrow(
    /PORTAL_INTERNAL_KEY/,
  );
  expect(parseEnv({ NODE_ENV: 'development' }).USE_STUBS).toBe('true'); // local work keeps its defaults
});
