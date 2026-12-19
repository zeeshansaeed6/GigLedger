// Shared error type: {"error":{"code","message","details"}}
export class AppError extends Error {
  constructor(code, status = 400, details = {}) {
    super(code);
    this.code = code;
    this.status = status;
    this.details = details;
  }
}
