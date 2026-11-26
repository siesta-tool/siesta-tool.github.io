# Storage layout

With the default S3 storage manager every log lives under `s3a://<storage_namespace>/<log_name>/`.
Tables are Delta Lake tables unless stated otherwise. All of them can be queried read-only through
[`/manager/query`](../usage/manager.md) under the names below.

| Table (SQL name) | Path | Written by | Content |
|---|---|---|---|
| `sequence_table` | `sequence_table/` | Indexing (merge/upsert) | All events. |
| `activity_index` | `activity_index/` | Indexing (append, partitioned by `activity`) | Events by activity. |
| `pairs_index` | `pairs_index/` | Indexing (append, partitioned by `source`) | Activity-pair occurrences. |
| `count_table` | `count_table/` | Indexing (overwrite) | Per-pair statistics. |
| `last_checked_table` | `last_checked_table/` | Indexing (overwrite) | Last indexed completion per trace and pair. |
| `trace_metadata_table` | `trace_metadata_table/` | Indexing (overwrite) | Last position per trace. |
| `metadata_table` | `metadata_table/` | Indexing, mining (overwrite) | One row of log-level metadata. |
| `positional_constraints` … `negation_constraints` | `declare_constraints/<category>.parquet` | Mining (overwrite, Parquet) | Per-trace constraint rows. |
| `all_activity_pairs` | `declare_constraints/all_activity_pairs` | Mining | All activity pairs `(source < target)` seen so far. |

Streaming ingestion additionally uses `raw_events/` (collected Kafka events) and checkpoint folders.

## Schemas

=== "Events"

    `sequence_table` and `activity_index`:

    | Column | Type | Notes |
    |---|---|---|
    | `activity` | string | |
    | `trace_id` | string | |
    | `position` | int | 0-based position in the trace |
    | `start_timestamp` | int | Unix epoch seconds |
    | `attributes` | map<string, string> | Selected source columns |

=== "Pairs"

    `pairs_index`:

    | Column | Type |
    |---|---|
    | `source`, `target` | string |
    | `trace_id` | string |
    | `source_timestamp`, `target_timestamp` | int |
    | `source_position`, `target_position` | int |
    | `source_attributes`, `target_attributes` | map<string, string> |

=== "Counts"

    `count_table`:

    | Column | Type |
    |---|---|
    | `source`, `target` | string |
    | `total_duration` | float |
    | `total_completions` | int |
    | `min_duration`, `max_duration` | float |
    | `sum_squared_duration` | double |

=== "Bookkeeping"

    `last_checked_table`: `trace_id`, `source`, `target`, `last_checked_moment` (int).

    `trace_metadata_table`: `trace_id`, `max_pos` (int).

    `metadata_table`: `log_name`, `storage_namespace`, `trace_count`, `event_count`, `pair_count`,
    `first_timestamp`, `last_timestamp`, `last_mined_timestamp`.

=== "Constraints"

    `*_constraints`: `template`, `source`, `trace_id`, `target`, `occurrences` — one row per trace that
    satisfies a constraint. The aggregated results (support, confidence, interest) are produced when
    mining runs; see [Mining](../usage/mining.md#output-columns).

## Inspecting the data directly

Besides `/manager/query`, the MinIO console (port 9001 by default) lets you browse the buckets, and
any Spark session with Delta Lake can read the tables, e.g.
`spark.read.format("delta").load("s3a://siesta/groundtruth/pairs_index")`.
