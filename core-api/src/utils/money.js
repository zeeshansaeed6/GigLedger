// Money is summed in integer paise to avoid float drift, and returned as rupees with 2 decimals.
export const toPaise = (v) => Math.round(Number(v) * 100);
export const toInr = (paise) => paise / 100;
