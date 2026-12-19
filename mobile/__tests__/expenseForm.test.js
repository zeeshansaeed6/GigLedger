const { emptyExpense, expenseToBody } = require('../src/utils/expenseForm');

const good = { ...emptyExpense(new Date(2026, 11, 22)), amountInr: '450' };

test('starts as fuel, dated today', () => {
  expect(emptyExpense(new Date(2026, 11, 22))).toEqual({ category: 'fuel', amountInr: '', spentOn: '2026-12-22', note: '' });
});

test('a good form becomes the API body, empty note becomes null', () => {
  expect(expenseToBody(good)).toEqual({ body: { category: 'fuel', amountInr: 450, spentOn: '2026-12-22', note: null } });
  expect(expenseToBody({ ...good, amountInr: '1,250.50', note: ' petrol ' }).body).toMatchObject({ amountInr: 1250.5, note: 'petrol' });
});

test('amount must be more than zero', () => {
  for (const amountInr of ['', '0', '-3', 'abc']) expect(expenseToBody({ ...good, amountInr }).errors).toEqual({ amountInr: 'amount' });
});

test('date and note are checked', () => {
  expect(expenseToBody({ ...good, spentOn: '22/12/2026' }).errors).toEqual({ spentOn: 'date' });
  expect(expenseToBody({ ...good, note: 'x'.repeat(201) }).errors).toEqual({ note: 'note' });
});
