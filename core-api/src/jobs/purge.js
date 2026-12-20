import { pathToFileURL } from 'node:url';
import { prisma } from '../db.js';
import { deleteImage } from '../services/storage.js';

const DAY = 24 * 60 * 60 * 1000;
const IMAGE_DAYS = 30; // screenshots and raw notification text
const ACCOUNT_DAYS = 30; // after the worker deletes the account
const BATCH = 200;

const ago = (now, days) => new Date(now.getTime() - days * DAY);

// Deletes every image; returns false if any failed so the caller keeps the rows and retries next run.
async function deleteAll(urls, dryRun) {
  if (dryRun) return true;
  const results = await Promise.allSettled(urls.map(deleteImage));
  return results.every((r) => r.status === 'fulfilled');
}

// Retention rules: expired OTP rows and old sessions, capture images and raw text after 30 days,
// whole accounts 30 days after deletion. Logs counts only, never personal data.
export async function runPurge({ now = new Date(), dryRun = false } = {}) {
  const out = { otp: 0, sessions: 0, captureImages: 0, accounts: 0, accountsSkipped: 0 };
  const act = (fn) => (dryRun ? { count: 0 } : fn());

  out.otp = (
    await act(() => prisma.otpChallenge.deleteMany({ where: { expiresAt: { lt: ago(now, 1) } } }))
  ).count;
  out.sessions = (
    await act(() => prisma.refreshToken.deleteMany({ where: { expiresAt: { lt: ago(now, 7) } } }))
  ).count;

  // Old captures: remove the image, then clear the URL and any raw notification text.
  const old = await prisma.capture.findMany({
    where: {
      createdAt: { lt: ago(now, IMAGE_DAYS) },
      OR: [{ imageUrl: { not: null } }, { rawText: { not: null } }],
    },
    take: BATCH,
  });
  for (const c of old) {
    if (c.imageUrl && !(await deleteAll([c.imageUrl], dryRun))) continue;
    if (!dryRun)
      await prisma.capture.update({ where: { id: c.id }, data: { imageUrl: null, rawText: null } });
    out.captureImages += 1;
  }

  // Accounts past the 30-day window: delete their images first, then all their rows.
  const users = await prisma.user.findMany({
    where: { deletedAt: { lt: ago(now, ACCOUNT_DAYS) } },
    take: BATCH,
  });
  for (const u of users) {
    const [caps, incs] = await Promise.all([
      prisma.capture.findMany({ where: { userId: u.id, imageUrl: { not: null } } }),
      prisma.incident.findMany({ where: { userId: u.id } }),
    ]);
    const urls = [...caps.map((c) => c.imageUrl), ...incs.flatMap((i) => i.evidenceUrls)];
    if (!(await deleteAll(urls, dryRun))) {
      out.accountsSkipped += 1;
      continue;
    }
    if (!dryRun) {
      const where = { userId: u.id };
      // Children first: earnings point at captures, everything points at the user.
      await prisma.$transaction([
        prisma.refreshToken.deleteMany({ where }),
        prisma.device.deleteMany({ where }),
        prisma.earning.deleteMany({ where }),
        prisma.expense.deleteMany({ where }),
        prisma.incident.deleteMany({ where }),
        prisma.capture.deleteMany({ where }),
        prisma.user.deleteMany({ where: { id: u.id } }),
      ]);
    }
    out.accounts += 1;
  }
  return out;
}

// npm run purge [-- --dry-run]
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const dryRun = process.argv.includes('--dry-run');
  runPurge({ dryRun })
    .then((r) => console.log(JSON.stringify({ purge: r, dryRun })))
    .catch((e) => {
      console.error('purge failed', e?.code ?? e?.message);
      process.exitCode = 1;
    })
    .finally(() => prisma.$disconnect());
}
