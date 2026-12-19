import { Router } from 'express';
import { z } from 'zod';
import { prisma } from '../db.js';
import { requireAuth } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { day } from '../utils/dates.js';
import { buildSummary } from '../services/summary.js';

export const summary = Router();

const querySchema = z
  .object({ from: day, to: day })
  .refine((q) => q.to >= q.from, 'to before from');

summary.get('/summary', requireAuth, validate(querySchema, 'query'), async (req, res) => {
  const { from, to } = req.valid;
  const [e, x] = await Promise.all([
    prisma.earning.findMany({
      where: { userId: req.userId, confirmedAt: { not: null }, dateFrom: { gte: from, lte: to } },
    }),
    prisma.expense.findMany({ where: { userId: req.userId, spentOn: { gte: from, lte: to } } }),
  ]);
  res.json(buildSummary(e, x));
});
