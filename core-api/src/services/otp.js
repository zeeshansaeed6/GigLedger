import crypto from 'node:crypto';
import { prisma } from '../db.js';
import { AppError } from '../utils/errors.js';
import { sendEmailOtp } from './email.js';
import { sendWhatsappOtp, whatsappConfigured } from './whatsapp.js';

const MIN = 60 * 1000;
const MAX_PER_DESTINATION = 3; // per 15 min
const MAX_PER_IP_PER_DAY = 20;
const RESEND_AFTER_SEC = 30;
const MAX_ATTEMPTS = 5;

const hash = (code, id) =>
  crypto.createHmac('sha256', process.env.OTP_HMAC_SECRET).update(`${id}:${code}`).digest('hex');

async function assertRateLimits({ destination, ip }) {
  const now = Date.now();
  const recent = await prisma.otpChallenge.count({
    where: { destination, createdAt: { gte: new Date(now - 15 * MIN) } },
  });
  if (recent >= MAX_PER_DESTINATION) throw new AppError('OTP_RATE_LIMITED', 429);

  const last = await prisma.otpChallenge.findFirst({
    where: { destination },
    orderBy: { createdAt: 'desc' },
  });
  if (last && now - last.createdAt.getTime() < RESEND_AFTER_SEC * 1000) {
    throw new AppError('OTP_RESEND_TOO_SOON', 429, { retryAfterSec: RESEND_AFTER_SEC });
  }

  const fromIp = await prisma.otpChallenge.count({
    where: { ip, createdAt: { gte: new Date(now - 24 * 60 * MIN) } },
  });
  if (fromIp >= MAX_PER_IP_PER_DAY) throw new AppError('OTP_RATE_LIMITED', 429);
}

export async function requestOtp({ channel, destination, ip }) {
  // Not set up (no Meta credentials or template yet): refuse before any quota is used.
  if (channel === 'whatsapp' && !whatsappConfigured()) throw new AppError('CHANNEL_NOT_AVAILABLE', 501);
  await assertRateLimits({ destination, ip });
  const id = crypto.randomUUID();
  const code = String(crypto.randomInt(0, 1_000_000)).padStart(6, '0');
  await prisma.otpChallenge.create({
    data: {
      id,
      channel,
      destination,
      ip,
      codeHash: hash(code, id),
      expiresAt: new Date(Date.now() + 5 * MIN),
    },
  });
  await (channel === 'whatsapp' ? sendWhatsappOtp : sendEmailOtp)(destination, code);
  return { challengeId: id, expiresInSec: 300, resendAfterSec: RESEND_AFTER_SEC };
}

export async function verifyOtp({ challengeId, code }) {
  const c = await prisma.otpChallenge.findUnique({ where: { id: challengeId } });
  if (!c || c.consumedAt || c.expiresAt < new Date()) throw new AppError('OTP_INVALID', 400);
  if (c.attempts >= MAX_ATTEMPTS) throw new AppError('OTP_LOCKED', 429);
  await prisma.otpChallenge.update({ where: { id: c.id }, data: { attempts: { increment: 1 } } });
  const ok = crypto.timingSafeEqual(Buffer.from(hash(code, c.id)), Buffer.from(c.codeHash));
  if (!ok) throw new AppError('OTP_INVALID', 400);
  await prisma.otpChallenge.update({ where: { id: c.id }, data: { consumedAt: new Date() } });
  return c;
}
