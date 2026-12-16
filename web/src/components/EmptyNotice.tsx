/** Nothing to list: a fresh install says so plainly, a filtered list says the filters did it. */
export function EmptyNotice({ filtered }: { filtered: boolean }) {
  return <p>{filtered ? "No plays match these filters." : "No plays have been recorded yet."}</p>;
}
