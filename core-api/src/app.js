import express from 'express';
import helmet from 'helmet';
import cors from 'cors';
import { pinoHttp } from 'pino-http';
import { env } from './config/env.js';
import { health } from './routes/health.js';
import { auth } from './routes/auth.js';
import { me } from './routes/me.js';
import { notFound, errorHandler } from './middleware/error.js';

export const app = express();
app.set('trust proxy', 1); // Render sits in front: real client IP for rate limits
app.use(helmet());
app.use(cors({ origin: env.CORS_ORIGINS.split(',') }));
app.use(express.json({ limit: '1mb' }));
if (env.NODE_ENV !== 'test') app.use(pinoHttp());

app.use('/v1', health);
app.use('/v1', auth);
app.use('/v1', me);
// TODO: mount captures, earnings, expenses, summary, statements, incidents, webview routes.

app.use(notFound);
app.use(errorHandler);
