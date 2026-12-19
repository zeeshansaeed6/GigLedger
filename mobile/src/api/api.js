import { getTokens, setTokens, clearTokens } from '../storage/tokens';

const BASE = process.env.EXPO_PUBLIC_API_URL;
const TIMEOUT_MS = 20000; // Neon cold starts can be slow

export class ApiError extends Error {
  constructor(code, status, details = {}) {
    super(code);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}

let onSignedOut = () => {};
export const setSignedOutHandler = (fn) => {
  onSignedOut = fn;
};

async function raw(path, { method = 'GET', body, token } = {}) {
  const isForm = typeof FormData !== 'undefined' && body instanceof FormData;
  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers: {
        ...(body && !isForm && { 'Content-Type': 'application/json' }),
        ...(token && { Authorization: `Bearer ${token}` }),
      },
      body: body && (isForm ? body : JSON.stringify(body)),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    throw new ApiError('NETWORK_ERROR', 0);
  }
  const json = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(json?.error?.code ?? 'UNKNOWN_ERROR', res.status, json?.error?.details);
  return json;
}

// One refresh at a time, even if several requests get a 401 together.
let refreshing = null;
const refresh = () => {
  refreshing ??= (async () => {
    const tokens = await getTokens();
    if (!tokens?.refreshToken) throw new ApiError('UNAUTHORIZED', 401);
    const next = await raw('/auth/refresh', { method: 'POST', body: { refreshToken: tokens.refreshToken } });
    await setTokens(next);
    return next.accessToken;
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
};

// Attaches the token and refreshes it once on a 401. A failed refresh signs the user out.
export async function api(path, opts = {}) {
  if (opts.auth === false) return raw(path, opts);
  const tokens = await getTokens();
  try {
    return await raw(path, { ...opts, token: tokens?.accessToken });
  } catch (e) {
    if (e.status !== 401) throw e;
  }
  try {
    return await raw(path, { ...opts, token: await refresh() });
  } catch (e) {
    if (e.status === 401) {
      await clearTokens();
      onSignedOut();
    }
    throw e;
  }
}
