import { ErrorNotice } from "../components/ErrorNotice";
import { useSources } from "../hooks/useSources";
import { serviceName } from "../lib/filters";
import { formatAge, formatDateTime } from "../lib/format";

const OUTCOMES = { ok: "OK", partial: "Partial", failed: "Failed" };

function Counts({ title, counts }: { title: string; counts: Record<string, number> }) {
  const entries = Object.entries(counts);
  return (
    entries.length > 0 && (
      <>
        <dt>{title}</dt>
        <dd>{entries.map(([name, n]) => `${name}: ${n}`).join(", ")}</dd>
      </>
    )
  );
}

/** `/sources`: whether capture works, one card per source, a failing one marked. */
export function Sources() {
  const sources = useSources();
  // The last answer's own time, not the clock's: reading it makes every refresh render, so an
  // age moves on even when the answer is the same, as a stopped poller's is.
  const now = sources.dataUpdatedAt;
  const { items, timezone } = sources.data ?? { items: [], timezone: "UTC" };
  return (
    <>
      <h2>Sources</h2>
      {sources.isPending && <p>Loading&hellip;</p>}
      {sources.isError && (
        <ErrorNotice error={sources.error} onRetry={() => void sources.refetch()} />
      )}
      {sources.data && items.length === 0 && <p>No sources are set up yet.</p>}
      <ul className="rows">
        {items.map((source) => {
          const run = source.last_run;
          const bad = run?.outcome === "failed" || run?.outcome === "partial";
          return (
            <li key={source.key} className={bad ? "card failing" : "card"}>
              <h3>
                {serviceName(source.service)} <small>{source.key}</small>
              </h3>
              <dl className="figures">
                <dt>Last success</dt>
                <dd>
                  {source.last_success_at
                    ? `${formatDateTime(source.last_success_at, timezone)} ` +
                      `(${formatAge(source.last_success_at, now)})`
                    : "never"}
                </dd>
                <dt>Last run</dt>
                <dd>
                  {run
                    ? `${run.outcome ? OUTCOMES[run.outcome] : "Running"}, ` +
                      formatDateTime(run.started_at, timezone)
                    : "Never run"}
                </dd>
                {run && <Counts title="Counted" counts={run.counts} />}
                {run && <Counts title="Dropped" counts={run.dropped} />}
                {run?.error && (
                  <>
                    <dt>Error</dt>
                    <dd>{run.error}</dd>
                  </>
                )}
              </dl>
            </li>
          );
        })}
      </ul>
    </>
  );
}
