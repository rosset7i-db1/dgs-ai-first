// Logger central do projeto (pino). O AGENTS.md proíbe console.log.
// Localização conforme Anexo C: /src/shared/logger.ts
import pino from 'pino';

export const logger = pino({
  level: process.env.LOG_LEVEL ?? 'info',
});
