import { AppError } from '../utils/errors.js';

export const notFound = (_req, res) =>
  res.status(404).json({ error: { code: 'NOT_FOUND', message: 'Not found', details: {} } });

// eslint-disable-next-line no-unused-vars
export const errorHandler = (err, _req, res, _next) => {
  const known = err instanceof AppError;
  res.status(known ? err.status : 500).json({
    error: {
      code: known ? err.code : 'INTERNAL_ERROR',
      message: known ? err.message : 'Something went wrong',
      details: known ? err.details : {},
    },
  });
};
