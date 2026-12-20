// Tokens and cookies never reach the logs.
export const httpLogOptions = {
  redact: ['req.headers.authorization', 'req.headers.cookie', 'res.headers["set-cookie"]'],
};
