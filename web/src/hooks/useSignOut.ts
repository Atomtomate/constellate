import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { api } from "../api/client";
import { isUnauthenticated, unwrapNoContent } from "../api/errors";
import { queryKeys } from "../api/queryKeys";

/** Exported for its test, which runs it without React. */
export function signOutOptions(queryClient: QueryClient) {
  return {
    mutationFn: async (): Promise<void> => {
      try {
        unwrapNoContent(await api.POST("/auth/logout"));
      } catch (error) {
        // Logout needs a live session, so a 401 means it had already ended: the goal is met.
        if (!isUnauthenticated(error)) throw error;
      }
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.session }),
  };
}

/** `POST /auth/logout`; success and "already signed out" both end as `GET /me` answering 401. */
export function useSignOut() {
  return useMutation(signOutOptions(useQueryClient()));
}
