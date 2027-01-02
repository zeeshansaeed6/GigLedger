import { Router } from 'express';
import { z } from 'zod';
import { prisma } from '../db.js';
import { requireAuth } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { AppError } from '../utils/errors.js';
import { day, pastDay, toDay } from '../utils/dates.js';

export const earnings = Router();
earnings.use('/earnings', requireAuth);

const fields = {
  platform: z.string().trim().min(1).max(30),
  periodType: z.enum(['daily', 'weekly', 'monthly']),
  dateFrom: pastDay,
  dateTo: pastDay,
  amountInr: z.number().min(0).max(10_000_000),
  trips: z.number().int().min(0).max(5000).nullish(),
  onlineHours: z.number().min(0).max(744).nullish(),
  incentivesInr: z.number().min(0).max(10_000_000).nullish(),
};
const rangeOk = (e) => !e.dateFrom || !e.dateTo || e.dateTo >= e.dateFrom;
export const earningCreateSchema = z.object(fields).strict().refine(rangeOk, 'dateTo before dateFrom');
const patchSchema = z.object(fields).partial().strict().refine(rangeOk, 'dateTo before dateFrom');
const listSchema = z.object({
  from: day.optional(),
  to: day.optional(),
  platform: z.string().max(30).optional(),
  limit: z.coerce.number().int().min(1).max(100).default(50),
  cursor: z.string().uuid().optional(),
});

export const earningDto = (e) => ({
  id: e.id,
  platform: e.platform,
  periodType: e.periodType,
  dateFrom: toDay(e.dateFrom),
  dateTo: toDay(e.dateTo),
  amountInr: Number(e.amountInr),
  trips: e.trips,
  onlineHours: e.onlineHours == null ? null : Number(e.onlineHours),
  incentivesInr: e.incentivesInr == null ? null : Number(e.incentivesInr),
});

// One unique row per user, platform, period and dates.
export const duplicateAs409 = (err) => {
  throw err?.code === 'P2002' ? new AppError('DUPLICATE_EARNING', 409) : err;
};

earnings.post('/earnings', validate(earningCreateSchema), async (req, res) => {
  const row = await prisma.earning
    .create({ data: { ...req.body, userId: req.userId, confirmedAt: new Date() } })
    .catch(duplicateAs409);
  res.status(201).json(earningDto(row));
});

earnings.get('/earnings', validate(listSchema, 'query'), async (req, res) => {
  const { from, to, platform, limit, cursor } = req.valid;
  const rows = await prisma.earning.findMany({
    where: {
      userId: req.userId,
      confirmedAt: { not: null },
      ...(platform && { platform }),
      ...((from || to) && { dateFrom: { ...(from && { gte: from }), ...(to && { lte: to }) } }),
    },
    orderBy: [{ dateFrom: 'desc' }, { id: 'desc' }],
    take: limit + 1,
    ...(cursor && { cursor: { id: cursor }, skip: 1 }),
  });
  const page = rows.slice(0, limit);
  res.json({ items: page.map(earningDto), nextCursor: rows.length > limit ? page.at(-1).id : null });
});

earnings.patch('/earnings/:id', validate(patchSchema), async (req, res) => {
  const where = { id: req.params.id, userId: req.userId };
  const { count } = await prisma.earning.updateMany({ where, data: req.body }).catch(duplicateAs409);
  if (!count) throw new AppError('NOT_FOUND', 404);
  res.json(earningDto(await prisma.earning.findFirst({ where })));
});

earnings.delete('/earnings/:id', async (req, res) => {
  const { count } = await prisma.earning.deleteMany({ where: { id: req.params.id, userId: req.userId } });
  if (!count) throw new AppError('NOT_FOUND', 404);
  res.status(204).end();
});
