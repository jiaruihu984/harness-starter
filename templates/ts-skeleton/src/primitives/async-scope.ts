export interface DisposableScope {
  readonly signal: AbortSignal;
  readonly isDisposed: () => boolean;
  setInterval(fn: () => void, ms: number): () => void;
  setTimeout(fn: () => void, ms: number): () => void;
  dispose(): void;
}

export function createAsyncScope(): DisposableScope {
  const controller = new AbortController();
  const cleanups = new Set<() => void>();
  let disposed = false;

  const isDisposed = (): boolean => disposed || controller.signal.aborted;

  return {
    signal: controller.signal,
    isDisposed,
    setInterval(fn: () => void, ms: number): () => void {
      if (isDisposed()) return () => {};
      const id = globalThis.setInterval(() => {
        if (!isDisposed()) fn();
      }, ms);
      const stop = (): void => {
        globalThis.clearInterval(id);
        cleanups.delete(stop);
      };
      cleanups.add(stop);
      return stop;
    },
    setTimeout(fn: () => void, ms: number): () => void {
      if (isDisposed()) return () => {};
      const id = globalThis.setTimeout(() => {
        cleanups.delete(stop);
        if (!isDisposed()) fn();
      }, ms);
      const stop = (): void => {
        globalThis.clearTimeout(id);
        cleanups.delete(stop);
      };
      cleanups.add(stop);
      return stop;
    },
    dispose(): void {
      if (disposed) return;
      disposed = true;
      controller.abort();
      for (const stop of Array.from(cleanups)) {
        stop();
      }
      cleanups.clear();
    },
  };
}
