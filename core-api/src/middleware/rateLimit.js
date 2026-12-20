import { rateLimit } from 'express-rate-limit';
import { AppError } from '../utils/errors.js';

const HOUR = 60 * 60 * 1000;
const base = (windowMs, max, extra) =>
  rateLimit({
    windowMs,
    limit: max,
    standardHeaders: 'draft-7',
    legacyHeaders: false,
    skip: () => process.env.RATE_LIMIT_DISABLED === 'true', // tests only
    handler: (_req, _res, next) => next(new AppError('RATE_LIMITED', 429)),
    ...extra,
  });

// Per worker, after requireAuth. Counted per user so workers sharing a mobile-network IP do not block each other.
// shortcut: counters are in memory, one instance only; move to a shared store when core-api scales out.
export const perUser = (max, windowMs = HOUR) =>
  base(windowMs, max, { keyGenerator: (req) => req.userId });

// Before login there is no user, so count per client IP (trust proxy is set, so this is the real IP).
export const perIp = (max, windowMs = 15 * 60 * 1000) => base(windowMs, max);
