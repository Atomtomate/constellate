import { onlineManager, QueryClient } from "@tanstack/react-query";

/**
 * The app's one QueryClient, and the test's. No retries: the default's three backed-off ones
 * hold a 401 on a spinner for seven seconds, and the UI has Retry. A 30 s `staleTime` keeps a
 * window focus from re-requesting every page of a list. Offline, a request is sent and fails
 * like any other, so the screen says so instead of waiting without a word; that mode switches
 * the refetch on reconnecting off, which is why it is asked for by name. Returning to the page asks
 * for nothing while offline: the reader did nothing that could fail.
 */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        staleTime: 30_000,
        networkMode: "always",
        refetchOnReconnect: true,
        refetchOnWindowFocus: () => onlineManager.isOnline(),
      },
      mutations: { networkMode: "always" },
    },
  });
}
