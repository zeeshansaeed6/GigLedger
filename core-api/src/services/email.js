import { AppError } from '../utils/errors.js';

export async function sendEmailOtp(to, code) {
  const res = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${process.env.RESEND_API_KEY}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      from: process.env.EMAIL_FROM,
      to,
      subject: 'Your GigLedger login code',
      text: `Your GigLedger code is ${code}. It expires in 5 minutes. Do not share it.`,
    }),
    signal: AbortSignal.timeout(15000),
  }).catch(() => null);
  if (!res?.ok) throw new AppError('OTP_SEND_FAILED', 502);
}
