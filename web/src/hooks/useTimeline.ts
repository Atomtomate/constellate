import { useInfiniteQuery } from "@tanstack/react-query";

import { api } from "../api/client";
import { unwrap } from "../api/errors";
import type { Filters } from "../lib/filters";

/**
 * `GET /events`, a page at a time. The cursor goes back exactly as received; a new filter is a
 * new key, so it starts again from the newest page.
 */
export function useTimeline(filters: Filters) {
  return useInfiniteQuery({
    queryKey: ["timeline", filters],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) =>
      unwrap(await api.GET("/events", { params: { query: { ...filters, cursor: pageParam } } })),
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
}
