const { profileToForm, profileToPatch } = require('../src/utils/profileForm');

test('missing profile values become empty text', () => {
  expect(profileToForm({ name: null, city: 'Hyderabad' })).toEqual({ name: '', city: 'Hyderabad', areaCode: '' });
  expect(profileToForm(null)).toEqual({ name: '', city: '', areaCode: '' });
});

test('text is trimmed and blanks are sent as null', () => {
  expect(profileToPatch({ name: '  Ravi ', city: '', areaCode: '   ' })).toEqual({ name: 'Ravi', city: null, areaCode: null });
});
