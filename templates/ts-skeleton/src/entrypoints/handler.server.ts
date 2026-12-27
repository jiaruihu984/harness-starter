import { parseItemId, type ItemState } from "../contracts/types";
import { archiveFeatureItem } from "../features/example/public";

export function handleServerArchive(rawId: unknown, title: string, reason: string): ItemState {
  const initial: ItemState = { kind: "draft", id: parseItemId(rawId), title };
  return archiveFeatureItem(initial, reason).next;
}
