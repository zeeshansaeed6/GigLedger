const { toIndianMobile } = require('../src/utils/phone');

test('accepts the ways people type an Indian mobile number', () => {
  for (const raw of ['9876543210', '98765 43210', '98765-43210', '09876543210', '+91 98765 43210', '919876543210']) {
    expect(toIndianMobile(raw)).toBe('+919876543210');
  }
  expect(toIndianMobile('9123456789')).toBe('+919123456789'); // starts with 91 but is a plain number
});

test('rejects foreign, short, long and non-mobile numbers', () => {
  for (const raw of ['', '12345', '5876543210', '+14155550123', '98765432101', 'abcdefghij']) {
    expect(toIndianMobile(raw)).toBeNull();
  }
});
