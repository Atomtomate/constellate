import type { components } from "../api/schema";

type Basis = Pick<
  components["schemas"]["EventOut"],
  "duration_basis" | "duration_ms" | "length_ms"
>;

/** The UI is English; one locale, so no screen picks its own. */
const LOCALE = "en-GB";

const pad = (n: number) => String(n).padStart(2, "0");

/**
 * Clock time of an instant in the zone the API names. Never the browser's zone: the owner
 * travels, and the API's `local_date` was cut in the configured one.
 */
export function formatClock(instant: string, timeZone: string): string {
  return new Intl.DateTimeFormat(LOCALE, {
    timeZone,
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(instant));
}

/** Day and clock time in the API's zone, for "last success" and the like. */
export function formatDateTime(instant: string, timeZone: string): string {
  return new Intl.DateTimeFormat(LOCALE, {
    timeZone,
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).format(new Date(instant));
}

/**
 * A local date (`2026-10-05`) has no zone, so its parts are formatted in UTC. Going through
 * `new Date("2026-10-05")` is UTC midnight, which west of Greenwich is the day before.
 */
function formatLocalDate(date: string, options: Intl.DateTimeFormatOptions): string {
  const [year, month, day] = date.split("-").map(Number);
  return new Intl.DateTimeFormat(LOCALE, { ...options, timeZone: "UTC" }).format(
    new Date(Date.UTC(year, month - 1, day)),
  );
}

/** A timeline day heading. */
export function formatDay(localDate: string): string {
  return formatLocalDate(localDate, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/** The label of a totals bucket from its first day. */
export function formatPeriod(start: string, bucket: "day" | "week" | "month"): string {
  switch (bucket) {
    case "day":
      return formatDay(start);
    case "week":
      return `Week of ${formatDay(start)}`;
    case "month":
      return formatLocalDate(start, { month: "long", year: "numeric" });
  }
}

/** `3:12`, or `1:02:03` from an hour up; rounded to the second before it is split. */
export function formatSpan(ms: number): string {
  const total = Math.round(ms / 1000);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  return hours > 0 ? `${hours}:${pad(minutes)}:${pad(seconds)}` : `${minutes}:${pad(seconds)}`;
}

/**
 * What an event says about how long it lasted, by its basis: measured time as is, an
 * estimate as "about", an upper bound as "up to". The switch is exhaustive, so a fourth
 * basis fails `tsc` here rather than showing a wrong number.
 */
export function durationLabel(event: Basis): string {
  const unknown = "length unknown";
  switch (event.duration_basis) {
    case "measured":
      return event.duration_ms === null ? unknown : formatSpan(event.duration_ms);
    case "to_end":
      return event.length_ms === null ? unknown : `about ${formatSpan(event.length_ms)}`;
    case "start_only":
      return event.length_ms === null ? unknown : `up to ${formatSpan(event.length_ms)}`;
    default: {
      const unreachable: never = event.duration_basis;
      return unreachable;
    }
  }
}

/** How long ago an instant was, coarsely; `now` is passed in so a test needs no clock. */
export function formatAge(instant: string, now: number): string {
  const minutes = Math.floor((now - Date.parse(instant)) / 60_000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.floor(minutes / 60);
  return hours < 48 ? `${hours} h ago` : `${Math.floor(hours / 24)} days ago`;
}
