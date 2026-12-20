import { Router } from 'express';
import { z } from 'zod';
import { perUser } from '../middleware/rateLimit.js';
import { requireAuth } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { AppError } from '../utils/errors.js';
import { toDay, day } from '../utils/dates.js';
import { createStatement, listStatements, getStatementPdf } from '../services/portalClient.js';

export const statements = Router();
statements.use('/statements', requireAuth);

const createSchema = z
  .object({ from: z.string(), to: z.string() })
  .strict()
  .pipe(z.object({ from: day, to: day }))
  .refine((r) => r.to >= r.from, 'to before from')
  .refine((r) => r.to - r.from <= 366 * 86400000, 'range over one year');

statements.post('/statements', perUser(20), validate(createSchema), async (req, res) => {
  const { from, to } = req.body;
  const made = await createStatement({ userId: req.userId, from: toDay(from), to: toDay(to) });
  res.status(201).json(made);
});

statements.get('/statements', async (req, res) => {
  res.json({ items: await listStatements({ userId: req.userId }) });
});

statements.get('/statements/:id/pdf', async (req, res) => {
  if (!z.string().uuid().safeParse(req.params.id).success) throw new AppError('NOT_FOUND', 404);
  const pdf = await getStatementPdf({ userId: req.userId, id: req.params.id });
  res.type('application/pdf').send(pdf);
});
