const { emptyIncident, incidentToBody, shareText } = require('../src/utils/incidentForm');

const good = { ...emptyIncident(new Date(2026, 11, 22)), platform: 'swiggy' };

test('starts as a deactivation dated today', () => {
  expect(emptyIncident(new Date(2026, 11, 22))).toEqual({ platform: '', type: 'deactivation', occurredOn: '2026-12-22', reasonStated: '' });
});

test('builds the API body and leaves out an empty reason', () => {
  expect(incidentToBody(good)).toEqual({ body: { platform: 'swiggy', type: 'deactivation', occurredOn: '2026-12-22' } });
  expect(incidentToBody({ ...good, reasonStated: ' low rating ' }).body.reasonStated).toBe('low rating');
});

test('checks platform, date and reason length', () => {
  expect(incidentToBody({ ...good, platform: '', occurredOn: '22-12-2026' }).errors).toEqual({ platform: 'required', occurredOn: 'date' });
  expect(incidentToBody({ ...good, reasonStated: 'x'.repeat(1001) }).errors).toEqual({ reasonStated: 'long' });
});

test('share text puts the subject above the letter', () => {
  expect(shareText('Review my account', 'Dear team')).toBe('Review my account\n\nDear team');
  expect(shareText('', 'Dear team')).toBe('Dear team');
});
