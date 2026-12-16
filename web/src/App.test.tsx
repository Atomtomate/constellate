// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { queryKeys } from "./api/queryKeys";
import { App } from "./App";

// Only the wire is scripted: the routes, the guard and the hooks are the real ones, so
// unplugging any of them fails here.
const { wire } = vi.hoisted(() => ({ wire: { me: "", health: "" } }));
vi.mock("./api/client", () => {
  const refusal = { error: { code: "unauthenticated", message: "Not signed in" } };
  const answer = (how: string, data: unknown) => {
    if (how === "down") throw new TypeError("Failed to fetch");
    if (how === "401") return { response: new Response(null, { status: 401 }), error: refusal };
    return { response: new Response(null, { status: 200 }), data };
  };
  return {
    api: {
      GET: async (path: string) =>
        path === "/me" ? answer(wire.me, { subject: "o" }) : answer(wire.health, { status: "ok" }),
      POST: async (path: string) => {
        wire.me = path === "/auth/login" ? "ok" : "401";
        return { response: new Response(null, { status: 204 }) };
      },
    },
  };
});

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;

let host: HTMLElement;
let root: Root;
let queryClient: QueryClient;

beforeEach(() => {
  Object.assign(wire, { me: "ok", health: "ok" });
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  host = document.body.appendChild(document.createElement("div"));
  root = createRoot(host);
});

afterEach(() => {
  act(() => root.unmount());
  host.remove();
});

const form = () => host.querySelectorAll("form").length;

/** Lets answers land and React render once. */
const turn = () => act(() => new Promise((resolve) => setTimeout(resolve, 0)));

async function shows(text: string) {
  for (let left = 20; left > 0 && !host.textContent!.includes(text); left--) await turn();
  expect(host.textContent).toContain(text);
}

function open(path: string) {
  act(() =>
    root.render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[path]}>
          <App />
        </MemoryRouter>
      </QueryClientProvider>,
    ),
  );
}

it("sends a signed-out visitor to the form, and back to the deep link after sign-in", async () => {
  wire.me = "401";
  open("/nowhere?x=1");
  await shows("Password");
  expect(form()).toBe(1);

  const submit = new Event("submit", { bubbles: true, cancelable: true });
  act(() => void host.querySelector("form")!.dispatchEvent(submit));
  await shows("Not found");
  expect(form()).toBe(0);

  // The finished session's 401 must not bounce the next sign-in back to the form.
  act(() => host.querySelector("button")!.click());
  await shows("Password");
  act(() => void host.querySelector("form")!.dispatchEvent(submit));
  await shows("Not found");
});

it("shows an outage at load as a notice, never the form", async () => {
  wire.me = "down";
  open("/");
  await shows("Could not reach the server");
  expect(host.querySelectorAll('[role="alert"]')).toHaveLength(1);
  expect(form()).toBe(0);
});

it("keeps the screen through a failed re-check, and ends the session on a screen's 401", async () => {
  open("/");
  await shows("API status: ok");

  wire.me = "down";
  await act(() => queryClient.invalidateQueries({ queryKey: queryKeys.session }));
  await turn();
  expect(queryClient.getQueryState(queryKeys.session)?.status).toBe("error");
  expect(host.textContent).toContain("API status: ok");

  Object.assign(wire, { me: "401", health: "401" });
  await act(() => queryClient.invalidateQueries({ queryKey: queryKeys.health }));
  await shows("Password");
  expect(form()).toBe(1);
});
