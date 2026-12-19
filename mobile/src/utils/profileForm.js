// Text fields the worker can edit. Empty text is sent as null so the server clears it.
export const profileToForm = (me) => ({ name: me?.name ?? '', city: me?.city ?? '', areaCode: me?.areaCode ?? '' });

export function profileToPatch(f) {
  const clean = (s) => {
    const v = s.trim();
    return v === '' ? null : v;
  };
  return { name: clean(f.name), city: clean(f.city), areaCode: clean(f.areaCode) };
}
