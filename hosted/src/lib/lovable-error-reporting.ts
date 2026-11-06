/**
 * Optional preview exception forwarding is disabled. Exception messages, stacks,
 * arbitrary context and URLs can contain private financial records or identifiers.
 * Platform-injected telemetry is a separate deployment control to review.
 */
export function reportLovableError(error: unknown, context: Record<string, unknown> = {}) {
  void error;
  void context;
}
