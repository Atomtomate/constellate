import type { QueryClient } from "@tanstack/react-query";

import { isUnauthenticated } from "./errors";
import { queryKeys } from "./queryKeys";

/**
 * Ends the session wherever the API says it has ended. Another query failing
 * `unauthenticated` invalidates the session query, which asks `GET /me` and so settles it;
 * the session query failing so removes every other query, so nothing from the finished
 * session shows after the next sign-in. The two never feed each other: the second branch
 * does not invalidate, which is what stops a loop. A mutation is not a query, so a wrong
 * password at sign-in never reaches here. Returns the unsubscribe.
 */
export function watchSessionExpiry(queryClient: QueryClient): () => void {
  return queryClient.getQueryCache().subscribe((event) => {
    if (event.type !== "updated" || event.action.type !== "error") return;
    if (!isUnauthenticated(event.query.state.error)) return;
    if (event.query.queryKey[0] === queryKeys.session[0]) {
      queryClient.removeQueries({
        predicate: (query) => query.queryKey[0] !== queryKeys.session[0],
      });
    } else {
      void queryClient.invalidateQueries({ queryKey: queryKeys.session });
    }
  });
}
