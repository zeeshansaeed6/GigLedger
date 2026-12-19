const en = require('../src/i18n/en.json');
const hi = require('../src/i18n/hi.json');
const te = require('../src/i18n/te.json');

const keys = (o, p = '') => Object.entries(o).flatMap(([k, v]) => (typeof v === 'object' ? keys(v, `${p}${k}.`) : [`${p}${k}`]));

test('Hindi and Telugu have exactly the same keys as English, none empty', () => {
  const base = keys(en).sort();
  expect(keys(hi).sort()).toEqual(base);
  expect(keys(te).sort()).toEqual(base);
  for (const lang of [hi, te]) {
    for (const k of base) expect(k.split('.').reduce((o, p) => o[p], lang).trim()).not.toBe('');
  }
});

test('every API error code the screens can show has a message', () => {
  for (const code of ['OTP_INVALID', 'OTP_LOCKED', 'OTP_RATE_LIMITED', 'OTP_RESEND_TOO_SOON', 'OTP_SEND_FAILED', 'INVALID_DESTINATION', 'NETWORK_ERROR', 'UNKNOWN_ERROR']) {
    expect(en.errors[code]).toBeTruthy();
  }
});
