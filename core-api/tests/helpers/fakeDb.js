import crypto from 'node:crypto';

// Minimal in-memory stand-in for the Prisma calls used by the routes.
export const makeFakeDb = () => {
  const t = { otpChallenge: [], user: [], device: [], refreshToken: [], earning: [], expense: [], capture: [], incident: [] };
  const cond = (val, v) => {
    if (v === null) return val == null;
    if (v instanceof Date || typeof v !== 'object') return val?.valueOf() === v?.valueOf();
    return (
      (!('lt' in v) || (val != null && val < v.lt)) && // SQL: null never matches
      (!('in' in v) || v.in.includes(val)) &&
      (!('gte' in v) || val >= v.gte) &&
      (!('lte' in v) || val <= v.lte) &&
      (!('not' in v) || (v.not === null ? val != null : val !== v.not))
    );
  };
  const match = (row, { OR, ...where } = {}) =>
    (!OR || OR.some((w) => match(row, w))) && Object.entries(where).every(([k, v]) => cond(row[k], v));
  const pick = (row, select) =>
    row && select ? Object.fromEntries(Object.keys(select).map((k) => [k, row[k]])) : row;
  const sorted = (rows, orderBy = []) =>
    [...rows].sort((a, b) => {
      for (const o of [].concat(orderBy)) {
        const [k, dir] = Object.entries(o)[0];
        if (a[k] === b[k]) continue;
        return (a[k] > b[k] ? 1 : -1) * (dir === 'desc' ? -1 : 1);
      }
      return 0;
    });
  const table = (name, defaults = () => ({}), unique = null) => ({
    create: async ({ data }) => {
      const row = { id: crypto.randomUUID(), createdAt: new Date(), ...defaults(), ...data };
      if (unique && t[name].some((r) => unique.every((k) => cond(r[k], row[k])))) {
        throw Object.assign(new Error('unique'), { code: 'P2002' });
      }
      t[name].push(row);
      return row;
    },
    findUnique: async ({ where }) => t[name].find((r) => match(r, where)) ?? null,
    findFirst: async ({ where, orderBy, select }) =>
      pick(sorted(t[name].filter((r) => match(r, where)), orderBy)[0], select) ?? null,
    findMany: async ({ where, orderBy, take, cursor, skip = 0 }) => {
      let rows = sorted(t[name].filter((r) => match(r, where)), orderBy);
      if (cursor) rows = rows.slice(rows.findIndex((r) => r.id === cursor.id) + skip);
      return rows.slice(0, take);
    },
    count: async ({ where }) => t[name].filter((r) => match(r, where)).length,
    update: async ({ where, data, select }) => {
      const row = t[name].find((r) => match(r, where));
      for (const [k, v] of Object.entries(data)) row[k] = v?.increment ? row[k] + v.increment : v;
      return pick(row, select);
    },
    updateMany: async ({ where, data }) => {
      const rows = t[name].filter((r) => match(r, where));
      rows.forEach((r) => Object.assign(r, data));
      return { count: rows.length };
    },
    deleteMany: async ({ where }) => {
      const rows = t[name].filter((r) => match(r, where));
      t[name] = t[name].filter((r) => !rows.includes(r));
      return { count: rows.length };
    },
  });
  const fake = {
    t,
    db: {
      $transaction: async (ops) => Promise.all(ops),
      otpChallenge: table('otpChallenge', () => ({ attempts: 0, consumedAt: null })),
      user: table('user', () => ({ language: 'en', poolOptIn: false, deletedAt: null })),
      device: table('device'),
      refreshToken: table('refreshToken'),
      earning: table('earning', () => ({}), ['userId', 'platform', 'periodType', 'dateFrom', 'dateTo']),
      expense: table('expense'),
      capture: table('capture'),
      incident: table('incident', () => ({ status: 'open', evidenceUrls: [] })),
    },
    reset: () => Object.keys(t).forEach((k) => (t[k] = [])),
  };
  return fake;
};
