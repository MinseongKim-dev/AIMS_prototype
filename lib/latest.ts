// Tickets for work that finishes later: each new ticket makes the earlier ones stale.
export function createLatest() {
  let current = 0;
  return () => {
    const mine = ++current;
    return () => mine === current;
  };
}
