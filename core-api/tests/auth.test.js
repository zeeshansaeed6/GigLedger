import request from 'supertest';
import jwt from 'jsonwebtoken';
import { test, expect, vi, beforeEach, afterEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';

const fake = makeFakeDb();
const sent = [];
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
vi.mock('../src/services/email.js', () => ({
  sendEmailOtp: async (to, code) => sent.push({ to, code }),
}));
const { app } = await import('../src/app.js');

const ask = (destination = 'Ravi@Example.com') =>
  request(app).post('/v1/auth/otp/request').send({ channel: 'email', destination });
const verify = (challengeId, code) =>
  request(app).post('/v1/auth/otp/verify').send({ challengeId, code });

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] });
  vi.setSystemTime(new Date('2026-12-22T10:00:00Z'));
  for (const rows of Object.values(fake.t)) rows.length = 0;
  sent.length = 0;
});
afterEach(() => vi.useRealTimers());

test('email OTP login creates a user and returns tokens', async () => {
  const r = await ask();
  expect(r.status).toBe(200);
  expect(r.body).toMatchObject({ expiresInSec: 300, resendAfterSec: 30 });
  expect(sent[0]).toMatchObject({ to: 'ravi@example.com' });

  const v = await verify(r.body.challengeId, sent[0].code);
  expect(v.status).toBe(200);
  expect(v.body.isNewUser).toBe(true);
  const claims = jwt.verify(v.body.accessToken, process.env.JWT_PUBLIC_KEY, { algorithms: ['RS256'] });
  expect(claims.sub).toBe(v.body.user.id);
  expect(fake.t.refreshToken[0].tokenHash).not.toContain(v.body.refreshToken);

  vi.setSystemTime(new Date('2026-12-22T10:01:00Z'));
  const r2 = await ask();
  const v2 = await verify(r2.body.challengeId, sent[1].code);
  expect(v2.body.isNewUser).toBe(false);
  expect(v2.body.user.id).toBe(v.body.user.id);
});

test('the code is stored only as a hash', async () => {
  await ask();
  expect(JSON.stringify(fake.t.otpChallenge)).not.toContain(sent[0].code);
});

test('wrong code, reuse and expiry are rejected', async () => {
  const r = await ask();
  const wrong = sent[0].code === '000000' ? '000001' : '000000';
  expect((await verify(r.body.challengeId, wrong)).body.error.code).toBe('OTP_INVALID');
  expect((await verify(r.body.challengeId, sent[0].code)).status).toBe(200);
  expect((await verify(r.body.challengeId, sent[0].code)).body.error.code).toBe('OTP_INVALID');

  vi.setSystemTime(new Date('2026-12-22T10:10:00Z'));
  const r2 = await ask();
  vi.setSystemTime(new Date('2026-12-22T10:16:00Z'));
  expect((await verify(r2.body.challengeId, sent[1].code)).body.error.code).toBe('OTP_INVALID');
});

test('locks after 5 wrong attempts, even with the right code', async () => {
  const r = await ask();
  const wrong = sent[0].code === '000000' ? '000001' : '000000';
  for (let i = 0; i < 5; i++) await verify(r.body.challengeId, wrong);
  const v = await verify(r.body.challengeId, sent[0].code);
  expect(v.status).toBe(429);
  expect(v.body.error.code).toBe('OTP_LOCKED');
});

test('resend delay of 30s and 3 requests per 15 min', async () => {
  expect((await ask()).status).toBe(200);
  expect((await ask()).body.error.code).toBe('OTP_RESEND_TOO_SOON');
  for (const s of [40, 80]) {
    vi.setSystemTime(new Date(Date.parse('2026-12-22T10:00:00Z') + s * 1000));
    expect((await ask()).status).toBe(200);
  }
  vi.setSystemTime(new Date('2026-12-22T10:02:00Z'));
  const r = await ask();
  expect(r.status).toBe(429);
  expect(r.body.error.code).toBe('OTP_RATE_LIMITED');
});

test('bad input uses the shared error shape and never echoes values', async () => {
  const r = await request(app).post('/v1/auth/otp/verify').send({ challengeId: 'x', code: 'secret-9' });
  expect(r.status).toBe(422);
  expect(r.body.error.code).toBe('VALIDATION_ERROR');
  expect(JSON.stringify(r.body)).not.toContain('secret-9');
  expect((await ask('not-an-email')).body.error.code).toBe('INVALID_DESTINATION');
});

test('WhatsApp is not available yet and consumes no quota', async () => {
  const r = await request(app).post('/v1/auth/otp/request').send({ channel: 'whatsapp', destination: '9876543210' });
  expect(r.status).toBe(501);
  expect(fake.t.otpChallenge).toHaveLength(0);
});
