import crypto from 'node:crypto';
import jwt from 'jsonwebtoken';
import { prisma } from '../db.js';

const pem = (v) => v.replace(/\\n/g, '\n');
export const hashToken = (t) => crypto.createHash('sha256').update(t).digest('hex');

export const signAccessToken = (userId) =>
  jwt.sign({}, pem(process.env.JWT_PRIVATE_KEY), {
    algorithm: 'RS256',
    subject: userId,
    expiresIn: '15m',
  });

export async function issueRefreshToken({ userId, familyId = crypto.randomUUID() }) {
  const token = crypto.randomBytes(32).toString('base64url');
  await prisma.refreshToken.create({
    data: {
      userId,
      familyId,
      tokenHash: hashToken(token),
      expiresAt: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000),
    },
  });
  return token;
}
