export interface SerializedStore<T> {
  read(): Promise<T>;
  update(mutator: (current: T) => T): Promise<T>;
}

export function createSerializedStore<T>(
  load: () => Promise<T>,
  persist: (next: T) => Promise<void>,
): SerializedStore<T> {
  let chain: Promise<unknown> = Promise.resolve();

  return {
    read(): Promise<T> {
      const next = chain.then(() => load());
      chain = next.catch(() => {});
      return next;
    },
    update(mutator: (current: T) => T): Promise<T> {
      const next = chain.then(async () => {
        const current = await load();
        const updated = mutator(current);
        await persist(updated);
        return updated;
      });
      chain = next.catch(() => {});
      return next;
    },
  };
}
