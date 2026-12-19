import { AppError } from '../utils/errors.js';

// Never echo submitted values: only location and message of each issue.
// source "query" puts the result on req.valid (Express 5 makes req.query read-only).
export const validate =
  (schema, source = 'body') =>
  (req, _res, next) => {
    const parsed = schema.safeParse(req[source]);
    if (!parsed.success) {
      const errors = parsed.error.issues.map((i) => ({ path: i.path.join('.'), message: i.message }));
      return next(new AppError('VALIDATION_ERROR', 422, { errors }));
    }
    if (source === 'body') req.body = parsed.data;
    else req.valid = parsed.data;
    next();
  };
