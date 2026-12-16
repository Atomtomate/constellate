import type { components } from "../api/schema";
import { ErrorNotice } from "../components/ErrorNotice";
import { useSources } from "../hooks/useSources";
import { serviceName } from "../lib/filters";
import { formatAge, formatDateTime } from "../lib/format";

type Run = components["schemas"]["RunOut"];

const OUTCOMES = { ok: "OK", partial: "Partial", failed: "Failed" };

function isBad(run: Run | null): boolean {
  return run?.outcome === "failed" || run?.outcome === "partial";
}

/** How a run ended and when it started, in the API's zone. */
function runLabel(run: Run, timezone: string): string {
  const outcome = run.outcome ? OUTCOMES[run.outcome] : "Running";
  return `${outcome}, ${formatDateTime(run.started_at, timezone)}`;
}

/** The counters above zero: a run has seven, and most of them are zero in most runs. */
function listCounts(counts: Record<string, number>): string {
  return Object.entries(counts)
    .filter(([, n]) => n > 0)
    .map(([name, n]) => `${name}: ${n}`)
    .join(", ");
}

/**
 * One run. An import leaves a run per new file, or a single one when it held no new file, so one
 * run may not say what the import did, and a file that failed is marked here: the card's own mark
 * follows the last run only.
 */
function RunRow({ run, timezone }: { run: Run; timezone: string }) {
  const counted = listCounts(run.counts);
  const dropped = listCounts(run.dropped);
  return (
    <li className={isBad(run) ? "run failing" : "run"}>
      {runLabel(run, timezone)}
      <div className="meta">
        {counted || (run.outcome && run.outcome !== "failed" && "no records")}
        {dropped && ` (dropped ${dropped})`}
      </div>
      {run.error && <div>{run.error}</div>}
    </li>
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
          return (
            <li key={source.key} className={isBad(run) ? "card failing" : "card"}>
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
                <dd>{run ? runLabel(run, timezone) : "Never run"}</dd>
              </dl>
              {source.recent_runs.length > 0 && (
                <details open>
                  <summary>Recent runs, newest first</summary>
                  <ul className="runs">
                    {source.recent_runs.map((recent) => (
                      <RunRow key={recent.id} run={recent} timezone={timezone} />
                    ))}
                  </ul>
                </details>
              )}
            </li>
          );
        })}
      </ul>
    </>
  );
}
