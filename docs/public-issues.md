# Public issues for contributors

These issues were filed on GitHub on 2026-12-14. Each section keeps the original title and body and links to the filed issue, where discussion and progress happen. Browse all [open issues](https://github.com/javadzareei/vintagelog/issues) or the [good first issues](https://github.com/javadzareei/vintagelog/labels/good%20first%20issue).

---

## Issue 1
**Filed as:** [#2](https://github.com/javadzareei/vintagelog/issues/2)

**Title:** Add a local Wrangler/Miniflare smoke-test harness for Worker deployment

**Body:**
Add an optional local smoke test using local fixtures (and update `docs/DEPLOYMENT.md` if needed) that runs `worker/worker.js` with KV, cron, and OIDC test bindings and exercises authorized `GET /runs` export, `403`/`451` provider refusal handling, and Python `landing.pull()` / `replay()` end to end. Keep the default `node --test worker/worker.test.mjs` and `pytest` suites free of external network calls and extra runtime dependencies.

---

## Issue 2
**Filed as:** [#3](https://github.com/javadzareei/vintagelog/issues/3)

**Title:** Audit additional example data terms and add multi-page redistributable fixtures

**Body:**
Audit and record collection, archival, attribution, and redistribution conditions for additional keyless open-terms macroeconomic feeds (such as ECB, Bank of England, or BIS public endpoints). Add a multi-page pagination test fixture and a documented, safely redistributable example configuration under `examples/`.

---

## Issue 3
**Filed as:** [#4](https://github.com/javadzareei/vintagelog/issues/4)

**Title:** Add publication calendars (weekdays, holidays, release windows) to freshness checks

**Body:**
Let sources define expected publication weekdays, holiday calendars, and release windows in TOML configuration and `Source` definitions while preserving the calendar-day default. Update `vintagelog.quality` to avoid false-positive missing-day or staleness alerts on skipped holidays, and add unit tests covering both a skipped holiday and a late release.

---

## Issue 4
**Filed as:** [#5](https://github.com/javadzareei/vintagelog/issues/5)

**Title:** Add `vintagelog revisions` command to inspect receipt order and event revisions

**Body:**
Add `vintagelog revisions --store DIR --series ID [--event-time TIMESTAMP] [--at TIMESTAMP]` to inspect receipt order, point-in-time eligibility at an optional historical cutoff, value revisions, revision lag, normalized deltas, and any validation-state change for a series or single event. Support stable JSON and CSV output with source attribution, and use `examples/quickstart-store` to demonstrate how a late revision changes a vintage.

---

## Issue 5
**Filed as:** [#6](https://github.com/javadzareei/vintagelog/issues/6)

**Title:** Add an optional local SQLite query cache for fast `as_of` and `daily` lookups

**Body:**
`Store.observations()` currently scans monthly JSONL files linearly. Add an optional rebuildable local `sqlite3` (standard library) index keyed by `(series, event_time, available_time)` that accelerates repeated `as_of()`, `vintage_as_of()`, and `daily()` queries without modifying the Git-tracked JSONL store.

---

## Issue 6
**Filed as:** [#7](https://github.com/javadzareei/vintagelog/issues/7)

**Title:** Add optional pandas / Polars export helpers (keeping core stdlib-only)

**Body:**
Provide optional DataFrame conversion helpers (under an optional extra or standalone helper module so `vintagelog` core stays Python 3.11+ standard-library-only) that load `daily()` and `vintage_as_of()` results with UTC-typed timestamps and attach provider attribution metadata.

---

## Issue 7
**Filed as:** [#8](https://github.com/javadzareei/vintagelog/issues/8)

**Title:** Add CLI support for manual Worker `after=` cursor backfill beyond the 15-minute KV overlap

**Body:**
Automatic Worker pulls use a bounded 15-minute cursor overlap (`DEFAULT_CURSOR_OVERLAP`) and track temporarily unreadable keys in `status.json` (`worker.pending_runs` and `worker.unreconciled_gaps`). Add a CLI flag (for example `--worker-after RUN_ID`) so operators can manually replay older KV runs when list visibility lagged beyond the automatic overlap window.
