import type { components } from "../api/schema";

export type ItemKind = components["schemas"]["ItemKind"];

/** The filters both lists share, under the names the API gives them. */
export type Filters = {
  service?: string;
  kind?: ItemKind;
  since?: string;
  until?: string;
  creator_id?: string;
  item_id?: string;
};

/**
 * The services M1 has, for the filter. The contract's service is an open string, so a row
 * of any other service shows its own name (`serviceName`) rather than being dropped.
 */
export const SERVICES: ReadonlyMap<string, string> = new Map([
  ["spotify", "Spotify"],
  ["youtube", "YouTube"],
]);

/** Keyed by the contract's enum, so a new kind fails `tsc` here instead of going unlabelled. */
export const KINDS: Record<ItemKind, string> = {
  track: "Track",
  episode: "Episode",
  chapter: "Chapter",
  video: "Video",
};

export const serviceName = (service: string): string => SERVICES.get(service) ?? service;

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** The date if it is one the API takes: a real day from 1900 to 2999. */
export function realDate(value: string | null): string | undefined {
  if (value === null || !/^(19|2\d)\d{2}-\d{2}-\d{2}$/.test(value)) return undefined;
  const [year, month, day] = value.split("-").map(Number);
  const date = new Date(Date.UTC(year, month - 1, day));
  return date.getUTCMonth() === month - 1 && date.getUTCDate() === day ? value : undefined;
}

/**
 * The filters a URL holds. The URL is untyped input: a value that is not a known service or
 * kind, a real date or an id is dropped, as if absent, rather than sent to be refused.
 */
export function parseFilters(params: URLSearchParams): Filters {
  const filters: Filters = {};
  const service = params.get("service");
  const kind = params.get("kind");
  const since = realDate(params.get("since"));
  const until = realDate(params.get("until"));
  const creator = params.get("creator_id");
  const item = params.get("item_id");
  if (service !== null && SERVICES.has(service)) filters.service = service;
  if (kind !== null && Object.hasOwn(KINDS, kind)) filters.kind = kind as ItemKind;
  if (since) filters.since = since;
  if (until) filters.until = until;
  if (creator !== null && UUID.test(creator)) filters.creator_id = creator;
  if (item !== null && UUID.test(item)) filters.item_id = item;
  return filters;
}

const ORDER = ["service", "kind", "since", "until", "creator_id", "item_id"] as const;

/** The filters in force as a query string, in one order, so a link and the URL agree. */
export function toSearch(filters: Filters): URLSearchParams {
  const params = new URLSearchParams();
  for (const key of ORDER) {
    const value = filters[key];
    if (value !== undefined) params.set(key, value);
  }
  return params;
}
