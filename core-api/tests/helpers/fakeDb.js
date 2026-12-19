import crypto from 'node:crypto';

// Minimal in-memory stand-in for the Prisma calls used by auth.
export const makeFakeDb = () => {
  const t = { otpChallenge: [], user: [], refreshToken: [] };
  const match = (row, where = {}) =>
    Object.entries(where).every(([k, v]) => {
      if (v && typeof v === 'object' && !(v instanceof Date)) {
        if ('gte' in v) return row[k] >= v.gte;
        return true;
      }
      return row[k] === v || (v === null && row[k] == null);
    });
  const pick = (row, select) =>
    row && select ? Object.fromEntries(Object.keys(select).map((k) => [k, row[k]])) : row;
  const table = (name, defaults = () => ({})) => ({
    create: async ({ data }) => {
      const row = { id: crypto.randomUUID(), createdAt: new Date(), ...defaults(), ...data };
      t[name].push(row);
      return row;
    },
    findUnique: async ({ where }) => t[name].find((r) => match(r, where)) ?? null,
    findFirst: async ({ where, orderBy, select }) => {
      const rows = t[name].filter((r) => match(r, where));
      if (orderBy?.createdAt === 'desc') rows.sort((a, b) => b.createdAt - a.createdAt);
      return pick(rows[0], select) ?? null;
    },
    count: async ({ where }) => t[name].filter((r) => match(r, where)).length,
    updateMany: async ({ where, data }) => {
      const rows = t[name].filter((r) => match(r, where));
      rows.forEach((r) => Object.assign(r, data));
      return { count: rows.length };
    },
    update: async ({ where, data, select }) => {
      const row = t[name].find((r) => match(r, where));
      for (const [k, v] of Object.entries(data)) row[k] = v?.increment ? row[k] + v.increment : v;
      return pick(row, select);
    },
  });
  return {
    t,
    db: {
      otpChallenge: table('otpChallenge', () => ({ attempts: 0, consumedAt: null })),
      user: table('user', () => ({ language: 'en', poolOptIn: false, deletedAt: null })),
      refreshToken: table('refreshToken'),
    },
  };
};
