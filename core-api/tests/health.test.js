import request from 'supertest';
import { test, expect } from 'vitest';
import { app } from '../src/app.js';

test('GET /v1/health', async () => {
  const res = await request(app).get('/v1/health');
  expect(res.status).toBe(200);
  expect(res.body).toEqual({ status: 'ok' });
});

test('unknown route uses the shared error shape', async () => {
  const res = await request(app).get('/v1/nope');
  expect(res.status).toBe(404);
  expect(res.body.error.code).toBe('NOT_FOUND');
});
