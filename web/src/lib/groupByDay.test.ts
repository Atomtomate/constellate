import { expect, it } from "vitest";

import { groupByDay } from "./groupByDay";

const at = (local_date: string, id: number) => ({ local_date, id });

it("groups consecutive days in the order given, and counts every event once", () => {
  const events = [
    at("2026-10-05", 1),
    at("2026-10-05", 2),
    at("2026-10-04", 3),
    at("2026-10-02", 4),
  ];
  const days = groupByDay(events);
  expect(days.map((day) => [day.date, day.events.map((e) => e.id)])).toEqual([
    ["2026-10-05", [1, 2]],
    ["2026-10-04", [3]],
    ["2026-10-02", [4]],
  ]);
  expect(days.flatMap((day) => day.events)).toHaveLength(events.length);
});

it("gives a day that spans two pages one group", () => {
  const first = [at("2026-10-05", 1), at("2026-10-04", 2)];
  const second = [at("2026-10-04", 3), at("2026-10-03", 4)];
  const days = groupByDay([...first, ...second]);
  expect(days.map((day) => [day.date, day.events.length])).toEqual([
    ["2026-10-05", 1],
    ["2026-10-04", 2],
    ["2026-10-03", 1],
  ]);
});

it("does not merge a day it meets again, since order is the API's", () => {
  expect(groupByDay([at("a", 1), at("b", 2), at("a", 3)])).toHaveLength(3);
  expect(groupByDay([])).toEqual([]);
});
