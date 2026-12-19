import { Router } from 'express';
import multer from 'multer';
import { z } from 'zod';
import { prisma } from '../db.js';
import { requireAuth } from '../middleware/auth.js';
import { validate } from '../middleware/validate.js';
import { AppError } from '../utils/errors.js';
import { extractScreenshot } from '../services/aiClient.js';
import { uploadImage } from '../services/storage.js';
import { earningCreateSchema, earningDto, duplicateAs409 } from './earnings.js';

export const captures = Router();
captures.use('/captures', requireAuth);

const MAX_BYTES = 8 * 1024 * 1024;
const upload = multer({
  storage: multer.memoryStorage(),
  limits: { fileSize: MAX_BYTES, files: 1 },
});

// Trust the bytes, not the client's Content-Type.
export const imageType = (b) =>
  b.subarray(0, 3).equals(Buffer.from([0xff, 0xd8, 0xff]))
    ? 'image/jpeg'
    : b.subarray(0, 4).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47]))
      ? 'image/png'
      : null;

export const takeImage = (req, res, next) =>
  upload.single('image')(req, res, (err) => {
    if (err?.code === 'LIMIT_FILE_SIZE') return next(new AppError('IMAGE_TOO_LARGE', 413));
    if (err) return next(new AppError('VALIDATION_ERROR', 422));
    next();
  });

const draftOf = (c) => c.draftJson ?? null;
const view = (c) => ({
  captureId: c.id,
  status: c.status,
  imageUrl: c.imageUrl,
  draft: draftOf(c),
});

captures.post('/captures/screenshot', takeImage, async (req, res) => {
  const buffer = req.file?.buffer;
  if (!buffer?.length) throw new AppError('EMPTY_IMAGE', 422);
  const mimetype = imageType(buffer);
  if (!mimetype) throw new AppError('UNSUPPORTED_MEDIA_TYPE', 415);

  const imageUrl = await uploadImage(buffer, mimetype);
  const capture = await prisma.capture.create({
    data: { userId: req.userId, source: 'screenshot', imageUrl, status: 'pending' },
  });
  // If the AI service fails or is slow the worker is never blocked: stay pending, app offers manual entry.
  const ai = await extractScreenshot({ buffer, mimetype }).catch(() => null);
  if (!ai) return res.json({ captureId: capture.id, status: 'pending', draft: null });

  const { model, promptVersion, ...draft } = ai;
  const updated = await prisma.capture.update({
    where: { id: capture.id },
    data: { status: 'drafted', draftJson: draft, model, promptVersion },
  });
  res.json(view(updated));
});

const listSchema = z.object({
  status: z.enum(['pending', 'drafted', 'confirmed', 'rejected']).optional(),
});

captures.get('/captures', validate(listSchema, 'query'), async (req, res) => {
  const rows = await prisma.capture.findMany({
    where: { userId: req.userId, ...(req.valid.status && { status: req.valid.status }) },
    orderBy: [{ createdAt: 'desc' }, { id: 'desc' }],
    take: 100,
  });
  res.json({ items: rows.map(view) });
});

const open = async (id, userId) => {
  const c = await prisma.capture.findFirst({ where: { id, userId } });
  if (!c) throw new AppError('NOT_FOUND', 404);
  if (c.status === 'confirmed' || c.status === 'rejected')
    throw new AppError('CAPTURE_CLOSED', 409);
  return c;
};

captures.post('/captures/:id/confirm', validate(earningCreateSchema), async (req, res) => {
  const c = await open(req.params.id, req.userId);
  const earning = await prisma.earning
    .create({ data: { ...req.body, userId: req.userId, captureId: c.id, confirmedAt: new Date() } })
    .catch(duplicateAs409);
  await prisma.capture.update({ where: { id: c.id }, data: { status: 'confirmed' } });
  res.json(earningDto(earning));
});

captures.post('/captures/:id/reject', async (req, res) => {
  const c = await open(req.params.id, req.userId);
  await prisma.capture.update({ where: { id: c.id }, data: { status: 'rejected' } });
  res.status(204).end();
});
