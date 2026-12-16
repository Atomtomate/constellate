import { useQuery } from "@tanstack/react-query";

import { api } from "../api/client";
import { unwrap } from "../api/errors";
import type { Filters } from "../lib/filters";

/** What totals can be filtered by; there is no creator or item filter on a total. */
export type TotalsFilters = Pick<Filters, "service" | "kind" | "since" | "until">;

/** `GET /totals/periods`: days, weeks or months, ascending, as the API gives them. */
export function usePeriodTotals(bucket: "day" | "week" | "month", filters: TotalsFilters) {
  return useQuery({
    queryKey: ["totals", "periods", bucket, filters],
    queryFn: async () =>
      unwrap(await api.GET("/totals/periods", { params: { query: { bucket, ...filters } } })),
  });
}

/** `GET /totals/creators` or `/totals/items`: a ranking, in the order the API ranked it. */
export function useSubjectTotals(
  subject: "creators" | "items",
  sort: "time" | "plays",
  filters: TotalsFilters,
) {
  return useQuery({
    queryKey: ["totals", subject, sort, filters],
    queryFn: async () => {
      const params = { params: { query: { sort, ...filters } } };
      return unwrap(
        subject === "creators"
          ? await api.GET("/totals/creators", params)
          : await api.GET("/totals/items", params),
      );
    },
  });
}
