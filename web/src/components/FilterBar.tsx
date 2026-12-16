import { KINDS, SERVICES, type Filters, type ItemKind } from "../lib/filters";

/**
 * The filters both lists share. It hands back the whole filter set with one field changed, so
 * the route keeps what it holds that the bar does not show (a creator or item filter).
 */
export function FilterBar({
  filters,
  onChange,
}: {
  filters: Filters;
  onChange: (next: Filters) => void;
}) {
  return (
    <div className="filters">
      <div>
        <label htmlFor="f-service">Service</label>
        <select
          id="f-service"
          value={filters.service ?? ""}
          onChange={(e) => onChange({ ...filters, service: e.target.value || undefined })}
        >
          <option value="">Any</option>
          {[...SERVICES].map(([key, name]) => (
            <option key={key} value={key}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor="f-kind">Kind</label>
        <select
          id="f-kind"
          value={filters.kind ?? ""}
          onChange={(e) =>
            onChange({ ...filters, kind: (e.target.value || undefined) as ItemKind | undefined })
          }
        >
          <option value="">Any</option>
          {Object.entries(KINDS).map(([key, name]) => (
            <option key={key} value={key}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor="f-since">From</label>
        <input
          id="f-since"
          type="date"
          value={filters.since ?? ""}
          onChange={(e) => onChange({ ...filters, since: e.target.value || undefined })}
        />
      </div>
      <div>
        <label htmlFor="f-until">Until</label>
        <input
          id="f-until"
          type="date"
          value={filters.until ?? ""}
          onChange={(e) => onChange({ ...filters, until: e.target.value || undefined })}
        />
      </div>
    </div>
  );
}
