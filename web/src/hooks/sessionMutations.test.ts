import { MutationObserver, QueryClient } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "../api/errors";
import { queryKeys } from "../api/queryKeys";
import { signInOptions } from "./useSignIn";
import { signOutOptions } from "./useSignOut";

// The real client builds a Request from a relative URL, which Node cannot; the contract
// under test is what the hooks do with the answer, so the answer is scripted.
const { post } = vi.hoisted(() => ({ post: vi.fn() }));
vi.mock("../api/client", () => ({ api: { POST: post } }));

const refused = () => ({
  response: new Response(null, { status: 401 }),
  error: { error: { code: "unauthenticated", message: "no session" } },
});

describe("session mutations", () => {
  let queryClient: QueryClient;
  beforeEach(() => {
    queryClient = new QueryClient();
    queryClient.setQueryData(queryKeys.session, { subject: "owner" });
  });

  it("treats a 401 on sign-out as success and re-asks the session", async () => {
    post.mockResolvedValue(refused());
    await new MutationObserver(queryClient, signOutOptions(queryClient)).mutate();
    expect(queryClient.getQueryState(queryKeys.session)?.isInvalidated).toBe(true);
  });

  it("fails sign-out on any other refusal", async () => {
    post.mockResolvedValue({
      response: new Response(null, { status: 500 }),
      error: { error: { code: "internal_error", message: "boom" } },
    });
    await expect(
      new MutationObserver(queryClient, signOutOptions(queryClient)).mutate(),
    ).rejects.toThrow("boom");
  });

  it("forgets the finished session's 401 on sign-in, so the guard does not act on it", async () => {
    // A session that was live and then ended keeps its data and the 401. Only marked stale, it
    // still read as signed out when the layout mounted, and a second sign-in bounced back.
    await queryClient
      .fetchQuery({
        queryKey: queryKeys.session,
        queryFn: () => Promise.reject(new ApiError({ code: "unauthenticated", message: "ended" })),
        retry: false,
      })
      .catch(() => {});
    expect(queryClient.getQueryState(queryKeys.session)?.status).toBe("error");

    post.mockResolvedValue({ response: new Response(null, { status: 204 }) });
    await new MutationObserver(queryClient, signInOptions(queryClient)).mutate("right");
    expect(queryClient.getQueryState(queryKeys.session)).toMatchObject({
      status: "pending",
      error: null,
      data: undefined,
    });
  });

  it("leaves the session query untouched when sign-in is refused", async () => {
    post.mockResolvedValue(refused());
    await expect(
      new MutationObserver(queryClient, signInOptions(queryClient)).mutate("wrong"),
    ).rejects.toThrow("no session");
    const state = queryClient.getQueryState(queryKeys.session);
    expect(state?.isInvalidated).toBe(false);
    expect(state?.data).toEqual({ subject: "owner" });
  });
});
