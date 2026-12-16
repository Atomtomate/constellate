import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { api } from "../api/client";
import { unwrapNoContent } from "../api/errors";
import { queryKeys } from "../api/queryKeys";

/** Exported for its test, which runs it without React. */
export function signInOptions(queryClient: QueryClient) {
  return {
    mutationFn: async (password: string): Promise<void> =>
      unwrapNoContent(await api.POST("/auth/login", { body: { password } })),
    // Reset, not invalidated: a session that ended keeps its 401 until the next answer, and the
    // guard would read that as signed out and return to the form.
    onSuccess: () => queryClient.resetQueries({ queryKey: queryKeys.session }),
  };
}

/** `POST /auth/login`. A wrong password is a 401 the form reports; it never clears a session. */
export function useSignIn() {
  return useMutation(signInOptions(useQueryClient()));
}
