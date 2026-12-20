import { readFile } from 'node:fs/promises';
import { z } from 'zod';
import { AppError } from '../utils/errors.js';

const draftSchema = z.object({
  platform: z.string().nullish(),
  periodType: z.enum(['daily', 'weekly', 'monthly']).nullish(),
  dateFrom: z.string().nullish(),
  dateTo: z.string().nullish(),
  amountInr: z.number().nullish(),
  trips: z.number().nullish(),
  onlineHours: z.number().nullish(),
  incentivesInr: z.number().nullish(),
  confidence: z.record(z.number()).default({}),
  needsReview: z.array(z.string()).default([]),
  model: z.string().nullish(),
  promptVersion: z.string().nullish(),
});

const FIXTURE = new URL('../../../docs/fixtures/extracted-earning.json', import.meta.url);

const post = (url, init) => fetch(url, { ...init, signal: AbortSignal.timeout(15000) });

// 15 s timeout, one retry on network errors only. Raw downstream bodies are never forwarded.
export async function extractScreenshot({ buffer, mimetype }) {
  let raw;
  if (process.env.USE_STUBS === 'true') {
    raw = JSON.parse(await readFile(FIXTURE, 'utf8'));
  } else {
    const form = new FormData();
    form.set('image', new Blob([buffer], { type: mimetype }), 'capture');
    const init = {
      method: 'POST',
      body: form,
      headers: { 'X-Internal-Key': process.env.AI_INTERNAL_KEY },
    };
    const url = `${process.env.AI_SERVICE_URL}/v1/extract/screenshot`;
    const res = await post(url, init)
      .catch(() => post(url, init))
      .catch(() => null);
    if (!res?.ok) throw new AppError('AI_UNAVAILABLE', 502);
    raw = await res.json().catch(() => null);
  }
  const parsed = draftSchema.safeParse(raw);
  if (!parsed.success) throw new AppError('AI_UNAVAILABLE', 502);
  return parsed.data;
}

// Same contract as the screenshot draft. The AI service only sees the allow-listed text.
export async function extractNotification(n) {
  let raw;
  if (process.env.USE_STUBS === 'true') {
    raw = JSON.parse(await readFile(FIXTURE, 'utf8'));
  } else {
    const init = {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Internal-Key': process.env.AI_INTERNAL_KEY },
      body: JSON.stringify(n),
    };
    const url = `${process.env.AI_SERVICE_URL}/v1/extract/notification`;
    const res = await post(url, init)
      .catch(() => post(url, init))
      .catch(() => null);
    if (!res?.ok) throw new AppError('AI_UNAVAILABLE', 502);
    raw = await res.json().catch(() => null);
  }
  const parsed = draftSchema.safeParse(raw);
  if (!parsed.success) throw new AppError('AI_UNAVAILABLE', 502);
  return parsed.data;
}

const appealSchema = z.object({
  subject: z.string(),
  body: z.string(),
  placeholders: z.array(z.string()).default([]),
  disclaimer: z.string(),
});

export async function draftAppeal(facts) {
  let raw;
  if (process.env.USE_STUBS === 'true') {
    raw = {
      subject: `Request to review account status (${facts.platform})`,
      body: 'Dear Support Team,\n\nPlease review my account and share the reason in writing.\n\nThank you.',
      placeholders: [],
      disclaimer: 'This is a draft to help you write your own request. It is not legal advice.',
    };
  } else {
    const init = {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Internal-Key': process.env.AI_INTERNAL_KEY },
      body: JSON.stringify(facts),
    };
    const url = `${process.env.AI_SERVICE_URL}/v1/appeal/draft`;
    const res = await post(url, init).catch(() => post(url, init)).catch(() => null);
    if (!res?.ok) throw new AppError('AI_UNAVAILABLE', 502);
    raw = await res.json().catch(() => null);
  }
  const parsed = appealSchema.safeParse(raw);
  if (!parsed.success) throw new AppError('AI_UNAVAILABLE', 502);
  return parsed.data;
}
