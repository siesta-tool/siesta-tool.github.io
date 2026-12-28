# Assumptions & limitations

## Data model

| Assumption | Details |
|---|---|
| Events belong to traces | Every event has a `trace_id` (string). Composite IDs can be built from several columns, see [field mappings](../configuration/indexing.md#field-mappings). |
| Activities are labels | `activity` is a string. In patterns, labels outside `[A-Za-z_][A-Za-z0-9_:]*` must be double-quoted. |
| Events are ordered by position | `position` is a 0-based integer per trace, derived from the timestamp (ties broken by input order). |
| One timestamp per event | `start_timestamp` is stored as integer Unix seconds; sub-second precision is lost. Analyses that need an end time read it from an attribute (`end_time`). |
| XES time zones are dropped | XES timestamps are truncated to `yyyy-MM-ddTHH:mm:ss` before parsing. |
| Attributes are strings | Attribute values are stored in a `map<string,string>`; numeric comparisons in patterns convert on the fly. |
| Input formats | Files: CSV, XES and JSON (an array, or one event per line), chosen by extension. Streaming: one JSON object per Kafka message. |
| Append-only, in time order | New batches add events after the stored ones of the same trace; events are never updated or deleted individually (start over with `clear_existing`, or delete the log). Uploading the same events twice stores them twice. |

## Semantics

- **Pairs** are formed with skip-till-next-match and bounded by the indexing
  [lookback](../configuration/indexing.md#lookback). Patterns whose consecutive elements are further
  apart than the lookback are not detected.
- **Sequence in patterns** means "eventually followed by" within the trace, not "directly followed
  by"; use `A[position=$1] B[position=$1+1]` for adjacency.
- **Detection returns the first match per trace** (its positions), not all matches. Its `support` is
  the fraction of traces that match, and `support_threshold` applies to the pattern as a whole.
- **The optional quantifier `?`** is parsed but not supported by detection; write the alternatives
  with `||`.
- **Statistics** use the count table; **accurate exploration** runs one detection per candidate
  continuation, so its cost grows with the number of distinct successors of the last activity.
- **Mining** support is computed over all traces of the log; interest is defined only for binary
  templates, and branched constraints report support only.

## Operation

- **One process per log writer.** Requests that change a log are serialised within a SIESTA
  process. Do not change the same log from the command line and the API at the same time.
- **Cancellation is per process.** A task can only be cancelled by the process that runs it.
- **Task results are bounded.** Only the latest `task_history` finished tasks and their result
  files are kept; command-line runs can export results with `output_path`.
- **Streams stop with SIESTA.** A Kafka stream runs until SIESTA stops or a forced Spark restart
  stops it; starting it again resumes from its checkpoint.
- **Task logs** hold what SIESTA's Python code logged in the task, capped at 5 MiB; Spark's own (JVM)
  logs and the lines of Kafka streams are only in the console.
- **Generated logs are drawn in the SIESTA process.** The reference profile is learnt with Spark,
  but the new events are built in the driver, so large logs need driver memory; a run generates at
  most 5,000,000 traces.
- **The watchdog runs only in the API.** Without a running API, no pipeline is triggered
  (command-line runs never start the watchdog). A schedule missed while SIESTA was stopped fires
  once, not once per missed occurrence.

## Deployment

- The only storage backend shipped is S3/MinIO with Delta Lake (others can be
  [added](../extending/storage.md)).
- Spark 4.0.1 runs inside the SIESTA process (`local[*]`) or on a standalone cluster; executors must
  run the same Python version as the driver.
- The API has **no authentication and no TLS**. Do not expose it publicly without a reverse proxy.
  `admin_token` protects only runtime configuration changes.
- Local files (tasks, results, overrides) are written to the `output/` folder of the machine
  running SIESTA.
