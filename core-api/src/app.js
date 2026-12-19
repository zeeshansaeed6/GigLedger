import express from 'express';
import helmet from 'helmet';
import cors from 'cors';
import { pinoHttp } from 'pino-http';
import { env } from './config/env.js';
import { health } from './routes/health.js';
import { notFound, errorHandler } from './middleware/error.js';

export const app = express();
app.use(helmet());
app.use(cors({ origin: env.CORS_ORIGINS.split(',') }));
app.use(express.json({ limit: '1mb' }));
if (env.NODE_ENV !== 'test') app.use(pinoHttp());

app.use('/v1', health);
// TODO: mount auth, me, captures, earnings, expenses, summary, statements, incidents, webview routes.

app.use(notFound);
app.use(errorHandler);
