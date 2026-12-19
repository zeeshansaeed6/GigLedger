import { toDay } from './dates';

export const INCIDENT_TYPES = ['deactivation', 'payout_dispute', 'other'];

export const emptyIncident = (now = new Date()) => ({ platform: '', type: 'deactivation', occurredOn: toDay(now), reasonStated: '' });

// Returns { body } ready for the API, or { errors } keyed by field.
export function incidentToBody(f) {
  const errors = {};
  if (!f.platform) errors.platform = 'required';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(f.occurredOn) || Number.isNaN(Date.parse(f.occurredOn))) errors.occurredOn = 'date';
  if (f.reasonStated.length > 1000) errors.reasonStated = 'long';
  if (Object.keys(errors).length) return { errors };
  const reason = f.reasonStated.trim();
  return { body: { platform: f.platform, type: f.type, occurredOn: f.occurredOn, ...(reason && { reasonStated: reason }) } };
}

// What the worker shares: the subject line, a blank line, then the letter.
export const shareText = (subject, body) => (subject ? `${subject}\n\n${body}` : body);
