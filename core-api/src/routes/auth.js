import { Router } from 'express';
import { z } from 'zod';
import { prisma } from '../db.js';
import { validate } from '../middleware/validate.js';
import { AppError } from '../utils/errors.js';
import { parseDestination } from '../utils/identity.js';
import { requestOtp, verifyOtp } from '../services/otp.js';
import { perIp } from '../middleware/rateLimit.js';
import { requireAuth } from '../middleware/auth.js';
import {
  signAccessToken,
  issueRefreshToken,
  rotateRefreshToken,
  revokeRefreshToken,
} from '../services/tokens.js';

export const auth = Router();

const requestSchema = z.object({
  channel: z.enum(['whatsapp', 'email']),
  destination: z.string().min(3).max(254),
});
const verifySchema = z.object({
  challengeId: z.string().uuid(),
  code: z.string().regex(/^\d{6}$/),
  device: z.object({ os: z.string().max(20).optional() }).optional(), // TODO: persist devices
});

auth.post('/auth/otp/request', perIp(30), validate(requestSchema), async (req, res) => {
  const destination = parseDestination(req.body.channel, req.body.destination);
  if (!destination) throw new AppError('INVALID_DESTINATION', 422);
  res.json(await requestOtp({ channel: req.body.channel, destination, ip: req.ip }));
});

auth.post('/auth/otp/verify', perIp(30), validate(verifySchema), async (req, res) => {
  const c = await verifyOtp(req.body);
  const key = c.channel === 'email' ? { email: c.destination } : { phoneE164: c.destination };
  let user = await prisma.user.findFirst({ where: { ...key, deletedAt: null } });
  const isNewUser = !user;
  user ??= await prisma.user.create({ data: key });
  res.json({
    accessToken: signAccessToken(user.id),
    refreshToken: (await issueRefreshToken({ userId: user.id })).token,
    user: { id: user.id, language: user.language, poolOptIn: user.poolOptIn },
    isNewUser,
  });
});

const refreshSchema = z.object({ refreshToken: z.string().min(20).max(200) });

auth.post('/auth/refresh', perIp(60), validate(refreshSchema), async (req, res) => {
  const { userId, refreshToken } = await rotateRefreshToken(req.body.refreshToken);
  const user = await prisma.user.findFirst({ where: { id: userId, deletedAt: null } });
  if (!user) throw new AppError('REFRESH_INVALID', 401);
  res.json({ accessToken: signAccessToken(userId), refreshToken });
});

auth.post('/auth/logout', requireAuth, validate(refreshSchema), async (req, res) => {
  await revokeRefreshToken(req.body.refreshToken, req.userId);
  res.status(204).end();
});
