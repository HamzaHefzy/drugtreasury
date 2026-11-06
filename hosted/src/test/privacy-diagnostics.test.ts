import { afterEach, describe, expect, it, vi } from 'vitest';
import { reportLovableError } from '@/lib/lovable-error-reporting';

const originalConsoleError = console.error;
afterEach(() => { console.error = originalConsoleError; vi.resetModules(); });

describe('Private diagnostic boundaries', () => {
  it('withholds exception messages, causes, raw objects and strings from the log sink', async () => {
    const sink = vi.fn();
    console.error = sink;
    const { describeError, consumeLastCapturedError } = await import('@/lib/error-capture');
    const sensitive = new Error('PRIVATE-PAYLOAD-SENTINEL', { cause: { token: 'PRIVATE-TOKEN-SENTINEL' } });
    console.error(sensitive, { source: 'PRIVATE-PAYLOAD-SENTINEL' }, 'PRIVATE-FILENAME-SENTINEL');
    expect(sink).toHaveBeenCalledWith('Application error (details withheld from logs)');
    expect(JSON.stringify(sink.mock.calls)).not.toMatch(/SENTINEL/);
    expect(describeError(sensitive)).not.toMatch(/SENTINEL/);
    expect(String(consumeLastCapturedError())).not.toMatch(/SENTINEL/);
  });
  it('does not forward private errors or context to optional preview telemetry', () => {
    const captureException = vi.fn();
    const runtimeHook = vi.fn();
    Object.assign(window, { __lovableEvents: { captureException }, __lovableReportRuntimeError: runtimeHook });
    reportLovableError(new Error('PRIVATE-PAYLOAD-SENTINEL'), { source: 'PRIVATE-FILENAME-SENTINEL' });
    expect(captureException).not.toHaveBeenCalled();
    expect(runtimeHook).not.toHaveBeenCalled();
    Reflect.deleteProperty(window, '__lovableEvents');
    Reflect.deleteProperty(window, '__lovableReportRuntimeError');
  });
});
