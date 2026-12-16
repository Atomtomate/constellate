import { useEffect, useState } from "react";

import { KINDS, SERVICES, realDate, type Filters, type ItemKind } from "../lib/filters";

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
      <DateField
        id="f-since"
        label="From"
        value={filters.since ?? ""}
        onChange={(since) => onChange({ ...filters, since })}
      />
      <DateField
        id="f-until"
        label="Until"
        value={filters.until ?? ""}
        onChange={(until) => onChange({ ...filters, until })}
      />
    </div>
  );
}

/**
 * A date that is handed on only once it is a real one, or emptied: a browser reports every
 * digit of a typed year as a change, so the draft stays here until the year is whole.
 */
function DateField({
  id,
  label,
  value,
  onChange,
}: {
  id: string;
  label: string;
  value: string;
  onChange: (next: string | undefined) => void;
}) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);
  return (
    <div>
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="date"
        value={draft}
        onChange={(e) => {
          const next = e.target.value;
          setDraft(next);
          if (next === "" || realDate(next)) onChange(next || undefined);
        }}
      />
    </div>
  );
}
