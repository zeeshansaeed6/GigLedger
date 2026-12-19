jest.mock('expo-secure-store', () => {
  const store = new Map();
  return {
    getItemAsync: async (k) => store.get(k) ?? null,
    setItemAsync: async (k, v) => void store.set(k, v),
    deleteItemAsync: async (k) => void store.delete(k),
  };
});

process.env.EXPO_PUBLIC_API_URL = 'http://api.test/v1';
const { api, setSignedOutHandler } = require('../src/api/api');
const { getTokens, setTokens } = require('../src/storage/tokens');

const reply = (status, body) => ({ ok: status < 400, status, json: async () => body });
const err = (status, code) => reply(status, { error: { code, message: '', details: {} } });
const calls = () => global.fetch.mock.calls.map(([url, init]) => `${init.method ?? 'GET'} ${url.replace('http://api.test/v1', '')} ${init.headers.Authorization ?? ''}`.trim());

beforeEach(async () => {
  global.fetch = jest.fn();
  await setTokens({ accessToken: 'old', refreshToken: 'r1' });
});

test('attaches the token and returns JSON', async () => {
  global.fetch.mockResolvedValueOnce(reply(200, { ok: 1 }));
  expect(await api('/me')).toEqual({ ok: 1 });
  expect(calls()).toEqual(['GET /me Bearer old']);
});

test('refreshes once on 401, stores the new tokens and retries', async () => {
  global.fetch
    .mockResolvedValueOnce(err(401, 'UNAUTHORIZED'))
    .mockResolvedValueOnce(reply(200, { accessToken: 'new', refreshToken: 'r2' }))
    .mockResolvedValueOnce(reply(200, { id: 'u1' }));
  expect(await api('/me')).toEqual({ id: 'u1' });
  expect(calls()).toEqual(['GET /me Bearer old', 'POST /auth/refresh', 'GET /me Bearer new']);
  expect(await getTokens()).toEqual({ accessToken: 'new', refreshToken: 'r2' });
});

test('parallel 401s share one refresh', async () => {
  global.fetch.mockImplementation(async (url, init) => {
    if (url.endsWith('/auth/refresh')) return reply(200, { accessToken: 'new', refreshToken: 'r2' });
    return init.headers.Authorization === 'Bearer new' ? reply(200, {}) : err(401, 'UNAUTHORIZED');
  });
  await Promise.all([api('/a'), api('/b'), api('/c')]);
  expect(calls().filter((c) => c.includes('/auth/refresh'))).toHaveLength(1);
});

test('a failed refresh clears the tokens and signs the user out', async () => {
  const out = jest.fn();
  setSignedOutHandler(out);
  global.fetch.mockResolvedValueOnce(err(401, 'UNAUTHORIZED')).mockResolvedValueOnce(err(401, 'REFRESH_REUSED'));
  await expect(api('/me')).rejects.toMatchObject({ code: 'REFRESH_REUSED' });
  expect(await getTokens()).toBeNull();
  expect(out).toHaveBeenCalled();
});

test('network errors do not sign the user out; other errors keep their code', async () => {
  const out = jest.fn();
  setSignedOutHandler(out);
  global.fetch.mockRejectedValueOnce(new TypeError('offline'));
  await expect(api('/me')).rejects.toMatchObject({ code: 'NETWORK_ERROR' });
  global.fetch.mockResolvedValueOnce(err(409, 'DUPLICATE_EARNING'));
  await expect(api('/earnings', { method: 'POST', body: {} })).rejects.toMatchObject({ code: 'DUPLICATE_EARNING', status: 409 });
  expect(out).not.toHaveBeenCalled();
  expect(await getTokens()).not.toBeNull();
});

test('auth:false sends no token and never refreshes', async () => {
  global.fetch.mockResolvedValueOnce(err(401, 'OTP_INVALID'));
  await expect(api('/auth/otp/verify', { method: 'POST', auth: false, body: {} })).rejects.toMatchObject({ code: 'OTP_INVALID' });
  expect(calls()).toEqual(['POST /auth/otp/verify']);
});

test('sends FormData untouched, without a JSON content type', async () => {
  global.fetch.mockResolvedValueOnce(reply(200, { ok: 1 }));
  const body = new FormData();
  body.append('image', { uri: 'file:///x.jpg', name: 'x', type: 'image/jpeg' });
  await api('/captures/screenshot', { method: 'POST', body });
  const [, init] = global.fetch.mock.calls[0];
  expect(init.body).toBe(body);
  expect(init.headers['Content-Type']).toBeUndefined();
});
