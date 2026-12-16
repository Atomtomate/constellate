/**
 * Consecutive runs of one `local_date`, in the order given: the API's order is the timeline's,
 * so nothing is sorted here. Taken over every page flattened, so a day that spans two pages
 * gets one heading.
 */
export function groupByDay<T extends { local_date: string }>(
  events: readonly T[],
): { date: string; events: T[] }[] {
  const days: { date: string; events: T[] }[] = [];
  for (const event of events) {
    const last = days.at(-1);
    if (last?.date === event.local_date) last.events.push(event);
    else days.push({ date: event.local_date, events: [event] });
  }
  return days;
}
