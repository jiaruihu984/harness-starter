import { assertNever, type ItemState } from "../contracts/types";

export function describeItemState(state: ItemState): string {
  switch (state.kind) {
    case "draft":
      return `Draft: ${state.title}`;
    case "published":
      return `Published (${state.publishedAtIso}): ${state.title}`;
    case "archived":
      return `Archived: ${state.reason}`;
    default:
      return assertNever(state);
  }
}

export function archiveItem(state: ItemState, reason: string): ItemState {
  if (state.kind === "archived") {
    return state;
  }
  return { kind: "archived", id: state.id, reason: reason.trim() || "unspecified" };
}
