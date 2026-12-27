/**
 * Starter Adversarial Test Template: Async Scope, Mid-Await Switch, Unmount & Retry (INV-06).
 *
 * Copy into your frontend test suite (Vitest / Jest) and wire your controller/store/modal.
 * Enforces the 4 mandatory fault-injection checks for every async UI flow:
 *   1. Account switch mid-`await` drops stale results and triggers 0 notices/mutations.
 *   2. View unmount mid-`await` still releases session-scoped shared locks (`answering`/`sending`).
 *   3. Transient 5xx failure preserves confirmation tickets so user Retry succeeds cleanly.
 *   4. Node 20+ `AggregateError` (ECONNREFUSED on localhost) classifies as `beforeSend = true`.
 */

export class DisposableScope {
  private readonly ac = new AbortController();
  private readonly cleanups = new Set<() => void>();

  get signal(): AbortSignal { return this.ac.signal; }
  get disposed(): boolean { return this.ac.signal.aborted; }

  onDispose(fn: () => void): () => void {
    if (this.disposed) { fn(); return () => {}; }
    this.cleanups.add(fn);
    return () => { this.cleanups.delete(fn); };
  }

  guard<T extends unknown[]>(fn: (...args: T) => void): (...args: T) => void {
    return (...args: T) => { if (!this.disposed) fn(...args); };
  }

  dispose(): void {
    if (this.disposed) return;
    this.ac.abort();
    for (const fn of [...this.cleanups]) fn();
    this.cleanups.clear();
  }
}

export function isBeforeSendOffline(reason: unknown): boolean {
  if (typeof AggregateError !== "undefined" && reason instanceof AggregateError && reason.errors.length > 0) {
    return reason.errors.every(isBeforeSendOffline);
  }
  const err = reason as { syscall?: string; code?: string } | undefined;
  return (err?.syscall === "connect" && err?.code === "ECONNREFUSED")
    || (err?.syscall === "getaddrinfo" && ["EAI_AGAIN", "ENOTFOUND"].includes(err?.code ?? ""));
}
