import { parseItemId, type ItemState } from "../contracts/types";
import { archiveFeatureItem } from "../features/example/public";
import { createAsyncScope } from "../primitives/async-scope";

export function mountClientSummary(rawId: unknown, title: string): { label: string; dispose: () => void } {
  const scope = createAsyncScope();
  const initial: ItemState = { kind: "draft", id: parseItemId(rawId), title };
  const result = archiveFeatureItem(initial, "user-requested");
  return { label: result.label, dispose: () => { scope.dispose(); } };
}
