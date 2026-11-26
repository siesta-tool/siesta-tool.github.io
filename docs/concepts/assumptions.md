# Assumptions & limitations

## Data model

| Assumption | Details |
|---|---|
| Events belong to traces | Every event has a `trace_id` (string). Composite ids can be built from several columns, see [field mappings](../configuration/indexing.md#field-mappings). |
| Activities are labels | `activity` is a string. In patterns, labels outside `[A-Za-z_][A-Za-z0-9_:]*` must be double-quoted. |
| Events are ordered by position | `position` is a 0-based integer per trace, derived from the timestamp (ties broken by input order). |
| One timestamp per event | `start_timestamp` is stored as integer Unix seconds; sub-second precision is lost. Analyses that need an end time read it from an attribute (`end_time`). |
| XES time zones are dropped | XES timestamps are truncated to `yyyy-MM-ddTHH:mm:ss` before parsing. |
| Attributes are strings | Attribute values are stored in a `map<string,string>`; numeric comparisons in patterns convert on the fly. |
| Input formats | Batch: CSV and XES (by file extension). Streaming: one JSON object per Kafka message. |
| Append-only, in time order | New batches add events after the stored ones of the same trace; events are never updated or deleted individually (rebuild with `clear_existing`, or delete the log). |

## Semantics

- **Pairs** are formed with skip-till-next-match and bounded by the indexing
  [lookback](../configuration/indexing.md#lookback). Patterns whose consecutive elements are further
  apart than the lookback are not detected.
- **Sequence in patterns** means "eventually followed by" within the trace, not "directly followed by";
  use `[position=$N+1]` for adjacency.
- **Detection returns the first match per trace** (its positions), not all matches.
- **Statistics** use the count table; **accurate exploration** runs one detection per candidate
  continuation, so its cost grows with the number of distinct successors of the last activity.
- **Mining** support is computed over all traces of the log; confidence and interest are defined only
  for binary templates.

## Deployment

- The only storage backend shipped is S3/MinIO with Delta Lake (others can be
  [added](../extending/storage.md)).
- Computation requires an Apache Spark 4.0.1 cluster (local or standalone/Swarm); executors must run
  the same Python version as the driver.
- The API has **no authentication and no TLS**. Do not expose it publicly without a reverse proxy.
- File outputs (mining CSVs, analyser exports) are written to the local `output/` folder of the
  machine running the API/driver.

## Known issues in the current release

The following behaviours were identified in the `main` branch while writing this documentation. They
are listed so that results can be interpreted correctly.

| Area | Behaviour | Workaround |
|---|---|---|
| Count table after incremental batches | `count_table` is computed from the pairs of the batch being indexed and written in overwrite mode, so after a second batch it reflects only that batch. This affects statistics queries and the candidates/estimates of exploration. | Re-index the whole log with `clear_existing: true` when exact statistics are needed. |
| Duration unit in the count table | Durations are computed as `(target_timestamp − source_timestamp) / 1000` while timestamps are in seconds, so `*_duration` values are in thousands of seconds. | Multiply by 1000 to get seconds. |
| `+` followed by another element | For patterns such as `A+ D`, the CEP adapter reports positions shifted after the Kleene-plus block (e.g. `[1, 3]` instead of `[1, 2]` for `D A D C`). Which traces match is not affected. | Use `positions` from such patterns with care. |
| Optional `?` | The parser accepts `?`, but detection raises `NotImplementedError`. | Write the alternatives explicitly with `\|\|`. |
| `fast` / `hybrid` exploration | These modes read the prefix from `query.alt_pattern` rather than `query.pattern`, so with only `pattern` set they find no candidates. | Send `alt_pattern` with the same value as `pattern`. |
