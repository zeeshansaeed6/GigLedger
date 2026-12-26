import { readFile } from 'node:fs/promises';
import { AppError } from '../utils/errors.js';

const FIXTURE = new URL('../../../docs/fixtures/statement.json', import.meta.url);
const STUB_PDF = Buffer.from('%PDF-1.4\n% stub statement\n');
const stubs = () => process.env.USE_STUBS === 'true';

const send = (path, init = {}) =>
  fetch(`${process.env.PORTAL_URL}${path}`, {
    ...init,
    headers: { ...init.headers, 'X-Internal-Key': process.env.PORTAL_INTERNAL_KEY },
    signal: AbortSignal.timeout(15000),
  });

// 15 s timeout, one retry on network errors. Downstream bodies are never forwarded.
async function call(path, init) {
  const res = await send(path, init).catch(() => send(path, init)).catch(() => null);
  if (res?.status === 404) throw new AppError('NOT_FOUND', 404);
  if (!res?.ok) throw new AppError('PORTAL_UNAVAILABLE', 502);
  return res;
}

export async function createStatement({ userId, from, to, worker }) {
  if (stubs()) return JSON.parse(await readFile(FIXTURE, 'utf8'));
  const res = await call('/internal/statements', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ userId, from, to, worker }),
  });
  return res.json();
}

// TODO(contract): GET /internal/statements?userId= is not in the contract yet (issue with Mayank).
export async function listStatements({ userId }) {
  if (stubs()) return [JSON.parse(await readFile(FIXTURE, 'utf8'))];
  return (await (await call(`/internal/statements?userId=${encodeURIComponent(userId)}`)).json()).items;
}

// The portal must check that the statement belongs to userId.
export async function getStatementPdf({ userId, id }) {
  if (stubs()) return STUB_PDF;
  const res = await call(`/internal/statements/${id}/pdf?userId=${encodeURIComponent(userId)}`);
  return Buffer.from(await res.arrayBuffer());
}
