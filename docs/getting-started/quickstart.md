# Quickstart

This walkthrough indexes the small sample log that ships with SIESTA and runs one query of each
kind. It assumes the API is reachable at `http://localhost:8000` (for example the
[all-in-one image](installation.md#option-a-all-in-one-docker-image)).

## 1. Get the sample log

`datasets/groundtruth.csv` in the SIESTA repository contains 5 traces and 32 events with three
columns:

```text
trace_id,activity,timestamp
1,D,2025-06-27T03:42:35
1,A,2025-06-27T03:51:35
1,D,2025-06-27T04:00:35
1,C,2025-06-27T04:08:35
...
```

```bash
curl -LO https://raw.githubusercontent.com/siesta-tool/siesta/main/datasets/groundtruth.csv
```

Ordered by timestamp, its traces are:

| trace_id | activities (position 0, 1, 2, ...) |
|---|---|
| 1 | D A D C |
| 2 | B B D A A D A D B |
| 3 | C E A E A |
| 4 | D B E C D D A C D |
| 5 | B A C C B B |

## 2. Index the log

The indexing endpoint takes a multipart form with the file and a JSON `index_config`. The
`field_mappings.csv` entry tells SIESTA which CSV columns hold the trace id, the activity and the
timestamp (see [Indexing configuration](../configuration/indexing.md)).

```bash
curl -X POST http://localhost:8000/indexing/run \
  -F 'index_config={"log_name": "groundtruth", "storage_namespace": "siesta",
                    "field_mappings": {"csv": {"trace_id": "trace_id",
                                               "activity": "activity",
                                               "start_timestamp": "timestamp"}}}' \
  -F "log_file=@groundtruth.csv"
```

```json
{"code": 200, "message": "Indexing: Batch processing completed.", "time": "..."}
```

SIESTA has now built the sequence table, the activity index, the pairs index and the count table
for `groundtruth` under the `siesta` namespace (see [Storage layout](../concepts/storage.md)).
Indexing the same `log_name` again with new events **appends** to these tables incrementally.

## 3. Query the log

All query endpoints take the same JSON body; only the endpoint decides the query type. The pattern
syntax is described in [Pattern language](../usage/pattern-language.md).

=== "Detection"

    Which traces contain a `D`, followed (not necessarily directly) by any number of further `A`s and
    then an `A`?

    ```bash
    curl -X POST http://localhost:8000/querying/detection \
      -H 'Content-Type: application/json' \
      -d '{"log_name": "groundtruth", "query": {"pattern": "D A* A"}}'
    ```

    ```json
    {
      "code": 200,
      "total": 3,
      "detected": [
        {"trace_id": "1", "support": 0.4, "positions": [0, 1]},
        {"trace_id": "2", "support": 0.4, "positions": [2, 3]},
        {"trace_id": "4", "support": 0.4, "positions": [0, 6]}
      ],
      "time": 0.0
    }
    ```

    `positions` are the positions of the first match in each trace (trace 4: `D` at 0, `A` at 6).
    See [Querying](../usage/querying.md#detection) for the meaning of every field.

=== "Statistics"

    Pair statistics for every pair the pattern implies, read from the count table:

    ```bash
    curl -X POST http://localhost:8000/querying/statistics \
      -H 'Content-Type: application/json' \
      -d '{"log_name": "groundtruth", "query": {"pattern": "D A* A"}}'
    ```

    ```json
    {
      "code": 200,
      "time": 0.0,
      "D,A": {"total_duration": 2.64, "total_completions": 4, "min_duration": 0.18,
              "max_duration": 1.62, "sum_squared_duration": 3.0384},
      "A,A": {"total_duration": 2.04, "total_completions": 3, "min_duration": 0.42,
              "max_duration": 1.14, "sum_squared_duration": 1.7064}
    }
    ```

    Values are rounded here. See [Querying](../usage/querying.md#statistics) for how pairs and
    durations are computed.

=== "Exploration"

    Which activity most often continues the prefix `D`?

    ```bash
    curl -X POST http://localhost:8000/querying/exploration \
      -H 'Content-Type: application/json' \
      -d '{"log_name": "groundtruth", "query": {"pattern": "D", "explore_mode": "accurate"}}'
    ```

    ```json
    {
      "code": 200,
      "explored": [
        {"next_activity": "A", "support": 0.6},
        {"next_activity": "D", "support": 0.6},
        {"next_activity": "B", "support": 0.4},
        {"next_activity": "C", "support": 0.4},
        {"next_activity": "E", "support": 0.2}
      ],
      "time": 0.0
    }
    ```

    `support` is the fraction of traces that match `D <next_activity>`.

!!! note "About the example outputs"
    The trace ids, positions, counts and supports above were computed with SIESTA's own pattern
    matcher and pair-extraction code on `groundtruth.csv`. The `time` values (shown as `0.0`) and the
    order of entries with equal support depend on your run.

## 4. Mine constraints and analyse

```bash
# Declare constraints with support >= 0.6
curl -X POST http://localhost:8000/mining/run \
  -H 'Content-Type: application/json' \
  -d '{"log_name": "groundtruth", "support_threshold": 0.6}'

# Loops inside traces
curl -X POST http://localhost:8000/analyser/loop_detection \
  -H 'Content-Type: application/json' \
  -d '{"log_name": "groundtruth"}'
```

See [Mining Declare constraints](../usage/mining.md) and [Process analysis](../usage/analyser.md).

## 5. The same from the command line

Every module except the log manager can also run as a one-off CLI job. Write the configuration to
files and pass the module name (`indexer`, `executor`, `miner`, `analyser`):

```json title="groundtruth.index.json"
{
  "log_name": "groundtruth",
  "log_path": "groundtruth.csv",
  "storage_namespace": "siesta",
  "field_mappings": {
    "csv": {"trace_id": "trace_id", "activity": "activity", "start_timestamp": "timestamp"}
  }
}
```

```json title="groundtruth.query.json"
{
  "log_name": "groundtruth",
  "storage_namespace": "siesta",
  "method": "detection",
  "query": {"pattern": "D A* A"}
}
```

```bash
python3 main.py --config config/siesta.config.json indexer  --index_config groundtruth.index.json
python3 main.py --config config/siesta.config.json executor --query_config groundtruth.query.json
```

The query result is written to the log (`Query result: ...`). See [Usage](../usage/index.md) for
all modules.
