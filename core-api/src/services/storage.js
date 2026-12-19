import crypto from 'node:crypto';
import { AppError } from '../utils/errors.js';

// Signed server-side upload to Cloudinary (no unsigned presets, no SDK).
export async function uploadImage(buffer, mimetype) {
  const m = process.env.CLOUDINARY_URL?.match(/^cloudinary:\/\/([^:]+):([^@]+)@(.+)$/);
  if (!m) throw new AppError('STORAGE_UNAVAILABLE', 502);
  const [, apiKey, secret, cloud] = m;
  const timestamp = String(Math.floor(Date.now() / 1000));
  const folder = 'captures';
  const signature = crypto
    .createHash('sha1')
    .update(`folder=${folder}&timestamp=${timestamp}${secret}`)
    .digest('hex');
  const form = new FormData();
  form.set('file', new Blob([buffer], { type: mimetype }), 'capture');
  Object.entries({ api_key: apiKey, timestamp, folder, signature }).forEach(([k, v]) =>
    form.set(k, v),
  );
  const res = await fetch(`https://api.cloudinary.com/v1_1/${cloud}/image/upload`, {
    method: 'POST',
    body: form,
    signal: AbortSignal.timeout(15000),
  }).catch(() => null);
  if (!res?.ok) throw new AppError('STORAGE_UNAVAILABLE', 502);
  return (await res.json()).secure_url;
}
