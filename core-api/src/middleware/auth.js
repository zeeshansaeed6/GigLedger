import jwt from 'jsonwebtoken';
import { AppError } from '../utils/errors.js';

// The user id always comes from the verified token, never from the request body.
export const requireAuth = (req, _res, next) => {
  const token = req.headers.authorization?.match(/^Bearer (.+)$/)?.[1];
  try {
    const claims = jwt.verify(token, process.env.JWT_PUBLIC_KEY.replace(/\\n/g, '\n'), {
      algorithms: ['RS256'],
      audience: 'api',
    });
    req.userId = claims.sub;
    next();
  } catch {
    next(new AppError('UNAUTHORIZED', 401));
  }
};
