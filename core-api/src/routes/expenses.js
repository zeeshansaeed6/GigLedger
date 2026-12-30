import { Router } from 'express';
import { z } from 'zod';
import { prisma } from '../db.js';
import { requireAuth } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { AppError } from '../utils/errors.js';
import { day, pastDay, toDay } from '../utils/dates.js';

export const expenses = Router();
expenses.use('/expenses', requireAuth);

const createSchema = z
  .object({
    category: z.enum(['fuel', 'emi', 'maintenance', 'data', 'other']),
    amountInr: z.number().positive().max(10_000_000),
    spentOn: pastDay,
    note: z.string().trim().max(200).nullish(),
  })
  .strict();
const listSchema = z.object({ from: day.optional(), to: day.optional() });

const dto = (e) => ({
  id: e.id,
  category: e.category,
  amountInr: Number(e.amountInr),
  spentOn: toDay(e.spentOn),
  note: e.note,
});

expenses.post('/expenses', validate(createSchema), async (req, res) => {
  res.status(201).json(dto(await prisma.expense.create({ data: { ...req.body, userId: req.userId } })));
});

expenses.get('/expenses', validate(listSchema, 'query'), async (req, res) => {
  const { from, to } = req.valid;
  const rows = await prisma.expense.findMany({
    where: {
      userId: req.userId,
      ...((from || to) && { spentOn: { ...(from && { gte: from }), ...(to && { lte: to }) } }),
    },
    orderBy: [{ spentOn: 'desc' }, { id: 'desc' }],
    take: 500,
  });
  res.json({ items: rows.map(dto) });
});

expenses.delete('/expenses/:id', async (req, res) => {
  const { count } = await prisma.expense.deleteMany({ where: { id: req.params.id, userId: req.userId } });
  if (!count) throw new AppError('NOT_FOUND', 404);
  res.status(204).end();
});
