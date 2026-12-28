# Storage and files

SIESTA keeps two kinds of data: the **tables of each log**, in the storage backend, and **local
files** (tasks, results, configuration overrides), managed by the file manager.

## Tables of a log

With the default S3 storage manager, every log lives under `s3a://<storage_namespace>/<log_name>/`.
Tables are Delta Lake tables unless stated otherwise. All of them can be queried read-only through
[`/manager/query`](../usage/manager.md) under the names below.

| Table (SQL name) | Path | Written by | Content |
|---|---|---|---|
| `sequence_table` | `sequence_table/` | Indexing (merge; existing events skipped) | All events. |
| `activity_index` | `activity_index/` | Indexing (append, partitioned by `activity`) | Events by activity. |
| `pairs_index` | `pairs_index/` | Indexing (append, partitioned by `source`) | Activity-pair occurrences. |
| `count_table` | `count_table/` | Indexing (merge) | Per-pair counts and duration statistics. |
| `last_checked_table` | `last_checked_table/` | Indexing (merge) | Last indexed completion per trace and pair. |
| `trace_metadata_table` | `trace_metadata_table/` | Indexing (overwrite) | Last position per trace. |
| `metadata_table` | `metadata_table/` | Indexing, mining (overwrite) | One row of log-level metadata. |
| `positional_constraints` … `negation_constraints` | `declare_constraints/<category>.parquet` | Mining (overwrite, Parquet) | Per-trace constraint rows. |
| `all_activity_pairs` | `declare_constraints/all_activity_pairs` | Mining | All activity pairs `(source < target)` seen so far. |

Next to the tables, each log has these objects:

| Path | Content |
|---|---|
| `batches/<batch>` | Uploaded files, including [generated logs](../usage/generation.md). A batch is named `<upload time in ns>_<file name>`, so names sort in upload order. |
| `pending_batches/<batch>` | An empty marker for each batch that waits to be indexed. |
| `indexing_journal/<step>.json` | Per indexing step: the batch, whether it finished, and the table versions to restore if it did not. |
| `raw_events/` | Events collected from Kafka (`raw_events_dir`). |
| `checkpoints/` | Checkpoints of the streaming queries (`checkpoint_dir`). |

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

    `count_table`, durations in seconds:

    | Column | Type |
    |---|---|
    | `source`, `target` | string |
    | `total_duration` | float |
    | `total_completions` | int |
    | `min_duration`, `max_duration` | float |
    | `sum_squared_duration` | double |

=== "Bookkeeping"

    `last_checked_table`: `trace_id`, `source`, `target`, `last_checked_moment` (int),
    `last_checked_position` (int, may be null).

    `trace_metadata_table`: `trace_id`, `max_pos` (int).

    `metadata_table`: `log_name`, `storage_namespace`, `trace_count`, `event_count`, `pair_count`,
    `first_timestamp`, `last_timestamp`, `last_mined_timestamp`.

=== "Constraints"

    `*_constraints`: `template`, `source`, `trace_id`, `target`, `occurrences`: one row per trace
    that satisfies a constraint. The aggregated results (support, confidence, interest) are produced
    when mining runs; see [Mining](../usage/mining.md#output-columns).

## Local files

All local files go through the file manager
([`siesta/core/fileManager.py`](https://github.com/siesta-tool/siesta/blob/main/siesta/core/fileManager.py)),
under `output_dir` (default `output`, `/data/output` in the all-in-one image):

```text
output/
  tasks/              <pid>.json (task record), <pid>.result (stored response), <pid>.log (task log); task_dir
  results/<pid>/      result files of a task: CSV, JSON, BPMN, PNML, PNG, HTML, pipeline outputs
  results/untracked/  files written outside a task
  scratch/<pid>/      temporary files of a task, removed when it ends
  system/             overrides.json: runtime configuration changes
  logs/               instrumentation logs
  pipelines/          pipeline definitions, their state between runs, alerts, watchdog.lock
```

Result folders are deleted with their task, when it falls out of the `task_history` latest
finished tasks. File names that requests supply (`output_path`) are reduced to a safe base name,
so no request can write outside these folders. Command-line runs also copy their result to
`<output_path>_<timestamp>.<ext>`, which SIESTA never deletes.

If `output_dir` is not writable (e.g. created by a container running as another user), SIESTA logs
a warning and uses a temporary folder instead, which a later run will not find.

## Inspecting the data directly

Besides `/manager/query`, the MinIO console (port 9001 by default) lets you browse the buckets, and
any Spark session with Delta Lake can read the tables, e.g.
`spark.read.format("delta").load("s3a://siesta/groundtruth/pairs_index")`.
