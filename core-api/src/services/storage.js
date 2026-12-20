import crypto from 'node:crypto';
import { AppError } from '../utils/errors.js';

const cloudinary = () => {
  const m = process.env.CLOUDINARY_URL?.match(/^cloudinary:\/\/([^:]+):([^@]+)@(.+)$/);
  if (!m) throw new AppError('STORAGE_UNAVAILABLE', 502);
  return { apiKey: m[1], secret: m[2], cloud: m[3] };
};

// Signed server-side upload to Cloudinary (no unsigned presets, no SDK).
export async function uploadImage(buffer, mimetype) {
  const { apiKey, secret, cloud } = cloudinary();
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

// Deletes one image by its secure_url. Resolves for "already gone", throws on any other failure
// so the purge job keeps the URL and retries on the next run.
export async function deleteImage(url) {
  const publicId = new URL(url).pathname.match(/\/upload\/(?:v\d+\/)?(.+)\.[A-Za-z0-9]+$/)?.[1];
  if (!publicId) return;
  const { apiKey, secret, cloud } = cloudinary();
  const timestamp = String(Math.floor(Date.now() / 1000));
  const signature = crypto
    .createHash('sha1')
    .update(`public_id=${publicId}&timestamp=${timestamp}${secret}`)
    .digest('hex');
  const res = await fetch(`https://api.cloudinary.com/v1_1/${cloud}/image/destroy`, {
    method: 'POST',
    body: new URLSearchParams({ public_id: publicId, api_key: apiKey, timestamp, signature }),
    signal: AbortSignal.timeout(15000),
  }).catch(() => null);
  if (!res?.ok) throw new AppError('STORAGE_UNAVAILABLE', 502);
}
