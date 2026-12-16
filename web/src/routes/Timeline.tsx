import { useSearchParams } from "react-router-dom";

import { ErrorNotice } from "../components/ErrorNotice";
import { FilterBar } from "../components/FilterBar";
import { useTimeline } from "../hooks/useTimeline";
import { parseFilters, serviceName, toSearch, KINDS } from "../lib/filters";
import { durationLabel, formatClock, formatDay } from "../lib/format";
import { groupByDay } from "../lib/groupByDay";

/** `/timeline`: what was played or watched, newest first, filtered by the URL. */
export function Timeline() {
  const [params, setParams] = useSearchParams();
  const filters = parseFilters(params);
  const timeline = useTimeline(filters);
  const pages = timeline.data?.pages ?? [];
  const timezone = pages[0]?.timezone ?? "UTC";
  const days = groupByDay(pages.flatMap((page) => page.items));
  const filtered = Object.keys(filters).length > 0;

  return (
    <>
      <h2>Timeline</h2>
      <FilterBar filters={filters} onChange={(next) => setParams(toSearch(next))} />
      {(["creator_id", "item_id"] as const).map(
        (key) =>
          filters[key] && (
            <p key={key}>
              Only this {key === "creator_id" ? "creator" : "item"}{" "}
              <button
                type="button"
                onClick={() => setParams(toSearch({ ...filters, [key]: undefined }))}
              >
                Clear
              </button>
            </p>
          ),
      )}
      {timeline.isPending && <p>Loading&hellip;</p>}
      {timeline.isError && !timeline.isFetchNextPageError && (
        <ErrorNotice error={timeline.error} onRetry={() => void timeline.refetch()} />
      )}
      {timeline.data && days.length === 0 && (
        <p>{filtered ? "No plays match these filters." : "No plays have been recorded yet."}</p>
      )}
      {days.map((day) => (
        <section key={day.date}>
          <h3>{formatDay(day.date)}</h3>
          <ul className="rows">
            {day.events.map((event) => (
              <li key={event.id} className="row">
                <span className="time">{formatClock(event.started_at, timezone)}</span>
                <div>
                  <strong>{event.item?.title ?? "Unidentified play"}</strong>
                  {event.item && (
                    <div>
                      {/* A creator credited twice (artist, album artist) is named once. */}
                      {[...new Map(event.item.creators.map((c) => [c.id, c.name])).values()].join(
                        ", ",
                      )}
                    </div>
                  )}
                  <div className="meta">
                    {[
                      serviceName(event.service),
                      event.item && KINDS[event.item.kind],
                      durationLabel(event),
                    ]
                      .filter(Boolean)
                      .join(" · ")}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {timeline.isFetchNextPageError && (
        <ErrorNotice error={timeline.error} onRetry={() => void timeline.fetchNextPage()} />
      )}
      {timeline.hasNextPage && (
        <button
          type="button"
          onClick={() => void timeline.fetchNextPage()}
          disabled={timeline.isFetchingNextPage}
        >
          Load more
        </button>
      )}
    </>
  );
}
