import { app } from './app.js';
import { env } from './config/env.js';

app.listen(env.PORT, () => console.log(`core-api listening on :${env.PORT}`));
