import { z } from 'zod';

const schema = z.object({
  NODE_ENV: z.enum(['development', 'test', 'production']).default('development'),
  PORT: z.coerce.number().default(4000),
  CORS_ORIGINS: z.string().default('http://localhost:8081'),
  USE_STUBS: z.enum(['true', 'false']).default('true'),
  // TODO: make DB, JWT, OTP and provider vars required as features land.
  DATABASE_URL: z.string().optional(),
  JWT_PRIVATE_KEY: z.string().optional(),
  JWT_PUBLIC_KEY: z.string().optional(),
  OTP_HMAC_SECRET: z.string().optional(),
  AI_SERVICE_URL: z.string().default('http://localhost:8001'),
  AI_INTERNAL_KEY: z.string().optional(),
  PORTAL_URL: z.string().default('http://localhost:8002'),
  PORTAL_INTERNAL_KEY: z.string().optional(),
});

export const env = schema.parse(process.env);
