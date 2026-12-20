import { AppError } from '../utils/errors.js';

export const whatsappConfigured = () =>
  Boolean(
    process.env.WHATSAPP_TOKEN &&
    process.env.WHATSAPP_PHONE_NUMBER_ID &&
    process.env.WHATSAPP_TEMPLATE_NAME,
  );

// Sends the code with an approved WhatsApp "authentication" template (Cloud API).
// The code goes in the message body and in the copy-code button, as Meta requires for that template type.
// Nothing about the number or the code is logged. Any failure is reported as OTP_SEND_FAILED.
export async function sendWhatsappOtp(toE164, code) {
  const version = process.env.WHATSAPP_API_VERSION || 'v21.0';
  const res = await fetch(
    `https://graph.facebook.com/${version}/${process.env.WHATSAPP_PHONE_NUMBER_ID}/messages`,
    {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${process.env.WHATSAPP_TOKEN}`,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        messaging_product: 'whatsapp',
        to: toE164.replace(/^\+/, ''),
        type: 'template',
        template: {
          name: process.env.WHATSAPP_TEMPLATE_NAME,
          language: { code: process.env.WHATSAPP_TEMPLATE_LANG || 'en' },
          components: [
            { type: 'body', parameters: [{ type: 'text', text: code }] },
            {
              type: 'button',
              sub_type: 'url',
              index: '0',
              parameters: [{ type: 'text', text: code }],
            },
          ],
        },
      }),
      signal: AbortSignal.timeout(15000),
    },
  ).catch(() => null);
  if (!res?.ok) throw new AppError('OTP_SEND_FAILED', 502);
}
