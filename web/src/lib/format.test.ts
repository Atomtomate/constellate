import { beforeAll, describe, expect, it } from "vitest";

import {
  durationLabel,
  formatAge,
  formatClock,
  formatDateTime,
  formatDay,
  formatPeriod,
  formatSpan,
} from "./format";

// A west-of-Greenwich browser is the zone where a local date parsed as UTC shows the day before.
beforeAll(() => {
  process.env.TZ = "America/Los_Angeles";
});

describe("local dates", () => {
  it("runs in a zone behind UTC, or the next tests prove nothing", () => {
    expect(new Date("2026-10-05").getDate()).toBe(4);
  });

  it("keeps the day it was given", () => {
    expect(formatDay("2026-10-05")).toMatch(/^Mon,? 5 Oct 2026$/);
    expect(formatDay("2026-01-01")).toMatch(/1 Jan 2026$/);
  });

  it("labels a bucket by its first day", () => {
    expect(formatPeriod("2026-10-05", "day")).toBe(formatDay("2026-10-05"));
    expect(formatPeriod("2026-10-05", "week")).toBe(`Week of ${formatDay("2026-10-05")}`);
    expect(formatPeriod("2026-10-01", "month")).toBe("October 2026");
  });
});

describe("clock times", () => {
  it("are in the zone the API names, not the browser's", () => {
    expect(formatClock("2026-10-06T03:30:00Z", "America/Los_Angeles")).toBe("20:30");
    expect(formatClock("2026-10-06T03:30:00Z", "Asia/Tokyo")).toBe("12:30");
  });

  it("write midnight as 00:00, never 24:00", () => {
    expect(formatClock("2026-10-06T07:05:00Z", "America/Los_Angeles")).toBe("00:05");
  });

  it("carry the day with them", () => {
    expect(formatDateTime("2026-10-06T03:30:00Z", "Asia/Tokyo")).toMatch(/6 Oct 2026.*12:30/);
  });
});

describe("spans", () => {
  it("read m:ss, and h:mm:ss from an hour", () => {
    expect(formatSpan(0)).toBe("0:00");
    expect(formatSpan(192_000)).toBe("3:12");
    expect(formatSpan(3_723_000)).toBe("1:02:03");
    expect(formatSpan(400 * 3_600_000)).toBe("400:00:00");
  });

  it("round to the second before splitting, so 59.6 s is 1:00", () => {
    expect(formatSpan(59_600)).toBe("1:00");
    expect(formatSpan(3_599_600)).toBe("1:00:00");
  });
});

describe("durationLabel", () => {
  type Basis = Parameters<typeof durationLabel>[0];
  const event = (
    duration_basis: Basis["duration_basis"],
    duration_ms: number | null,
    length_ms: number | null,
  ): Basis => ({ duration_basis, duration_ms, length_ms });

  it("says what each basis is", () => {
    expect(durationLabel(event("measured", 192_000, 999_000))).toBe("3:12");
    expect(durationLabel(event("to_end", null, 220_000))).toBe("about 3:40");
    expect(durationLabel(event("start_only", null, 220_000))).toBe("up to 3:40");
  });

  it("says when there is no number to show", () => {
    expect(durationLabel(event("measured", null, null))).toBe("length unknown");
    expect(durationLabel(event("to_end", null, null))).toBe("length unknown");
    expect(durationLabel(event("start_only", null, null))).toBe("length unknown");
  });
});

describe("formatAge", () => {
  const at = "2026-10-05T12:00:00Z";
  const later = (ms: number) => Date.parse(at) + ms;

  it("is coarse, and never negative", () => {
    expect(formatAge(at, later(-5_000))).toBe("just now");
    expect(formatAge(at, later(5 * 60_000))).toBe("5 min ago");
    expect(formatAge(at, later(3 * 3_600_000))).toBe("3 h ago");
    expect(formatAge(at, later(72 * 3_600_000))).toBe("3 days ago");
  });
});
