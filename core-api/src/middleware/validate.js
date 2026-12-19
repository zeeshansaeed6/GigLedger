import { AppError } from '../utils/errors.js';

// Never echo submitted values: only location and message of each issue.
export const validate = (schema) => (req, _res, next) => {
  const parsed = schema.safeParse(req.body);
  if (!parsed.success) {
    const errors = parsed.error.issues.map((i) => ({ path: i.path.join('.'), message: i.message }));
    return next(new AppError('VALIDATION_ERROR', 422, { errors }));
  }
  req.body = parsed.data;
  next();
};
