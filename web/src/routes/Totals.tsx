import { Link, useSearchParams } from "react-router-dom";

import { EmptyNotice } from "../components/EmptyNotice";
import { ErrorNotice } from "../components/ErrorNotice";
import { FilterBar } from "../components/FilterBar";
import { TotalFigures } from "../components/TotalFigures";
import { usePeriodTotals, useSubjectTotals, type TotalsFilters } from "../hooks/useTotals";
import { parseFilters, toSearch } from "../lib/filters";
import { formatPeriod } from "../lib/format";

const GROUPS = {
  day: "Days",
  week: "Weeks",
  month: "Months",
  creators: "Creators",
  items: "Items",
};
type Group = keyof typeof GROUPS;
type Sort = "time" | "plays";

const search = (group: Group, sort: Sort, filters: TotalsFilters) =>
  `?${new URLSearchParams([["group", group], ["sort", sort], ...toSearch(filters)])}`;

/** `/totals`: time per day, week or month, or per creator or item, filtered by the URL. */
export function Totals() {
  const [params, setParams] = useSearchParams();
  const { service, kind, since, until } = parseFilters(params);
  const filters = { service, kind, since, until };
  const raw = params.get("group") ?? "";
  const group: Group = Object.hasOwn(GROUPS, raw) ? (raw as Group) : "day";
  const sort: Sort = params.get("sort") === "plays" ? "plays" : "time";
  const filtered = Object.values(filters).some((value) => value !== undefined);

  return (
    <>
      <h2>Totals</h2>
      <nav aria-label="Group by" className="tabs">
        {Object.entries(GROUPS).map(([key, name]) => (
          <Link
            key={key}
            to={search(key as Group, sort, filters)}
            aria-current={key === group ? "page" : undefined}
          >
            {name}
          </Link>
        ))}
      </nav>
      <FilterBar filters={filters} onChange={(next) => setParams(search(group, sort, next))} />
      {group === "creators" || group === "items" ? (
        <>
          <label htmlFor="sort">Rank by</label>
          <select
            id="sort"
            value={sort}
            onChange={(e) => setParams(search(group, e.target.value as Sort, filters))}
          >
            <option value="time">Time</option>
            <option value="plays">Plays</option>
          </select>
          <Subjects subject={group} sort={sort} filters={filters} filtered={filtered} />
        </>
      ) : (
        <Periods bucket={group} filters={filters} filtered={filtered} />
      )}
    </>
  );
}

function Periods({
  bucket,
  filters,
  filtered,
}: {
  bucket: "day" | "week" | "month";
  filters: TotalsFilters;
  filtered: boolean;
}) {
  const totals = usePeriodTotals(bucket, filters);
  if (totals.isPending) return <p>Loading&hellip;</p>;
  if (totals.isError) {
    return <ErrorNotice error={totals.error} onRetry={() => void totals.refetch()} />;
  }
  if (totals.data.items.length === 0) return <EmptyNotice filtered={filtered} />;
  return (
    <ul className="rows">
      {totals.data.items.map((row) => (
        <li key={row.period_start} className="card">
          <h3>{formatPeriod(row.period_start, bucket)}</h3>
          <TotalFigures row={row} />
        </li>
      ))}
    </ul>
  );
}

function Subjects({
  subject,
  sort,
  filters,
  filtered,
}: {
  subject: "creators" | "items";
  sort: Sort;
  filters: TotalsFilters;
  filtered: boolean;
}) {
  const totals = useSubjectTotals(subject, sort, filters);
  if (totals.isPending) return <p>Loading&hellip;</p>;
  if (totals.isError) {
    return <ErrorNotice error={totals.error} onRetry={() => void totals.refetch()} />;
  }
  const { items, omitted_count } = totals.data;
  const filterKey = subject === "creators" ? "creator_id" : "item_id";
  return (
    <>
      {omitted_count > 0 && (
        <p>
          Not in this list: {omitted_count} {omitted_count === 1 ? "play" : "plays"} that name no
          item.
        </p>
      )}
      {subject === "creators" && (
        <p>
          A play counts for every creator credited on it, so the rows do not add up to the whole.
          Plays whose item credits nobody are left out and not counted.
        </p>
      )}
      {items.length === 0 ? (
        <EmptyNotice filtered={filtered} />
      ) : (
        <ul className="rows">
          {items.map((row) => (
            <li key={row.id} className="card">
              <h3>
                <Link
                  to={`/timeline?${toSearch({ ...filters, [filterKey]: row.id })}`}
                >
                  {row.label}
                </Link>
              </h3>
              <TotalFigures row={row} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
