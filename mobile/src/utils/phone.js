// Indian mobile number as +91XXXXXXXXXX, or null. Accepts spaces, dashes, a leading 0, 91 or +91.
// Same rule as the server (starts 6-9, ten digits).
export function toIndianMobile(raw) {
  const digits = raw.replace(/[\s-]/g, '').replace(/^(\+91|91(?=\d{10}$)|0)/, '');
  return /^[6-9]\d{9}$/.test(digits) ? `+91${digits}` : null;
}
