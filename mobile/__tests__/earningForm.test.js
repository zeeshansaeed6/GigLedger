const { draftToForm, formToBody } = require('../src/utils/earningForm');

const draft = { platform: 'swiggy', periodType: 'daily', dateFrom: '2026-12-22', dateTo: '2026-12-22', amountInr: 1180.5, trips: 21, onlineHours: null, incentivesInr: 150 };

test('draft becomes editable text, missing values stay empty', () => {
  const f = draftToForm(draft);
  expect(f).toMatchObject({ platform: 'swiggy', amountInr: '1180.5', trips: '21', onlineHours: '', incentivesInr: '150' });
});

test('no draft gives a manual form dated today', () => {
  const f = draftToForm(null, new Date(2026, 11, 22));
  expect(f).toMatchObject({ platform: '', periodType: 'daily', dateFrom: '2026-12-22', dateTo: '2026-12-22', amountInr: '' });
});

test('a good form becomes the API body, blanks become null', () => {
  expect(formToBody(draftToForm(draft))).toEqual({
    body: { platform: 'swiggy', periodType: 'daily', dateFrom: '2026-12-22', dateTo: '2026-12-22', amountInr: 1180.5, trips: 21, onlineHours: null, incentivesInr: 150 },
  });
});

test('accepts commas in amounts', () => {
  expect(formToBody({ ...draftToForm(draft), amountInr: '1,180.50' }).body.amountInr).toBe(1180.5);
});

test('reports each bad field', () => {
  const f = { ...draftToForm(draft), platform: '', dateFrom: '22-12-2026', dateTo: '2026-12-01', amountInr: 'abc', trips: '2.5', onlineHours: '800' };
  expect(formToBody(f).errors).toEqual({ platform: 'required', dateFrom: 'date', amountInr: 'amount', trips: 'whole', onlineHours: 'hours' });
  expect(formToBody({ ...draftToForm(draft), dateFrom: '2026-12-22', dateTo: '2026-12-01' }).errors).toEqual({ dateTo: 'order' });
});

test('impossible and future dates are rejected', () => {
  const at = (day) => formToBody({ ...draftToForm(draft), dateFrom: day, dateTo: day }).errors;
  expect(at('2026-02-31')).toEqual({ dateFrom: 'date', dateTo: 'date' });
  expect(at('2099-01-01')).toEqual({ dateFrom: 'future', dateTo: 'future' });
});

test('amount is required and cannot be negative', () => {
  expect(formToBody({ ...draftToForm(draft), amountInr: '' }).errors.amountInr).toBe('amount');
  expect(formToBody({ ...draftToForm(draft), amountInr: '-5' }).errors.amountInr).toBe('amount');
});
