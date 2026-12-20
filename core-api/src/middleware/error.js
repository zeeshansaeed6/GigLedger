import { AppError } from '../utils/errors.js';

export const notFound = (_req, res) =>
  res.status(404).json({ error: { code: 'NOT_FOUND', message: 'Not found', details: {} } });

// Body-parser problems are the client's fault: answer 400 or 413, not 500.
const BODY_ERRORS = {
  'entity.parse.failed': ['INVALID_JSON', 400],
  'entity.too.large': ['PAYLOAD_TOO_LARGE', 413],
};

// eslint-disable-next-line no-unused-vars
export const errorHandler = (err, req, res, _next) => {
  const known = err instanceof AppError;
  const [bodyCode, bodyStatus] = BODY_ERRORS[err?.type] ?? [];
  const code = known ? err.code : (bodyCode ?? 'INTERNAL_ERROR');
  const status = known ? err.status : (bodyStatus ?? 500);
  // Unexpected failures are logged by name and code only: library messages can contain user data.
  if (status === 500) req.log?.error({ errName: err?.name, errCode: err?.code }, 'unhandled error');
  res.status(status).json({
    error: {
      code,
      message: known ? err.message : status === 500 ? 'Something went wrong' : code,
      details: known ? err.details : {},
    },
  });
};
