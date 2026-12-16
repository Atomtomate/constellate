import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { api } from "../api/client";
import { isUnauthenticated, unwrap } from "../api/errors";
import { queryKeys } from "../api/queryKeys";
import { watchSessionExpiry } from "../api/sessionExpiry";

/** `unavailable` is any failure but a 401 while no session is known yet. */
type SessionStatus = "pending" | "signed-in" | "signed-out" | "unavailable";

/**
 * `GET /me`, and the one place the session is decided. An outage never reads as
 * `signed-out`, and a known session outlives a failed re-check, so a phone waking before its
 * network keeps its screen. Mount it once, in the signed-in layout: it also starts
 * `watchSessionExpiry` for the whole app.
 */
export function useSession() {
  const queryClient = useQueryClient();
  useEffect(() => watchSessionExpiry(queryClient), [queryClient]);

  const query = useQuery({
    queryKey: queryKeys.session,
    queryFn: async () => unwrap(await api.GET("/me")),
    retry: false,
  });
  const status: SessionStatus = isUnauthenticated(query.error)
    ? "signed-out"
    : query.data
      ? "signed-in"
      : query.isPending
        ? "pending"
        : "unavailable";
  return { status, error: query.error, refetch: query.refetch };
}
