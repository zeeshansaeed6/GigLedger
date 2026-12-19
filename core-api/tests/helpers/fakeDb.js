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
  const table = (name, defaults = () => ({})) => ({
    create: async ({ data }) => {
      const row = { id: crypto.randomUUID(), createdAt: new Date(), ...defaults(), ...data };
      t[name].push(row);
      return row;
    },
    findUnique: async ({ where }) => t[name].find((r) => match(r, where)) ?? null,
    findFirst: async ({ where, orderBy }) => {
      const rows = t[name].filter((r) => match(r, where));
      if (orderBy?.createdAt === 'desc') rows.sort((a, b) => b.createdAt - a.createdAt);
      return rows[0] ?? null;
    },
    count: async ({ where }) => t[name].filter((r) => match(r, where)).length,
    update: async ({ where, data }) => {
      const row = t[name].find((r) => match(r, where));
      for (const [k, v] of Object.entries(data)) row[k] = v?.increment ? row[k] + v.increment : v;
      return row;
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
