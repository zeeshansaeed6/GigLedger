import request from 'supertest';
import jwt from 'jsonwebtoken';
import { test, expect, vi, beforeEach } from 'vitest';
import { makeFakeDb } from './helpers/fakeDb.js';

const fake = makeFakeDb();
const portal = { createStatement: vi.fn(), listStatements: vi.fn(), getStatementPdf: vi.fn() };
vi.mock('../src/db.js', () => ({ prisma: fake.db }));
vi.mock('../src/services/portalClient.js', () => portal);
const { app } = await import('../src/app.js');
const { signAccessToken } = await import('../src/services/tokens.js');

process.env.PORTAL_URL = 'https://portal.example';
const asUser = async (data = {}) => {
  const u = await fake.db.user.create({ data: { email: `${Math.random()}@x.com`, ...data } });
  return { id: u.id, h: { Authorization: `Bearer ${signAccessToken(u.id)}` } };
};
const wv = (who, target) => request(app).post('/v1/webview-token').set(who.h).send({ target });
const ID = '11111111-1111-4111-8111-111111111111';

beforeEach(() => {
  fake.reset();
  Object.values(portal).forEach((f) => f.mockReset());
});

test('webview token: RS256, audience portal, subject = caller, 2 minutes', async () => {
  const a = await asUser();
  const r = await wv(a, 'statements');
  expect(r.status).toBe(200);
  expect(r.body.expiresInSec).toBe(120);
  const url = new URL(r.body.url);
  expect(url.origin + url.pathname).toBe('https://portal.example/m/statements');
  const c = jwt.verify(url.searchParams.get('t'), process.env.JWT_PUBLIC_KEY, {
    algorithms: ['RS256'],
    audience: 'portal',
  });
  expect(c.sub).toBe(a.id);
  expect(c.exp - c.iat).toBe(120);
});

test('insights need the pooling opt-in; bad target and missing token fail', async () => {
  const no = await asUser();
  expect((await wv(no, 'insights')).body.error.code).toBe('POOL_OPT_IN_REQUIRED');
  const yes = await asUser({ poolOptIn: true });
  expect((await wv(yes, 'insights')).status).toBe(200);
  expect((await wv(yes, 'admin')).status).toBe(422);
  const anon = await request(app).post('/v1/webview-token').send({ target: 'statements' });
  expect(anon.status).toBe(401);
});

test('create statement uses the JWT user; userId in the body is rejected', async () => {
  const a = await asUser({ name: 'Ravi Kumar', city: 'Pune', phoneE164: '+919812345678' });
  portal.createStatement.mockResolvedValue({ statementId: ID, verifyCode: 'ABC', pdfSha256: '0' });
  const post = (body) => request(app).post('/v1/statements').set(a.h).send(body);
  expect((await post({ from: '2026-12-01', to: '2026-12-31' })).status).toBe(201);
  expect(portal.createStatement).toHaveBeenCalledWith({
    userId: a.id,
    from: '2026-12-01',
    to: '2026-12-31',
    worker: { name: 'Ravi Kumar', city: 'Pune', phoneLast4: '5678' },
  });
  expect((await post({ from: '2026-12-01', to: '2026-12-31', userId: 'x' })).status).toBe(422);
  expect((await post({ from: '2026-12-31', to: '2026-12-01' })).status).toBe(422);
  expect((await post({ from: '2020-01-01', to: '2026-12-01' })).status).toBe(422);
});

test('pdf is streamed with the caller id; non-uuid is 404; token required', async () => {
  const a = await asUser();
  portal.getStatementPdf.mockResolvedValue(Buffer.from('%PDF-1.4 x'));
  const r = await request(app).get(`/v1/statements/${ID}/pdf`).set(a.h);
  expect(r.headers['content-type']).toContain('application/pdf');
  expect(portal.getStatementPdf).toHaveBeenCalledWith({ userId: a.id, id: ID });
  expect((await request(app).get('/v1/statements/not-a-uuid/pdf').set(a.h)).status).toBe(404);
  expect((await request(app).get(`/v1/statements/${ID}/pdf`)).status).toBe(401);
});

test('list passes the caller id; portal failure is a clean 502', async () => {
  const a = await asUser();
  portal.listStatements.mockResolvedValue([{ statementId: ID }]);
  expect((await request(app).get('/v1/statements').set(a.h)).body.items).toHaveLength(1);
  expect(portal.listStatements).toHaveBeenCalledWith({ userId: a.id });
  const { AppError } = await import('../src/utils/errors.js');
  portal.listStatements.mockRejectedValue(new AppError('PORTAL_UNAVAILABLE', 502));
  const r = await request(app).get('/v1/statements').set(a.h);
  expect(r.status).toBe(502);
  expect(r.body.error.code).toBe('PORTAL_UNAVAILABLE');
});

test('statement worker details: only last 4 phone digits go out; missing profile gives nulls', async () => {
  const a = await asUser({ name: null, city: null, phoneE164: null });
  portal.createStatement.mockResolvedValue({ statementId: ID, verifyCode: 'ABC', pdfSha256: '0' });
  const body = { from: '2026-12-01', to: '2026-12-31' };
  expect((await request(app).post('/v1/statements').set(a.h).send(body)).status).toBe(201);
  const { worker } = portal.createStatement.mock.calls[0][0];
  expect(worker).toEqual({ name: null, city: null, phoneLast4: null });
  expect(JSON.stringify(portal.createStatement.mock.calls)).not.toContain('9812345678');
});

test('create statement for a deleted account is 401 and never calls the portal', async () => {
  const a = await asUser({ deletedAt: new Date() });
  const r = await request(app).post('/v1/statements').set(a.h).send({ from: '2026-12-01', to: '2026-12-31' });
  expect(r.status).toBe(401);
  expect(portal.createStatement).not.toHaveBeenCalled();
});
