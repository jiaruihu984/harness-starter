import type { ItemState } from "../../contracts/types";
import { buildArchiveSummary } from "./internal/compute";

export function archiveFeatureItem(state: ItemState, reason: string): { next: ItemState; label: string } {
  return buildArchiveSummary(state, reason);
}
