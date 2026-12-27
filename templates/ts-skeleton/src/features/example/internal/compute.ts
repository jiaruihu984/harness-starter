import type { ItemState } from "../../../contracts/types";
import { archiveItem, describeItemState } from "../../../domain/policy.pure";

export function buildArchiveSummary(state: ItemState, reason: string): { next: ItemState; label: string } {
  const next = archiveItem(state, reason);
  return { next, label: describeItemState(next) };
}
