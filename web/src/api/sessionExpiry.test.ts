import { QueryClient, QueryObserver } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "./errors";
import { queryKeys } from "./queryKeys";
import { watchSessionExpiry } from "./sessionExpiry";

const unauthenticated = () => new ApiError({ code: "unauthenticated", message: "no session" });
const settle = () => vi.advanceTimersByTimeAsync(20);

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

/** A client with a watched, observed session query whose answers are scripted by `answers`. */
function setup(answers: Array<"ok" | "401">) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const stop = watchSessionExpiry(queryClient);
  let calls = 0;
  const observer = new QueryObserver(queryClient, {
    queryKey: queryKeys.session,
    queryFn: async () => {
      const answer = answers[Math.min(calls++, answers.length - 1)];
      if (answer === "401") throw unauthenticated();
      return { subject: "owner" };
    },
  });
  const unobserve = observer.subscribe(() => {});
  const teardown = () => {
    unobserve();
    stop();
    queryClient.clear();
  };
  return { queryClient, sessionCalls: () => calls, teardown };
}

describe("watchSessionExpiry", () => {
  it("re-asks the session once when another query is refused, and does not loop", async () => {
    const { queryClient, sessionCalls, teardown } = setup(["ok", "401"]);
    await settle();
    expect(sessionCalls()).toBe(1);

    await queryClient
      .fetchQuery({ queryKey: ["timeline"], queryFn: () => Promise.reject(unauthenticated()) })
      .catch(() => {});
    await settle();

    // One call at mount, one from the invalidation; the session failing in turn only
    // removes queries, so there is no third.
    expect(sessionCalls()).toBe(2);
    teardown();
  });

  it("leaves the session alone when another query fails for any other reason", async () => {
    const { queryClient, sessionCalls, teardown } = setup(["ok"]);
    await settle();

    await queryClient
      .fetchQuery({
        queryKey: ["timeline"],
        queryFn: () => Promise.reject(new ApiError({ code: "internal_error", message: "boom" })),
      })
      .catch(() => {});
    await settle();

    expect(sessionCalls()).toBe(1);
    teardown();
  });

  it("removes every other query when the session itself is refused", async () => {
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const stop = watchSessionExpiry(queryClient);
    queryClient.setQueryData(["timeline"], { items: [] });
    queryClient.setQueryData(["totals"], { rows: [] });
    expect(queryClient.getQueryCache().getAll()).toHaveLength(2);

    await queryClient
      .fetchQuery({ queryKey: queryKeys.session, queryFn: () => Promise.reject(unauthenticated()) })
      .catch(() => {});
    await settle();

    const left = queryClient.getQueryCache().getAll();
    expect(left).toHaveLength(1);
    expect(left[0].queryKey).toEqual(queryKeys.session);
    stop();
    queryClient.clear();
  });
});
