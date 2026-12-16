// @vitest-environment jsdom
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { SignedInLayout } from "./SignedInLayout";

const { useSession } = vi.hoisted(() => ({ useSession: vi.fn() }));
vi.mock("../hooks/useSession", () => ({ useSession }));
vi.mock("../hooks/useSignOut", () => ({
  useSignOut: () => ({ mutate: vi.fn(), isPending: false, isError: false, error: null }),
}));

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

function SignInProbe() {
  return <p id="from">{String(useLocation().state?.from)}</p>;
}

let root: Root | undefined;
let host: HTMLElement | undefined;

function visit(status: string, path = "/timeline?service=spotify") {
  useSession.mockReturnValue({ status, error: new Error("down"), refetch: vi.fn() });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  act(() =>
    root!.render(
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/sign-in" element={<SignInProbe />} />
          <Route element={<SignedInLayout />}>
            <Route path="*" element={<p id="screen">a screen</p>} />
          </Route>
        </Routes>
      </MemoryRouter>,
    ),
  );
  return host;
}

afterEach(() => {
  act(() => root?.unmount());
  host?.remove();
});

describe("SignedInLayout", () => {
  it("shows nothing but a notice while the session is pending", () => {
    const page = visit("pending");
    expect(page.textContent).toContain("Checking session");
    expect(page.querySelectorAll("#screen")).toHaveLength(0);
  });

  it("sends a signed-out visitor to sign-in, carrying where they were going", () => {
    const page = visit("signed-out");
    expect(page.querySelectorAll("#screen")).toHaveLength(0);
    expect(page.querySelector("#from")?.textContent).toBe("/timeline?service=spotify");
  });

  it("says so when the session cannot be checked, rather than showing the form", () => {
    const page = visit("unavailable");
    expect(page.querySelectorAll('[role="alert"]')).toHaveLength(1);
    expect(page.querySelectorAll("#screen, #from")).toHaveLength(0);
  });

  it("shows the screen and one sign-out button when signed in", () => {
    const page = visit("signed-in");
    expect(page.querySelectorAll("#screen")).toHaveLength(1);
    expect(page.querySelectorAll("button")).toHaveLength(1);
    expect(page.querySelector("button")?.textContent).toBe("Sign out");
  });
});
