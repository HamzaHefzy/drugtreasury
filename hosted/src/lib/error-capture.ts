// Application-owned diagnostics must not serialize uploaded records, filenames,
// tokens, request objects, exception messages/stacks, or nested causes.
let lastCapturedError: { error: string; at: number } | undefined;
const TTL_MS = 5_000;

export function describeError(error: unknown): string {
  if (error instanceof Response) return `Application request failed (HTTP ${error.status})`;
  return 'Application error (details withheld from logs)';
}

function record(error: unknown) {
  lastCapturedError = { error: describeError(error), at: Date.now() };
}

const originalConsoleError = console.error.bind(console);
console.error = (...args: unknown[]) => {
  // Even strings/plain objects can contain private source data from dependencies.
  record(args[0]);
  originalConsoleError('Application error (details withheld from logs)');
};

if (typeof globalThis.addEventListener === 'function') {
  globalThis.addEventListener('error', () => record(undefined));
  globalThis.addEventListener('unhandledrejection', () => record(undefined));
}

export function consumeLastCapturedError(): unknown {
  if (!lastCapturedError) return undefined;
  const captured = lastCapturedError;
  lastCapturedError = undefined;
  return Date.now() - captured.at > TTL_MS ? undefined : captured.error;
}
