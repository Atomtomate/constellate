// @vitest-environment jsdom
import {
  focusManager,
  onlineManager,
  QueryClientProvider,
  type QueryClient,
} from "@tanstack/react-query";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, useNavigate } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { queryKeys } from "./api/queryKeys";
import type { components } from "./api/schema";
import { App } from "./App";
import { createQueryClient } from "./queryClient";

// Only the wire is scripted: the routes, the guard and the hooks are the real ones, so
// unplugging any of them fails here. `reply` answers a path with data, "401" or "down".
const { wire } = vi.hoisted(() => ({
  wire: {
    me: "",
    logout: "",
    afterLogout: "",
    reply: (_path: string, _query: Record<string, unknown>): unknown => "",
    calls: [] as { path: string; query: Record<string, unknown> }[],
  },
}));
vi.mock("./api/client", () => {
  const refusal = { error: { code: "unauthenticated", message: "Not signed in" } };
  const answer = (how: unknown) => {
    if (how === "down") throw new TypeError("Failed to fetch");
    if (how === "401") return { response: new Response(null, { status: 401 }), error: refusal };
    return { response: new Response(null, { status: 200 }), data: how };
  };
  return {
    api: {
      GET: async (path: string, init?: { params?: { query?: Record<string, unknown> } }) => {
        const query = init?.params?.query ?? {};
        wire.calls.push({ path, query });
        if (path === "/me") return answer(wire.me === "ok" ? { subject: "o" } : wire.me);
        return answer(wire.reply(path, query));
      },
      POST: async (path: string) => {
        if (path === "/auth/logout" && wire.logout === "down") answer("down");
        wire.me = path === "/auth/login" ? "ok" : wire.afterLogout;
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
  Object.assign(wire, { me: "ok", logout: "ok", afterLogout: "401" });
  Object.assign(wire, { reply: () => page([]), calls: [] });
  vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  queryClient = createQueryClient();
  host = document.body.appendChild(document.createElement("div"));
  root = createRoot(host);
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  onlineManager.setOnline(true);
  focusManager.setFocused(undefined);
  act(() => root.unmount());
  host.remove();
});

type Schemas = components["schemas"];
const ID = "0190a3c2-7b1e-7000-8000-000000000001";

function play(
  id: string,
  startedAt: string,
  localDate: string,
  title: string | null,
): Schemas["EventOut"] {
  return {
    id,
    started_at: startedAt,
    local_date: localDate,
    service: "spotify",
    duration_basis: "measured",
    duration_ms: 192_000,
    length_ms: null,
    item: title === null ? null : {
      id: ID,
      service: "spotify",
      kind: "track",
      title,
      detail: { album: "never shown" },
      creators: [
        { id: ID, kind: "artist", name: "Nina", role: "artist" },
        { id: ID, kind: "artist", name: "Nina", role: "album-artist" },
      ],
    },
  };
}

const page = (items: Schemas["EventOut"][], next_cursor: string | null = null) => ({
  items,
  next_cursor,
  timezone: "America/Los_Angeles",
});

const subjects = (omitted_count: number) => ({
  omitted_count,
  items: [
    {
      id: ID,
      label: "Nina",
      event_count: 3,
      measured_ms: 192_000,
      estimated_ms: 0,
      upper_bound_ms: 0,
      unknown_count: 1,
    },
  ],
});

const total = (id: string, label: string) => ({
  id,
  label,
  event_count: 9,
  measured_ms: 60_000,
  estimated_ms: 120_000,
  upper_bound_ms: 180_000,
  unknown_count: 4,
});

const refetch = async (key: string) => {
  await act(() => queryClient.invalidateQueries({ queryKey: [key] }));
  await turn();
};

const clickByText = (text: string) =>
  act(() => [...host.querySelectorAll("button")].find((b) => b.textContent === text)!.click());

const form = () => host.querySelectorAll("form").length;

/** Lets answers land and React render once. */
const turn = () => act(() => new Promise((resolve) => setTimeout(resolve, 0)));

async function shows(text: string) {
  for (let left = 20; left > 0 && !host.textContent!.includes(text); left--) await turn();
  expect(host.textContent).toContain(text);
}

/** The browser's Back, which jsdom's memory router has no button for. */
let back: () => void;
function Back() {
  const navigate = useNavigate();
  back = () => navigate(-1);
  return null;
}

function open(path: string) {
  act(() =>
    root.render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter initialEntries={[path]}>
          <App />
          <Back />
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
  await shows("No plays have been recorded yet");

  wire.me = "down";
  await act(() => queryClient.invalidateQueries({ queryKey: queryKeys.session }));
  await turn();
  expect(queryClient.getQueryState(queryKeys.session)?.status).toBe("error");
  expect(host.textContent).toContain("No plays have been recorded yet");

  Object.assign(wire, { me: "401", reply: () => "401" });
  await act(() => queryClient.invalidateQueries({ queryKey: ["timeline"] }));
  await shows("Password");
  expect(form()).toBe(1);
});

it("clears the screen once signed out, even when the session cannot be asked for again", async () => {
  wire.reply = () => page([play("a", "2026-10-06T03:30:00Z", "2026-10-05", "Song A")]);
  wire.afterLogout = "down";
  open("/timeline");
  await shows("Song A");
  await clickByText("Sign out");
  await shows("Could not reach the server");
  expect(host.textContent).not.toContain("Song A");
  expect(host.textContent).not.toContain("Sign out");

  wire.me = "401";
  await clickByText("Retry");
  await shows("Password");
});

it("says at once that signing out failed while offline, and can be asked again", async () => {
  open("/timeline");
  await shows("No plays have been recorded yet");
  onlineManager.setOnline(false);
  wire.logout = "down";
  await clickByText("Sign out");
  await shows("Could not reach the server");
  const button = [...host.querySelectorAll("button")].find((b) => b.textContent === "Sign out")!;
  expect(button.disabled).toBe(false);

  onlineManager.setOnline(true);
  wire.logout = "ok";
  await clickByText("Retry");
  await shows("Password");
});

it("says that a screen failed to load while offline, and loads it on reconnecting", async () => {
  open("/timeline");
  await shows("No plays have been recorded yet");
  onlineManager.setOnline(false);
  wire.reply = () => "down";
  act(() => host.querySelector<HTMLElement>('a[href="/totals"]')!.click());
  await shows("Could not reach the server");

  wire.reply = () => ({ bucket: "day", items: [], timezone: "UTC" });
  act(() => onlineManager.setOnline(true));
  await shows("No plays in this range");
  expect(host.querySelectorAll('[role="alert"]')).toHaveLength(0);
});

it("asks again on returning to the page once 30 s have passed, and never while offline", async () => {
  vi.useFakeTimers({ toFake: ["Date"], now: Date.parse("2026-10-05T12:00:00Z") });
  open("/timeline");
  await shows("No plays have been recorded yet");
  const asked = wire.calls.length;
  const comeBack = async () => {
    act(() => focusManager.setFocused(false));
    act(() => focusManager.setFocused(true));
    await turn();
  };
  await comeBack();
  expect(wire.calls).toHaveLength(asked);

  vi.setSystemTime(Date.parse("2026-10-05T12:01:00Z"));
  onlineManager.setOnline(false);
  await comeBack();
  expect(wire.calls).toHaveLength(asked);

  // Without the reconnect event, whose own refetch would hide the one under test.
  vi.spyOn(onlineManager, "isOnline").mockReturnValue(true);
  await comeBack();
  expect(wire.calls).toHaveLength(asked + 2);
});

it("opens another screen at its top, and leaves Back and a filter where they were", async () => {
  const scrolled = vi.mocked(window.scrollTo);
  open("/timeline");
  await shows("No plays have been recorded yet");
  expect(scrolled).not.toHaveBeenCalled();

  const select = host.querySelector<HTMLSelectElement>("#f-kind")!;
  act(() => {
    select.value = "video";
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await shows("No plays match these filters");
  expect(scrolled).not.toHaveBeenCalled();

  wire.reply = () => ({ bucket: "day", items: [], timezone: "UTC" });
  act(() => host.querySelector<HTMLElement>('a[href="/totals"]')!.click());
  await shows("No plays in this range");
  expect(scrolled.mock.calls).toEqual([[0, 0]]);

  act(() => back());
  await shows("No plays match these filters");
  expect(scrolled).toHaveBeenCalledTimes(1);
});

it("pages by the cursor, keeps its rows when a page fails, and heads a day once", async () => {
  wire.reply = (_path, query) =>
    query.cursor === undefined
      ? page(
          [
            play("a", "2026-10-06T03:30:00Z", "2026-10-05", "Song A"),
            play("b", "2026-10-06T02:00:00Z", "2026-10-05", null),
          ],
          "c1",
        )
      : page([play("c", "2026-10-06T01:00:00Z", "2026-10-05", "Song C")]);
  open("/timeline");
  await shows("Song A");
  expect(host.textContent).toContain("20:30");
  expect(host.textContent).toContain("Unidentified play");
  expect(host.textContent).not.toContain("never shown");
  expect(host.querySelector("li")!.textContent!.match(/Nina/g)).toHaveLength(1);

  const real = wire.reply;
  wire.reply = () => "down";
  await clickByText("Load more");
  await shows("Could not reach the server");
  expect(host.querySelectorAll("li")).toHaveLength(2);
  // Beside the button that failed, not above a list that has scrolled it off a phone.
  const last = [...host.querySelectorAll("li")].at(-1)!;
  const notice = host.querySelector('[role="alert"]')!;
  expect(last.compareDocumentPosition(notice)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);

  wire.reply = real;
  await clickByText("Retry");
  await shows("Song C");
  expect(wire.calls.at(-1)!.query.cursor).toBe("c1");
  expect(host.querySelectorAll("li")).toHaveLength(3);
  expect(host.querySelectorAll("h3")).toHaveLength(1);
  expect(host.textContent).not.toContain("Load more");
});

it("sends the URL's filters, and a changed filter, with the request", async () => {
  open("/timeline?service=youtube&kind=nonsense");
  await shows("No plays match these filters");
  expect(wire.calls.at(-1)).toEqual({
    path: "/events",
    query: { service: "youtube", cursor: undefined },
  });

  const select = host.querySelector<HTMLSelectElement>("#f-kind")!;
  act(() => {
    select.value = "video";
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await turn();
  expect(wire.calls.at(-1)!.query).toMatchObject({ service: "youtube", kind: "video" });
});

it("asks nothing while a date is half typed, and keeps what was typed", async () => {
  // Every digit of the year is a change: 0002, 0020 and 0202 were each sent and refused.
  open("/timeline");
  await shows("No plays have been recorded yet");
  const asked = wire.calls.length;
  const type = (value: string) => {
    const input = host.querySelector<HTMLInputElement>("#f-since")!;
    // React tracks the value it set, so the change has to go through the element's own setter.
    const { set } = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!;
    act(() => {
      set!.call(input, value);
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });
    return input;
  };
  for (const year of ["0002", "0020", "0202"]) {
    expect(type(`${year}-12-14`).value).toBe(`${year}-12-14`);
  }
  expect(wire.calls).toHaveLength(asked);

  type("2026-12-14");
  await shows("No plays match these filters");
  expect(wire.calls).toHaveLength(asked + 1);
  expect(wire.calls.at(-1)!.query.since).toBe("2026-12-14");
});

it("says where an undated period list starts, and claims no more when it is empty", async () => {
  wire.reply = () => ({ bucket: "week", items: [], timezone: "UTC" });
  open("/totals?group=week");
  await shows("No plays in this range");
  expect(wire.calls.at(-1)).toEqual({ path: "/totals/periods", query: { bucket: "week" } });
  expect(host.textContent).toContain("starts 30 weeks before today");
  expect(host.textContent).not.toContain("recorded yet");
});

it("counts an undated start back from the end date when there is one", async () => {
  wire.reply = () => ({ bucket: "day", items: [], timezone: "UTC" });
  open("/totals?until=2025-01-31");
  await shows("starts 30 days before the end date");
});

it("asks the ranking the URL describes, shows each figure as its own, keeps the group", async () => {
  wire.reply = () => ({ items: [total(ID, "Song")], omitted_count: 0 });
  open("/totals?group=items&sort=plays&kind=track&until=2026-10-31");
  await shows("Song");
  const query = { sort: "plays", limit: 50, kind: "track", until: "2026-10-31" };
  expect(wire.calls.at(-1)).toEqual({ path: "/totals/items", query });
  expect(host.querySelector("h3 a")!.getAttribute("href")).toBe(
    `/timeline?kind=track&until=2026-10-31&item_id=${ID}`,
  );
  expect([...host.querySelectorAll("dd")].map((dd) => dd.textContent)).toEqual([
    "9",
    "1:00",
    "about 2:00",
    "up to 3:00",
    "4 plays",
  ]);
  expect(host.textContent).not.toContain("top 50");

  const select = host.querySelector<HTMLSelectElement>("#f-service")!;
  act(() => {
    select.value = "youtube";
    select.dispatchEvent(new Event("change", { bubbles: true }));
  });
  await turn();
  expect(wire.calls.at(-1)).toEqual({
    path: "/totals/items",
    query: { ...query, service: "youtube" },
  });
});

it("says when a ranking is cut, and keeps its rows through a failed refresh", async () => {
  const rows = Array.from({ length: 50 }, (_, n) => total(`id-${n}`, `Song ${n}`));
  wire.reply = () => ({ items: rows, omitted_count: 0 });
  open("/totals?group=items");
  await shows("This list stops at the top 50.");

  wire.reply = () => "down";
  await refetch("totals");
  expect(host.querySelectorAll('[role="alert"]')).toHaveLength(1);
  expect(host.querySelectorAll("li")).toHaveLength(50);
});

it("keeps the periods through a failed refresh", async () => {
  const items = [{ ...total("", ""), period_start: "2026-10-01" }];
  wire.reply = () => ({ bucket: "month", items, timezone: "UTC" });
  open("/totals?group=month");
  await shows("October 2026");
  wire.reply = () => "down";
  await refetch("totals");
  expect(host.querySelectorAll('[role="alert"]')).toHaveLength(1);
  expect(host.textContent).toContain("October 2026");
});

it("does not call the log empty when a ranking only left its plays out", async () => {
  wire.reply = () => ({ items: [], omitted_count: 1 });
  open("/totals?group=creators");
  await shows("Not in this list: 1 play that names no item.");
  expect(host.textContent).toContain("No creators to rank");
  expect(host.textContent).not.toContain("recorded yet");
});

it("links a total's row to the timeline with its filters, and says what it left out", async () => {
  wire.reply = () => subjects(2);
  open("/totals?group=creators&service=spotify&since=2026-10-01&until=bogus");
  await shows("Nina");
  expect(wire.calls.at(-1)).toEqual({
    path: "/totals/creators",
    query: { sort: "time", limit: 50, service: "spotify", since: "2026-10-01" },
  });
  expect(host.querySelector("h3 a")!.getAttribute("href")).toBe(
    `/timeline?service=spotify&since=2026-10-01&creator_id=${ID}`,
  );
  expect(host.textContent).toContain("Not in this list: 2 plays that name no item.");
  expect(host.textContent).toContain("do not add up to the whole");
  expect(host.textContent).toContain("1 play");
});

it("ages a source by the last answer, even when the answer did not change", async () => {
  vi.useFakeTimers({ toFake: ["Date"], now: Date.parse("2026-10-05T12:05:00Z") });
  const source = { key: "lf", service: "spotify", last_run: null, recent_runs: [] };
  wire.reply = () => ({
    timezone: "UTC",
    items: [{ ...source, last_success_at: "2026-10-05T12:00:00Z" }],
  });
  open("/sources");
  await shows("5 min ago");
  vi.setSystemTime(Date.parse("2026-10-05T20:05:00Z"));
  await refetch("sources");
  expect(host.textContent).toContain("8 h ago");
});

it("shows a source never run beside one that failed and one that ended partial", async () => {
  const source = (key: string, service: string, last_run: Schemas["RunOut"] | null) => ({
    key,
    service,
    last_success_at: null,
    last_run,
    recent_runs: last_run ? [last_run] : [],
  });
  wire.reply = () => ({
    timezone: "UTC",
    items: [
      source("yt", "youtube", null),
      source("lf", "lastfm", {
        id: ID,
        started_at: "2026-10-05T12:00:00Z",
        finished_at: "2026-10-05T12:00:05Z",
        outcome: "failed",
        error: "quota exceeded",
        counts: { new: 0 },
        dropped: { no_track: 2 },
      }),
      source("tk", "youtube", {
        id: ID,
        started_at: "2026-10-05T12:00:00Z",
        finished_at: "2026-10-05T12:00:05Z",
        outcome: "partial",
        error: null,
        counts: { rejected: 1 },
        dropped: {},
      }),
    ],
  });
  open("/sources");
  await shows("quota exceeded");
  const cards = [...host.querySelectorAll("li.card")];
  expect(cards).toHaveLength(3);
  expect(cards[0].textContent).toContain("Never run");
  expect(cards[1].textContent).toContain("lastfm");
  expect(cards[1].textContent).toContain("Failed");
  expect(cards[1].textContent).toContain("no_track: 2");
  expect(cards[1].className).toContain("failing");
  expect(cards[2].textContent).toContain("Partial");
  expect(cards[2].className).toContain("failing");
});

it("shows every file of an import, a run each, and not the last one's counts alone", async () => {
  const run = (n: number, over: Partial<Schemas["RunOut"]>): Schemas["RunOut"] => ({
    id: ID.slice(0, -1) + n,
    started_at: `2026-10-05T12:0${n}:00Z`,
    finished_at: `2026-10-05T12:0${n}:05Z`,
    outcome: "ok",
    error: null,
    counts: { new: n * 100, duplicate: 0 },
    dropped: {},
    ...over,
  });
  const recent_runs = [
    run(4, { finished_at: null, outcome: null, counts: {} }),
    run(3, {}),
    run(2, { outcome: "failed", error: "DataError", counts: {}, dropped: {} }),
    run(1, { dropped: { podcast: 7 } }),
  ];
  const key = "spotify_export";
  const source = { key, service: "spotify", last_success_at: null, recent_runs };
  wire.reply = () => ({ timezone: "UTC", items: [{ ...source, last_run: recent_runs[0] }] });
  open("/sources");
  await shows("Recent runs");
  expect(host.querySelector("details")!.open).toBe(true);
  expect([...host.querySelectorAll(".run")].map((row) => row.textContent)).toEqual([
    "Running, 5 Oct 2026, 12:04",
    "OK, 5 Oct 2026, 12:03new: 300",
    "Failed, 5 Oct 2026, 12:02DataError",
    "OK, 5 Oct 2026, 12:01new: 100 (dropped podcast: 7)",
  ]);
  expect(host.querySelectorAll(".failing")).toHaveLength(1);
  expect(host.querySelector(".run.failing")!.textContent).toContain("12:02");
});

it("marks the current screen in the nav", async () => {
  open("/totals");
  await shows("Totals");
  const current = host.querySelectorAll('nav[aria-label="Screens"] [aria-current="page"]');
  expect(current).toHaveLength(1);
  expect(current[0].textContent).toBe("Totals");
});
