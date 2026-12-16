import { formatSpan } from "../lib/format";

type Figures = {
  event_count: number;
  measured_ms: number;
  estimated_ms: number;
  upper_bound_ms: number;
  unknown_count: number;
};

const plays = (n: number) => `${n} ${n === 1 ? "play" : "plays"}`;

/**
 * The four numbers of a total, shown as four and never added: time that was measured, an
 * estimate from lengths, a ceiling from lengths, and the plays no time can be read for.
 */
export function TotalFigures({ row }: { row: Figures }) {
  return (
    <dl className="figures">
      <dt>Plays</dt>
      <dd>{row.event_count}</dd>
      <dt>Measured</dt>
      <dd>{formatSpan(row.measured_ms)}</dd>
      <dt>Estimated</dt>
      <dd>about {formatSpan(row.estimated_ms)}</dd>
      <dt>At most more</dt>
      <dd>up to {formatSpan(row.upper_bound_ms)}</dd>
      <dt>No length</dt>
      <dd>{plays(row.unknown_count)}</dd>
    </dl>
  );
}
