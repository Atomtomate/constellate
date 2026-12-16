import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { api } from "../api/client";
import { isUnauthenticated, unwrap } from "../api/errors";
import { queryKeys } from "../api/queryKeys";
import { watchSessionExpiry } from "../api/sessionExpiry";

/** What the rest of the client needs to know about the session; `unavailable` is any failure but 401. */
type SessionStatus = "pending" | "signed-in" | "signed-out" | "unavailable";

/**
 * `GET /me`, and the one place the session is decided. An outage is `unavailable`, never
 * `signed-out`, so it cannot bounce a signed-in owner to the form. Mount it once, in the
 * signed-in layout: it also starts `watchSessionExpiry` for the whole app.
 */
export function useSession() {
  const queryClient = useQueryClient();
  useEffect(() => watchSessionExpiry(queryClient), [queryClient]);

  const query = useQuery({
    queryKey: queryKeys.session,
    queryFn: async () => unwrap(await api.GET("/me")),
    retry: false,
  });
  const status: SessionStatus = query.isPending
    ? "pending"
    : query.isSuccess
      ? "signed-in"
      : isUnauthenticated(query.error)
        ? "signed-out"
        : "unavailable";
  return { status, error: query.error, refetch: query.refetch };
}
