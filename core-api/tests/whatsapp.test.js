import request from 'supertest';
import { test, expect, vi, beforeEach, afterEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';

const fake = makeFakeDb();
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
vi.mock('../src/services/email.js', () => ({ sendEmailOtp: async () => {} }));
const { app } = await import('../src/app.js');

const ask = (destination = '98765 43210') =>
  request(app).post('/v1/auth/otp/request').send({ channel: 'whatsapp', destination });
const verify = (challengeId, code) =>
  request(app).post('/v1/auth/otp/verify').send({ challengeId, code });
const waCalls = [];
const configure = () =>
  Object.assign(process.env, {
    WHATSAPP_TOKEN: 'wa-token',
    WHATSAPP_PHONE_NUMBER_ID: '1234567890',
    WHATSAPP_TEMPLATE_NAME: 'gigledger_login_otp',
  });

beforeEach(() => {
  fake.reset();
  waCalls.length = 0;
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url, init) => {
      waCalls.push({ url, init, body: JSON.parse(init.body) });
      return { ok: true };
    }),
  );
  configure();
});
afterEach(() => {
  vi.unstubAllGlobals();
  for (const k of [
    'WHATSAPP_TOKEN',
    'WHATSAPP_PHONE_NUMBER_ID',
    'WHATSAPP_TEMPLATE_NAME',
    'WHATSAPP_TEMPLATE_LANG',
  ])
    delete process.env[k];
});

test('sends the code with the approved template, to the right number', async () => {
  const r = await ask();
  expect(r.status).toBe(200);
  expect(r.body).toMatchObject({ expiresInSec: 300, resendAfterSec: 30 });
  const [call] = waCalls;
  expect(call.url).toBe('https://graph.facebook.com/v21.0/1234567890/messages');
  expect(call.init.headers.Authorization).toBe('Bearer wa-token');
  expect(call.body).toMatchObject({
    messaging_product: 'whatsapp',
    to: '919876543210',
    type: 'template',
    template: { name: 'gigledger_login_otp', language: { code: 'en' } },
  });
  const [body, button] = call.body.template.components;
  expect(body.parameters[0].text).toMatch(/^\d{6}$/);
  expect(button).toMatchObject({ type: 'button', sub_type: 'url', index: '0' });
  expect(button.parameters[0].text).toBe(body.parameters[0].text);
});

test('the template language can be set', async () => {
  process.env.WHATSAPP_TEMPLATE_LANG = 'hi';
  await ask();
  expect(waCalls[0].body.template.language.code).toBe('hi');
});

test('full WhatsApp login stores the number in E.164 and returns tokens', async () => {
  const r = await ask();
  const code = waCalls[0].body.template.components[0].parameters[0].text;
  const v = await verify(r.body.challengeId, code);
  expect(v.status).toBe(200);
  expect(v.body.isNewUser).toBe(true);
  expect(fake.t.user[0].phoneE164).toBe('+919876543210');
  expect(JSON.stringify(fake.t.otpChallenge)).not.toContain(code);
});

test('without Meta credentials the channel is unavailable and uses no quota', async () => {
  delete process.env.WHATSAPP_TOKEN;
  const r = await ask();
  expect(r.status).toBe(501);
  expect(r.body.error.code).toBe('CHANNEL_NOT_AVAILABLE');
  expect(fake.t.otpChallenge).toHaveLength(0);
  expect(waCalls).toHaveLength(0);
});

test('a Meta error or timeout is OTP_SEND_FAILED and never leaks the number or code', async () => {
  fetch.mockResolvedValueOnce({ ok: false, status: 400 });
  const r = await ask();
  expect(r.status).toBe(502);
  expect(r.body.error.code).toBe('OTP_SEND_FAILED');
  expect(JSON.stringify(r.body)).not.toContain('9876543210');
  fake.reset();
  fetch.mockRejectedValueOnce(new Error('timeout'));
  expect((await ask()).body.error.code).toBe('OTP_SEND_FAILED');
});

test('only Indian mobile numbers are accepted, so nobody can run up costs abroad', async () => {
  for (const bad of ['+14155550123', '+442071838750', '12345', '5876543210', '+9112345']) {
    const r = await ask(bad);
    expect(r.status, bad).toBe(422);
    expect(r.body.error.code).toBe('INVALID_DESTINATION');
  }
  expect(waCalls).toHaveLength(0);
  expect((await ask('+91 98765-43210')).status).toBe(200);
  expect((await ask('09876543211')).status).toBe(200);
});

test('the per-number and resend limits apply to WhatsApp too', async () => {
  await ask();
  expect((await ask()).body.error.code).toBe('OTP_RESEND_TOO_SOON');
});
