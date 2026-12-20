import crypto from 'node:crypto';
import jwt from 'jsonwebtoken';
import { prisma } from '../db.js';
import { AppError } from '../utils/errors.js';

const pem = (v) => v.replace(/\\n/g, '\n');
export const hashToken = (t) => crypto.createHash('sha256').update(t).digest('hex');

export const signAccessToken = (userId) =>
  jwt.sign({}, pem(process.env.JWT_PRIVATE_KEY), {
    algorithm: 'RS256',
    subject: userId,
    audience: 'api', // a portal WebView token must never work as an API token
    expiresIn: '15m',
  });

const DAY = 24 * 60 * 60 * 1000;

// Returns the plain token once; only its hash is stored.
// Short-lived token that opens a portal page inside the app's WebView.
export const signWebviewToken = (userId) =>
  jwt.sign({}, pem(process.env.JWT_PRIVATE_KEY), {
    algorithm: 'RS256',
    subject: userId,
    audience: 'portal',
    expiresIn: '2m',
  });

export async function issueRefreshToken({ userId, familyId = crypto.randomUUID() }) {
  const token = crypto.randomBytes(32).toString('base64url');
  const row = await prisma.refreshToken.create({
    data: {
      userId,
      familyId,
      tokenHash: hashToken(token),
      expiresAt: new Date(Date.now() + 30 * DAY),
    },
  });
  return { token, id: row.id };
}

const revokeFamily = (familyId) =>
  prisma.refreshToken.updateMany({
    where: { familyId, revokedAt: null },
    data: { revokedAt: new Date() },
  });

// Rotate on every use. Reusing an old token revokes the whole family.
export async function rotateRefreshToken(presented) {
  const old = await prisma.refreshToken.findFirst({ where: { tokenHash: hashToken(presented) } });
  if (!old) throw new AppError('REFRESH_INVALID', 401);
  if (old.revokedAt) {
    await revokeFamily(old.familyId);
    throw new AppError('REFRESH_REUSED', 401);
  }
  if (old.expiresAt < new Date()) throw new AppError('REFRESH_INVALID', 401);
  const next = await issueRefreshToken({ userId: old.userId, familyId: old.familyId });
  await prisma.refreshToken.update({
    where: { id: old.id },
    data: { revokedAt: new Date(), replacedBy: next.id },
  });
  return { userId: old.userId, refreshToken: next.token };
}

// Only the owner can revoke; unknown or foreign tokens are silently ignored.
export async function revokeRefreshToken(presented, userId) {
  const row = await prisma.refreshToken.findFirst({ where: { tokenHash: hashToken(presented) } });
  if (row?.userId === userId) await revokeFamily(row.familyId);
}

export const revokeAllForUser = (userId) =>
  prisma.refreshToken.updateMany({ where: { userId, revokedAt: null }, data: { revokedAt: new Date() } });
