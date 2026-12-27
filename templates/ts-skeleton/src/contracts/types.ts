export type TenantId = string & { readonly __brand: "TenantId" };
export type ItemId = string & { readonly __brand: "ItemId" };

export type ItemState =
  | { readonly kind: "draft"; readonly id: ItemId; readonly title: string }
  | { readonly kind: "published"; readonly id: ItemId; readonly title: string; readonly publishedAtIso: string }
  | { readonly kind: "archived"; readonly id: ItemId; readonly reason: string };

export function parseTenantId(raw: unknown): TenantId {
  if (typeof raw !== "string" || raw.trim().length === 0 || /[\\/]/.test(raw)) {
    throw new Error("Invalid TenantId");
  }
  return raw.trim() as TenantId;
}

export function parseItemId(raw: unknown): ItemId {
  if (typeof raw !== "string" || raw.trim().length === 0 || /[\\/]/.test(raw)) {
    throw new Error("Invalid ItemId");
  }
  return raw.trim() as ItemId;
}

export function assertNever(value: never): never {
  throw new Error(`Unhandled discriminated union variant: ${String(value)}`);
}
