import express from 'express';
import helmet from 'helmet';
import cors from 'cors';
import { pinoHttp } from 'pino-http';
import { env } from './config/env.js';
import { httpLogOptions } from './config/logging.js';
import { health } from './routes/health.js';
import { auth } from './routes/auth.js';
import { me } from './routes/me.js';
import { earnings } from './routes/earnings.js';
import { expenses } from './routes/expenses.js';
import { summary } from './routes/summary.js';
import { captures } from './routes/captures.js';
import { statements } from './routes/statements.js';
import { webview } from './routes/webview.js';
import { incidents } from './routes/incidents.js';
import { notFound, errorHandler } from './middleware/error.js';

export const app = express();
app.set('trust proxy', 1); // Render sits in front: real client IP for rate limits
app.use(helmet());
app.use(cors({ origin: env.CORS_ORIGINS.split(',') }));
app.use((_req, res, next) => {
  res.set('Cache-Control', 'no-store'); // earnings and statements must not sit in shared caches
  next();
});
app.use(express.json({ limit: '1mb' }));
if (env.NODE_ENV !== 'test') app.use(pinoHttp(httpLogOptions));

app.use('/v1', health);
app.use('/v1', auth);
app.use('/v1', me);
app.use('/v1', earnings);
app.use('/v1', expenses);
app.use('/v1', summary);
app.use('/v1', captures);
app.use('/v1', statements);
app.use('/v1', webview);
app.use('/v1', incidents);

app.use(notFound);
app.use(errorHandler);
