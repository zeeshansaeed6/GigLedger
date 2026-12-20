import { Router } from 'express';
import { z } from 'zod';
import { prisma } from '../db.js';
import { perUser } from '../middleware/rateLimit.js';
import { requireAuth } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { AppError } from '../utils/errors.js';
import { signWebviewToken } from '../services/tokens.js';

export const webview = Router();

const schema = z.object({ target: z.enum(['insights', 'statements']) }).strict();

webview.post('/webview-token', requireAuth, perUser(60), validate(schema), async (req, res) => {
  if (req.body.target === 'insights') {
    const user = await prisma.user.findFirst({
      where: { id: req.userId, deletedAt: null },
      select: { poolOptIn: true },
    });
    if (!user?.poolOptIn) throw new AppError('POOL_OPT_IN_REQUIRED', 403);
  }
  const base = process.env.PORTAL_PUBLIC_URL || process.env.PORTAL_URL;
  const url = `${base}/m/${req.body.target}?t=${signWebviewToken(req.userId)}`;
  res.json({ url, expiresInSec: 120 });
});
