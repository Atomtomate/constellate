import { describe, it, expect } from "vitest";
import { ApiError, describeError, isUnauthenticated, unwrap, unwrapNoContent } from "./errors.ts";

/**
 * `ApiError.requestId` is read from the `X-Request-ID` response header through
 * `toErrorBody`; `unwrap` is the entry point that exercises the full path. The header is
 * the only externally-observable surface (the internal `toErrorBody` is not exported), so
 * these cases test via `unwrap` rather than directly.
 */
describe("ApiError.requestId", () => {
  function failWith(headers: Record<string, string> = {}): ApiError {
    const response = new Response(
      JSON.stringify({ error: { code: "not_found", message: "not found" } }),
      { status: 404, headers: { "Content-Type": "application/json", ...headers } },
    );
    try {
      unwrap({
        data: undefined,
        error: { error: { code: "not_found", message: "not found" } },
        response,
      });
    } catch (e) {
      if (e instanceof ApiError) return e;
    }
    throw new Error("unwrap did not throw");
  }

  it("carries the request id when the header is present", () => {
    const err = failWith({ "X-Request-ID": "req-abc-123" });
    expect(err.requestId).toBe("req-abc-123");
  });

  it("is null when the header is absent", () => {
    const err = failWith();
    expect(err.requestId).toBeNull();
  });
});

describe("unwrapNoContent", () => {
  it("accepts a 204 without reading a body", () => {
    expect(() =>
      unwrapNoContent({ response: new Response(null, { status: 204 }) }),
    ).not.toThrow();
  });

  it("throws the envelope's code on a refusal", () => {
    const response = new Response(null, { status: 401, headers: { "X-Request-ID": "r-1" } });
    const raw = { error: { code: "unauthenticated", message: "no session" } };
    try {
      unwrapNoContent({ error: raw, response });
      throw new Error("did not throw");
    } catch (e) {
      expect(isUnauthenticated(e)).toBe(true);
      expect((e as ApiError).requestId).toBe("r-1");
    }
  });
});

describe("describeError", () => {
  it("says the server was not reached for an error that is not an ApiError", () => {
    expect(describeError(new TypeError("Failed to fetch"))).toEqual({
      message: "Could not reach the server",
      requestId: null,
    });
  });

  it("falls through to the server's message for a code it has no wording for", () => {
    const error = new ApiError({ code: "unexpected_response", message: "Bad Gateway" });
    expect(describeError(error).message).toBe("Bad Gateway");
  });

  it("passes the request id through", () => {
    const error = new ApiError({ code: "not_found", message: "gone", requestId: "r-9" });
    expect(describeError(error)).toEqual({ message: "gone", requestId: "r-9" });
  });
});
