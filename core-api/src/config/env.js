import { z } from 'zod';

const PLACEHOLDER = /^(change-me.*|)$/;

const schema = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
  PORT: z.coerce.number().default(4000),
  CORS_ORIGINS: z.string().default('http://localhost:8081'),
  USE_STUBS: z.enum(['true', 'false']).default('true'),
  DATABASE_URL: z.string().optional(),
  JWT_PRIVATE_KEY: z.string().optional(),
  JWT_PUBLIC_KEY: z.string().optional(),
  OTP_HMAC_SECRET: z.string().optional(),
  AI_SERVICE_URL: z.string().default('http://localhost:8001'),
  AI_INTERNAL_KEY: z.string().optional(),
  PORTAL_URL: z.string().default('http://localhost:8002'),
  PORTAL_INTERNAL_KEY: z.string().optional(),
});

// In production the app refuses to start without real secrets, and never serves stub data.
const REQUIRED_IN_PRODUCTION = [
  'DATABASE_URL',
  'JWT_PRIVATE_KEY',
  'JWT_PUBLIC_KEY',
  'OTP_HMAC_SECRET',
  'AI_INTERNAL_KEY',
  'PORTAL_INTERNAL_KEY',
];

export const parseEnv = (source) =>
  schema
    .superRefine((e, ctx) => {
      if (e.NODE_ENV !== 'production') return;
      const bad = (path, message) => ctx.addIssue({ code: 'custom', path: [path], message });
      if (e.USE_STUBS === 'true') bad('USE_STUBS', 'must be false in production');
      for (const k of REQUIRED_IN_PRODUCTION) {
        if (PLACEHOLDER.test(e[k] ?? '')) bad(k, 'must be set to a real value in production');
      }
    })
    .parse(source);

export const env = parseEnv(process.env);
