import { Router } from 'express';
import { z } from 'zod';
import { prisma } from '../db.js';
import { requireAuth } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { AppError } from '../utils/errors.js';
import { revokeAllForUser } from '../services/tokens.js';

export const me = Router();
me.use('/me', requireAuth);

const PUBLIC = { id: true, name: true, language: true, city: true, areaCode: true, platforms: true, poolOptIn: true };

const patchSchema = z
  .object({
    name: z.string().trim().max(80).nullable(),
    language: z.enum(['en', 'hi', 'te']),
    city: z.string().trim().max(80).nullable(),
    areaCode: z.string().trim().max(40).nullable(),
    platforms: z.array(z.string().max(30)).max(10),
    poolOptIn: z.boolean(),
  })
  .partial()
  .strict();

const current = async (userId) => {
  const user = await prisma.user.findFirst({ where: { id: userId, deletedAt: null }, select: PUBLIC });
  if (!user) throw new AppError('UNAUTHORIZED', 401);
  return user;
};

me.get('/me', async (req, res) => res.json(await current(req.userId)));

me.patch('/me', validate(patchSchema), async (req, res) => {
  await current(req.userId);
  res.json(await prisma.user.update({ where: { id: req.userId }, data: req.body, select: PUBLIC }));
});

// Soft delete now; the purge job removes the data after 30 days.
me.delete('/me', async (req, res) => {
  await current(req.userId);
  await prisma.user.update({ where: { id: req.userId }, data: { deletedAt: new Date() } });
  await revokeAllForUser(req.userId);
  res.status(204).end();
});
