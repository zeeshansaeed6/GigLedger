import { Router } from 'express';
import { z } from 'zod';
import { prisma } from '../db.js';
import { requireAuth } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { AppError } from '../utils/errors.js';
import { pastDay, toDay } from '../utils/dates.js';
import { uploadImage } from '../services/storage.js';
import { draftAppeal } from '../services/aiClient.js';
import { aiPlatform, workerSummary } from '../services/appealFacts.js';
import { perUser } from '../middleware/rateLimit.js';
import { takeImage, imageType } from './captures.js';

export const incidents = Router();
incidents.use('/incidents', requireAuth);

const MAX_EVIDENCE = 10;
const createSchema = z
  .object({
    platform: z.string().trim().min(1).max(30),
    type: z.enum(['deactivation', 'payout_dispute', 'other']),
    occurredOn: pastDay,
    reasonStated: z.string().trim().max(1000).optional(),
  })
  .strict();
const patchSchema = z
  .object({
    reasonStated: z.string().trim().max(1000),
    status: z.enum(['open', 'appealed', 'closed']),
    appealDraft: z.string().max(8000),
  })
  .partial()
  .strict();
const draftSchema = z
  .object({ workerStatement: z.string().max(4000).optional(), language: z.enum(['en', 'hi', 'te']).optional() })
  .strict();

const dto = (i) => ({
  id: i.id,
  platform: i.platform,
  type: i.type,
  occurredOn: toDay(i.occurredOn),
  reasonStated: i.reasonStated ?? null,
  evidenceUrls: i.evidenceUrls ?? [],
  appealDraft: i.appealDraft ?? null,
  status: i.status,
  createdAt: i.createdAt,
});

const own = async (req) => {
  const i = await prisma.incident.findFirst({ where: { id: req.params.id, userId: req.userId } });
  if (!i) throw new AppError('NOT_FOUND', 404);
  return i;
};

incidents.post('/incidents', validate(createSchema), async (req, res) => {
  const row = await prisma.incident.create({
    data: { ...req.body, userId: req.userId, evidenceUrls: [], status: 'open' },
  });
  res.status(201).json(dto(row));
});

incidents.get('/incidents', async (req, res) => {
  const rows = await prisma.incident.findMany({
    where: { userId: req.userId },
    orderBy: [{ createdAt: 'desc' }, { id: 'desc' }],
    take: 100,
  });
  res.json({ items: rows.map(dto) });
});

incidents.patch('/incidents/:id', validate(patchSchema), async (req, res) => {
  const i = await own(req);
  res.json(dto(await prisma.incident.update({ where: { id: i.id }, data: req.body })));
});

incidents.post('/incidents/:id/evidence', perUser(30), takeImage, async (req, res) => {
  const i = await own(req);
  const buffer = req.file?.buffer;
  if (!buffer?.length) throw new AppError('EMPTY_IMAGE', 422);
  const mimetype = imageType(buffer);
  if (!mimetype) throw new AppError('UNSUPPORTED_MEDIA_TYPE', 415);
  if (i.evidenceUrls.length >= MAX_EVIDENCE) throw new AppError('TOO_MANY_EVIDENCE_FILES', 409);
  const url = await uploadImage(buffer, mimetype);
  const row = await prisma.incident.update({
    where: { id: i.id },
    data: { evidenceUrls: [...i.evidenceUrls, url] },
  });
  res.status(201).json(dto(row));
});

// The letter is a draft the worker edits (PATCH appealDraft). Not legal advice.
incidents.post('/incidents/:id/appeal-draft', perUser(10), validate(draftSchema), async (req, res) => {
  const i = await own(req);
  const [user, earnings] = await Promise.all([
    prisma.user.findFirst({ where: { id: req.userId }, select: { language: true } }),
    prisma.earning.findMany({
      where: { userId: req.userId, platform: i.platform, confirmedAt: { not: null } },
    }),
  ]);
  const draft = await draftAppeal({
    platform: aiPlatform(i.platform),
    occurredOn: toDay(i.occurredOn),
    reasonStated: i.reasonStated ?? '',
    workerSummary: workerSummary(earnings),
    workerStatement: req.body.workerStatement ?? '',
    language: req.body.language ?? user?.language ?? 'en',
  });
  await prisma.incident.update({ where: { id: i.id }, data: { appealDraft: draft.body } });
  res.json(draft);
});
