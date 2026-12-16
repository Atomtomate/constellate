import { describe, expect, it } from "vitest";

import { parseFilters, serviceName, toSearch } from "./filters";

const ID = "0190a3c2-7b1e-7000-8000-000000000001";
const parse = (query: string) => parseFilters(new URLSearchParams(query));

describe("parseFilters", () => {
  it("keeps what is valid", () => {
    const query =
      `service=spotify&kind=video&since=2026-02-28&until=2026-03-01&creator_id=${ID}&item_id=${ID}`;
    expect(parse(query)).toEqual({
      service: "spotify",
      kind: "video",
      since: "2026-02-28",
      until: "2026-03-01",
      creator_id: ID,
      item_id: ID,
    });
  });

  it("drops what is not, rather than sending it to be refused", () => {
    const query = `service=tidal&kind=podcast&since=2026-02-31&until=x&creator_id=7&item_id=${ID}x`;
    expect(parse(query)).toEqual({});
    expect(parse("service=&kind=constructor&since=2026-13-01")).toEqual({});
    expect(parse("since=1899-12-31&until=3000-01-01")).toEqual({});
  });
});

describe("toSearch", () => {
  it("writes one order, skipping what is unset, and round-trips", () => {
    const filters = { item_id: ID, kind: "track" as const, service: "spotify", since: undefined };
    expect(toSearch(filters).toString()).toBe(`service=spotify&kind=track&item_id=${ID}`);
    expect(parseFilters(toSearch(filters))).toEqual({
      service: "spotify",
      kind: "track",
      item_id: ID,
    });
  });
});

describe("serviceName", () => {
  it("names a known service and shows an unknown one as it is", () => {
    expect(serviceName("youtube")).toBe("YouTube");
    expect(serviceName("lastfm")).toBe("lastfm");
    expect(serviceName("constructor")).toBe("constructor");
  });
});
