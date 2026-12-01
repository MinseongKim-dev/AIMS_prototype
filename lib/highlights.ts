// The backend lists the words it tried to emphasize. When it applied no guidance, none were emphasized.
export function shownHighlights(r: { highlights?: string[]; cfg_applied?: boolean }): string[] {
  return r.cfg_applied === false ? [] : r.highlights ?? [];
}
